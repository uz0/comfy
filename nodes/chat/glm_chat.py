"""
ZhipuAI GLM Chat Node
Models: glm-4.6, glm-4.6v, glm-4.5, glm-4.5-flash, glm-4.5-air, glm-4.5-airx, glm-4-32b-0414-128k

Features:
- Text and vision support (glm-4.6v)
- Thinking mode for Chain of Thought
- Web search integration
- Tool calling capabilities
- Retrieval augmented generation
- Streaming support
"""

import json
import re
import time
import warnings
from typing import Any, Dict, List, Optional, Tuple

import requests
import torch

from ...core.api_client import retry_on_failure, validate_input
from ...core.config import APIKeyManager
from ...core.exceptions import APIError, ContentFilterError, ValidationError
from ...core.image_utils import ImageConverter


class GLMChatNode:
    """
    ZhipuAI GLM Chat - GLM-4.6, GLM-4.5 series with vision support
    Supports: text chat, vision (GLM-4.6V), thinking mode, web search

    Advanced chat capabilities with Chinese language optimization.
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
                        "default": "https://api.z.ai/api/paas/v4",
                        "multiline": False,
                    },
                ),
                "model": (
                    [
                        "glm-4.6",
                        "glm-4.6v",  # Vision model
                        "glm-4.5",
                        "glm-4.5-flash",
                        "glm-4.5-air",
                        "glm-4.5-airx",
                        "glm-4-32b-0414-128k",
                    ],
                    {"default": "glm-4.6"},
                ),
                # Vision input (for glm-4.6v)
                "images": ("IMAGE",),
                "image_url": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": False,
                        "placeholder": "URL to an image (alternative to images input)...",
                    },
                ),
                # Generation parameters
                "temperature": (
                    "FLOAT",
                    {"default": 1.0, "min": 0.0, "max": 1.0, "step": 0.1},
                ),
                "top_p": (
                    "FLOAT",
                    {"default": 0.95, "min": 0.01, "max": 1.0, "step": 0.05},
                ),
                "max_tokens": (
                    "INT",
                    {"default": 4096, "min": 1, "max": 131072},
                ),
                # Thinking mode (Chain of Thought)
                "thinking_mode": (
                    ["enabled", "disabled"],
                    {"default": "disabled"},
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
                # Tools and capabilities
                "enable_web_search": ("BOOLEAN", {"default": False}),
                "enable_retrieval": ("BOOLEAN", {"default": False}),
                "retrieval_knowledge_id": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": False,
                        "placeholder": "Knowledge base ID for retrieval...",
                    },
                ),
                "enable_tools": ("BOOLEAN", {"default": False}),
                "tools_json": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "placeholder": "Custom tools definition in JSON format...",
                    },
                ),
                # Advanced parameters
                "do_sample": ("BOOLEAN", {"default": True}),
                "stream": ("BOOLEAN", {"default": False}),
                "stop_sequences": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": False,
                        "placeholder": "Comma-separated stop sequences...",
                    },
                ),
                # User tracking
                "user_id": ("STRING", {"default": "", "multiline": False}),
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
        "STRING",
        "STRING",
        "INT",
    )
    RETURN_NAMES = (
        "response",
        "reasoning_content",
        "tool_calls",
        "chat_history",
        "tokens_used",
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
    def chat(
        self,
        user_prompt: str,
        system_prompt: str = "You are a helpful AI assistant.",
        api_key: str = "",
        api_base: str = "https://api.z.ai/api/paas/v4",
        model: str = "glm-4.6",
        images: Optional[torch.Tensor] = None,
        image_url: str = "",
        temperature: float = 1.0,
        top_p: float = 0.95,
        max_tokens: int = 4096,
        thinking_mode: str = "disabled",
        json_mode: bool = False,
        json_schema: str = "",
        enable_web_search: bool = False,
        enable_retrieval: bool = False,
        retrieval_knowledge_id: str = "",
        enable_tools: bool = False,
        tools_json: str = "",
        do_sample: bool = True,
        stream: bool = False,
        stop_sequences: str = "",
        user_id: str = "",
        chat_history: str = "",
        timeout: int = 120,
        max_retries: int = 3,
        **kwargs,
    ) -> Tuple[str, str, str, str, int]:
        """Chat with GLM models

        Args:
            user_prompt: User message or question
            system_prompt: System instructions or role definition
            api_key: ZhipuAI API key
            api_base: API base URL
            model: GLM model to use
            images: Input images for vision models
            image_url: URL to an image (alternative to images input)
            temperature: Generation randomness (0.0-1.0)
            top_p: Nucleus sampling parameter
            max_tokens: Maximum response length
            thinking_mode: Enable Chain of Thought reasoning
            json_mode: Force JSON response format
            json_schema: JSON schema for structured output
            enable_web_search: Enable web search tool
            enable_retrieval: Enable retrieval augmented generation
            retrieval_knowledge_id: Knowledge base ID for retrieval
            enable_tools: Enable custom tools
            tools_json: Custom tools definition in JSON
            do_sample: Enable sampling
            stream: Enable streaming response
            stop_sequences: Stop sequences for generation
            user_id: User identifier
            chat_history: Previous conversation history
            timeout: Request timeout
            max_retries: Maximum retry attempts

        Returns:
            Tuple of (response, reasoning_content, tool_calls, updated_chat_history, tokens_used)
        """
        # Get API configuration
        try:
            api_key = APIKeyManager.get_key("zhipuai", api_key)
            api_base = APIKeyManager.get_endpoint("zhipuai", api_base)
        except Exception as e:
            raise ValidationError(f"API configuration error: {str(e)}")

        # Check if vision is supported
        is_vision_model = model.endswith("v")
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

        # Parse chat history (filter out any existing system messages)
        if chat_history.strip():
            try:
                history = json.loads(chat_history.strip())
                if isinstance(history, list):
                    # Filter out system messages from history to prevent duplication
                    filtered_history = [msg for msg in history if msg.get("role") != "system"]
                    messages.extend(filtered_history)
                else:
                    warnings.warn("Invalid chat history format, ignoring")
            except json.JSONDecodeError:
                warnings.warn(
                    "Failed to parse chat history, starting new conversation"
                )

        # User message with optional vision
        if is_vision_model and (images is not None or image_url.strip()):
            # Vision model - multimodal content
            content_parts = []

            # Add images from tensor
            if images is not None:
                pil_images = ImageConverter.tensor_to_pil(images)
                for img in pil_images:
                    b64 = ImageConverter.pil_to_base64(img, format="PNG")
                    content_parts.append(
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{b64}"
                            },
                        }
                    )

            # Add image from URL if provided
            elif image_url.strip():
                content_parts.append(
                    {
                        "type": "image_url",
                        "image_url": {"url": image_url.strip()},
                    }
                )

            # Add text content
            content_parts.append({"type": "text", "text": user_prompt.strip()})

            user_content = content_parts
        else:
            # Text-only content
            user_content = user_prompt.strip()

        messages.append({"role": "user", "content": user_content})

        # Prepare request headers
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept-Language": "en-US,en",
        }

        # Build payload
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "top_p": top_p,
            "max_tokens": max_tokens,
            "do_sample": do_sample,
            "stream": stream,
        }

        # Thinking mode
        if thinking_mode == "enabled":
            payload["thinking"] = {"type": "enabled"}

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

        # Tools
        tools = []
        if enable_web_search:
            tools.append(
                {"type": "web_search", "web_search": {"enable": True}}
            )

        if enable_retrieval and retrieval_knowledge_id.strip():
            tools.append(
                {
                    "type": "retrieval",
                    "retrieval": {
                        "knowledge_id": retrieval_knowledge_id.strip()
                    },
                }
            )

        if enable_tools and tools_json.strip():
            try:
                custom_tools = json.loads(tools_json.strip())
                if isinstance(custom_tools, list):
                    tools.extend(custom_tools)
            except json.JSONDecodeError:
                warnings.warn("Failed to parse custom tools JSON")

        if tools:
            payload["tools"] = tools

        # Stop sequences
        if stop_sequences.strip():
            stop_list = [
                s.strip() for s in stop_sequences.split(",") if s.strip()
            ]
            if stop_list:
                payload["stop"] = stop_list[
                    :1
                ]  # GLM typically supports one stop sequence

        # User ID
        if user_id.strip():
            payload["user_id"] = user_id.strip()

        # Make request with retry logic
        last_error = None
        result = None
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
            # Loop completed without break - all retries exhausted
            if last_error:
                raise last_error
            raise APIError("Max retries exceeded without response")

        # Parse response (only reached via break)
        if "choices" not in result or not result["choices"]:
            raise APIError("Invalid response format from API")

        choice = result["choices"][0]
        message = choice.get("message", {})

        response_text = message.get("content", "")
        reasoning_content = message.get("reasoning_content", "")
        tool_calls = json.dumps(message.get("tool_calls", []))

        # Update chat history (filter out system messages before persisting)
        messages.append({"role": "assistant", "content": response_text})
        filtered_messages = [msg for msg in messages if msg.get("role") != "system"]
        updated_history = json.dumps(filtered_messages)

        # Token usage
        usage = result.get("usage", {})
        tokens_used = usage.get("total_tokens", 0)

        return (
            response_text,
            reasoning_content,
            tool_calls,
            updated_history,
            tokens_used,
        )

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        """Force regeneration when parameters change"""
        return hash(str(sorted(kwargs.items())))
