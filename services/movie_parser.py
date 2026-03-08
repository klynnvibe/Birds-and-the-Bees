"""
Movie Parser Service
Uses AI to parse user input and extract movie information.
"""
import re
from typing import Dict, Any
from datetime import datetime
from config.settings import get_ai_client


class MovieParser:
    """Parse user input to extract movie information."""

    def __init__(self):
        self.ai_client = get_ai_client()

    def parse(self, text: str) -> Dict[str, Any]:
        """
        Parse user input to extract movie information.

        Args:
            text: User input text

        Returns:
            Dict with parsed information:
            - title: Movie title
            - watch_date: Watch date (YYYY-MM-DD)
            - review: User review/impressions
            - rating: Star rating (1-5)
            - media_type: movie/drama/variety show
        """
        prompt = self._build_prompt(text)

        response = self.ai_client.chat(prompt)
        result = self._parse_ai_response(response)

        # Set default watch date to today if not provided
        if not result.get("watch_date"):
            result["watch_date"] = datetime.now().strftime("%Y-%m-%d")

        return result

    def _build_prompt(self, text: str) -> str:
        """Build prompt for AI to extract movie info."""
        return f"""从文本提取观影信息，返回JSON: {{"title":"","media_type":"电影","watch_date":"","review":"","rating":3,"sentiment":"中性"}}
文本: {text}
日期推算:昨天→具体日期,上周→具体日期
评分:负面1-2星,中性3星,正面4-5星"""

    def _parse_ai_response(self, response: str) -> Dict[str, Any]:
        """Parse AI response to extract structured data."""
        try:
            # Extract JSON from response
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                import json
                data = json.loads(json_match.group())

                # Validate and clean data
                return {
                    "title": data.get("title", "").strip(),
                    "media_type": data.get("media_type", "电影").strip(),
                    "watch_date": data.get("watch_date", "").strip(),
                    "review": data.get("review", "").strip(),
                    "rating": int(data.get("rating", 3)),
                    "sentiment": data.get("sentiment", "中性").strip()
                }
        except Exception as e:
            print(f"Parse error: {e}")

        # Default fallback
        return {
            "title": "",
            "media_type": "电影",
            "watch_date": "",
            "review": "",
            "rating": 3,
            "sentiment": "中性"
        }


def parse_movie_input(text: str) -> Dict[str, Any]:
    """
    Convenience function to parse movie input.

    Args:
        text: User input text

    Returns:
        Parsed movie information
    """
    parser = MovieParser()
    return parser.parse(text)
