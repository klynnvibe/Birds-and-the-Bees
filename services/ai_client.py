"""
Generic AI Service Interface
Provides a unified interface for different AI providers.
"""
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any


class AIProvider(ABC):
    """Base class for AI providers."""

    @abstractmethod
    def chat(self, prompt: str, model: Optional[str] = None, **kwargs) -> str:
        """
        Send a chat request and get the response.

        Args:
            prompt: The prompt/message to send
            model: Optional model name (provider-specific)
            **kwargs: Additional provider-specific parameters

        Returns:
            The AI response as a string
        """
        pass

    @abstractmethod
    def get_provider_name(self) -> str:
        """Return the name of the provider."""
        pass


class AIClient:
    """
    Generic AI client that supports multiple providers.
    """

    def __init__(self, provider: AIProvider):
        self.provider = provider

    def chat(self, prompt: str, model: Optional[str] = None, **kwargs) -> str:
        """Send a chat request."""
        return self.provider.chat(prompt, model, **kwargs)

    @property
    def provider_name(self) -> str:
        """Get the current provider name."""
        return self.provider.get_provider_name()


# Factory function to create AI client
def create_ai_client(
    provider_type: str,
    api_key: str,
    model: str = None,
    group_id: str = None,
    **kwargs
) -> AIClient:
    """
    Factory function to create an AI client.

    Args:
        provider_type: One of 'anthropic', 'minimax', 'openai', 'deepseek', etc.
        api_key: API key for the provider
        model: Model name
        group_id: MiniMax group ID (only for minimax)
        **kwargs: Additional provider-specific parameters

    Returns:
        AIClient instance
    """
    from .minimax import MiniMaxProvider
    from .anthropic import AnthropicProvider
    from .openai import OpenAIProvider

    provider_type = provider_type.lower()

    if provider_type == 'minimax':
        provider = MiniMaxProvider(api_key=api_key, group_id=group_id, model=model or "MiniMax-Text-01")
    elif provider_type == 'anthropic':
        provider = AnthropicProvider(api_key=api_key, model=model or "claude-sonnet-4-20250514")
    elif provider_type == 'openai':
        provider = OpenAIProvider(api_key=api_key, model=model or "gpt-4o")
    else:
        raise ValueError(f"Unknown provider: {provider_type}")

    return AIClient(provider=provider)
