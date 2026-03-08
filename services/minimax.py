"""
MiniMax AI Provider
Implements AIProvider for MiniMax API.
"""
import requests
import time
from typing import Optional, Dict, Any
from .ai_client import AIProvider


class MiniMaxProvider(AIProvider):
    """
    MiniMax AI provider implementation.

    API Docs: https://platform.minimaxi.com/document/Guides/Authentication
    """

    def __init__(
        self,
        api_key: str,
        group_id: str = "",
        base_url: str = "https://api.minimax.chat/v1",
        model: str = "MiniMax-Text-01"
    ):
        self.api_key = api_key
        self.group_id = group_id
        self.base_url = base_url
        self.default_model = model

    def chat(
        self,
        prompt: str,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 8192,
        **kwargs
    ) -> str:
        """
        Send a chat request to MiniMax API.

        Args:
            prompt: The prompt to send
            model: Model name (default: MiniMax-Text-01)
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate

        Returns:
            The AI response as a string
        """
        model = model or self.default_model

        # Build URL with optional GroupId
        if self.group_id:
            url = f"{self.base_url}/text/chatcompletion_v2?GroupId={self.group_id}"
        else:
            url = f"{self.base_url}/text/chatcompletion_v2"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        payload = {
            "model": model,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
            **kwargs
        }

        # Extended timeout for long content processing (10 minutes)
        timeout = 600

        # Retry mechanism: 3 retries for network errors or 500 errors
        max_retries = 3
        retry_delay = 5

        for attempt in range(max_retries):
            try:
                response = requests.post(url, headers=headers, json=payload, timeout=timeout)
                break
            except (requests.exceptions.SSLError, requests.exceptions.ConnectionError,
                    requests.exceptions.Timeout) as e:
                if attempt < max_retries - 1:
                    print(f"MiniMax request failed (attempt {attempt + 1}/{max_retries}): {e}")
                    time.sleep(retry_delay)
                    retry_delay *= 2  # Exponential backoff
                else:
                    raise

        # Handle 500 errors with retry
        if response.status_code >= 500:
            for attempt in range(max_retries):
                print(f"MiniMax server error {response.status_code} (attempt {attempt + 1}/{max_retries})")
                time.sleep(retry_delay)
                retry_delay *= 2
                response = requests.post(url, headers=headers, json=payload, timeout=timeout)
                if response.status_code < 500:
                    break

        response.raise_for_status()

        result = response.json()
        print(f"MiniMax response: {result}")  # Debug

        # Handle MiniMax response format
        if 'choices' in result and result['choices']:
            content = result['choices'][0]['message'].get('content')
            if content:
                return content
        if 'content' in result and result['content']:
            return result['content']

        raise ValueError(f"Empty response from MiniMax: {result}")

    def get_provider_name(self) -> str:
        return "minimax"
