import os
from dotenv import load_dotenv

load_dotenv()

# AI Provider Settings
AI_PROVIDER = os.getenv("AI_PROVIDER", "minimax")  # minimax, anthropic, openai
AI_API_KEY = os.getenv("AI_API_KEY", "")
AI_MODEL = os.getenv("AI_MODEL", "")  # Provider-specific model name
MINIMAX_GROUP_ID = os.getenv("MINIMAX_GROUP_ID", "")  # MiniMax Group ID

# Notion
NOTION_API_KEY = os.getenv("NOTION_API_KEY", "")
NOTION_DATABASE_ID = os.getenv("NOTION_DATABASE_ID", "")

# Movie Database
MOVIE_DATABASE_ID = os.getenv("MOVIE_DATABASE_ID", "")

# TMDB API
TMDB_API_KEY = os.getenv("TMDB_API_KEY", "")

# Whisper
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "base")

# Download settings
TEMP_DIR = os.getenv("TEMP_DIR", "./temp")

# AI Client cache
_ai_client = None


def get_ai_client():
    """
    Factory function to create the AI client based on configuration.
    Uses cached instance for better performance.
    """
    global _ai_client

    if _ai_client is not None:
        return _ai_client

    from services.ai_client import create_ai_client

    if not AI_API_KEY:
        raise ValueError("AI_API_KEY is not set in environment variables")

    _ai_client = create_ai_client(
        provider_type=AI_PROVIDER,
        api_key=AI_API_KEY,
        model=AI_MODEL,
        group_id=MINIMAX_GROUP_ID
    )

    return _ai_client
