"""
OpenAI GPT Image Generation Node
Models: gpt-image-1, gpt-image-1.5, gpt-image-1-mini

Features:
- State-of-the-art multimodal image generation
- Edit and generation operations
- Transparent backgrounds with PNG
- Token-based pricing and usage tracking
- Comprehensive parameter exposure
"""

import base64
import json
import time
import warnings
from io import BytesIO
from typing import Any, Dict, List, Optional, Tuple

import requests
import torch
from PIL import Image

from ...core.api_client import retry_on_failure, validate_input
from ...core.config import api_key_manager
from ...core.exceptions import APIError, ContentFilterError, ValidationError
from ...core.image_utils import ImageConverter


class GPTImageNode:
    """
    OpenAI GPT Image - State-of-the-art multimodal image generation
    Models: gpt-image-1, gpt-image-1-mini, gpt-image-1.5

    Supports generation, editing, and comprehensive output format control.
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "operation": (["generate", "edit"], {"default": "generate"}),
                "user_prompt": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "placeholder": "Describe the image you want to generate or edit...",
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
                        "default": "https://api.openai.com/v1",
                        "multiline": False,
                    },
                ),
                "model": (
                    [
                        "gpt-image-1.5",
                        "gpt-image-1",
                        "gpt-image-1-mini",
                    ],
                    {"default": "gpt-image-1.5"},
                ),
                # Input images for editing
                "input_image": ("IMAGE",),
                "mask_image": ("IMAGE",),
                "reference_images": ("IMAGE",),  # Batch support
                # Generation parameters
                "n": ("INT", {"default": 1, "min": 1, "max": 10}),
                "size": (
                    ["1024x1024", "1536x1024", "1024x1536", "auto"],
                    {"default": "1024x1024"},
                ),
                "quality": (
                    ["auto", "high", "medium", "low"],
                    {"default": "auto"},
                ),
                "style": (["vivid", "natural"], {"default": "vivid"}),
                # Output format control
                "output_format": (["png", "jpeg", "webp"], {"default": "png"}),
                "output_compression": (
                    "INT",
                    {
                        "default": 100,
                        "min": 0,
                        "max": 100,
                        "step": 1,
                        "display": "slider",
                    },
                ),
                "background": (
                    ["auto", "transparent", "opaque"],
                    {"default": "auto"},
                ),
                # Content and moderation
                "moderation": (["auto", "low"], {"default": "auto"}),
                "seed": ("INT", {"default": -1, "min": -1, "max": 2147483647}),
                "response_format": (["url", "b64_json"], {"default": "url"}),
                # Advanced options
                "user": ("STRING", {"default": ""}),
                "timeout": ("INT", {"default": 120, "min": 30, "max": 300}),
                "max_retries": ("INT", {"default": 3, "min": 1, "max": 5}),
                # Future features (commented out as they may not be fully supported)
                # "stream": ("BOOLEAN", {"default": False}),
                # "partial_images": ("INT", {"default": 0, "min": 0, "max": 3}),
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
        "images",
        "generation_info",
        "tokens_used",
        "api_response",
    )
    FUNCTION = "generate"
    CATEGORY = "uz0/API Image"

    @validate_input(
        validators={
            "user_prompt": lambda x: x.strip() if x and x.strip() else (_ for _ in ()).throw(ValueError("user_prompt is required")),
            "system_prompt": lambda x: x.strip() if x else "",
            "n": lambda x: max(1, min(10, int(x))),
        },
    )
    def generate(
        self,
        operation: str,
        user_prompt: str,
        system_prompt: str = "",
        api_key: str = "",
        api_base: str = "https://api.openai.com/v1",
        model: str = "gpt-image-1.5",
        input_image: Optional[torch.Tensor] = None,
        mask_image: Optional[torch.Tensor] = None,
        reference_images: Optional[torch.Tensor] = None,
        n: int = 1,
        size: str = "1024x1024",
        quality: str = "auto",
        style: str = "vivid",
        output_format: str = "png",
        output_compression: int = 100,
        background: str = "auto",
        moderation: str = "auto",
        seed: int = -1,
        response_format: str = "url",
        user: str = "",
        timeout: int = 120,
        max_retries: int = 3,
        **kwargs,
    ) -> Tuple[torch.Tensor, str, int, str]:
        """Generate or edit images using OpenAI GPT Image models

        Args:
            operation: "generate" or "edit"
            user_prompt: Description of image to generate or edit
            system_prompt: Optional style guidance
            api_key: OpenAI API key
            api_base: API base URL
            model: GPT Image model to use
            input_image: Input image for editing (required for edit operation)
            mask_image: Mask for editing operation
            reference_images: Reference images for style guidance
            n: Number of images to generate (1-10)
            size: Image size or "auto"
            quality: Image quality setting
            style: Image style (vivid/natural)
            output_format: Output image format
            output_compression: Compression for JPEG/WEBP
            background: Background setting
            moderation: Content moderation level
            seed: Random seed for reproducibility
            response_format: Response format (url or base64)
            user: User identifier
            timeout: Request timeout
            max_retries: Maximum retry attempts

        Returns:
            Tuple of (images_tensor, generation_info, tokens_used, api_response)
        """
        # Get API configuration
        try:
            api_key = api_key_manager.get_key("openai", api_key)
            api_base = api_key_manager.get_endpoint("openai", api_base)
        except Exception as e:
            raise ValidationError(f"API configuration error: {str(e)}")

        # Validate operation requirements
        if operation == "edit" and input_image is None:
            raise ValidationError("Input image is required for edit operation")

        # Combine prompts
        full_prompt = user_prompt.strip()
        if system_prompt.strip():
            full_prompt = f"{system_prompt.strip()}\n\n{user_prompt.strip()}"

        # Prepare request headers
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

        # Prepare base payload
        payload = {
            "model": model,
            "prompt": full_prompt,
            "n": n,
            "response_format": response_format,
        }

        # Add optional parameters
        if size != "auto":
            payload["size"] = size

        if quality != "auto":
            payload["quality"] = quality

        if style != "vivid":  # Only add if not default
            payload["style"] = style

        if seed != -1:
            payload["seed"] = seed

        if user.strip():
            payload["user"] = user.strip()

        # Format and compression settings
        if output_format != "png":
            payload["format"] = output_format
            if output_format in ["jpeg", "webp"]:
                payload["output_compression"] = output_compression

        if background != "auto":
            if background == "transparent":
                payload["background"] = "transparent"
            elif background == "opaque":
                payload["background"] = "opaque"

        # Moderation settings
        if moderation != "auto":
            payload["moderation"] = moderation

        # Determine endpoint and handle images
        if operation == "edit":
            endpoint = "images/edits"

            # Convert and encode input image
            input_images = ImageConverter.tensor_to_pil(input_image)
            if len(input_images) > 1:
                input_images = [input_images[0]]  # Use first image for editing

            # Convert input image to RGB for editing
            input_img = input_images[0].convert("RGB")
            input_buffer = BytesIO()
            input_img.save(input_buffer, format="PNG")
            input_buffer.seek(0)

            # Prepare files for multipart form data
            files = {
                "image": ("image.png", input_buffer, "image/png"),
                "prompt": (None, full_prompt),
            }

            # Add mask if provided
            if mask_image is not None:
                mask_images = ImageConverter.tensor_to_pil(mask_image)
                if len(mask_images) > 1:
                    mask_images = [mask_images[0]]

                # Ensure mask is grayscale
                mask_img = mask_images[0].convert("L")
                mask_buffer = BytesIO()
                mask_img.save(mask_buffer, format="PNG")
                mask_buffer.seek(0)
                files["mask"] = ("mask.png", mask_buffer, "image/png")

            # Add other parameters as form fields
            if n != 1:
                files["n"] = (None, str(n))
            if size != "auto":
                files["size"] = (None, size)
            if response_format != "url":
                files["response_format"] = (None, response_format)
            if user.strip():
                files["user"] = (None, user.strip())

            # Make multipart form request
            headers.pop("Content-Type", None)  # Let requests set it

        else:  # generate operation
            endpoint = "images/generations"
            files = None

            # Add reference images if provided
            if reference_images is not None:
                ref_images = ImageConverter.tensor_to_pil(reference_images)
                ref_b64_list = []

                for i, ref_img in enumerate(
                    ref_images[:4]
                ):  # Limit to 4 reference images
                    ref_b64_list.append(
                        ImageConverter.pil_to_base64(ref_img, format="PNG")
                    )

                if ref_b64_list:
                    payload["reference_images"] = ref_b64_list

        # Make request with retry logic
        last_error = None
        for attempt in range(max_retries):
            try:
                if operation == "edit":
                    response = requests.post(
                        f"{api_base}/{endpoint}",
                        headers=headers,
                        files=files,
                        timeout=timeout,
                    )
                else:
                    response = requests.post(
                        f"{api_base}/{endpoint}",
                        headers=headers,
                        json=payload,
                        timeout=timeout,
                    )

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

        else:
            # Loop exhausted without success
            if last_error:
                raise last_error
            raise APIError("Max retries exceeded without response")

        # Parse response and process images (only reached via break)
        if "data" not in result or not result["data"]:
            raise APIError("Invalid response format from API")

        images = []
        total_pixels = 0
        image_urls = []

        for item in result["data"]:
            if response_format == "url":
                # Download image from URL
                img_url = item["url"]
                image_urls.append(img_url)

                try:
                    img_response = requests.get(img_url, timeout=30)
                    img_response.raise_for_status()
                    img = Image.open(BytesIO(img_response.content))

                except Exception as e:
                    raise APIError(f"Failed to download image: {str(e)}")

            else:  # b64_json
                # Decode base64 image
                b64_data = item["b64_json"]
                try:
                    img = ImageConverter.base64_to_pil(b64_data)
                except Exception as e:
                    raise APIError(f"Failed to decode base64 image: {str(e)}")

            # Convert to RGB if needed, but preserve alpha channel for transparent PNGs
            if img.mode != "RGB":
                if background == "transparent" and output_format == "png":
                    # Keep alpha channel for transparent PNGs
                    if img.mode != "RGBA":
                        img = img.convert("RGBA")
                else:
                    img = img.convert("RGB")

            # Resize to target size if specified
            if size != "auto" and "x" in size:
                target_w, target_h = map(int, size.split("x"))
                if img.size != (target_w, target_h):
                    img = img.resize((target_w, target_h), Image.LANCZOS)

            images.append(img)
            total_pixels += img.size[0] * img.size[1]

        # Convert to ComfyUI tensor
        tensor = ImageConverter.pil_to_tensor(images)

        # Estimate token usage (simplified calculation)
        # GPT Image pricing is complex, this is a rough estimate
        base_tokens = 100 * len(user_prompt.split())
        generation_tokens = total_pixels // 1000  # Rough estimate
        tokens_used = base_tokens + generation_tokens

        # Prepare generation info
        generation_info = json.dumps(
            {
                "model": model,
                "operation": operation,
                "prompt": full_prompt,
                "n": n,
                "size": size,
                "quality": quality,
                "style": style,
                "output_format": output_format,
                "background": background,
                "moderation": moderation,
                "seed": seed,
                "total_images": len(images),
                "total_pixels": total_pixels,
                "estimated_tokens": tokens_used,
                "image_urls": image_urls,
                "original_prompt": user_prompt,
                "system_prompt": system_prompt,
            },
            indent=2,
        )

        # Store full API response
        api_response_json = json.dumps(result, indent=2)

        return (tensor, generation_info, tokens_used, api_response_json)

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        """Force regeneration when parameters change"""
        return hash(str(sorted(kwargs.items())))
