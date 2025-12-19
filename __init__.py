"""
uz0/comfy - Premium ComfyUI Custom Nodes for API-based Image Generation and Chat

Version: 0.1.0

This package provides high-quality ComfyUI custom nodes for:
- API Image Nodes: Nano Banana (Gemini), Imagen, GPT Image, CogView-4
- API Chat Nodes: Gemini, OpenAI, GLM (including GLM-4.6V)

All nodes feature:
- Purple color scheme for visual consistency
- Two prompt inputs (system + user)
- Maximum API configuration exposure
- Batch image/file support where possible
- Environment variable API key management
"""

from .core.version import __version__, get_version, get_version_info

__version__ = __version__

# Chat nodes
from .nodes.chat.gemini_chat import GeminiChatNode
from .nodes.chat.glm_chat import GLMChatNode
from .nodes.chat.openai_chat import OpenAIChatNode

# Config node
from .nodes.config.settings import UZ0STATUS
from .nodes.image.cogview import CogViewNode
from .nodes.image.gpt_image import GPTImageNode
from .nodes.image.imagen import ImagenNode

# Image nodes
from .nodes.image.nano_banana import NanoBananaNode

# Utility nodes (optional but useful)
from .nodes.utils.image_input import UZ0ImageInput
from .nodes.utils.prompt_template import UZ0PromptTemplate

NODE_CLASS_MAPPINGS = {
    # Config
    "UZ0_STATUS": UZ0STATUS,
    # Utils (optional)
    "UZ0_ImageInput": UZ0ImageInput,
    "UZ0_PromptTemplate": UZ0PromptTemplate,
    # Image
    "UZ0_NanoBanana": NanoBananaNode,
    "UZ0_Imagen": ImagenNode,
    "UZ0_GPTImage": GPTImageNode,
    "UZ0_CogView": CogViewNode,
    # Chat
    "UZ0_GeminiChat": GeminiChatNode,
    "UZ0_OpenAIChat": OpenAIChatNode,
    "UZ0_GLMChat": GLMChatNode,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    # Config
    "UZ0_STATUS": "📊 Status Display",
    # Utils (optional)
    "UZ0_ImageInput": "📥 Image Input",
    "UZ0_PromptTemplate": "📝 Prompt Template",
    # Image
    "UZ0_NanoBanana": "🍌 Nano Banana (Gemini)",
    "UZ0_Imagen": "🖼️ Imagen 4",
    "UZ0_GPTImage": "🎨 GPT Image",
    "UZ0_CogView": "👁️ CogView-4",
    # Chat
    "UZ0_GeminiChat": "💎 Gemini Chat",
    "UZ0_OpenAIChat": "🤖 OpenAI Chat",
    "UZ0_GLMChat": "🧠 GLM Chat",
}

WEB_DIRECTORY = "./web"

__all__ = [
    "NODE_CLASS_MAPPINGS",
    "NODE_DISPLAY_NAME_MAPPINGS",
    "WEB_DIRECTORY",
]

__version__ = "1.0.0"
__author__ = "uz0"
__description__ = (
    "Premium ComfyUI custom nodes for API-based image generation and chat"
)
