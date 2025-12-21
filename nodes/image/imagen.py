"""
Google Imagen 4 Image Generation Node
Models: imagen-4.0-generate-001, imagen-4.0-ultra-generate-001, imagen-4.0-fast-generate-001

Features:
- High-fidelity image generation
- Multiple aspect ratios and sizes
- Advanced prompt enhancement
- Person generation controls
- Comprehensive safety filtering
"""

import json
import warnings
from io import BytesIO
from typing import Any, Dict, List, Optional, Tuple

import google.generativeai as genai
import requests
import torch
from PIL import Image

from ...core.api_client import retry_on_failure, validate_input
from ...core.config import APIKeyManager
from ...core.exceptions import APIError, ContentFilterError, ValidationError
from ...core.image_utils import ImageConverter


class ImagenNode:
    """
    Google Imagen 4 - High-fidelity image generation
    Best for: photorealism, artistic detail, specific styles

    Uses Google's latest Imagen 4 models for high-quality image generation.
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "user_prompt": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "placeholder": "Describe the image you want to generate...",
                    },
                ),
            },
            "optional": {
                "system_prompt": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "placeholder": "Style guidance or context (optional)...",
                    },
                ),
                "api_key": ("STRING", {"default": ""}),
                "model": (
                    [
                        "imagen-4.0-generate-001",
                        "imagen-4.0-ultra-generate-001",
                        "imagen-4.0-fast-generate-001",
                    ],
                    {"default": "imagen-4.0-generate-001"},
                ),
                # Image settings
                "number_of_images": (
                    "INT",
                    {"default": 1, "min": 1, "max": 4},
                ),
                "image_size": (["1K", "2K"], {"default": "1K"}),
                "aspect_ratio": (
                    ["1:1", "3:4", "4:3", "9:16", "16:9"],
                    {"default": "1:1"},
                ),
                # Advanced generation settings
                "enhance_prompt": ("BOOLEAN", {"default": True}),
                "negative_prompt": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "placeholder": "Describe what you DON'T want in the image...",
                    },
                ),
                "seed": ("INT", {"default": -1, "min": -1, "max": 2147483647}),
                # Style and quality controls
                "style": (
                    ["natural", "vivid", "dramatic", "cinematic"],
                    {"default": "natural"},
                ),
                "lighting": (
                    ["natural", "studio", "golden_hour", "dramatic"],
                    {"default": "natural"},
                ),
                "color_palette": (
                    ["vibrant", "pastel", "monochromatic", "vintage"],
                    {"default": "vibrant"},
                ),
                # Safety and content controls
                "person_generation": (
                    ["allow_adult", "dont_allow"],
                    {"default": "allow_adult"},
                ),
                "safety_filter_level": (
                    ["block_some", "block_few", "block_most"],
                    {"default": "block_some"},
                ),
                "enable_aspect_ratio_consistency": (
                    "BOOLEAN",
                    {"default": True},
                ),
                # Technical settings
                "temperature": (
                    "FLOAT",
                    {"default": 0.5, "min": 0.0, "max": 2.0, "step": 0.1},
                ),
                "top_k": ("INT", {"default": 100, "min": 1, "max": 1000}),
                "top_p": (
                    "FLOAT",
                    {"default": 0.95, "min": 0.1, "max": 1.0, "step": 0.05},
                ),
                # API settings
                "timeout": ("INT", {"default": 180, "min": 30, "max": 600}),
                "max_retries": ("INT", {"default": 3, "min": 1, "max": 5}),
            },
            "hidden": {
                "unique_id": "UNIQUE_ID",
            },
        }

    RETURN_TYPES = (
        "IMAGE",
        "STRING",
        "STRING",
    )
    RETURN_NAMES = (
        "images",
        "generation_info",
        "cost_estimate",
    )
    FUNCTION = "generate"
    CATEGORY = "uz0/API Image"

    @validate_input(
        required_fields=["user_prompt"],
        validators={
            "user_prompt": lambda x: x.strip() if x else "",
            "system_prompt": lambda x: x.strip() if x else "",
            "negative_prompt": lambda x: x.strip() if x else "",
            "number_of_images": lambda x: max(1, min(4, int(x))),
        },
    )
    def generate(
        self,
        user_prompt: str,
        system_prompt: str = "",
        api_key: str = "",
        model: str = "imagen-4.0-generate-001",
        number_of_images: int = 1,
        image_size: str = "1K",
        aspect_ratio: str = "1:1",
        enhance_prompt: bool = True,
        negative_prompt: str = "",
        seed: int = -1,
        style: str = "natural",
        lighting: str = "natural",
        color_palette: str = "vibrant",
        person_generation: str = "allow_adult",
        safety_filter_level: str = "block_some",
        enable_aspect_ratio_consistency: bool = True,
        temperature: float = 0.5,
        top_k: int = 100,
        top_p: float = 0.95,
        timeout: int = 180,
        max_retries: int = 3,
        **kwargs,
    ) -> Tuple[torch.Tensor, str, str]:
        """Generate images using Google Imagen 4

        Args:
            user_prompt: Description of the image to generate
            system_prompt: Optional style guidance
            api_key: Google API key
            model: Imagen model to use
            number_of_images: Number of images to generate
            image_size: Base resolution (1K or 2K)
            aspect_ratio: Image aspect ratio
            enhance_prompt: Whether to enhance the prompt
            negative_prompt: What to avoid in the image
            seed: Random seed for reproducibility
            style: Image style
            lighting: Lighting style
            color_palette: Color scheme
            person_generation: Whether to allow adult content
            safety_filter_level: Safety filtering strictness
            enable_aspect_ratio_consistency: Maintain aspect ratio
            temperature: Generation randomness
            top_k: Top-k sampling
            top_p: Top-p sampling
            timeout: Request timeout
            max_retries: Maximum retry attempts

        Returns:
            Tuple of (images_tensor, generation_info, cost_estimate)
        """
        # Get API configuration
        try:
            api_key = APIKeyManager.get_key("gemini", api_key)
        except Exception as e:
            raise ValidationError(f"API configuration error: {str(e)}")

        # Configure Gemini
        genai.configure(api_key=api_key)

        # Combine prompts
        full_prompt = user_prompt.strip()
        if system_prompt.strip():
            full_prompt = f"{system_prompt.strip()}\n\n{user_prompt.strip()}"

        # Add negative prompt if provided
        if negative_prompt.strip():
            full_prompt += f"\n\nAvoid: {negative_prompt.strip()}"

        # Enhance prompt if requested
        if enhance_prompt:
            try:
                full_prompt = self._enhance_prompt_with_gemini(
                    full_prompt, api_key
                )
            except Exception as e:
                warnings.warn(f"Failed to enhance prompt: {str(e)}")

        # Add style descriptors
        style_modifiers = self._get_style_modifiers(
            style, lighting, color_palette
        )
        if style_modifiers:
            full_prompt = f"{style_modifiers}\n\n{full_prompt}"

        # Determine image dimensions
        dimensions = self._get_dimensions(image_size, aspect_ratio)
        width, height = dimensions

        # Prepare generation config
        generation_config = {
            "temperature": temperature,
            "top_k": top_k,
            "top_p": top_p,
            "candidate_count": number_of_images,
        }

        if seed != -1:
            generation_config["seed"] = seed

        # Prepare safety settings
        safety_settings = self._get_safety_settings(
            safety_filter_level, person_generation
        )

        # Manual retry loop to honor max_retries parameter
        def generate_with_retry():
            import time
            last_error = None

            for attempt in range(max_retries):
                try:
                    # Use the new Gen AI client for Imagen image generation
                    client = genai.Client()
                    return client.models.generate_images(
                        model=model,
                        prompt=full_prompt,
                        config=generation_config,
                        safety_settings=safety_settings,
                    )
                except Exception as e:
                    last_error = e
                    if attempt < max_retries - 1:  # Don't sleep on last attempt
                        wait_time = min(2 ** attempt, 30)  # Exponential backoff, capped at 30s
                        print(f"[uz0] Imagen retry in {wait_time}s (attempt {attempt + 1}/{max_retries})")
                        time.sleep(wait_time)

            # If we get here, all retries failed
            raise last_error

        try:
            # Generate content
            response = generate_with_retry()

            # Process response to extract images
            images = self._process_imagen_response(response, width, height)

            if not images:
                raise APIError("No images generated in response")

        except Exception as e:
            if "safety" in str(e).lower():
                raise ContentFilterError(
                    f"Content blocked by safety filters: {str(e)}"
                )
            elif "quota" in str(e).lower() or "rate" in str(e).lower():
                raise APIError(f"API quota/rate limit exceeded: {str(e)}")
            else:
                raise APIError(f"Generation failed: {str(e)}")

        # Convert to ComfyUI tensor
        tensor = ImageConverter.pil_to_tensor(images)

        # Estimate cost using centralized pricing
        from ...core.cost_estimator import CostEstimator

        cost_estimator = CostEstimator()
        estimated_cost = cost_estimator.estimate(
            provider="gemini",
            model=model,
            n=number_of_images,
            operation="image_generation"
        )
        cost_estimate = cost_estimator.format_cost(estimated_cost)

        # Prepare generation info
        generation_info = json.dumps(
            {
                "model": model,
                "prompt": full_prompt,
                "enhanced_prompt": enhance_prompt,
                "negative_prompt": negative_prompt,
                "number_of_images": number_of_images,
                "image_size": image_size,
                "aspect_ratio": aspect_ratio,
                "dimensions": f"{width}x{height}",
                "style": style,
                "lighting": lighting,
                "color_palette": color_palette,
                "temperature": temperature,
                "top_k": top_k,
                "top_p": top_p,
                "seed": seed,
                "person_generation": person_generation,
                "safety_filter_level": safety_filter_level,
                "estimated_cost": estimated_cost,
                "original_prompt": user_prompt,
                "system_prompt": system_prompt,
            },
            indent=2,
        )

        return (tensor, generation_info, cost_estimate)

    def _get_dimensions(
        self, image_size: str, aspect_ratio: str
    ) -> Tuple[int, int]:
        """Calculate image dimensions based on size and aspect ratio"""
        # Base dimensions
        base_sizes = {
            "1K": 1024,
            "2K": 2048,
        }

        base_dim = base_sizes.get(image_size, 1024)

        # Aspect ratio calculations
        aspect_ratios = {
            "1:1": (1, 1),
            "4:3": (4, 3),
            "3:4": (3, 4),
            "16:9": (16, 9),
            "9:16": (9, 16),
        }

        ratio_w, ratio_h = aspect_ratios.get(aspect_ratio, (1, 1))

        # Calculate dimensions to fit within the base size
        if ratio_w >= ratio_h:
            width = base_dim
            height = int(base_dim * ratio_h / ratio_w)
        else:
            height = base_dim
            width = int(base_dim * ratio_w / ratio_h)

        # Ensure dimensions are valid and divisible by 8
        width = max(256, (width // 8) * 8)
        height = max(256, (height // 8) * 8)

        return width, height

    def _get_style_modifiers(
        self, style: str, lighting: str, color_palette: str
    ) -> str:
        """Generate style modifiers for the prompt"""
        modifiers = []

        # Style modifiers
        style_desc = {
            "natural": "photorealistic, natural lighting, authentic",
            "vivid": "vibrant colors, high contrast, saturated",
            "dramatic": "dramatic lighting, high contrast, moody atmosphere",
            "cinematic": "cinematic quality, film grain, dramatic lighting",
        }

        lighting_desc = {
            "natural": "natural daylight",
            "studio": "studio lighting",
            "golden_hour": "golden hour lighting, warm tones",
            "dramatic": "dramatic lighting, high contrast",
        }

        color_desc = {
            "vibrant": "vibrant, saturated colors",
            "pastel": "soft pastel colors, gentle tones",
            "monochromatic": "monochromatic color scheme",
            "vintage": "vintage color grading, film look",
        }

        if style in style_desc:
            modifiers.append(style_desc[style])
        if lighting in lighting_desc:
            modifiers.append(lighting_desc[lighting])
        if color_palette in color_desc:
            modifiers.append(color_desc[color_palette])

        return ", ".join(modifiers)

    def _get_safety_settings(
        self, safety_filter_level: str, person_generation: str
    ):
        """Get safety settings for Imagen"""
        # Note: This is a simplified version. In practice, Imagen uses different
        # safety settings than Gemini text models
        settings = []

        # Map safety levels to current Imagen API values
        level_mapping = {
            "block_most": "block_low_and_above",
            "block_some": "block_medium_and_above",
            "block_few": "block_only_high",
        }

        threshold = level_mapping.get(safety_filter_level, "block_medium_and_above")

        # Person generation settings
        person_generation_setting = "allow_adult" if person_generation == "allow_adult" else "dont_allow"

        # Return settings matching current Imagen API structure
        return {
            "safetySetting": threshold,
            "personGeneration": person_generation_setting,
        }

    def _enhance_prompt_with_gemini(self, prompt: str, api_key: str) -> str:
        """Enhance prompt using Gemini for better image generation"""
        try:
            model = genai.GenerativeModel("gemini-1.5-pro")

            enhancement_prompt = (
                "You are an expert prompt engineer for Google Imagen. "
                "Enhance the following image generation prompt to be more descriptive "
                "and specific. Add details about composition, lighting, style, and mood. "
                "Keep the core concept but make it more vivid and detailed. "
                "Return only the enhanced prompt, no explanations."
            )

            response = model.generate_content(
                f"{enhancement_prompt}\n\nOriginal prompt: {prompt}"
            )

            if response.text and len(response.text.strip()) > len(prompt):
                return response.text.strip()

        except Exception as e:
            warnings.warn(f"Prompt enhancement failed: {str(e)}")

        return prompt

    def _process_imagen_response(
        self, response, width: int, height: int
    ) -> List[Image.Image]:
        """Process Imagen response to extract images"""
        images = []

        # Handle new Gen AI client response format for generate_images
        if hasattr(response, 'generated_images'):
            for generated_image in response.generated_images:
                # Extract image from the new response structure
                if hasattr(generated_image, 'image') and hasattr(generated_image.image, 'bytes_'):
                    img_data = generated_image.image.bytes_
                    img = Image.open(BytesIO(img_data))

                    # Resize to target dimensions if needed
                    if img.size != (width, height):
                        img = img.resize(
                            (width, height), Image.Resampling.LANCZOS
                        )

                    # Convert to RGB if needed
                    if img.mode != "RGB":
                        img = img.convert("RGB")

                    images.append(img)

        # Fallback to old format for backward compatibility
        elif hasattr(response, "candidates"):
            for candidate in response.candidates:
                if hasattr(candidate, "content") and hasattr(
                    candidate.content, "parts"
                ):
                    for part in candidate.content.parts:
                        if hasattr(part, "inline_data") and part.inline_data:
                            # Extract image from inline data
                            import base64

                            img_data = base64.b64decode(part.inline_data.data)
                            img = Image.open(BytesIO(img_data))

                            # Resize to target dimensions if needed
                            if img.size != (width, height):
                                img = img.resize(
                                    (width, height), Image.Resampling.LANCZOS
                                )

                            # Convert to RGB if needed
                            if img.mode != "RGB":
                                img = img.convert("RGB")

                            images.append(img)

        return images

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        """Force regeneration when parameters change"""
        return hash(str(sorted(kwargs.items())))
