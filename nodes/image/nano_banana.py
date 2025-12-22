"""
Google Gemini 2.5 Flash Image Generation Node (Nano Banana)
Model: gemini-2.5-flash-image-preview

Features:
- Multimodal image generation with text and vision
- Multiple operations: generate, edit, style_transfer, object_insertion
- Up to 5 reference images for style transfer
- Cost tracking and usage estimation
"""

import json
import time
from typing import Any, Dict, List, Optional, Tuple

import google.generativeai as genai
import numpy as np
import torch
from google.generativeai.types import HarmBlockThreshold, HarmCategory
from PIL import Image

from ...core.api_client import validate_input
from ...core.config import api_key_manager
from ...core.exceptions import APIError, ContentFilterError, ValidationError
from ...core.image_utils import ImageConverter


class NanoBananaNode:
    """
    Google Gemini 2.5 Flash Image (Nano Banana) - Multimodal image generation
    Supports: generate, edit, style_transfer, object_insertion

    Uses Google's Gemini 2.5 Flash model with multimodal capabilities.
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "operation": (
                    ["generate", "edit", "style_transfer", "object_insertion"],
                    {"default": "generate"},
                ),
                "user_prompt": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "placeholder": "Describe the image you want to generate or the operation you want to perform...",
                    },
                ),
            },
            "optional": {
                "system_prompt": (
                    "STRING",
                    {
                        "default": "You are a creative image generation assistant.",
                        "multiline": True,
                        "placeholder": "Optional context or style guidance...",
                    },
                ),
                "api_key": ("STRING", {"default": ""}),
                "model": (
                    [
                        "gemini-2.5-flash-image-preview",
                        "gemini-2.0-flash-exp",
                        "gemini-1.5-flash",
                    ],
                    {"default": "gemini-2.5-flash-image-preview"},
                ),
                # Reference images (up to 5)
                "reference_image_1": ("IMAGE",),
                "reference_image_2": ("IMAGE",),
                "reference_image_3": ("IMAGE",),
                "reference_image_4": ("IMAGE",),
                "reference_image_5": ("IMAGE",),
                # Input image for editing operations
                "input_image": ("IMAGE",),
                # Generation parameters
                "batch_count": ("INT", {"default": 1, "min": 1, "max": 4}),
                "temperature": (
                    "FLOAT",
                    {"default": 0.7, "min": 0.0, "max": 2.0, "step": 0.1},
                ),
                "aspect_ratio": (
                    ["1:1", "16:9", "9:16", "4:3", "3:4"],
                    {"default": "1:1"},
                ),
                "image_size": (["1K", "2K"], {"default": "1K"}),
                # Safety and content settings
                "safety_filter": (
                    ["default", "low", "medium", "high"],
                    {"default": "default"},
                ),
                "block_harassment": ("BOOLEAN", {"default": True}),
                "block_hate_speech": ("BOOLEAN", {"default": True}),
                "block_sexually_explicit": ("BOOLEAN", {"default": True}),
                "block_dangerous_content": ("BOOLEAN", {"default": True}),
                # Advanced options
                "seed": ("INT", {"default": -1, "min": -1, "max": 2147483647}),
                "timeout": ("INT", {"default": 120, "min": 30, "max": 300}),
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
        "STRING",
    )
    RETURN_NAMES = (
        "images",
        "response_text",
        "cost_estimate",
        "generation_info",
    )
    FUNCTION = "generate"
    CATEGORY = "uz0/API Image"

    @validate_input(
        validators={
            "user_prompt": lambda x: x.strip() if x else "",
            "system_prompt": lambda x: x.strip() if x else "",
            "batch_count": lambda x: max(1, min(4, int(x))),
        },
    )
    def generate(
        self,
        operation: str,
        user_prompt: str,
        system_prompt: str = "You are a creative image generation assistant.",
        api_key: str = "",
        model: str = "gemini-2.5-flash-image-preview",
        reference_image_1: Optional[torch.Tensor] = None,
        reference_image_2: Optional[torch.Tensor] = None,
        reference_image_3: Optional[torch.Tensor] = None,
        reference_image_4: Optional[torch.Tensor] = None,
        reference_image_5: Optional[torch.Tensor] = None,
        input_image: Optional[torch.Tensor] = None,
        batch_count: int = 1,
        temperature: float = 0.7,
        aspect_ratio: str = "1:1",
        image_size: str = "1K",
        safety_filter: str = "default",
        block_harassment: bool = True,
        block_hate_speech: bool = True,
        block_sexually_explicit: bool = True,
        block_dangerous_content: bool = True,
        seed: int = -1,
        timeout: int = 120,
        max_retries: int = 3,
        **kwargs,
    ) -> Tuple[torch.Tensor, str, str, str]:
        """Generate images using Gemini Flash (Nano Banana)

        Args:
            operation: Type of operation (generate, edit, style_transfer, object_insertion)
            user_prompt: Description of what to generate or modify
            system_prompt: Context or style guidance
            api_key: Google API key
            model: Gemini model to use
            reference_image_1-5: Reference images for style transfer
            input_image: Base image for editing operations
            batch_count: Number of images to generate
            temperature: Generation randomness (0.0-2.0)
            aspect_ratio: Image aspect ratio
            image_size: Image resolution (1K or 2K)
            safety_filter: Safety filtering level
            block_*: Individual safety category blocks
            seed: Random seed for reproducibility
            timeout: Request timeout (currently used for logging purposes)
            max_retries: Maximum retry attempts with exponential backoff

        Returns:
            Tuple of (images_tensor, response_text, cost_estimate, generation_info)
        """
        # Get API configuration
        try:
            api_key = api_key_manager.get_key("gemini", api_key)
        except Exception as e:
            raise ValidationError(f"API configuration error: {str(e)}")

        # Validate operation requirements
        if operation in ["edit", "object_insertion"] and input_image is None:
            raise ValidationError(
                f"Input image is required for {operation} operation"
            )

        # Collect all reference images
        reference_images = []
        reference_tensors = [
            reference_image_1,
            reference_image_2,
            reference_image_3,
            reference_image_4,
            reference_image_5,
        ]

        for img_tensor in reference_tensors:
            if img_tensor is not None:
                ref_imgs = ImageConverter.tensor_to_pil(img_tensor)
                reference_images.extend(ref_imgs)

        # Limit reference images
        reference_images = reference_images[:5]

        # Configure safety settings
        safety_settings = self._get_safety_settings(
            safety_filter,
            block_harassment,
            block_hate_speech,
            block_sexually_explicit,
            block_dangerous_content,
        )

        # Initialize Gemini
        genai.configure(api_key=api_key)

        # Create model configuration
        generation_config = {
            "temperature": temperature,
            "candidate_count": batch_count,
            "response_modalities": ["TEXT", "IMAGE"],
        }

        # Set seed if provided
        if seed != -1:
            generation_config["seed"] = seed

        # Determine image dimensions
        if image_size == "1K":
            base_size = 1024
        else:  # 2K
            base_size = 2048

        # Calculate dimensions based on aspect ratio
        aspect_ratios = {
            "1:1": (1, 1),
            "16:9": (16, 9),
            "9:16": (9, 16),
            "4:3": (4, 3),
            "3:4": (3, 4),
        }

        ratio_w, ratio_h = aspect_ratios.get(aspect_ratio, (1, 1))
        scale_factor = base_size / max(ratio_w, ratio_h)
        width = int(ratio_w * scale_factor)
        height = int(ratio_h * scale_factor)

        # Ensure dimensions are valid
        width = (width // 8) * 8  # Ensure divisible by 8
        height = (height // 8) * 8

        # Build prompt based on operation
        full_prompt = self._build_prompt(
            operation, user_prompt, system_prompt, width, height
        )

        # Prepare content for Gemini
        content = [full_prompt]

        # Add reference images
        for ref_img in reference_images:
            content.append(ref_img)

        # Add input image for editing operations
        if input_image is not None:
            input_images = ImageConverter.tensor_to_pil(input_image)
            if input_images:
                content.append(input_images[0])

        try:
            # Initialize model
            gemini_model = genai.GenerativeModel(
                model_name=model,
                generation_config=generation_config,
                safety_settings=safety_settings,
            )

            # Generate content with retry logic
            response = None
            last_exception = None

            for attempt in range(max_retries + 1):  # +1 for initial attempt
                try:
                    # Configure generation with timeout
                    genai.configure(api_key=api_key)
                    response = gemini_model.generate_content(content)
                    break  # Success, exit retry loop
                except Exception as e:
                    last_exception = e
                    if attempt < max_retries:
                        # Exponential backoff: wait 1s, 2s, 4s...
                        wait_time = 2 ** attempt
                        trouble.warning(f"Generation attempt {attempt + 1} failed, retrying in {wait_time}s: {str(e)}")
                        time.sleep(wait_time)
                    else:
                        trouble.error(f"All {max_retries + 1} generation attempts failed")

            if response is None:
                raise last_exception or APIError("Failed to generate content after retries")

            # Process response
            images, response_text = self._process_response(
                response, width, height
            )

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
            operation="image_generation",
            count=batch_count
        )
        cost_estimate = cost_estimator.format_cost(estimated_cost)

        # Prepare generation info
        generation_info = json.dumps(
            {
                "model": model,
                "operation": operation,
                "prompt": full_prompt,
                "batch_count": batch_count,
                "temperature": temperature,
                "aspect_ratio": aspect_ratio,
                "image_size": image_size,
                "dimensions": f"{width}x{height}",
                "reference_images": len(reference_images),
                "has_input_image": input_image is not None,
                "safety_filter": safety_filter,
                "estimated_cost": estimated_cost,
                "response_candidates": (
                    len(response.candidates)
                    if hasattr(response, "candidates")
                    else 1
                ),
                "original_prompt": user_prompt,
                "system_prompt": system_prompt,
            },
            indent=2,
        )

        return (tensor, response_text, cost_estimate, generation_info)

    def _get_safety_settings(
        self,
        safety_filter: str,
        block_harassment: bool,
        block_hate_speech: bool,
        block_sexually_explicit: bool,
        block_dangerous_content: bool,
    ) -> List[Dict]:
        """Get safety settings for Gemini"""
        settings = []

        # Define block thresholds
        thresholds = {
            "low": HarmBlockThreshold.LOW_AND_ABOVE,
            "medium": HarmBlockThreshold.MEDIUM_AND_ABOVE,
            "high": HarmBlockThreshold.ONLY_HIGH,
            "default": HarmBlockThreshold.MEDIUM_AND_ABOVE,
        }

        threshold = thresholds.get(safety_filter, thresholds["default"])

        # Add safety settings
        if block_harassment:
            settings.append(
                {
                    "category": HarmCategory.HARM_CATEGORY_HARASSMENT,
                    "threshold": threshold,
                }
            )

        if block_hate_speech:
            settings.append(
                {
                    "category": HarmCategory.HARM_CATEGORY_HATE_SPEECH,
                    "threshold": threshold,
                }
            )

        if block_sexually_explicit:
            settings.append(
                {
                    "category": HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT,
                    "threshold": threshold,
                }
            )

        if block_dangerous_content:
            settings.append(
                {
                    "category": HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT,
                    "threshold": threshold,
                }
            )

        return settings

    def _build_prompt(
        self,
        operation: str,
        user_prompt: str,
        system_prompt: str,
        width: int,
        height: int,
    ) -> str:
        """Build the prompt for the specific operation"""
        base_prompt = f"{system_prompt}\n\n" if system_prompt else ""

        if operation == "generate":
            base_prompt += (
                f"Generate an image based on this description: {user_prompt}\n"
                f"Image size: {width}x{height} pixels.\n"
                f"Create a high-quality, detailed image that matches the description."
            )

        elif operation == "edit":
            base_prompt += (
                f"Edit the provided image according to this instruction: {user_prompt}\n"
                f"Maintain the original image dimensions: {width}x{height}.\n"
                f"Apply the requested changes while preserving the overall composition and quality."
            )

        elif operation == "style_transfer":
            base_prompt += (
                f"Apply the style from the reference images to create a new image: {user_prompt}\n"
                f"Image size: {width}x{height} pixels.\n"
                f"Analyze the artistic style from the reference images and apply it to generate "
                f"a new image following the description while maintaining that style."
            )

        elif operation == "object_insertion":
            base_prompt += (
                f"Insert objects or elements into the provided image: {user_prompt}\n"
                f"Maintain the original image dimensions: {width}x{height}.\n"
                f"Seamlessly integrate the requested elements into the existing image "
                f"while maintaining photorealism and consistent lighting."
            )

        base_prompt += "\n\nPlease generate the image as requested."

        return base_prompt

    def _process_response(
        self, response, width: int, height: int
    ) -> Tuple[List[Image.Image], str]:
        """Process Gemini response to extract images and text"""
        images = []
        text_parts = []

        if hasattr(response, "parts"):
            for part in response.parts:
                if hasattr(part, "text") and part.text:
                    text_parts.append(part.text)
                elif hasattr(part, "inline_data") and part.inline_data:
                    # Extract image from inline data
                    import base64
                    from io import BytesIO

                    img_data = base64.b64decode(part.inline_data.data)
                    img = Image.open(BytesIO(img_data))

                    # Resize to target dimensions if needed
                    if img.size != (width, height):
                        img = img.resize((width, height), Image.LANCZOS)

                    # Convert to RGB if needed
                    if img.mode != "RGB":
                        img = img.convert("RGB")

                    images.append(img)

        response_text = (
            "\n".join(text_parts)
            if text_parts
            else "Image generated successfully"
        )

        return images, response_text

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        """Force regeneration when parameters change"""
        return hash(str(sorted(kwargs.items())))
