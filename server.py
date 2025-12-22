"""
uz0/comfy Server Extensions
Provides API endpoints for settings management and payment webhooks
"""

import hashlib
import hmac
import json
import os
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, Optional, Any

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
        providers = ["openai", "gemini", "zhipuai"]
        status = {}

        for provider in providers:
            try:
                key = config.get_api_key(provider)
                status[provider] = bool(key)
            except Exception:
                status[provider] = False

        return web.json_response(status)
    except ImportError:
        # Return empty status when config is unavailable
        return web.json_response({"openai": False, "gemini": False, "zhipuai": False})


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
        "version": "0.1.0",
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


# Payment webhook settings
WEBHOOK_SECRET = os.getenv("UZ0_WEBHOOK_SECRET", "")
WEBHOOK_LOG_FILE = Path(__file__).parent / "data" / "webhook_logs.json"


class PaymentWebhookHandler:
    """Handles payment webhooks with signature verification and event processing."""

    SUPPORTED_PROVIDERS = ["stripe", "paypal", "square", "coinbase"]

    @staticmethod
    def verify_signature(payload: bytes, signature: str, secret: str, provider: str = "stripe") -> bool:
        """Verify webhook signature based on provider."""
        if not secret:
            return False

        try:
            if provider == "stripe":
                # Stripe signature format: t=timestamp,v1=hash
                # Use constant-time comparison to prevent timing attacks
                sig_parts = {}
                for part in signature.split(','):
                    if '=' not in part:
                        continue  # Skip malformed parts
                    key, value = part.split('=', 1)
                    sig_parts[key] = value

                if 't' not in sig_parts or 'v1' not in sig_parts:
                    return False

                timestamp = sig_parts['t']

                # Validate timestamp is within acceptable window (5 minutes)
                try:
                    webhook_time = int(timestamp)
                    current_time = int(datetime.now(timezone.utc).timestamp())
                    if abs(current_time - webhook_time) > 300:
                        print(f"[uz0] Webhook timestamp outside acceptable window")
                        return False
                except ValueError:
                    return False

                signed_payload = f"{timestamp}.{payload.decode('utf-8')}"
                expected_signature = hmac.new(
                    secret.encode('utf-8'),
                    signed_payload.encode('utf-8'),
                    hashlib.sha256
                ).hexdigest()
                expected_sig_prefix = f"v1={expected_signature}"

                return hmac.compare_digest(expected_sig_prefix, f"v1={sig_parts['v1']}")

            elif provider == "coinbase":
                # Coinbase uses HMAC-SHA256
                expected_signature = hmac.new(
                    secret.encode('utf-8'),
                    payload,
                    hashlib.sha256
                ).hexdigest()
                return hmac.compare_digest(expected_signature, signature)

            else:
                # Generic HMAC verification
                expected_signature = hmac.new(
                    secret.encode('utf-8'),
                    payload,
                    hashlib.sha256
                ).hexdigest()
                return hmac.compare_digest(expected_signature, signature)

        except Exception as e:
            print(f"[uz0] Webhook signature verification error: {e}")
            return False

    @staticmethod
    def parse_webhook_event(data: Dict[str, Any], provider: str) -> Dict[str, Any]:
        """Parse webhook event data into standardized format."""
        event_type = ""
        payment_status = ""
        payment_id = ""
        amount = 0
        currency = "USD"
        customer_id = ""

        try:
            if provider == "stripe":
                event_type = data.get("type", "")
                payment_data = data.get("data", {}).get("object", {})
                payment_status = payment_data.get("status", "")
                payment_id = payment_data.get("id", "")
                amount = payment_data.get("amount", 0) / 100  # Convert from cents
                currency = payment_data.get("currency", "USD").upper()
                customer_id = payment_data.get("customer", "")

            elif provider == "paypal":
                event_type = data.get("event_type", "")
                resource = data.get("resource", {})
                payment_status = resource.get("status", "")
                payment_id = resource.get("id", "")
                # Safe amount conversion with error handling
                try:
                    amount_str = resource.get("amount", {}).get("total", "0")
                    amount = float(amount_str)
                except (ValueError, TypeError):
                    amount = 0.0
                currency = resource.get("amount", {}).get("currency", "USD")
                customer_id = resource.get("payer", {}).get("payer_id", "")

            elif provider == "square":
                event_type = data.get("event_type", "")
                payment_data = data.get("data", {}).get("object", {}).get("payment", {})
                payment_status = payment_data.get("status", "")
                payment_id = payment_data.get("id", "")
                amount = payment_data.get("amount_money", {}).get("amount", 0) / 100
                currency = payment_data.get("amount_money", {}).get("currency", "USD")
                customer_id = payment_data.get("customer_id", "")

            elif provider == "coinbase":
                event_type = data.get("event", {}).get("type", "")
                payment_data = data.get("event", {}).get("data", {})
                payment_status = payment_data.get("status", "")
                payment_id = payment_data.get("code", "")
                # Safe amount conversion with error handling
                try:
                    amount_str = payment_data.get("amount", {}).get("amount", "0")
                    amount = float(amount_str)
                except (ValueError, TypeError):
                    amount = 0.0
                currency = payment_data.get("amount", {}).get("currency", "USD")
                customer_id = payment_data.get("metadata", {}).get("customer_id", "")

            # Create redacted payload summary for logging (removes PII)
            redacted_data = {
                "provider": provider,
                "event_type": event_type,
                "payment_status": payment_status,
                "payment_id": payment_id,
                "amount": amount,
                "currency": currency,
                "customer_id": customer_id[-4:] if len(customer_id) > 4 else customer_id if customer_id else "",
                "processed_at": datetime.now(timezone.utc).isoformat(),
                "raw_data_retained": True,
                "retention_expires_at": (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
            }

            return redacted_data

        except Exception as e:
            print(f"[uz0] Error parsing webhook event: {e}")
            return {
                "provider": provider,
                "event_type": "error",
                "payment_status": "error",
                "payment_id": "",
                "amount": 0,
                "currency": "USD",
                "customer_id": "",
                "processed_at": datetime.now(timezone.utc).isoformat(),
                "error": str(e),
                "raw_data_retained": True,
                "retention_expires_at": (datetime.now(timezone.utc).replace(hour=23, minute=59, second=59)).isoformat()
            }

    @staticmethod
    def log_webhook_event(event_data: Dict[str, Any]) -> None:
        """Log webhook event to file with atomic write to prevent race conditions."""
        try:
            WEBHOOK_LOG_FILE.parent.mkdir(exist_ok=True)

            # Read existing logs
            logs = []
            if WEBHOOK_LOG_FILE.exists():
                try:
                    with open(WEBHOOK_LOG_FILE, "r") as f:
                        logs = json.load(f)
                except (json.JSONDecodeError, FileNotFoundError):
                    logs = []

            # Add new event
            logs.append(event_data)

            # Keep only last 1000 events
            if len(logs) > 1000:
                logs = logs[-1000:]

            # Atomic write: write to temporary file first, then rename
            temp_file = WEBHOOK_LOG_FILE.with_suffix('.tmp')
            with open(temp_file, "w") as f:
                json.dump(logs, f, indent=2)
                f.flush()  # Ensure data is written to disk
                os.fsync(f.fileno())  # Force write to disk

            # Atomic rename
            temp_file.replace(WEBHOOK_LOG_FILE)

        except Exception as e:
            print(f"[uz0] Error logging webhook event: {e}")


@PromptServer.instance.routes.post("/uz0/webhook/payment")
async def payment_webhook(request: web.Request) -> web.Response:
    """
    Handle payment webhooks from various providers.

    Supported providers: stripe, paypal, square, coinbase
    Headers:
    - X-Webhook-Provider: Provider name (required)
    - X-Webhook-Signature: HMAC signature (required for security)
    """
    try:
        # Get provider from headers
        provider = request.headers.get("X-Webhook-Provider", "").lower()
        if provider not in PaymentWebhookHandler.SUPPORTED_PROVIDERS:
            return web.json_response(
                {"status": "error", "message": f"Unsupported provider: {provider}"},
                status=400
            )

        # Get signature from headers
        signature = request.headers.get("X-Webhook-Signature", "")
        if not signature:
            return web.json_response(
                {"status": "error", "message": "Missing signature"},
                status=401
            )

        # Read raw payload for signature verification
        payload = await request.read()

        # Verify signature
        if not PaymentWebhookHandler.verify_signature(payload, signature, WEBHOOK_SECRET, provider):
            return web.json_response(
                {"status": "error", "message": "Invalid signature"},
                status=401
            )

        # Parse JSON data
        try:
            data = json.loads(payload.decode('utf-8'))
        except json.JSONDecodeError as e:
            return web.json_response(
                {"status": "error", "message": f"Invalid JSON: {str(e)}"},
                status=400
            )

        # Parse and process webhook event
        event_data = PaymentWebhookHandler.parse_webhook_event(data, provider)

        # Log the event
        PaymentWebhookHandler.log_webhook_event(event_data)

        # Handle different event types
        event_type = event_data["event_type"]
        payment_status = event_data["payment_status"]

        print(f"[uz0] Payment webhook received: {provider} - {event_type} - {payment_status}")

        # Update payment status in settings if applicable
        if payment_status in ["succeeded", "completed", "paid"]:
            try:
                settings = load_settings()
                payments = settings.get("payments", {})
                # Mask customer_id PII - only keep last 4 characters
                customer_id = event_data.get("customer_id", "")
                masked_customer_id = customer_id[-4:] if len(customer_id) > 4 else customer_id

                payments["last_payment"] = {
                    "provider": provider,
                    "payment_id": event_data["payment_id"],
                    "amount": event_data["amount"],
                    "currency": event_data["currency"],
                    "customer_id": masked_customer_id,
                    "timestamp": event_data["processed_at"]
                }
                settings["payments"] = payments
                save_settings(settings)
            except Exception as e:
                print(f"[uz0] Error updating payment settings: {e}")

        # Return success response
        return web.json_response({
            "status": "success",
            "message": "Webhook processed successfully",
            "event_type": event_type,
            "payment_status": payment_status
        })

    except Exception as e:
        print(f"[uz0] Payment webhook processing error: {e}")
        return web.json_response(
            {"status": "error", "message": "Internal server error"},
            status=500
        )


@PromptServer.instance.routes.get("/uz0/webhook/logs")
async def get_webhook_logs(request: web.Request) -> web.Response:
    """Get webhook event logs."""
    try:
        # Authentication check
        webhook_logs_token = os.getenv("WEBHOOK_LOGS_TOKEN", "")
        if webhook_logs_token:
            # Check Authorization header or X-Admin-Token header
            auth_token = request.headers.get("Authorization", "").replace("Bearer ", "")
            if not auth_token:
                auth_token = request.headers.get("X-Admin-Token", "")

            if not auth_token or not hmac.compare_digest(auth_token, webhook_logs_token):
                return web.json_response(
                    {"status": "error", "message": "Unauthorized"},
                    status=401
                )

        if not WEBHOOK_LOG_FILE.exists():
            return web.json_response({"logs": []})

        # Validate limit parameter with explicit conversion
        limit_str = request.query.get("limit", "50")
        try:
            limit = int(limit_str)
            # Clamp to reasonable range
            if limit < 1:
                limit = 1
            elif limit > 1000:
                limit = 1000
        except (ValueError, TypeError):
            limit = 50
        provider = request.query.get("provider", "")

        try:
            with open(WEBHOOK_LOG_FILE, "r") as f:
                logs = json.load(f)
        except json.JSONDecodeError:
            return web.json_response({"logs": [], "warning": "Log file corrupted"})
        except FileNotFoundError:
            logs = []

        # Filter by provider if specified
        if provider:
            logs = [log for log in logs if log.get("provider") == provider]

        # Return most recent logs first, limited by requested amount
        logs = logs[-limit:] if limit > 0 else logs
        logs.reverse()  # Most recent first

        return web.json_response({"logs": logs})

    except Exception as e:
        print(f"[uz0] Error retrieving webhook logs: {e}")
        return web.json_response(
            {"status": "error", "message": "Failed to retrieve logs"},
            status=500
        )


@PromptServer.instance.routes.post("/uz0/webhook/test")
async def test_webhook(request: web.Request) -> web.Response:
    """Test endpoint for webhook validation."""
    try:
        # Require authentication for test endpoint
        webhook_logs_token = os.getenv("WEBHOOK_LOGS_TOKEN", "")
        if webhook_logs_token:
            auth_token = request.headers.get("Authorization", "").replace("Bearer ", "")
            if not auth_token:
                auth_token = request.headers.get("X-Admin-Token", "")
            if not auth_token or not hmac.compare_digest(auth_token, webhook_logs_token):
                return web.json_response(
                    {"status": "error", "message": "Unauthorized"},
                    status=401
                )

        data = await request.json()
        provider = data.get("provider", "stripe")

        # Generate provider-specific test event
        test_events = {
            "stripe": {
                "type": "payment_intent.succeeded",
                "data": {"object": {"id": "pi_test_123456", "status": "succeeded", "amount": 2000, "currency": "usd", "customer": "cus_test_123456"}}
            },
            "paypal": {
                "event_type": "PAYMENT.CAPTURE.COMPLETED",
                "resource": {"id": "PAY_test_123456", "status": "COMPLETED", "amount": {"total": "20.00", "currency": "USD"}, "payer": {"payer_id": "PAYER_test_123456"}}
            },
        }
        test_event = test_events.get(provider, test_events["stripe"])

        event_data = PaymentWebhookHandler.parse_webhook_event(test_event, provider)
        event_data["is_test"] = True  # Mark as test event
        PaymentWebhookHandler.log_webhook_event(event_data)

        return web.json_response({
            "status": "success",
            "message": "Test webhook processed successfully",
            "event_data": event_data
        })

    except Exception as e:
        return web.json_response(
            {"status": "error", "message": str(e)},
            status=500
        )


print("[uz0] Server extensions loaded")
