"""
Image Input Utility Node - Batch image preparation for API nodes
"""

import torch

from ...core.image_utils import (
    pil_to_tensor,
    prepare_images_for_api,
    resize_for_api,
    tensor_to_pil,
)
from ...core.trouble import trouble


class UZ0ImageInput:
    """Prepare and validate images for API submission."""

    CATEGORY = "uz0/Utils"
    RETURN_TYPES = ("IMAGE", "STRING", "STRING", "INT")
    RETURN_NAMES = ("images", "info", "help", "count")
    FUNCTION = "prepare_images"

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
            "optional": {
                "image_1": ("IMAGE",),
                "image_2": ("IMAGE",),
                "image_3": ("IMAGE",),
                "image_4": ("IMAGE",),
                "image_5": ("IMAGE",),
                "image_batch": ("IMAGE",),
                "max_images": ("INT", {"default": 5, "min": 1, "max": 10}),
                "resize_mode": (["none", "fit_1024", "fit_512", "fit_2048"],),
                "format": (["PNG", "JPEG", "WEBP"],),
                "quality": ("INT", {"default": 95, "min": 1, "max": 100}),
                "preview_count": ("INT", {"default": 1, "min": 1, "max": 10}),
            },
        }

    def get_help(self) -> str:
        """Return help text for this node."""
        return """
📥 Image Input
Prepare images for API nodes with validation and optimization

INPUTS:
• image_1-5: Individual images
• image_batch: Batch of images
• max_images: Maximum images to process (1-10)
• resize_mode: Resize images for API compatibility
• format: Output format (PNG/JPEG/WEBP)
• quality: Compression quality for lossy formats
• preview_count: Number of images to output

OUTPUTS:
• images: Prepared image tensor
• info: Image metadata and processing details
• help: This help text
• count: Number of images processed

TIPS:
- Use individual inputs for different reference images
- Use batch input for multiple similar images
- Most APIs limit to 5 images max
- PNG for quality, JPEG/WEBP for smaller files
        """.strip()

    def prepare_images(
        self,
        image_1=None,
        image_2=None,
        image_3=None,
        image_4=None,
        image_5=None,
        image_batch=None,
        max_images=5,
        resize_mode="fit_1024",
        format="PNG",
        quality=95,
        preview_count=1,
    ):
        """Prepare images for API submission."""
        trouble.clear()

        try:
            # Collect all images
            all_images = []

            # Add individual images
            for i, img in enumerate(
                [image_1, image_2, image_3, image_4, image_5], 1
            ):
                if img is not None:
                    # Convert tensor to PIL image for consistency
                    pil_img = tensor_to_pil(img)
                    if pil_img:  # tensor_to_pil returns a list
                        all_images.extend(pil_img)
                        trouble.info(f"Added image_{i} to batch")

            # Add batch images
            if image_batch is not None:
                # Convert batch to list and add individual images
                batch_pil = tensor_to_pil(image_batch)
                for i, img in enumerate(batch_pil):
                    if len(all_images) < max_images:
                        all_images.append(img)
                        trouble.info(f"Added batch image {i+1} to batch")
                    else:
                        break

            if not all_images:
                trouble.warning("No images provided")
                # Return empty tensor
                empty = torch.zeros((1, 64, 64, 3))
                return empty, "No images provided", self.get_help(), 0

            # Limit to max_images
            if len(all_images) > max_images:
                all_images = all_images[:max_images]
                trouble.warning(f"Limited to {max_images} images")

            # Apply resize mode
            max_dim = 0
            if resize_mode == "fit_1024":
                max_dim = 1024
            elif resize_mode == "fit_512":
                max_dim = 512
            elif resize_mode == "fit_2048":
                max_dim = 2048

            if max_dim > 0:
                resized_images = []
                for img in all_images:
                    resized_img = resize_for_api(img, max_dim)
                    resized_images.append(resized_img)
                all_images = resized_images
                trouble.info(f"Resized images to max {max_dim}px")

            # Convert back to tensor
            image_tensor = pil_to_tensor(all_images)

            # Prepare for API (get base64 for info)
            api_images = prepare_images_for_api(
                image_tensor,
                max_images=max_images,
                max_dim=max_dim if max_dim > 0 else 1024,
                format=format,
                quality=quality,
            )

            # Build info
            info_lines = [
                f"📊 Image Input Summary",
                f"Images processed: {len(all_images)}",
                f"Format: {format}",
                f"Quality: {quality}%",
            ]

            if max_dim > 0:
                info_lines.append(f"Max dimension: {max_dim}px")

            # Add image sizes
            for i, img in enumerate(all_images[:preview_count]):
                w, h = img.size
                info_lines.append(f"Image {i+1}: {w}x{h}px")

            if len(all_images) > preview_count:
                info_lines.append(
                    f"... (+{len(all_images) - preview_count} more)"
                )

            info_lines.append(f"API ready: {len(api_images)} base64 images")

            # Calculate approximate total size
            total_pixels = sum(img.size[0] * img.size[1] for img in all_images)
            info_lines.append(f"Total pixels: {total_pixels:,}")

            info_text = "\n".join(info_lines)
            trouble.success(f"Processed {len(all_images)} images successfully")

            return image_tensor, info_text, self.get_help(), len(all_images)

        except Exception as e:
            trouble.error(f"Image preparation failed: {str(e)}")
            empty = torch.zeros((1, 64, 64, 3))
            return empty, f"❌ Error: {str(e)}", self.get_help(), 0


# Node registration
NODE_CLASS_MAPPINGS = {
    "UZ0_ImageInput": UZ0ImageInput,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "UZ0_ImageInput": "📥 Image Input",
}
