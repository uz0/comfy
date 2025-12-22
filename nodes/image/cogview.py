"""
ZhipuAI CogView-4 Image Generation Node
Model: cogview-4-250304

Features:
- Chinese AI image generation
- Custom dimensions (512-2048px, divisible by 16)
- HD/Standard quality modes
- Prompt enhancement with GLM
- Content filtering
"""

import json
import time
import warnings
from io import BytesIO
from typing import Any, Dict, Optional, Tuple

import requests
import torch
from PIL import Image

from ...core.api_client import validate_input
from ...core.config import api_key_manager
from ...core.exceptions import APIError, ContentFilterError, ValidationError
from ...core.image_utils import ImageConverter


class CogViewNode:
    """
    ZhipuAI CogView-4 - Chinese AI image generation
    Model: cogview-4-250304

    Supports custom dimensions, HD quality, and prompt enhancement.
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
                        "placeholder": "Describe the image you want to generate (supports Chinese/English)...",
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
                "api_base": (
                    "STRING",
                    {
                        "default": "https://api.z.ai/api/paas/v4",
                        "multiline": False,
                    },
                ),
                "model": (["cogview-4-250304"],),
                # Size configuration
                "size_preset": (
                    [
                        "1024x1024",
                        "768x1344",
                        "864x1152",
                        "1344x768",
                        "1152x864",
                        "1440x720",
                        "720x1440",
                        "custom",
                    ],
                    {"default": "1024x1024"},
                ),
                "width": (
                    "INT",
                    {
                        "default": 1024,
                        "min": 512,
                        "max": 2048,
                        "step": 16,
                        "display": "number",
                    },
                ),
                "height": (
                    "INT",
                    {
                        "default": 1024,
                        "min": 512,
                        "max": 2048,
                        "step": 16,
                        "display": "number",
                    },
                ),
                # Quality settings
                "quality": (["standard", "hd"], {"default": "standard"}),
                # Advanced options
                "user_id": ("STRING", {"default": "", "multiline": False}),
                "enhance_prompt": ("BOOLEAN", {"default": False}),
                "timeout": ("INT", {"default": 60, "min": 30, "max": 120}),
                # Retry settings
                "max_retries": ("INT", {"default": 3, "min": 1, "max": 5}),
            },
            "hidden": {
                "unique_id": "UNIQUE_ID",
            },
        }

    RETURN_TYPES = (
        "IMAGE",
        "STRING",
        "INT",
        "STRING",
    )
    RETURN_NAMES = (
        "image",
        "image_url",
        "content_filter_level",
        "generation_info",
    )
    FUNCTION = "generate"
    CATEGORY = "uz0/API Image"

    @validate_input(
        validators={
            "user_prompt": lambda x: x.strip() if x else "",
            "system_prompt": lambda x: x.strip() if x else "",
        },
    )
    def generate(
        self,
        user_prompt: str,
        system_prompt: str = "",
        api_key: str = "",
        api_base: str = "https://api.z.ai/api/paas/v4",
        model: str = "cogview-4-250304",
        size_preset: str = "1024x1024",
        width: int = 1024,
        height: int = 1024,
        quality: str = "standard",
        user_id: str = "",
        enhance_prompt: bool = False,
        timeout: int = 60,
        max_retries: int = 3,
        **kwargs,
    ) -> Tuple[torch.Tensor, str, int, str]:
        """Generate image using CogView-4

        Args:
            user_prompt: Main description of the image to generate
            system_prompt: Optional style guidance or context
            api_key: ZhipuAI API key (or use environment variable)
            api_base: API base URL
            model: CogView model to use
            size_preset: Predefined size preset or "custom"
            width: Custom width (if size_preset is "custom")
            height: Custom height (if size_preset is "custom")
            quality: "standard" or "hd" quality mode
            user_id: Optional user identifier
            enhance_prompt: Whether to enhance prompt with GLM
            timeout: Request timeout in seconds
            max_retries: Maximum retry attempts

        Returns:
            Tuple of (image_tensor, image_url, content_filter_level, generation_info)
        """
        # Get API configuration
        try:
            api_key = api_key_manager.get_key("zhipuai", api_key)
            api_base = api_key_manager.get_endpoint("zhipuai", api_base)
        except Exception as e:
            raise ValidationError(f"API configuration error: {str(e)}")

        # Combine prompts
        full_prompt = user_prompt.strip()
        if system_prompt.strip():
            full_prompt = f"{system_prompt.strip()}\n\n{user_prompt.strip()}"

        # Determine image dimensions
        if size_preset == "custom":
            image_size = f"{width}x{height}"
        else:
            image_size = size_preset

        # Validate pixel count (max 2^21 pixels)
        try:
            w, h = map(int, image_size.split("x"))
            pixel_count = w * h
            max_pixels = 2**21  # ~2 million pixels

            if pixel_count > max_pixels:
                raise ValidationError(
                    f"Image size {w}x{h} ({pixel_count:,} pixels) exceeds maximum "
                    f"pixel count ({max_pixels:,})"
                )

            # Ensure dimensions are valid
            if w < 512 or h < 512 or w > 2048 or h > 2048:
                raise ValidationError(
                    f"Dimensions must be between 512-2048px. Got {w}x{h}"
                )

            # Ensure divisible by 16
            if w % 16 != 0 or h % 16 != 0:
                raise ValidationError(
                    f"Dimensions must be divisible by 16. Got {w}x{h}"
                )

        except ValueError as e:
            raise ValidationError(f"Invalid image size format: {image_size}")

        # Optional: Enhance prompt with GLM
        if enhance_prompt:
            try:
                full_prompt = self._enhance_prompt_with_glm(
                    full_prompt, api_key, api_base, timeout
                )
            except Exception as e:
                warnings.warn(f"Failed to enhance prompt: {str(e)}")

        # Prepare API request
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept-Language": "en-US,en",
        }

        payload = {
            "model": model,
            "prompt": full_prompt,
            "size": image_size,
            "quality": quality,
        }

        # Add optional user_id
        if user_id.strip():
            payload["user_id"] = user_id.strip()

        # Make request with retry logic
        last_error = None
        result = None
        for attempt in range(max_retries):
            try:
                response = requests.post(
                    f"{api_base}/images/generations",
                    headers=headers,
                    json=payload,
                    timeout=timeout,
                )

                # Handle different response codes
                if response.status_code == 200:
                    result = response.json()
                    break
                elif response.status_code == 401:
                    raise ValidationError("Invalid API key")
                elif response.status_code == 429:
                    retry_after = float(
                        response.headers.get("Retry-After", 30)
                    )
                    warnings.warn(f"Rate limited, waiting {retry_after}s", stacklevel=2)
                    time.sleep(retry_after)
                    continue
                elif response.status_code >= 500:
                    last_error = APIError(
                        f"Server error: {response.status_code}",
                        status_code=response.status_code,
                    )
                    continue
                else:
                    error_data = (
                        response.json()
                        if response.content
                        else {"error": response.text}
                    )
                    raise APIError(
                        f"API error {response.status_code}: {error_data.get('error', {}).get('message', 'Unknown error')}",
                        status_code=response.status_code,
                        response_data=error_data,
                    )

            except requests.Timeout:
                last_error = APIError(f"Request timeout after {timeout}s")
                continue
            except requests.RequestException as e:
                last_error = APIError(f"Request failed: {str(e)}")
                continue

        if last_error:
            raise last_error

        if not result:
            raise APIError("No result returned from API after retries")

        # Parse response
        if not result or "data" not in result or not result["data"]:
            raise APIError("Invalid response format from API")

        image_data = result["data"][0]
        if "url" not in image_data:
            raise APIError("No image URL in response")

        image_url = image_data["url"]

        # Download the generated image
        try:
            img_response = requests.get(image_url, timeout=30)
            img_response.raise_for_status()

            # Load and convert image
            img = Image.open(BytesIO(img_response.content))

            # Convert to RGB if needed
            if img.mode != "RGB":
                img = img.convert("RGB")

            # Ensure correct dimensions
            if img.size != (w, h):
                orig_size = img.size
                img = img.resize((w, h), Image.LANCZOS)
                warnings.warn(f"Image resized from {orig_size} to ({w}, {h})")

            # Convert to ComfyUI tensor
            tensor = ImageConverter.pil_to_tensor([img])

        except Exception as e:
            raise APIError(f"Failed to download or process image: {str(e)}")

        # Extract content filter information
        content_filter_level = 3  # default: least severe
        if "content_filter" in result:
            for cf in result["content_filter"]:
                if cf.get("role") == "assistant":
                    content_filter_level = cf.get("level", 3)
                    break

        # Check for content filtering issues
        if content_filter_level < 3:
            warnings.warn(
                f"Image was content filtered (level: {content_filter_level}). "
                "Result may be modified or censored."
            )

        # Prepare generation info
        generation_info = json.dumps(
            {
                "model": model,
                "prompt": full_prompt,
                "size": image_size,
                "quality": quality,
                "pixels": pixel_count,
                "user_id": user_id,
                "enhanced": enhance_prompt,
                "content_filter_level": content_filter_level,
                "original_prompt": user_prompt,
                "system_prompt": system_prompt,
            },
            indent=2,
        )

        return (tensor, image_url, content_filter_level, generation_info)

    def _enhance_prompt_with_glm(
        self, prompt: str, api_key: str, api_base: str, timeout: int
    ) -> str:
        """Use GLM-4-Plus to enhance the image prompt

        Args:
            prompt: Original prompt to enhance
            api_key: ZhipuAI API key
            api_base: API base URL
            timeout: Request timeout

        Returns:
            Enhanced prompt string
        """
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

        enhancement_prompt = (
            "You are an expert prompt engineer for image generation. "
            "Rewrite the following prompt to be more detailed and descriptive "
            "for CogView-4 image generation. Keep the core concept but add "
            "artistic details, lighting, composition, and style suggestions. "
            "Focus on making the prompt more vivid and specific. "
            "Only return the enhanced prompt, no explanations."
        )

        payload = {
            "model": "glm-4-plus",
            "messages": [
                {"role": "system", "content": enhancement_prompt},
                {"role": "user", "content": prompt},
            ],
            "max_tokens": 500,
            "temperature": 0.7,
            "top_p": 0.9,
        }

        response = requests.post(
            f"{api_base}/chat/completions",
            headers=headers,
            json=payload,
            timeout=timeout,
        )

        if response.status_code == 200:
            result = response.json()
            enhanced = result["choices"][0]["message"]["content"].strip()
            if enhanced and len(enhanced) > len(prompt):
                return enhanced

        return prompt  # Fallback to original

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        """Force regeneration when parameters change"""
        return hash(str(sorted(kwargs.items())))
