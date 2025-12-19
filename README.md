# uz0/comfy - Premium ComfyUI Custom Nodes

[![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://python.org)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![ComfyUI](https://img.shields.io/badge/ComfyUI-Compatible-purple.svg)](https://github.com/comfyanonymous/ComfyUI)

**uz0/comfy** provides premium ComfyUI custom nodes for API-based image generation and chat capabilities. All nodes feature a consistent purple color scheme, comprehensive parameter exposure, and robust error handling.

## ✨ Features

### 🎨 Image Generation Nodes
- **🍌 Nano Banana (Gemini)** - Google Gemini 2.5 Flash multimodal image generation
- **🖼️ Imagen 4** - Google's high-fidelity image generation
- **🎨 GPT Image** - OpenAI's state-of-the-art multimodal image generation
- **🎭 CogView-4** - ZhipuAI's advanced Chinese AI image generation

### 💬 Chat Completion Nodes
- **💬 Gemini Chat** - Google's conversational AI with vision support
- **💬 OpenAI Chat** - GPT-4o with comprehensive tool calling support
- **💬 GLM Chat** - ZhipuAI GLM-4.6 with thinking mode and web search

### 🛠️ Configuration & Utility Nodes
- **📊 Status Display** - View current configuration and API status
- **📥 Image Input** - Batch image preparation and optimization for APIs (optional)
- **📝 Prompt Template** - Load templates with dynamic variable substitution (optional)

### 🌟 Universal Features
- **Purple Color Scheme** - All nodes use consistent purple theming
- **Dual Prompt Inputs** - System + user prompts on all nodes
- **Environment Variable Support** - Secure API key management with fallback chain
- **Maximum API Exposure** - Full parameter control
- **Batch Processing** - Support for multiple images/files with proper handling
- **Cost Tracking** - Usage estimation with currency conversion
- **Robust Error Handling** - Comprehensive retry logic with exponential backoff
- **TroubleCollector** - Centralized error reporting and issue aggregation
- **ComfyUI Settings Integration** - Persistent API key storage in UI
- **JSON Model Configs** - User-editable model definitions with private support
- **Self-Contained Nodes** - All options exposed directly in each node

## 🚀 Quick Start

### Installation

1. **ComfyUI Manager (Recommended)**
   ```
   Search for "uz0-comfy" in ComfyUI Manager and install
   ```

2. **Manual Installation**
   ```bash
   cd ComfyUI/custom_nodes
   git clone https://github.com/uz0-dev/uz0-comfy.git
   cd uz0-comfy
   pip install -r requirements.txt
   ```

### Environment Variables

Set your API keys as environment variables for secure usage:

```bash
# OpenAI
export OPENAI_API_KEY="your_openai_api_key"

# Google Gemini
export GEMINI_API_KEY="your_gemini_api_key"

# ZhipuAI
export ZHIPUAI_API_KEY="your_zhipuai_api_key"
```

### Basic Usage

1. **Image Generation**
   - Add an image node (e.g., GPT Image, Nano Banana)
   - Provide your user prompt
   - Optionally add a system prompt for style guidance
   - Adjust parameters like quality, size, and batch count
   - Connect to a Preview node to see results

2. **Chat Completions**
   - Add a chat node (e.g., OpenAI Chat, GLM Chat)
   - Provide your system prompt and user message
   - Enable advanced features like tools or web search
   - Connect to a Text Display node to see responses

## 📚 Node Documentation

### Image Generation Nodes

#### 🍌 Nano Banana (Gemini)
- **Models**: gemini-2.5-flash-image-preview, gemini-2.0-flash-exp
- **Operations**: generate, edit, style_transfer, object_insertion
- **Features**: Up to 5 reference images, cost tracking
- **Cost**: ~$0.039 per image

#### 🎨 GPT Image (OpenAI)
- **Models**: gpt-image-1.5, gpt-image-1, gpt-image-1-mini
- **Operations**: generate, edit
- **Features**: Transparent backgrounds, custom dimensions, token tracking
- **Formats**: PNG, JPEG, WEBP

#### 🖼️ Imagen 4 (Google)
- **Models**: imagen-4.0-generate-001, imagen-4.0-ultra, imagen-4.0-fast
- **Features**: Multiple aspect ratios, advanced styling, person generation controls
- **Quality**: Photorealism with artistic detail

#### 🎭 CogView-4 (ZhipuAI)
- **Models**: cogview-4-250304
- **Features**: Chinese/English support, HD quality, prompt enhancement
- **Dimensions**: 512-2048px, custom aspect ratios

### Chat Completion Nodes

#### 💬 OpenAI Chat
- **Models**: gpt-4o, gpt-4o-mini, gpt-4-turbo, gpt-3.5-turbo
- **Features**: Vision support, tool calling, JSON mode, logprobs
- **Vision**: Multi-image input with detail control

#### 💬 GLM Chat (ZhipuAI)
- **Models**: glm-4.6, glm-4.6v (vision), glm-4.5 series
- **Features**: Thinking mode, web search, retrieval augmentation
- **Tools**: Custom function calling, knowledge base integration

#### 💬 Gemini Chat (Google)
- **Models**: gemini-2.0-flash-exp, gemini-1.5-pro, gemini-1.5-flash
- **Features**: Multimodal chat, advanced safety controls
- **Vision**: Comprehensive image and document processing

## 🔧 Configuration

### API Key Management

uz0/comfy supports multiple methods for API key configuration:

1. **Environment Variables (Recommended)**
   ```bash
   export OPENAI_API_KEY="your_key_here"
   export GEMINI_API_KEY="your_key_here"
   export ZHIPUAI_API_KEY="your_key_here"
   ```

2. **Node Input Override**
   - Provide API key directly in the node input field
   - Takes precedence over environment variables

3. **Custom API Endpoints**
   - Configure custom endpoints for OpenAI-compatible APIs
   - Support for proxy servers and alternative endpoints

### Parameter Reference

#### Common Parameters

| Parameter | Type | Description | Default |
|-----------|------|-------------|---------|
| `system_prompt` | STRING | Style guidance or context | Empty |
| `user_prompt` | STRING | Main request or instruction | Required |
| `api_key` | STRING | API key override | Empty |
| `temperature` | FLOAT | Generation randomness | 0.7 |
| `max_retries` | INT | Retry attempts | 3 |
| `timeout` | INT | Request timeout (seconds) | 120 |

#### Image-Specific Parameters

| Parameter | Type | Description | Range |
|-----------|------|-------------|-------|
| `batch_count` | INT | Number of images | 1-4 |
| `aspect_ratio` | COMBO | Image proportion | 1:1, 16:9, 9:16, etc. |
| `quality` | COMBO | Generation quality | auto, high, medium, low |
| `output_format` | COMBO | File format | PNG, JPEG, WEBP |

#### Chat-Specific Parameters

| Parameter | Type | Description | Range |
|-----------|------|-------------|-------|
| `max_tokens` | INT | Maximum response length | 1-128000 |
| `top_p` | FLOAT | Nucleus sampling | 0.0-1.0 |
| `tools_json` | STRING | Function definitions | JSON format |
| `chat_history` | STRING | Conversation history | JSON format |

## 🐛 Troubleshooting

### Common Issues

1. **API Key Errors**
   - Ensure environment variables are set correctly
   - Check API key validity and permissions
   - Verify custom endpoint URLs

2. **Rate Limiting**
   - Increase timeout and retry values
   - Check API quota limits
   - Implement request batching

3. **Vision Issues**
   - Ensure model supports vision capabilities
   - Check image format and size limits
   - Verify image preprocessing

4. **Memory Issues**
   - Reduce batch sizes
   - Use smaller image dimensions
   - Clear ComfyUI cache

### Debug Mode

Enable debug logging by setting:
```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

## 🤝 Contributing

Contributions are welcome! Please read our [Contributing Guide](CONTRIBUTING.md) for details.

### Development Setup

```bash
git clone https://github.com/uz0-dev/uz0-comfy.git
cd uz0-comfy
pip install -e ".[dev]"
pytest
```

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- [ComfyUI](https://github.com/comfyanonymous/ComfyUI) - The amazing node-based UI
- [OpenAI](https://openai.com/) - GPT models and API
- [Google](https://ai.google.dev/) - Gemini and Imagen models
- [ZhipuAI](https://zhipuai.cn/) - GLM and CogView models

## 📞 Support

- **GitHub Issues**: [Report bugs and request features](https://github.com/uz0-dev/uz0-comfy/issues)
- **Discord**: [Join our community](https://discord.gg/uz0)
- **Documentation**: [Full documentation](https://uz0-comfy.readthedocs.io)

---

<div align="center">
  Made with ❤️ by the uz0 team
</div>