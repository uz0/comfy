"""
Prompt Template Utility Node - Load and substitute variables in prompt templates
"""

import glob
from pathlib import Path

from ...core.config import config
from ...core.trouble import trouble


class UZ0PromptTemplate:
    """Load and substitute variables in prompt templates."""

    CATEGORY = "uz0/Utils"
    RETURN_TYPES = ("STRING", "STRING", "STRING")
    RETURN_NAMES = ("prompt", "info", "help")
    FUNCTION = "load_template"
    INPUT_IS_LIST = False

    @classmethod
    def INPUT_TYPES(cls):
        # Discover available templates
        templates = cls._discover_templates()

        return {
            "required": {
                "template": (templates,),
            },
            "optional": {
                "user_prompt": ("STRING", {"multiline": True, "default": ""}),
                "style": ("STRING", {"default": ""}),
                "subject": ("STRING", {"default": ""}),
                "mood": ("STRING", {"default": ""}),
                "setting": ("STRING", {"default": ""}),
                "additional_vars": (
                    "STRING",
                    {"multiline": True, "default": ""},
                ),
                "include_template_info": ("BOOLEAN", {"default": True}),
            },
        }

    @classmethod
    def _discover_templates(cls):
        """Discover available prompt templates."""
        templates = {}

        # Get prompts directory
        try:
            prompts_dir = (
                Path(__file__).parent.parent.parent / "data" / "prompts"
            )
        except (NameError, AttributeError, OSError) as e:
            prompts_dir = Path("data/prompts")

        # Find all .txt files
        for pattern in ["*.txt", "custom/*.txt"]:
            for file_path in prompts_dir.glob(pattern):
                # Create display name
                rel_path = file_path.relative_to(prompts_dir)
                display_name = (
                    str(rel_path).replace("/", " > ").replace(".txt", "")
                )
                templates[display_name] = str(file_path)

        # Add manual option
        templates["[Manual Entry]"] = ""

        return sorted(templates.keys())

    def get_help(self) -> str:
        """Return help text for this node."""
        return """
📝 Prompt Template
Load and customize prompt templates with variable substitution

TEMPLATES:
• Built-in templates for common tasks
• Custom templates from data/prompts/custom/
• Manual entry for custom prompts

VARIABLES:
• ##USER_PROMPT##: Main user input
• ##STYLE##: Artistic style or genre
• ##SUBJECT##: Main subject or character
• ##MOOD##: Emotional tone or atmosphere
• ##SETTING##: Location or environment

ADDITIONAL VARIABLES:
• Format: key=value (one per line)
• Example: temperature=warm, time=daylight

OUTPUTS:
• prompt: Template with variables substituted
• info: Template metadata and substitutions
• help: This help text

TIPS:
- Use INPUT_IS_LIST to accumulate variables
- Add custom templates to data/prompts/custom/
- Variables are case-sensitive
- Use ##VARIABLE_NAME## format
        """.strip()

    def load_template(
        self,
        template,
        user_prompt="",
        style="",
        subject="",
        mood="",
        setting="",
        additional_vars="",
        include_template_info=True,
    ):
        """Load and substitute template variables."""
        trouble.clear()

        try:
            # Parse the template selection
            if template == "[Manual Entry]":
                # Use a basic template
                template_content = "##USER_PROMPT##"
                template_name = "Manual Entry"
            else:
                # Load the template file
                template_path = self._get_template_path(template)
                if not template_path:
                    raise ValueError(f"Template not found: {template}")

                try:
                    with open(template_path, "r", encoding="utf-8") as f:
                        template_content = f.read()
                except Exception as e:
                    raise ValueError(f"Failed to load template: {str(e)}")

                template_name = template

            # Prepare substitutions
            substitutions = {
                "USER_PROMPT": user_prompt,
                "STYLE": style,
                "SUBJECT": subject,
                "MOOD": mood,
                "SETTING": setting,
            }

            # Parse additional variables
            if additional_vars:
                for line in additional_vars.strip().split("\n"):
                    if "=" in line:
                        key, value = line.split("=", 1)
                        substitutions[key.strip()] = value.strip()

            # Count variables before substitution
            variables_found = []
            for var in substitutions.keys():
                if f"##{var}##" in template_content:
                    variables_found.append(var)

            # Perform variable substitution
            prompt = template_content
            used_vars = {}
            unused_vars = {}

            for var, value in substitutions.items():
                placeholder = f"##{var}##"
                if placeholder in prompt:
                    prompt = prompt.replace(placeholder, str(value))
                    used_vars[var] = value
                else:
                    unused_vars[var] = value

            # Check for unsubstituted variables
            import re

            remaining_vars = re.findall(r"##([^#]+)##", prompt)

            # Build info
            info_lines = [
                f"📝 Template: {template_name}",
                "",
                f"Variables substituted: {len(used_vars)}",
            ]

            if used_vars:
                info_lines.append("Used:")
                for var, value in used_vars.items():
                    preview = str(value)[:30]
                    if len(str(value)) > 30:
                        preview += "..."
                    info_lines.append(f"  ##{var}##: {preview}")

            if unused_vars:
                info_lines.append("Not found in template:")
                for var in unused_vars.keys():
                    info_lines.append(f"  ##{var}##")

            if remaining_vars:
                info_lines.append("Remaining unsubstituted:")
                for var in remaining_vars[:5]:  # Show first 5
                    info_lines.append(f"  ##{var}##")
                if len(remaining_vars) > 5:
                    info_lines.append(
                        f"  ... (+{len(remaining_vars) - 5} more)"
                    )

            info_lines.append("")
            info_lines.append(f"Final prompt length: {len(prompt)} characters")

            if include_template_info:
                info = "\n".join(info_lines)
            else:
                info = f"Template: {template_name} | Variables: {len(used_vars)}/{len(substitutions)}"

            trouble.success(
                f"Loaded template '{template_name}' with {len(used_vars)} substitutions"
            )

            return prompt, info, self.get_help()

        except Exception as e:
            trouble.error(f"Template loading failed: {str(e)}")
            return (
                f"❌ Error: {str(e)}",
                f"Failed to load template: {template}",
                self.get_help(),
            )

    def _get_template_path(self, template_display_name):
        """Get file path from display name."""
        try:
            prompts_dir = (
                Path(__file__).parent.parent.parent / "data" / "prompts"
            )
            template_file = template_display_name.replace(" > ", "/") + ".txt"
            template_path = prompts_dir / template_file

            if template_path.exists():
                return template_path
        except (TypeError, ValueError, OSError, FileNotFoundError):
            pass

        return None


# Node registration
NODE_CLASS_MAPPINGS = {
    "UZ0_PromptTemplate": UZ0PromptTemplate,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "UZ0_PromptTemplate": "📝 Prompt Template",
}
