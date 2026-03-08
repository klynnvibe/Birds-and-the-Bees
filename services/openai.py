"""
OpenAI AI Provider
Implements AIProvider for OpenAI API.
"""
import openai
from typing import Optional
from .ai_client import AIProvider


class OpenAIProvider(AIProvider):
    """OpenAI GPT provider implementation."""

    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4o"
    ):
        self.client = openai.OpenAI(api_key=api_key)
        self.default_model = model

    def chat(
        self,
        prompt: str,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 8192,
        **kwargs
    ) -> str:
        model = model or self.default_model

        response = self.client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=temperature,
            max_tokens=max_tokens,
            **kwargs
        )

        return response.choices[0].message.content

    def get_provider_name(self) -> str:
        return "openai"
