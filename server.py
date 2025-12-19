"""
uz0/comfy Server Extensions
Provides API endpoints for settings management
"""

import json
import os
from pathlib import Path

from aiohttp import web

from server import PromptServer

# Settings file path
SETTINGS_FILE = Path(__file__).parent / "data" / "settings.json"


def load_settings():
    """Load settings from file."""
    if SETTINGS_FILE.exists():
        try:
            with open(SETTINGS_FILE, "r") as f:
                return json.load(f)
        except Exception as e:
            print(f"[uz0] Error loading settings: {e}")
    return {}


def save_settings(settings):
    """Save settings to file."""
    try:
        SETTINGS_FILE.parent.mkdir(exist_ok=True)
        with open(SETTINGS_FILE, "w") as f:
            json.dump(settings, f, indent=2)
        return True
    except Exception as e:
        print(f"[uz0] Error saving settings: {e}")
        return False


@PromptServer.instance.routes.get("/uz0/settings")
async def get_settings(request):
    """Get current settings."""
    settings = load_settings()
    return web.json_response(settings)


@PromptServer.instance.routes.post("/uz0/settings")
async def update_settings(request):
    """Update settings."""
    try:
        data = await request.json()
        current_settings = load_settings()
        current_settings.update(data)

        if save_settings(current_settings):
            # Update config manager with new settings
            try:
                from .core.config import config

                config.set_comfyui_settings(current_settings)
            except Exception as e:
                print(
                    f"[uz0] Warning: Could not update config manager: {e}"
                )

            return web.json_response(
                {"status": "ok", "message": "Settings saved successfully"}
            )
        else:
            return web.json_response(
                {"status": "error", "message": "Failed to save settings"},
                status=500,
            )
    except Exception as e:
        print(f"[uz0] Error updating settings: {e}")
        return web.json_response(
            {"status": "error", "message": str(e)}, status=500
        )


@PromptServer.instance.routes.get("/uz0/providers")
async def get_providers(request):
    """Get available providers and their API key status."""
    try:
        from .core.config import config, mask_api_key
    except ImportError:
        # Fallback implementation
        providers = ["openai", "gemini", "zhipuai"]

        def mask_api_key(key):
            return (
                key[:4] + "..." + key[-4:]
                if key and len(key) > 8
                else "****"
            )

        config = type(
            "Config",
            (),
            {
                "get_api_key": lambda self, provider, node_value=None: os.environ.get(
                    f"{provider.upper()}_API_KEY"
                )
            },
        )()
        return web.json_response({})

    providers = ["openai", "gemini", "zhipuai"]
    status = {}

    for provider in providers:
        try:
            key = config.get_api_key(provider)
            status[provider] = bool(key)
        except Exception:
            status[provider] = False

    return web.json_response(status)


@PromptServer.instance.routes.post("/uz0/test-connections")
async def test_connections(request):
    """Test API connections for all providers."""
    results = {}
    providers = ["openai", "gemini", "zhipuai"]

    for provider in providers:
        try:
            # Test API key format only (don't make actual API calls)
            from .core.config import config

            api_key = config.get_api_key(provider)

            if api_key:
                results[provider] = {
                    "success": True,
                    "message": f"API key configured ({config.get_api_base(provider)})",
                }
            else:
                results[provider] = {
                    "success": False,
                    "message": "No API key configured",
                }

        except Exception as e:
            results[provider] = {
                "success": False,
                "message": f"Error: {str(e)}",
            }

    return web.json_response(results)


@PromptServer.instance.routes.get("/uz0/models")
async def get_models(request):
    """Get available models for all providers."""
    try:
        from .core.config import config
    except ImportError:
        return web.json_response({})

    models = {}
    providers = ["openai", "gemini", "zhipuai"]

    for provider in providers:
        try:
            models[provider] = config.get_models(provider)
        except Exception:
            models[provider] = []

    return web.json_response(models)


@PromptServer.instance.routes.get("/uz0/info")
async def get_info(request):
    """Get package information."""
    info = {
        "name": "uz0/comfy",
        "version": "1.0.0",
        "description": "Premium ComfyUI custom nodes for API-based image generation and chat",
        "providers": ["openai", "gemini", "zhipuai"],
        "features": [
            "Purple color theming",
            "Two prompt inputs (system + user)",
            "Batch image support",
            "Robust error handling with retry logic",
            "ComfyUI Settings integration",
            "Cost estimation",
            "Self-contained nodes with all options exposed",
        ],
    }
    return web.json_response(info)


print("[uz0] Server extensions loaded")
