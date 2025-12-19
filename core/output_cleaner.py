"""
Clean LLM output artifacts.
Removes thinking tags, markdown, common prefixes.
"""

import re


def clean_llm_output(text: str) -> str:
    """
    Remove common LLM artifacts from output.

    Removes:
    - <thinking>...</thinking> tags
    - <reasoning>...</reasoning> tags
    - Markdown code blocks (if just plain text)
    - Common response prefixes
    - Extra newlines
    """
    # Remove thinking tags
    text = re.sub(r"<thinking>.*?</thinking>", "", text, flags=re.DOTALL)
    text = re.sub(r"<reasoning>.*?</reasoning>", "", text, flags=re.DOTALL)
    text = re.sub(r"<answer>(.*?)</answer>", r"\1", text, flags=re.DOTALL)

    # Remove markdown code blocks (for non-code output)
    text = re.sub(
        r"```(?:json|text|)\n?(.*?)\n?```", r"\1", text, flags=re.DOTALL
    )

    # Remove common prefixes
    prefixes = [
        "Here's ",
        "Here is ",
        "Sure, ",
        "Of course, ",
        "I'll ",
        "Let me ",
        "Based on ",
        "As requested, ",
        "Certainly! ",
        "Absolutely! ",
    ]
    for prefix in prefixes:
        if text.startswith(prefix):
            text = text[len(prefix) :]
            break

    # Remove repeated newlines
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()
