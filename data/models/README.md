# Custom Model Configurations

This directory contains model configuration files for different API providers. You can add custom models by creating files with the following naming convention:

## Standard Model Files

- `openai_models.json` - OpenAI models
- `gemini_models.json` - Google Gemini models
- `zhipuai_models.json` - ZhipuAI models

## Private Model Files

You can add custom or private models by creating files with the prefix `private_`. For example:

- `private_openai_custom.json`
- `private_gemini_experimental.json`
- `private_zhipuai_internal.json`

## Model Configuration Format

Each model configuration should follow this JSON structure:

```json
{
    "provider": "provider_name",
    "last_updated": "2024-12-19",
    "models": [
        {
            "id": "model_id",
            "name": "Human Readable Name",
            "type": "image|chat",
            "capabilities": ["text_to_image", "vision"],
            "max_size": "1024x1024",
            "context_window": 128000,
            "pricing": {
                "1024x1024": 0.040,
                "input_1k": 0.0025,
                "output_1k": 0.01
            }
        }
    ]
}
```

**Note:** For image models, use the `max_size` field and `pricing` keys like "1024x1024". For chat models, use the `context_window` field and `pricing` keys like "input_1k" and "output_1k".

## Adding New Providers

1. Create a new model file: `newprovider_models.json`
2. Add the provider to `core/config_enhanced.py`
3. Update the pricing configuration if needed

## Notes

- Files with `private_` prefix are loaded automatically
- Model IDs should match the API provider's expected model names
- Pricing information is used for cost estimation