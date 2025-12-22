"""
Google Gemini Chat Node
Models: gemini-2.0-flash-exp, gemini-1.5-pro, gemini-1.5-flash, gemini-1.5-flash-8b

Features:
- Multimodal chat with vision support
- Advanced safety controls
- Configurable generation parameters
- Multiple model options
- File and document processing
"""

import json
import time
import warnings
from typing import Any, Dict, List, Optional, Tuple

import google.generativeai as genai
import numpy as np
import torch
from google.generativeai.types import HarmBlockThreshold, HarmCategory
from PIL import Image

from ...core.api_client import retry_on_failure, validate_input
from ...core.config import api_key_manager
from ...core.exceptions import APIError, ContentFilterError, ValidationError
from ...core.image_utils import ImageConverter


class GeminiChatNode:
    """
    Google Gemini Chat - Text and Vision capabilities
    Models: gemini-2.0-flash-exp, gemini-1.5-pro, gemini-1.5-flash, gemini-1.5-flash-8b

    Advanced conversational AI with multimodal understanding.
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
                        "placeholder": "Your message or question...",
                    },
                ),
            },
            "optional": {
                "system_prompt": (
                    "STRING",
                    {
                        "default": "You are a helpful AI assistant.",
                        "multiline": True,
                        "placeholder": "System instructions or role definition...",
                    },
                ),
                "api_key": ("STRING", {"default": ""}),
                "model": (
                    [
                        "gemini-2.0-flash-exp",
                        "gemini-1.5-pro",
                        "gemini-1.5-flash",
                        "gemini-1.5-flash-8b",
                    ],
                    {"default": "gemini-1.5-pro"},
                ),
                # Vision input
                "images": ("IMAGE",),
                "files": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "placeholder": "File paths or URLs for additional context...",
                    },
                ),
                # Generation parameters
                "temperature": (
                    "FLOAT",
                    {"default": 0.7, "min": 0.0, "max": 2.0, "step": 0.1},
                ),
                "top_p": (
                    "FLOAT",
                    {"default": 0.95, "min": 0.0, "max": 1.0, "step": 0.05},
                ),
                "top_k": ("INT", {"default": 40, "min": 1, "max": 100}),
                "max_tokens": (
                    "INT",
                    {"default": 4096, "min": 1, "max": 32768},
                ),
                "candidate_count": ("INT", {"default": 1, "min": 1, "max": 8}),
                # Safety settings
                "safety_settings": (
                    ["default", "none", "low", "medium", "high"],
                    {"default": "default"},
                ),
                "block_harassment": ("BOOLEAN", {"default": True}),
                "block_hate_speech": ("BOOLEAN", {"default": True}),
                "block_sexually_explicit": ("BOOLEAN", {"default": True}),
                "block_dangerous_content": ("BOOLEAN", {"default": True}),
                # Advanced options
                "enable_json_mode": ("BOOLEAN", {"default": False}),
                "stream": ("BOOLEAN", {"default": False}),
                "seed": ("INT", {"default": -1, "min": -1, "max": 2147483647}),
                # Context and history
                "chat_history": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "placeholder": "Previous conversation history in JSON format...",
                    },
                ),
                # API settings
                "timeout": ("INT", {"default": 120, "min": 30, "max": 600}),
                "max_retries": ("INT", {"default": 3, "min": 1, "max": 5}),
            },
            "hidden": {
                "unique_id": "UNIQUE_ID",
            },
        }

    RETURN_TYPES = (
        "STRING",
        "STRING",
        "INT",
        "STRING",
    )
    RETURN_NAMES = (
        "response",
        "chat_history",
        "tokens_used",
        "generation_info",
    )
    FUNCTION = "chat"
    CATEGORY = "uz0/API Chat"

    @validate_input(
        required_fields=["user_prompt"],
        validators={
            "user_prompt": lambda x: x.strip() if x else "",
            "system_prompt": lambda x: x.strip() if x else "",
            "chat_history": lambda x: x.strip() if x else "",
        },
    )
    def chat(
        self,
        user_prompt: str,
        system_prompt: str = "You are a helpful AI assistant.",
        api_key: str = "",
        model: str = "gemini-1.5-pro",
        images: Optional[torch.Tensor] = None,
        files: str = "",
        temperature: float = 0.7,
        top_p: float = 0.95,
        top_k: int = 40,
        max_tokens: int = 4096,
        candidate_count: int = 1,
        safety_settings: str = "default",
        block_harassment: bool = True,
        block_hate_speech: bool = True,
        block_sexually_explicit: bool = True,
        block_dangerous_content: bool = True,
        enable_json_mode: bool = False,
        stream: bool = False,
        seed: int = -1,
        chat_history: str = "",
        timeout: int = 120,
        max_retries: int = 3,
        **kwargs,
    ) -> Tuple[str, str, int, str]:
        """Chat with Gemini models

        Args:
            user_prompt: User message or question
            system_prompt: System instructions or role definition
            api_key: Google API key
            model: Gemini model to use
            images: Input images for multimodal chat
            files: File paths or URLs
            temperature: Generation randomness (0.0-2.0)
            top_p: Nucleus sampling parameter
            top_k: Top-k sampling parameter
            max_tokens: Maximum response length
            candidate_count: Number of response candidates
            safety_settings: Safety filtering level
            block_*: Individual safety category blocks
            enable_json_mode: Force JSON response format
            stream: Enable streaming response
            seed: Random seed for reproducibility
            chat_history: Previous conversation history
            timeout: Request timeout
            max_retries: Maximum retry attempts

        Returns:
            Tuple of (response, updated_chat_history, tokens_used, generation_info)
        """
        # Get API configuration
        try:
            api_key = api_key_manager.get_key("gemini", api_key)
        except Exception as e:
            raise ValidationError(f"API configuration error: {str(e)}")

        # Configure Gemini
        genai.configure(api_key=api_key)

        # Prepare safety settings
        gemini_safety_settings = self._get_safety_settings(
            safety_settings,
            block_harassment,
            block_hate_speech,
            block_sexually_explicit,
            block_dangerous_content,
        )

        # Prepare generation config
        generation_config = {
            "temperature": temperature,
            "top_p": top_p,
            "top_k": top_k,
            "max_output_tokens": max_tokens,
            "candidate_count": candidate_count,
        }

        if enable_json_mode:
            generation_config["response_mime_type"] = "application/json"

        if seed != -1:
            generation_config["seed"] = seed

        # Initialize conversation history
        conversation_history = []

        # Parse chat history
        if chat_history.strip():
            try:
                history = json.loads(chat_history.strip())
                if isinstance(history, list):
                    conversation_history = history
                else:
                    warnings.warn(
                        "Invalid chat history format, starting new conversation"
                    )
            except json.JSONDecodeError:
                warnings.warn(
                    "Failed to parse chat history, starting new conversation"
                )

        # System prompt handling
        if system_prompt.strip():
            # For Gemini, system prompt is typically included in the first user message
            full_user_prompt = (
                f"{system_prompt.strip()}\n\n{user_prompt.strip()}"
            )
        else:
            full_user_prompt = user_prompt.strip()

        # Prepare content for Gemini
        content = []

        # Add text content
        content.append(full_user_prompt)

        # Initialize pil_images list
        pil_images = []

        # Add images if provided
        if images is not None:
            pil_images = ImageConverter.tensor_to_pil(images)
            for img in pil_images:
                # Resize image for Gemini API
                img = ImageConverter.resize_for_api(img, "gemini")
                content.append(img)

        # Process files (basic implementation)
        if files.strip():
            try:
                file_list = [
                    f.strip() for f in files.splitlines() if f.strip()
                ]
                # This would be expanded to handle actual file processing
                if file_list:
                    content.append(
                        f"\n\nAdditional context from files: {', '.join(file_list)}"
                    )
            except Exception as e:
                warnings.warn(f"Failed to process files: {str(e)}")

        # Retry logic for API calls
        last_exception = None
        delay = 1.0

        for attempt in range(max_retries + 1):
            try:
                # Initialize model
                gemini_model = genai.GenerativeModel(
                    model_name=model,
                    generation_config=generation_config,
                    safety_settings=gemini_safety_settings,
                )

                # Start chat if we have history
                if conversation_history:
                    chat = gemini_model.start_chat(history=[])

                    # Replay conversation history with validation and normalization
                    normalized_history = []
                    for i, entry in enumerate(conversation_history):
                        try:
                            # Handle different entry formats
                            if isinstance(entry, dict):
                                # Entry is already structured with role
                                if "role" in entry and "content" in entry:
                                    role = entry["role"]
                                    content = entry["content"]
                                    # Normalize role names
                                    if role.lower() in ["user", "human", "prompt"]:
                                        normalized_role = "user"
                                    elif role.lower() in ["assistant", "model", "ai", "bot"]:
                                        normalized_role = "model"
                                    else:
                                        trouble.warning(f"Unknown role '{role}' in chat history entry {i}, skipping")
                                        continue

                                    normalized_history.append({
                                        "role": normalized_role,
                                        "content": str(content)
                                    })
                                else:
                                    trouble.warning(f"Invalid structured entry in chat history at index {i}, skipping")
                                    continue
                            elif isinstance(entry, str):
                                # Entry is a simple string, assume alternating pattern
                                role = "user" if i % 2 == 0 else "model"
                                normalized_history.append({
                                    "role": role,
                                    "content": entry
                                })
                            else:
                                trouble.warning(f"Unsupported entry type in chat history at index {i}, skipping")
                                continue
                        except Exception as e:
                            trouble.warning(f"Error processing chat history entry {i}: {str(e)}, skipping")
                            continue

                    # Apply normalized history to chat
                    for entry in normalized_history:
                        chat.history.append({
                            "role": entry["role"],
                            "parts": [{"text": entry["content"]}]
                        })

                    # Send current message
                    response = chat.send_message(content)
                else:
                    # Direct generation for new conversation
                    response = gemini_model.generate_content(content)

                break  # Success, exit retry loop

            except Exception as e:
                last_exception = e
                if attempt < max_retries:
                    wait_time = delay * (2 ** attempt)
                    trouble.warning(f"Retrying in {wait_time:.1f}s (attempt {attempt + 1}/{max_retries}): {str(e)}")
                    time.sleep(wait_time)
                else:
                    trouble.error(f"All {max_retries} retry attempts failed")
                    raise last_exception

        try:
            # Process response
            response_text = ""
            if hasattr(response, "text"):
                response_text = response.text
            elif hasattr(response, "parts"):
                for part in response.parts:
                    if hasattr(part, "text") and part.text:
                        response_text += part.text

            if not response_text:
                raise APIError("Empty response from model")

            # Estimate token usage (Gemini doesn't always provide token counts)
            tokens_used = self._estimate_tokens(
                full_user_prompt, response_text,
                has_images=images is not None,
                image_count=len(pil_images) if images is not None else 0
            )

        except Exception as e:
            if "safety" in str(e).lower():
                raise ContentFilterError(
                    f"Content blocked by safety filters: {str(e)}"
                )
            elif "quota" in str(e).lower() or "rate" in str(e).lower():
                raise APIError(f"API quota/rate limit exceeded: {str(e)}")
            else:
                raise APIError(f"Generation failed: {str(e)}")

        # Update chat history
        conversation_history.append(full_user_prompt)
        conversation_history.append(response_text)
        updated_history = json.dumps(conversation_history)

        # Prepare generation info
        generation_info = json.dumps(
            {
                "model": model,
                "temperature": temperature,
                "top_p": top_p,
                "top_k": top_k,
                "max_tokens": max_tokens,
                "candidate_count": candidate_count,
                "safety_settings": safety_settings,
                "json_mode": enable_json_mode,
                "stream": stream,
                "has_images": images is not None,
                "image_count": (
                    len(ImageConverter.tensor_to_pil(images))
                    if images is not None
                    else 0
                ),
                "estimated_tokens": tokens_used,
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

        return (response_text, updated_history, tokens_used, generation_info)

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
            "none": HarmBlockThreshold.NONE,
            "low": HarmBlockThreshold.LOW_AND_ABOVE,
            "medium": HarmBlockThreshold.MEDIUM_AND_ABOVE,
            "high": HarmBlockThreshold.ONLY_HIGH,
            "default": HarmBlockThreshold.MEDIUM_AND_ABOVE,
        }

        threshold = thresholds.get(safety_filter, thresholds["default"])

        # Add safety settings based on blocks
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

    def _estimate_tokens(self, prompt: str, response: str, has_images: bool = False, image_count: int = 0) -> int:
        """Estimate token usage (simplified calculation)"""
        # Rough estimation: ~4 characters per token for English text
        prompt_tokens = len(prompt) // 4
        response_tokens = len(response) // 4

        # Add some overhead for images and processing
        # Gemini uses ~258 tokens per image tile
        image_tokens = 258 * image_count if has_images else 0

        return prompt_tokens + response_tokens + image_tokens

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        """Force regeneration when parameters change"""
        return hash(str(sorted(kwargs.items())))
