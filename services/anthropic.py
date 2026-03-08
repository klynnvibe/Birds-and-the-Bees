"""
Anthropic AI Provider
Implements AIProvider for Anthropic Claude API.
"""
import anthropic
from typing import Optional
from .ai_client import AIProvider


class AnthropicProvider(AIProvider):
    """Anthropic Claude provider implementation."""

    def __init__(
        self,
        api_key: str,
        model: str = "claude-sonnet-4-20250514"
    ):
        self.client = anthropic.Anthropic(api_key=api_key)
        self.default_model = model

    def chat(
        self,
        prompt: str,
        model: Optional[str] = None,
        max_tokens: int = 8192,
        **kwargs
    ) -> str:
        model = model or self.default_model

        message = self.client.messages.create(
            model=model,
            max_tokens=max_tokens,
            messages=[
                {
                    "role": "user",
                    "content": [{"type": "text", "text": prompt}]
                }
            ],
            **kwargs
        )

        # Handle response - find the first text block (skip thinking blocks)
        for block in message.content:
            if hasattr(block, 'text'):
                return block.text
        return ""

    def get_provider_name(self) -> str:
        return "anthropic"
