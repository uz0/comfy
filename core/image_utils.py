"""
Image conversion utilities for ComfyUI tensors, PIL images, and base64
"""

import base64
import warnings
from io import BytesIO
from typing import List, Tuple, Union

import numpy as np
import torch
from PIL import Image, ImageOps

from .exceptions import ValidationError


class ImageConverter:
    """Convert between ComfyUI tensors, PIL images, and base64"""

    # Supported image formats for API transmission
    SUPPORTED_FORMATS = ["PNG", "JPEG", "WEBP"]

    # Maximum dimensions for different APIs
    MAX_DIMENSIONS = {
        "openai": {"max_size": 2048, "max_pixels": 2048 * 2048},
        "zhipuai": {"max_size": 2048, "max_pixels": 2**21},  # ~2 million pixels
        "gemini": {"max_size": 4096, "max_pixels": 4096 * 4096},
    }

    @staticmethod
    def tensor_to_pil(tensor: torch.Tensor) -> List[Image.Image]:
        """Convert ComfyUI tensor [B,H,W,C] to list of PIL images

        Args:
            tensor: ComfyUI image tensor with shape [B,H,W,C] in range 0-1

        Returns:
            List of PIL Image objects in RGB mode

        Raises:
            ValidationError: If tensor format is invalid
        """
        if not isinstance(tensor, torch.Tensor):
            raise ValidationError("Input must be a torch.Tensor")

        if tensor.dim() == 3:
            tensor = tensor.unsqueeze(0)
        elif tensor.dim() != 4:
            raise ValidationError(
                f"Expected tensor with 3 or 4 dimensions, got {tensor.dim()}"
            )

        if tensor.shape[0] == 0:
            raise ValidationError("Tensor has no batch dimension")

        # Ensure tensor is in range [0, 1]
        if tensor.min() < 0 or tensor.max() > 1:
            warnings.warn("Tensor values outside [0, 1] range, clamping")
            tensor = torch.clamp(tensor, 0, 1)

        images = []
        for i in range(tensor.shape[0]):
            # Convert to numpy and scale to [0, 255]
            img_np = (tensor[i].cpu().numpy() * 255).astype(np.uint8)

            # Ensure RGB format
            if img_np.shape[2] == 1:
                # Grayscale to RGB
                img_np = np.repeat(img_np, 3, axis=2)
            elif img_np.shape[2] == 4:
                # RGBA to RGB (composite on white)
                rgb = img_np[:, :, :3]
                alpha = img_np[:, :, 3:] / 255.0
                img_np = rgb * alpha + 255 * (1 - alpha)
                img_np = img_np.astype(np.uint8)

            # Create PIL image
            img = Image.fromarray(img_np, mode="RGB")
            images.append(img)

        return images

    @staticmethod
    def pil_to_tensor(images: List[Image.Image]) -> torch.Tensor:
        """Convert list of PIL images to ComfyUI tensor [B,H,W,C]

        Args:
            images: List of PIL Image objects

        Returns:
            ComfyUI tensor [B,H,W,C] float32 in range 0-1
        """
        if not images:
            raise ValidationError("No images provided")

        tensors = []
        for img in images:
            # Convert to RGB if needed
            if img.mode != "RGB":
                img = img.convert("RGB")

            # Convert to numpy array
            img_np = np.array(img, dtype=np.float32) / 255.0

            # Create tensor
            img_tensor = torch.from_numpy(img_np)
            tensors.append(img_tensor)

        return torch.stack(tensors)

    @staticmethod
    def pil_to_base64(
        image: Image.Image, format: str = "PNG", quality: int = 95
    ) -> str:
        """Convert PIL image to base64 string

        Args:
            image: PIL Image object
            format: Image format (PNG, JPEG, WEBP)
            quality: Quality for JPEG/WEBP (0-100)

        Returns:
            Base64 encoded image string
        """
        if format not in ImageConverter.SUPPORTED_FORMATS:
            raise ValueError(f"Unsupported format: {format}")

        buffer = BytesIO()

        # Configure save parameters based on format
        save_kwargs = {}
        if format == "JPEG":
            save_kwargs.update({"quality": quality, "optimize": True})
        elif format == "WEBP":
            save_kwargs.update(
                {"quality": quality, "optimize": True, "method": 6}
            )
        elif format == "PNG":
            save_kwargs.update({"optimize": True})

        image.save(buffer, format=format, **save_kwargs)
        return base64.b64encode(buffer.getvalue()).decode("utf-8")

    @staticmethod
    def base64_to_pil(b64_string: str) -> Image.Image:
        """Convert base64 string to PIL image

        Args:
            b64_string: Base64 encoded image string

        Returns:
            PIL Image object

        Raises:
            ValidationError: If base64 string is invalid
        """
        try:
            img_data = base64.b64decode(b64_string)
            img = Image.open(BytesIO(img_data))
            # Auto-orient based on EXIF immediately after opening
            return ImageOps.exif_transpose(img)
        except Exception as e:
            raise ValidationError(f"Invalid base64 image data: {str(e)}")

    @staticmethod
    def resize_for_api(
        image: Image.Image, provider: str = "openai"
    ) -> Image.Image:
        """Resize image to fit within API limits while maintaining aspect ratio

        Args:
            image: PIL Image to resize
            provider: API provider name for size limits

        Returns:
            Resized PIL Image
        """
        limits = ImageConverter.MAX_DIMENSIONS.get(
            provider, ImageConverter.MAX_DIMENSIONS["openai"]
        )
        max_size = limits["max_size"]
        max_pixels = limits["max_pixels"]

        w, h = image.size

        # Check if resize is needed
        if max(w, h) <= max_size and w * h <= max_pixels:
            return image

        # Calculate new dimensions
        # First respect pixel count limit
        if w * h > max_pixels:
            scale = np.sqrt(max_pixels / (w * h))
            new_w = int(w * scale)
            new_h = int(h * scale)
        else:
            new_w, new_h = w, h

        # Then respect maximum dimension limit
        if max(new_w, new_h) > max_size:
            scale = max_size / max(new_w, new_h)
            new_w = int(new_w * scale)
            new_h = int(new_h * scale)

        # Ensure dimensions are divisible by 8 (required by some APIs)
        new_w = (new_w // 8) * 8
        new_h = (new_h // 8) * 8

        # Ensure dimensions never become zero
        new_w = max(8, new_w)
        new_h = max(8, new_h)

        return image.resize((new_w, new_h), Image.LANCZOS)

    @staticmethod
    def center_crop(
        image: Image.Image, target_size: Tuple[int, int]
    ) -> Image.Image:
        """Center crop image to target size

        Args:
            image: PIL Image to crop
            target_size: (width, height) tuple

        Returns:
            Center-cropped PIL Image
        """
        w, h = image.size
        target_w, target_h = target_size

        # Calculate crop box
        left = (w - target_w) // 2
        top = (h - target_h) // 2
        right = left + target_w
        bottom = top + target_h

        # If image is smaller than target, pad instead
        if w < target_w or h < target_h:
            # Create new image with target size and center the original
            new_img = Image.new("RGB", target_size, (255, 255, 255))
            paste_left = (target_w - w) // 2
            paste_top = (target_h - h) // 2
            new_img.paste(image, (paste_left, paste_top))
            return new_img

        return image.crop((left, top, right, bottom))

    @staticmethod
    def get_image_info(image: Union[Image.Image, torch.Tensor]) -> dict:
        """Get information about an image

        Args:
            image: PIL Image or ComfyUI tensor

        Returns:
            Dict with image information
        """
        if isinstance(image, torch.Tensor):
            if image.dim() == 4:
                batch_size, height, width, channels = image.shape
            else:
                batch_size = 1
                height, width, channels = image.shape
            return {
                "type": "tensor",
                "batch_size": batch_size,
                "height": height,
                "width": width,
                "channels": channels,
                "pixels": height * width * batch_size,
            }
        elif isinstance(image, Image.Image):
            w, h = image.size
            return {
                "type": "pil",
                "mode": image.mode,
                "width": w,
                "height": h,
                "pixels": w * h,
            }
        else:
            raise ValidationError("Unsupported image type")

    @staticmethod
    def optimize_for_api(
        images: List[Image.Image], provider: str = "openai"
    ) -> List[Image.Image]:
        """Optimize images for API transmission

        Args:
            images: List of PIL Images
            provider: API provider name

        Returns:
            List of optimized PIL Images
        """
        optimized = []
        for img in images:
            # Convert to RGB
            if img.mode != "RGB":
                img = img.convert("RGB")

            # Resize if needed
            img = ImageConverter.resize_for_api(img, provider)

            optimized.append(img)

        return optimized


# Enhanced functions for the plan
def tensor_to_pil(images: torch.Tensor) -> List[Image.Image]:
    """
    Convert ComfyUI IMAGE tensor to list of PIL Images.

    IMPORTANT: Properly handles batch dimension!
    ComfyUI IMAGE format: [B, H, W, C] float32 range [0, 1]

    Args:
        images: Tensor [B, H, W, C] or [H, W, C]

    Returns:
        List of PIL Images (length = batch size)
    """
    return ImageConverter.tensor_to_pil(images)


def pil_to_tensor(
    images: Union[Image.Image, List[Image.Image]],
) -> torch.Tensor:
    """
    Convert PIL Image(s) to ComfyUI IMAGE tensor.

    Args:
        images: Single PIL Image or list of PIL Images

    Returns:
        Tensor [B, H, W, C] float32 range [0, 1]
    """
    if isinstance(images, Image.Image):
        images = [images]
    return ImageConverter.pil_to_tensor(images)


def pil_to_base64(
    image: Image.Image, format: str = "PNG", quality: int = 95
) -> str:
    """Convert PIL Image to base64 string for API requests."""
    return ImageConverter.pil_to_base64(image, format, quality)


def base64_to_pil(data: str) -> Image.Image:
    """Convert base64 string to PIL Image."""
    if "," in data:
        data = data.split(",", 1)[1]
    return ImageConverter.base64_to_pil(data)


def resize_for_api(image: Image.Image, max_dim: int = 1024) -> Image.Image:
    """Resize image for API submission, maintaining aspect ratio."""
    width, height = image.size
    if max(width, height) <= max_dim:
        return image

    scale = max_dim / max(width, height)
    new_width = int(width * scale)
    new_height = int(height * scale)

    return image.resize((new_width, new_height), Image.Resampling.LANCZOS)


def prepare_images_for_api(
    images: torch.Tensor,
    max_images: int = 5,
    max_dim: int = 1024,
    format: str = "PNG",
    quality: int = 95,
) -> List[str]:
    """
    Prepare batch images for API submission.

    Args:
        images: ComfyUI IMAGE tensor [B, H, W, C]
        max_images: Maximum images to process
        max_dim: Resize limit
        format: Output format
        quality: Quality for JPEG/WEBP (0-100)

    Returns:
        List of base64-encoded images
    """
    pil_images = tensor_to_pil(images)[:max_images]

    result = []
    for img in pil_images:
        img = resize_for_api(img, max_dim)
        result.append(pil_to_base64(img, format, quality))

    return result
