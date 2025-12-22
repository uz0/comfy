"""
Settings Display Node - Shows current configuration and provider status
"""

import json

from ...core.config import config, mask_api_key
from ...core.trouble import Severity, trouble


class UZ0STATUS:
    """Display current uz0/comfy settings and provider status."""

    CATEGORY = "uz0/Config"
    RETURN_TYPES = ("STRING", "STRING")
    RETURN_NAMES = ("status", "help")
    FUNCTION = "show_status"

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
            "optional": {
                "show_api_keys": ("BOOLEAN", {"default": False}),
                "show_models": ("BOOLEAN", {"default": True}),
                "format": (["text", "json"],),
            },
        }

    def get_help(self) -> str:
        """Return help text for this node."""
        return """
📊 Status Display
Shows current configuration and API provider status

INPUTS:
• show_api_keys: Display masked API keys
• show_models: Include available models list
• format: Output format (text/json)

OUTPUTS:
• status: Configuration summary
• help: This help text

USEFUL FOR:
- Debugging API key issues
- Checking available models
- Verifying configuration
- Troubleshooting connection problems
        """.strip()

    def show_status(
        self, show_api_keys=False, show_models=True, format="text"
    ):
        """Generate status report."""
        trouble.clear()

        try:
            # Get provider status
            providers = config.detect_available_providers()

            # Build status report
            if format == "json":
                status_data = {
                    "providers": {},
                    "models": {},
                    "configuration": {},
                }

                for provider, has_key in providers.items():
                    status_data["providers"][provider] = {
                        "name": config.PROVIDERS.get(provider, {}).get(
                            "name", provider
                        ),
                        "has_api_key": has_key,
                        "api_key_preview": (
                            mask_api_key(config.get_api_key(provider))
                            if has_key and show_api_keys
                            else None
                        ),
                        "api_base": config.get_api_base(provider),
                    }

                    if show_models:
                        status_data["models"][provider] = config.get_models(
                            provider
                        )

                return json.dumps(status_data, indent=2), self.get_help()

            else:
                # Text format
                lines = []
                lines.append("🟣 uz0/comfy Configuration Status")
                lines.append("=" * 40)
                lines.append("")

                for provider, has_key in providers.items():
                    provider_config = config.PROVIDERS.get(provider, {})
                    provider_name = provider_config.get("name", provider)
                    status = "✅ Configured" if has_key else "❌ No API Key"

                    lines.append(f"{provider_name}")
                    lines.append(f"  Status: {status}")
                    lines.append(
                        f"  API Base: {config.get_api_base(provider)}"
                    )

                    if has_key and show_api_keys:
                        api_key = config.get_api_key(provider)
                        lines.append(f"  API Key: {mask_api_key(api_key)}")

                    if show_models:
                        models = config.get_models(provider)
                        if models:
                            lines.append(f"  Models: {', '.join(models[:3])}")
                            if len(models) > 3:
                                lines.append(f"    (+{len(models) - 3} more)")
                        else:
                            lines.append("  Models: None found")

                    lines.append("")

                # Add best provider recommendation
                best_provider = config.get_best_provider("image")
                if best_provider:
                    lines.append(
                        f"Recommended for image generation: {config.PROVIDERS.get(best_provider, {}).get('name', best_provider)}"
                    )

                best_chat = config.get_best_provider("chat")
                if best_chat:
                    lines.append(
                        f"Recommended for chat: {config.PROVIDERS.get(best_chat, {}).get('name', best_chat)}"
                    )

                return "\n".join(lines), self.get_help()

        except Exception as e:
            trouble.error(f"Status check failed: {str(e)}")
            return f"❌ Error: {str(e)}", self.get_help()


# Node registration
NODE_CLASS_MAPPINGS = {
    "UZ0_STATUS": UZ0STATUS,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "UZ0_STATUS": "📊 Status Display",
}
