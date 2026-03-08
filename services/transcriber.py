"""
Whisper Transcription Service
Uses OpenAI Whisper to transcribe audio files.
"""
import whisper
from typing import Optional
from config.settings import WHISPER_MODEL


class Transcriber:
    def __init__(self, model_name: str = WHISPER_MODEL):
        """Initialize Whisper model."""
        self.model_name = model_name
        self.model = None

    def load_model(self):
        """Load Whisper model (lazy loading)."""
        if self.model is None:
            self.model = whisper.load_model(self.model_name)
        return self.model

    def transcribe(
        self,
        audio_path: str,
        language: Optional[str] = None,
        verbose: bool = False
    ) -> dict:
        """
        Transcribe audio file.

        Args:
            audio_path: Path to audio file
            language: Language code (e.g., 'zh', 'en'). Auto-detect if None.
            verbose: Print progress

        Returns:
            Dict with 'text', 'segments', and optionally 'language'
        """
        model = self.load_model()

        options = {}
        if language:
            options['language'] = language

        result = model.transcribe(audio_path, verbose=verbose, **options)

        return {
            'text': result['text'],
            'segments': result.get('segments', []),
            'language': result.get('language', language or 'auto'),
        }

    def transcribe_with_timestamps(
        self,
        audio_path: str,
        language: Optional[str] = None
    ) -> list[dict]:
        """
        Transcribe audio and return segments with timestamps.

        Returns:
            List of segments with 'start', 'end', 'text'
        """
        result = self.transcribe(audio_path, language)
        return [
            {
                'start': seg['start'],
                'end': seg['end'],
                'text': seg['text'].strip()
            }
            for seg in result['segments']
        ]


def transcribe_audio(audio_path: str, model_name: str = WHISPER_MODEL) -> dict:
    """
    Convenience function to transcribe audio.

    Returns:
        Dict with 'text', 'segments', 'language'
    """
    transcriber = Transcriber(model_name)
    return transcriber.transcribe(audio_path)
