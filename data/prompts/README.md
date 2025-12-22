# Prompt Templates

This directory contains prompt templates that can be used with uz0/comfy nodes.

## Available Templates

- `image_gen_system.txt` - System prompt for image generation
- `chat_system.txt` - System prompt for chat conversations
- `style_transfer.txt` - Template for style transfer operations

## Using Templates

Templates can be loaded using the `UZ0_PromptTemplate` node and support variable substitution with the format `##VARIABLE_NAME##`.

Common variables:
- `##USER_PROMPT##` - Will be replaced with the user's input
- `##STYLE##` - Artistic style to apply
- `##MOOD##` - Emotional tone or atmosphere

## Custom Templates

You can add your own templates in the `custom/` subdirectory. Custom templates will be automatically discovered and available in the PromptTemplate node.

### Template Format

Templates should be plain text files that include:
1. Clear instructions for the AI
2. Variable placeholders in the format `##VARIABLE_NAME##`
3. Any specific guidelines or constraints

### Example Custom Template

```text
You are a professional photographer specializing in ##STYLE## photography.
Create a detailed description of a ##SUBJECT## with ##MOOD## atmosphere.
Focus on:
- Composition and framing
- Lighting conditions
- Color palette
- Technical camera settings
```

## Tips for Good Templates

- Be specific about the expected output format
- Include examples when helpful
- Define any constraints or limitations
- Use clear, unambiguous language
- Test templates with various inputs