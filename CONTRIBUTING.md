# Contributing to uz0/comfy

Thank you for your interest in contributing to uz0/comfy! This guide will help you get started with development, testing, and submitting pull requests.

## 🏗️ Project Structure

```
.
├── __init__.py                    # Main package registration (modify only when adding/removing nodes)
├── server.py                      # ComfyUI server endpoints
├── pyproject.toml                  # Package configuration (USE WITH CARE)
├── requirements.txt                # Dependencies (SUBMIT PR FOR CHANGES)
├── README.md                       # Main documentation
├── LICENSE                         # MIT License (DO NOT MODIFY)
├── CONTRIBUTING.md                  # This file (symlinked)
├── AGENTS.md                       # symlinks to this file
├── CLAUDE.md                      # symlinks to this file
├── core/                          # Core infrastructure
│   ├── __init__.py                # Core module init
│   ├── api_client.py              # HTTP client with retry logic
│   ├── config.py                  # Basic configuration
│   ├── config_enhanced.py         # Enhanced config with fallbacks
│   ├── cost_estimator.py          # Cost tracking
│   ├── exceptions.py              # Custom exceptions
│   ├── image_utils.py             # Image processing (CRITICAL - BATCH FIX)
│   ├── output_cleaner.py          # LLM output cleaning
│   └── trouble.py                 # Error reporting system
├── nodes/                         # All node implementations
│   ├── __init__.py                # Node module init (REGISTER NEW NODES HERE)
│   ├── config/                    # Configuration nodes
│   │   ├── __init__.py
│   │   └── settings.py             # UZ0_STATUS node
│   ├── utils/                     # Utility nodes
│   │   ├── __init__.py
│   │   ├── image_input.py          # UZ0_ImageInput
│   │   └── prompt_template.py      # UZ0_PromptTemplate
│   ├── image/                     # Image generation nodes
│   │   ├── __init__.py
│   │   ├── cogview.py              # UZ0_CogView
│   │   ├── gpt_image.py            # UZ0_GPTImage
│   │   ├── imagen.py               # UZ0_Imagen
│   │   └── nano_banana.py          # UZ0_NanoBanana
│   └── chat/                      # Chat nodes
│       ├── __init__.py
│       ├── gemini_chat.py          # UZ0_GeminiChat
│       ├── glm_chat.py             # UZ0_GLMChat
│       └── openai_chat.py          # UZ0_OpenAIChat
├── web/                          # Web extensions
│   └── js/
│       ├── uz0_nodes.js           # Purple theming
│       └── uz0_settings.js        # Settings panel
└── data/                         # Data files (USER-EDITABLE)
    ├── models/                   # Model configurations
    │   ├── openai_models.json    # OpenAI models
    │   ├── gemini_models.json    # Gemini models
    │   ├── zhipuai_models.json    # ZhipuAI models
    │   ├── anthropic_models.json  # Anthropic models
    │   └── README.md              # How to add models
    ├── pricing.json              # Cost estimation data
    └── prompts/                   # Prompt templates
        ├── image_gen_system.txt
        ├── chat_system.txt
        └── custom/                # User custom templates
```

## 🚀 Getting Started

### Prerequisites

- Python 3.8+
- ComfyUI installed locally
- Git installed
- API keys for providers you want to test with

### Development Setup

1. **Clone and Setup**
```bash
git clone https://github.com/uz0/comfy.git
cd comfy

# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install in development mode
pip install -e ".[dev]"
```

2. **Configure API Keys**
```bash
# Set environment variables
export OPENAI_API_KEY="your_key_here"
export GEMINI_API_KEY="your_key_here"
export ZHIPUAI_API_KEY="your_key_here"
```

3. **Link to ComfyUI**
```bash
# Option 1: Symlink to ComfyUI custom_nodes
ln -s $(pwd) /path/to/ComfyUI/custom_nodes/uz0-comfy

# Option 2: Copy to ComfyUI
cp -r . /path/to/ComfyUI/custom_nodes/uz0-comfy
```

## 🧪 Development Workflow

### 1. Making Changes

**Adding a New Node:**
```python
# 1. Create the node file (e.g., nodes/image/new_provider.py)
# 2. Implement node class with required methods
# 3. Add to nodes/image/__init__.py:
from .new_provider import NewProviderNode

# 4. Add to main __init__.py:
from .nodes.image.new_provider import NewProviderNode
NODE_CLASS_MAPPINGS["UZ0_NewProvider"] = NewProviderNode
```

**Updating Existing Nodes:**
- Follow the existing patterns
- Maintain purple theming
- Keep all required return types
- Use proper error handling with trouble collector

### 2. Testing Changes

**Local Development Checklist:**

- [ ] **Python Syntax Check**
  ```bash
  python -m py_compile core/**/*.py
  python -m py_compile nodes/**/*.py
  ```

- [ ] **Import Test**
  ```bash
  python -c "import __init__; print('✅ All imports work')"
  ```

- [ ] **Linting**
  ```bash
  black --check .
  isort --check-only .
  flake8 .
  ```

- [ ] **Type Checking**
  ```bash
  mypy .
  ```

- [ ] **ComfyUI Load Test**
  1. Start ComfyUI
  2. Check console for errors
  3. Verify your node appears in node list
  4. Test basic functionality

- [ ] **Manual Testing**
  ```bash
  # Create simple workflow with your node
  # Test all parameter combinations
  # Test error handling
  # Verify cost estimation
  ```

### 3. Updating Data Files

**Adding New Models:**
```json
// data/models/openai_models.json
{
  "provider": "openai",
  "last_updated": "2024-12-19",
  "models": [
    {
      "id": "gpt-image-2",
      "name": "DALL-E 3 HD",
      "type": "image",
      "capabilities": ["text_to_image"],
      "pricing": {
        "1024x1024": 0.080
      }
    }
  ]
}
```

**Updating Pricing:**
```json
// data/pricing.json
{
  "providers": {
    "openai": {
      "models": {
        "gpt-image-2": {
          "1024x1024": 0.080
        }
      }
    }
  }
}
```

**Private Models:**
```bash
# Create private model files
echo '{"provider": "openai", "models": [...]}' > data/models/private_custom.json
```

## 📋 Pull Request Checklist

### Before Submitting PR

- [ ] **Code Quality**
  - [ ] All Python files compile without errors
  - [ ] Code follows PEP 8 style (use `black` and `isort`)
  - [ ] No linting warnings (`flake8` clean)
  - [ ] Type checking passes (`mypy`)

- [ ] **Functionality**
  - [ ] Node registers properly in ComfyUI
  - [ ] All parameters work as expected
  - [ ] Error handling implemented with TroubleCollector
  - [ ] Help text provided
  - [ ] Cost estimation works (if applicable)

- [ ] **Testing**
  - [ ] Manual testing completed
  - [ ] Edge cases tested
  - [ ] Error scenarios tested
  - [ ] Multiple providers tested (if applicable)

- [ ] **Documentation**
  - [ ] Code comments where necessary
  - [ ] Node help text updated
  - [ ] README.md updated if needed
  - [ ] Model/pricing data updated if needed

### PR Requirements

1. **Descriptive Title**
   - Bad: "fix bug"
   - Good: "Fix batch image handling in UZ0_ImageInput"

2. **Clear Description**
   - What changes were made
   - Why the changes are needed
   - How to test the changes

3. **Small, Focused Changes**
   - One feature or bug fix per PR
   - Large changes should be split into multiple PRs

4. **Testing Evidence**
   - Screenshots of node working
   - Example workflows
   - Test results

## 🐛 Debugging Common Issues

### Import Errors
```bash
# Check Python path
python -c "import sys; print(sys.path)"

# Check individual imports
python -c "from nodes.image.nano_banana import NanoBananaNode"
```

### ComfyUI Loading Issues
1. Check ComfyUI console for errors
2. Verify `__init__.py` registration
3. Check web extensions in browser console
4. Verify data files exist

### Node Not Appearing
1. Check `NODE_CLASS_MAPPINGS` in `__init__.py`
2. Verify import paths
3. Check for Python syntax errors
4. Restart ComfyUI completely

### Cost Estimation Issues
1. Verify model ID matches pricing.json
2. Check cost_estimator.py logic
3. Verify provider configuration

## 🔧 Development Tools

### Pre-commit Hooks (Recommended)
```bash
# Install pre-commit
pip install pre-commit

# Setup hooks
pre-commit install
```

### Development Scripts
```bash
# Run all checks
make check

# Format code
make format

# Run tests
make test

# Build package
make build
```

### VS Code Configuration
```json
{
  "python.defaultInterpreterPath": "./venv/bin/python",
  "python.linting.enabled": true,
  "python.linting.flake8Enabled": true,
  "python.linting.pylintEnabled": false,
  "python.formatting.provider": "black"
}
```

## 📝 Code Style Guidelines

### Python Style
- Use `black` for formatting
- Use `isort` for imports
- Maximum line length: 100 characters
- Use type hints where appropriate

### Node Implementation
```python
class UZ0ExampleNode:
    """Example node following uz0/comfy patterns"""

    CATEGORY = "uz0/Example"
    RETURN_TYPES = ("IMAGE", "STRING", "STRING", "STRING", "STRING")
    RETURN_NAMES = ("images", "info", "cost", "troubles", "help")
    FUNCTION = "execute"

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "prompt": ("STRING", {"multiline": True}),
            },
            "optional": {
                "api_key": ("STRING", {"default": ""}),
                "model": (["model1", "model2"],),
            }
        }

    def get_help(self) -> str:
        """Return help text for this node."""
        return "Help text here..."

    def execute(self, prompt, api_key="", model="model1"):
        """Main node execution."""
        from ...core.trouble import trouble

        try:
            trouble.info("Starting generation")
            # Your logic here
            trouble.success("Generation completed")

            return (
                result_images,
                result_info,
                cost_estimate,
                trouble.get_report(),
                self.get_help()
            )
        except Exception as e:
            trouble.error(f"Generation failed: {str(e)}")
            return (
                placeholder_image,
                error_info,
                "N/A",
                trouble.get_report(),
                self.get_help()
            )
```

## 🤝 Community Guidelines

### Getting Help
- Check existing issues before asking
- Use Discord for quick questions
- Use GitHub issues for bugs/features

### Code Reviews
- Be constructive and respectful
- Focus on code quality and functionality
- Suggest improvements clearly

### Release Process
1. All PRs must pass CI checks
2. Maintainers review and approve
3. Version bump in pyproject.toml
4. Tag release
5. Update CHANGELOG.md

## 📄 License

By contributing, you agree that your contributions will be licensed under the MIT License.

---

Thank you for contributing to uz0/comfy! Your help makes this project better for everyone. 🙏