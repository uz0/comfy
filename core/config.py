"""
Unified configuration management for uz0/comfy nodes.
Combines simple API key management with advanced configuration features.
"""

import glob
import json
import os
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import ValidationError


@dataclass
class ProviderConfig:
    """Configuration for a single API provider."""

    name: str
    env_var_names: List[str]  # Multiple fallback names
    default_api_base: str
    models_file: str


PROVIDERS = {
    "openai": ProviderConfig(
        name="OpenAI",
        env_var_names=["OPENAI_API_KEY", "OAI_KEY", "OPENAI_KEY"],
        default_api_base="https://api.openai.com/v1",
        models_file="openai_models.json",
    ),
    "gemini": ProviderConfig(
        name="Google Gemini",
        env_var_names=[
            "GEMINI_API_KEY",
            "GOOGLE_API_KEY",
            "GOOGLE_GEMINI_KEY",
        ],
        default_api_base="https://generativelanguage.googleapis.com/v1beta",
        models_file="gemini_models.json",
    ),
    "zhipuai": ProviderConfig(
        name="ZhipuAI",
        env_var_names=["ZHIPUAI_API_KEY", "ZHIPU_API_KEY", "GLM_API_KEY"],
        default_api_base="https://open.bigmodel.cn/api/paas/v4",
        models_file="zhipuai_models.json",
    ),
}


def clean_input(value, default=None):
    """
    Handle ComfyUI's optional input quirks.
    Unconnected inputs may be None, "", or "undefined".
    """
    if value is None:
        return default
    if isinstance(value, str) and value.lower() in ("undefined", "none", ""):
        return default
    return value


def mask_api_key(key: Optional[str]) -> str:
    """Mask API key for safe display in logs."""
    if not key:
        return "None"
    if len(key) < 8:
        return "****"
    return f"{key[:4]}...{key[-4:]}"


class APIKeyManager:
    """
    Centralized API key management with multiple fallback sources.

    This is the main class used by nodes for simple API key access.
    """

    _instance = None

    # Make PROVIDERS available as class attribute
    PROVIDERS = PROVIDERS

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._comfyui_settings = {}
            cls._instance._init_paths()
        return cls._instance

    def _init_paths(self):
        self.root_dir = Path(__file__).parent.parent
        self.data_dir = self.root_dir / "data"
        self.models_dir = self.data_dir / "models"

    def get_key(self, provider: str, override: Optional[str] = None) -> str:
        """Get API key with priority: override > env var > ComfyUI settings

        Args:
            provider: The provider name (gemini, openai, zhipuai)
            override: Optional override key from node input

        Returns:
            str: The API key

        Raises:
            Exception: If no API key is found
        """
        # Priority 1: Node input
        override = clean_input(override)
        if override and self._validate_key_format(provider, override):
            return override.strip()

        # Priority 2: Environment variables (multiple names)
        provider_config = PROVIDERS.get(provider)
        if provider_config:
            for env_var in provider_config.env_var_names:
                key = os.environ.get(env_var)
                if key and self._validate_key_format(provider, key):
                    return key.strip()

        # Priority 3: ComfyUI settings
        settings_key = self._comfyui_settings.get(f"{provider}_api_key")
        if settings_key and self._validate_key_format(provider, settings_key):
            return settings_key.strip()

        raise ValidationError(
            f"No valid API key found for {provider}. "
            f"Set environment variable (e.g., OPENAI_API_KEY) "
            f"or provide key in node."
        )

    def get_endpoint(self, provider: str, override: Optional[str] = None) -> str:
        """Get API endpoint with priority: override > default"""
        override = clean_input(override)
        if override:
            return override.rstrip("/")

        provider_config = PROVIDERS.get(provider)
        return provider_config.default_api_base if provider_config else ""

    def mask_key(self, key: str) -> str:
        """Mask API key for display"""
        return mask_api_key(key)

    def _validate_key_format(self, provider: str, key: str) -> bool:
        """Basic validation of API key format"""
        if not key or len(key) < 10:
            return False

        # Basic format checks for different providers
        if provider == "openai":
            # OpenAI keys start with 'sk-' or 'sk-proj-'
            return (key.startswith("sk-") or key.startswith("sk-proj-")) and len(key) > 40
        elif provider == "gemini":
            # Gemini keys are typically long alphanumeric strings
            return (
                len(key) > 30
                and key.replace("-", "").replace("_", "").isalnum()
            )
        elif provider == "zhipuai":
            # ZhipuAI keys have specific format
            return len(key) > 40

        # For unknown providers, just check basic length
        return len(key) > 20

    def _get_config_summary_instance(self) -> Dict[str, Dict[str, Any]]:
        """Internal instance method for config summary"""
        summary = {}
        for provider, config in PROVIDERS.items():
            has_key = False
            key_preview = None
            try:
                key = self.get_key(provider)
                has_key = True
                key_preview = mask_api_key(key)
            except Exception:
                pass

            summary[provider] = {
                "name": config.name,
                "endpoint": config.default_api_base,
                "env_vars": config.env_var_names,
                "has_key": has_key,
                "key_preview": key_preview,
            }
        return summary

    @classmethod
    def get_config_summary(cls) -> Dict[str, Dict[str, Any]]:
        """Legacy class method - get configuration summary without instantiation"""
        # Create a temporary instance and call the internal method
        temp_instance = cls()
        return temp_instance._get_config_summary_instance()

    def set_comfyui_settings(self, settings: Dict):
        """Update from ComfyUI settings."""
        self._comfyui_settings.update(settings)

    def get_models(self, provider: str) -> List[str]:
        """
        Get available models from JSON configs.

        Loads from:
        1. Main config (e.g., openai_models.json)
        2. Private configs (private_*{provider}*.json)
        """
        models = []

        # Load main config
        provider_config = PROVIDERS.get(provider)
        if provider_config:
            main_file = self.models_dir / provider_config.models_file
            if main_file.exists():
                with open(main_file, "r") as f:
                    data = json.load(f)
                    models.extend([m.get("id", m.get("name", "")) for m in data.get("models", [])])

        # Load private configs
        pattern = str(self.models_dir / f"private_*{provider}*.json")
        for private_file in glob.glob(pattern):
            try:
                with open(private_file, "r") as f:
                    data = json.load(f)
                    models.extend([m.get("id", m.get("name", "")) for m in data.get("models", [])])
            except Exception:
                pass

        # Remove duplicates, preserve order
        return list(dict.fromkeys([m for m in models if m]))

    # Alias methods for backward compatibility
    def get_api_key(self, provider: str, node_value: Optional[str] = None) -> str:
        """Alias for get_key method"""
        return self.get_key(provider, node_value)

    def get_api_base(self, provider: str) -> str:
        """Alias for get_endpoint method"""
        return self.get_endpoint(provider)

    def detect_available_providers(self) -> Dict[str, bool]:
        """Detect which providers have API keys configured"""
        providers = {}
        for provider in PROVIDERS.keys():
            try:
                # Try to get key without raising exception
                provider_config = PROVIDERS.get(provider)
                if provider_config:
                    for env_var in provider_config.env_var_names:
                        key = os.environ.get(env_var)
                        if key and self._validate_key_format(provider, key):
                            providers[provider] = True
                            break
                    else:
                        # Check ComfyUI settings
                        settings_key = self._comfyui_settings.get(f"{provider}_api_key")
                        if settings_key and self._validate_key_format(provider, settings_key):
                            providers[provider] = True
                        else:
                            providers[provider] = False
                else:
                    providers[provider] = False
            except Exception:
                providers[provider] = False
        return providers

    def get_best_provider(self, purpose: str) -> Optional[str]:
        """Get the best provider for a specific purpose (image/chat)"""
        # Priority order for different purposes
        if purpose == "image":
            preferred_order = ["openai", "zhipuai", "gemini"]
        elif purpose == "chat":
            preferred_order = ["openai", "gemini", "zhipuai"]
        else:
            preferred_order = list(PROVIDERS.keys())

        available = self.detect_available_providers()

        for provider in preferred_order:
            if available.get(provider, False):
                return provider

        # Fallback to any available provider
        for provider, has_key in available.items():
            if has_key:
                return provider

        return None


# Global singleton instance
_config_instance = None

def get_config_instance():
    """Get the global config instance"""
    global _config_instance
    if _config_instance is None:
        _config_instance = APIKeyManager()
    return _config_instance

# Global singletons for backward compatibility
config = get_config_instance()
api_key_manager = get_config_instance()