"""
OpenAI Chat Completion Node
Models: gpt-4o, gpt-4o-mini, gpt-4-turbo, gpt-4, gpt-3.5-turbo

Features:
- GPT-4o vision support
- Tool calling and function execution
- JSON mode and structured output
- Streaming support
- Custom API endpoints
- Comprehensive parameter exposure
"""

import base64
import json
import warnings
from io import BytesIO
from typing import Any, Dict, List, Optional, Tuple

import requests
import torch

from ...core.api_client import retry_on_failure, validate_input
from ...core.config import APIKeyManager
from ...core.exceptions import APIError, ContentFilterError, ValidationError
from ...core.image_utils import ImageConverter


class OpenAIChatNode:
    """
    OpenAI Chat - GPT-4o, GPT-4o-mini with vision support

    Comprehensive OpenAI chat completion with full parameter control.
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
                "api_base": (
                    "STRING",
                    {
                        "default": "https://api.openai.com/v1",
                        "multiline": False,
                    },
                ),
                "model": (
                    [
                        "gpt-4o",
                        "gpt-4o-mini",
                        "gpt-4-turbo",
                        "gpt-4",
                        "gpt-4-32k",
                        "gpt-3.5-turbo",
                        "gpt-3.5-turbo-16k",
                    ],
                    {"default": "gpt-4o"},
                ),
                # Vision input
                "images": ("IMAGE",),
                "image_detail": (["auto", "low", "high"], {"default": "auto"}),
                # Files and attachments
                "files": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "placeholder": "File paths or file IDs (for assistants)...",
                    },
                ),
                # Generation parameters
                "temperature": (
                    "FLOAT",
                    {"default": 0.7, "min": 0.0, "max": 2.0, "step": 0.1},
                ),
                "top_p": (
                    "FLOAT",
                    {"default": 1.0, "min": 0.0, "max": 1.0, "step": 0.1},
                ),
                "max_tokens": (
                    "INT",
                    {"default": 4096, "min": 1, "max": 128000},
                ),
                "frequency_penalty": (
                    "FLOAT",
                    {"default": 0.0, "min": -2.0, "max": 2.0, "step": 0.1},
                ),
                "presence_penalty": (
                    "FLOAT",
                    {"default": 0.0, "min": -2.0, "max": 2.0, "step": 0.1},
                ),
                # Response format
                "json_mode": ("BOOLEAN", {"default": False}),
                "json_schema": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "placeholder": "JSON schema for structured output (optional)...",
                    },
                ),
                # Tools and function calling
                "enable_tools": ("BOOLEAN", {"default": False}),
                "tools_json": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "placeholder": "Function/tool definitions in JSON format...",
                    },
                ),
                "tool_choice": (
                    ["auto", "required", "none"],
                    {"default": "auto"},
                ),
                # Advanced parameters
                "seed": ("INT", {"default": -1, "min": -1, "max": 2147483647}),
                "stop_sequences": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "placeholder": "Stop sequences (one per line)...",
                    },
                ),
                "logprobs": ("BOOLEAN", {"default": False}),
                "top_logprobs": ("INT", {"default": 5, "min": 0, "max": 20}),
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
                "organization": (
                    "STRING",
                    {"default": "", "multiline": False},
                ),
                "timeout": ("INT", {"default": 120, "min": 30, "max": 600}),
                "max_retries": ("INT", {"default": 3, "min": 1, "max": 5}),
                # Streaming (future support)
                # "stream": ("BOOLEAN", {"default": False}),
            },
            "hidden": {
                "unique_id": "UNIQUE_ID",
            },
        }

    RETURN_TYPES = (
        "STRING",
        "STRING",
        "STRING",
        "STRING",
        "INT",
        "STRING",
    )
    RETURN_NAMES = (
        "response",
        "tool_calls",
        "chat_history",
        "finish_reason",
        "tokens_used",
        "logprobs_info",
    )
    FUNCTION = "chat"
    CATEGORY = "uz0/API Chat"

    @validate_input(
        required_fields=["user_prompt"],
        validators={
            "user_prompt": lambda x: x.strip() if x else "",
            "system_prompt": lambda x: x.strip() if x else "",
            "chat_history": lambda x: x.strip() if x else "",
            "tools_json": lambda x: x.strip() if x else "",
        },
    )
    @retry_on_failure(max_retries=2, delay=1.0)
    def chat(
        self,
        user_prompt: str,
        system_prompt: str = "You are a helpful AI assistant.",
        api_key: str = "",
        api_base: str = "https://api.openai.com/v1",
        model: str = "gpt-4o",
        images: Optional[torch.Tensor] = None,
        image_detail: str = "auto",
        files: str = "",
        temperature: float = 0.7,
        top_p: float = 1.0,
        max_tokens: int = 4096,
        frequency_penalty: float = 0.0,
        presence_penalty: float = 0.0,
        json_mode: bool = False,
        json_schema: str = "",
        enable_tools: bool = False,
        tools_json: str = "",
        tool_choice: str = "auto",
        seed: int = -1,
        stop_sequences: str = "",
        logprobs: bool = False,
        top_logprobs: int = 5,
        chat_history: str = "",
        organization: str = "",
        timeout: int = 120,
        max_retries: int = 3,
        **kwargs,
    ) -> Tuple[str, str, str, str, int, str]:
        """Chat with OpenAI models

        Args:
            user_prompt: User message or question
            system_prompt: System instructions or role definition
            api_key: OpenAI API key
            api_base: API base URL
            model: OpenAI model to use
            images: Input images for vision models
            image_detail: Image detail level (auto/low/high)
            files: File paths or IDs
            temperature: Generation randomness (0.0-2.0)
            top_p: Nucleus sampling parameter
            max_tokens: Maximum response length
            frequency_penalty: Frequency penalty
            presence_penalty: Presence penalty
            json_mode: Force JSON response format
            json_schema: JSON schema for structured output
            enable_tools: Enable function calling
            tools_json: Function definitions in JSON
            tool_choice: Tool choice strategy
            seed: Random seed for reproducibility
            stop_sequences: Stop sequences for generation
            logprobs: Enable log probabilities
            top_logprobs: Number of top log probabilities
            chat_history: Previous conversation history
            organization: OpenAI organization ID
            timeout: Request timeout
            max_retries: Maximum retry attempts

        Returns:
            Tuple of (response, tool_calls, updated_chat_history, finish_reason, tokens_used, logprobs_info)
        """
        # Get API configuration
        try:
            api_key = APIKeyManager.get_key("openai", api_key)
            api_base = APIKeyManager.get_endpoint("openai", api_base)
        except Exception as e:
            raise ValidationError(f"API configuration error: {str(e)}")

        # Check if vision is supported
        vision_models = ["gpt-4o", "gpt-4o-mini", "gpt-4-turbo"]
        is_vision_model = any(v in model for v in vision_models)

        if images is not None and not is_vision_model:
            warnings.warn(
                f"Images provided but model {model} doesn't support vision. Images will be ignored."
            )
            images = None

        # Build messages
        messages = []

        # System prompt
        if system_prompt.strip():
            messages.append(
                {"role": "system", "content": system_prompt.strip()}
            )

        # Parse chat history
        if chat_history.strip():
            try:
                history = json.loads(chat_history.strip())
                if isinstance(history, list):
                    messages.extend(history)
                else:
                    warnings.warn("Invalid chat history format, ignoring")
            except json.JSONDecodeError:
                warnings.warn(
                    "Failed to parse chat history, starting new conversation"
                )

        # User message with optional vision
        if is_vision_model and images is not None:
            # Vision model - multimodal content
            content = []

            # Add text content
            content.append({"type": "text", "text": user_prompt.strip()})

            # Add images
            pil_images = ImageConverter.tensor_to_pil(images)
            for img in pil_images:
                # Resize image for API (max 2048x2048 for gpt-4o)
                img = ImageConverter.resize_for_api(img, "openai")
                b64 = ImageConverter.pil_to_base64(img, format="PNG")

                content.append(
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/png;base64,{b64}",
                            "detail": image_detail,
                        },
                    }
                )

            user_content = content
        else:
            # Text-only content
            user_content = user_prompt.strip()

        messages.append({"role": "user", "content": user_content})

        # Prepare request headers
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

        # Add organization if provided
        if organization.strip():
            headers["OpenAI-Organization"] = organization.strip()

        # Build payload
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "top_p": top_p,
            "max_tokens": max_tokens,
            "frequency_penalty": frequency_penalty,
            "presence_penalty": presence_penalty,
        }

        # Seed for reproducibility
        if seed != -1:
            payload["seed"] = seed

        # Stop sequences
        if stop_sequences.strip():
            stop_list = [
                s.strip() for s in stop_sequences.splitlines() if s.strip()
            ]
            if stop_list:
                payload["stop"] = stop_list[
                    :4
                ]  # OpenAI supports up to 4 stop sequences

        # Log probabilities
        if logprobs:
            payload["logprobs"] = True
            payload["top_logprobs"] = max(0, min(20, top_logprobs))

        # JSON mode
        if json_mode:
            if json_schema.strip():
                try:
                    schema = json.loads(json_schema.strip())
                    payload["response_format"] = {
                        "type": "json_object",
                        "schema": schema,
                    }
                except json.JSONDecodeError:
                    payload["response_format"] = {"type": "json_object"}
            else:
                payload["response_format"] = {"type": "json_object"}

        # Tools and function calling
        if enable_tools and tools_json.strip():
            try:
                tools = json.loads(tools_json.strip())
                if isinstance(tools, list):
                    payload["tools"] = tools
                    if tool_choice != "auto":
                        payload["tool_choice"] = tool_choice
            except json.JSONDecodeError:
                warnings.warn("Failed to parse tools JSON")

        # Make request with retry logic
        last_error = None
        for attempt in range(max_retries):
            try:
                response = requests.post(
                    f"{api_base}/chat/completions",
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
                    warnings.warn(f"Rate limited, waiting {retry_after}s")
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

        if "last_error" in locals() and last_error:
            raise last_error

        # Parse response
        if not result or "choices" not in result or not result["choices"]:
            raise APIError("Invalid response format from API")

        choice = result["choices"][0]
        message = choice.get("message", {})

        response_text = message.get("content", "")
        tool_calls = json.dumps(message.get("tool_calls", []))
        finish_reason = choice.get("finish_reason", "unknown")

        # Log probabilities info
        logprobs_info = ""
        if logprobs and "logprobs" in choice:
            logprobs_data = choice["logprobs"]
            logprobs_info = json.dumps(logprobs_data, indent=2)

        # Update chat history
        messages.append(
            {
                "role": "assistant",
                "content": response_text,
                "tool_calls": json.loads(tool_calls) if tool_calls else None,
            }
        )
        updated_history = json.dumps(messages)

        # Token usage
        usage = result.get("usage", {})
        tokens_used = usage.get("total_tokens", 0)

        return (
            response_text,
            tool_calls,
            updated_history,
            finish_reason,
            tokens_used,
            logprobs_info,
        )

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        """Force regeneration when parameters change"""
        return hash(str(sorted(kwargs.items())))
