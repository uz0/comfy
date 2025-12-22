"""
Cost estimation for API calls with currency conversion.
"""

import json
import threading
from pathlib import Path
from typing import Dict


class CostEstimator:
    """
    Estimate API costs with currency conversion.

    Usage:
        estimator = CostEstimator()
        cost = estimator.estimate("openai", "gpt-image-1", n=4, size="1024x1024")
        print(cost["display"])  # "~$0.060 USD (~¥0.432 CNY)"
    """

    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        # Double-checked locking pattern for thread safety
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._load_pricing()
        return cls._instance

    def _load_pricing(self):
        pricing_file = Path(__file__).parent.parent / "data" / "pricing.json"
        if pricing_file.exists():
            try:
                with open(pricing_file, "r", encoding="utf-8") as f:
                    self.pricing = json.load(f)
            except (json.JSONDecodeError, OSError) as e:
                print(f"[uz0] Error loading pricing file: {e}")
                print("[uz0] Using default pricing configuration")
                self.pricing = self._default_pricing()
        else:
            self.pricing = self._default_pricing()

        # Exchange rates last updated: 2024-12-21
        # Source: Approximate market rates as of Dec 2024
        # These rates should be periodically updated via external API in production
        self.exchange_rates = {
            "USD": 1.0,
            "EUR": 0.92,
            "CNY": 7.2,
            "RUB": 90.0,
            "GBP": 0.79,
        }

    def _default_pricing(self) -> Dict:
        return {
            "openai": {
                "gpt-image-1": {
                    "1024x1024": 0.015,
                    "1536x1024": 0.020,
                    "1024x1536": 0.020,
                },
                "gpt-4o": {"input_1k": 0.0025, "output_1k": 0.01},
            },
            "gemini": {"gemini-2.5-flash-image": {"per_image": 0.039}},
            "zhipuai": {
                "cogview-4": {"standard": 0.02, "hd": 0.04},
                "glm-4": {"input_1k": 0.001, "output_1k": 0.002},
            },
        }

    def estimate(
        self,
        provider: str,
        model: str,
        n: int = 1,
        size: str = "1024x1024",
        quality: str = "standard",
        input_tokens: int = 0,
        output_tokens: int = 0,
        currency: str = "USD",
    ) -> Dict:
        """
        Estimate cost for API call.

        Returns:
            Dict with cost_usd, cost_local, currency, display
        """
        provider_pricing = self.pricing.get(provider, {})
        model_pricing = provider_pricing.get(model, {})

        # Calculate base cost
        if "per_image" in model_pricing:
            base_cost = model_pricing["per_image"] * n
        elif size in model_pricing:
            base_cost = model_pricing[size] * n
        elif quality in model_pricing:
            base_cost = model_pricing[quality] * n
        elif "input_1k" in model_pricing:
            input_cost = (input_tokens / 1000) * model_pricing["input_1k"]
            output_cost = (output_tokens / 1000) * model_pricing.get(
                "output_1k", 0
            )
            base_cost = input_cost + output_cost
        else:
            return {
                "cost_usd": 0,
                "cost_local": 0,
                "currency": currency,
                "display": "Unknown",
            }

        # Convert currency
        rate = self.exchange_rates.get(currency, 1.0)
        local_cost = base_cost * rate

        # Format display
        symbols = {"USD": "$", "EUR": "€", "CNY": "¥", "RUB": "₽", "GBP": "£"}
        symbol = symbols.get(currency, currency)

        display = f"~${base_cost:.3f} USD"
        if currency != "USD":
            display += f" (~{symbol}{local_cost:.3f} {currency})"

        return {
            "cost_usd": base_cost,
            "cost_local": local_cost,
            "currency": currency,
            "display": display,
        }


# Singleton
cost_estimator = CostEstimator()
