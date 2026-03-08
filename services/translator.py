"""
Translator Service
Uses AI to translate transcripts to bilingual Chinese-English format.
Supports chunking for long transcripts to avoid timeout issues.
"""
from typing import List, Dict
from .ai_client import AIClient


class Translator:
    # Chunk size in characters (leaving room for prompt overhead)
    CHUNK_SIZE = 4000
    # Overlap between chunks to maintain context
    CHUNK_OVERLAP = 200

    def __init__(self, ai_client: AIClient):
        self.ai_client = ai_client
        self.context_summary = ""

    def translate_transcript(
        self,
        transcript_segments: List[Dict],
        source_language: str = "auto"
    ) -> str:
        """
        Translate transcript segments to bilingual format.
        Uses chunking for long transcripts to avoid timeout.

        Args:
            transcript_segments: List of dicts with 'start', 'end', 'text'
            source_language: Source language code

        Returns:
            Bilingual transcript in markdown format
        """
        # Build full text
        full_text = "\n".join([
            f"[{self._format_timestamp(seg['start'])}] {seg['text']}"
            for seg in transcript_segments
        ])

        # Check if chunking is needed
        if len(full_text) <= self.CHUNK_SIZE:
            return self._translate_single_chunk(full_text)
        else:
            return self._translate_with_chunking(transcript_segments)

    def _translate_with_chunking(
        self,
        transcript_segments: List[Dict]
    ) -> str:
        """
        Translate long transcripts in chunks with context continuity.
        """
        results = []
        self.context_summary = ""

        # Group segments into chunks
        chunks = self._create_chunks(transcript_segments)

        for i, chunk in enumerate(chunks):
            print(f"Translating chunk {i+1}/{len(chunks)}...")

            # Build context prompt if not first chunk
            if i > 0:
                context_prompt = f"""
上一段翻译的简要摘要（用于保持术语一致性）:
{self.context_summary}

"""
            else:
                context_prompt = ""

            # Translate this chunk
            chunk_result = self._translate_single_chunk(
                chunk["text"],
                context_prompt=context_prompt,
                start_time=chunk["start_time"]
            )
            results.append(chunk_result)

            # Update context summary for next chunk
            self.context_summary = self._generate_chunk_summary(chunk["text"])

        return "\n\n".join(results)

    def _create_chunks(
        self,
        transcript_segments: List[Dict]
    ) -> List[Dict]:
        """
        Create chunks from transcript segments.
        """
        chunks = []
        current_chunk_text = ""
        current_start_time = 0

        for seg in transcript_segments:
            seg_text = f"[{self._format_timestamp(seg['start'])}] {seg['text']}\n"

            # If adding this segment would exceed chunk size, start new chunk
            if len(current_chunk_text) + len(seg_text) > self.CHUNK_SIZE and current_chunk_text:
                chunks.append({
                    "text": current_chunk_text.strip(),
                    "start_time": current_start_time
                })
                # Keep overlap for context
                current_chunk_text = seg_text
                current_start_time = seg['start']
            else:
                current_chunk_text += seg_text
                if current_start_time == 0:
                    current_start_time = seg['start']

        # Add remaining content
        if current_chunk_text:
            chunks.append({
                "text": current_chunk_text.strip(),
                "start_time": current_start_time
            })

        return chunks

    def _translate_single_chunk(
        self,
        text: str,
        context_prompt: str = "",
        start_time: float = 0
    ) -> str:
        """
        Translate a single chunk of text.
        """
        prompt = f"""你是一个专业翻译助手。请将以下访谈/演讲内容翻译成中英文对照格式。

{context_prompt}要求：
1. 保留每个段落的时间戳 [MM:SS]
2. 格式：中文在上，英文在下
3. 保持原文的语气和风格
4. 如果原文是中文，翻译成英文；如果是英文，翻译成中文
5. 如果无法确定语言，同时提供两种语言的翻译
6. 保持与前文翻译的术语一致性

原文内容：
{text}

请直接输出翻译结果，不需要其他解释。"""

        return self.ai_client.chat(prompt)

    def _generate_chunk_summary(self, text: str) -> str:
        """
        Generate a brief summary of the chunk for context continuity.
        """
        prompt = f"""请用一句话简要概括以下内容的主要话题和关键术语（用于后续翻译保持一致性）:

{text[:1000]}

只输出概括内容，不要其他解释。"""

        try:
            return self.ai_client.chat(prompt, max_tokens=200)
        except:
            return ""

    def _format_timestamp(self, seconds: float) -> str:
        """Format seconds to MM:SS."""
        mins = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{mins:02d}:{secs:02d}"


def translate_transcript(
    transcript_segments: List[Dict],
    ai_client: AIClient
) -> str:
    """
    Convenience function to translate transcript.

    Returns:
        Bilingual transcript text
    """
    translator = Translator(ai_client)
    return translator.translate_transcript(transcript_segments)
