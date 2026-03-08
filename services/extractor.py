"""
Key Point Extractor Service
Uses AI to extract key points from transcripts.
Supports chunking for long transcripts to avoid timeout issues.
"""
from typing import Dict, List
from .ai_client import AIClient


class KeyPointExtractor:
    # Chunk size in characters
    CHUNK_SIZE = 4000

    def __init__(self, ai_client: AIClient):
        self.ai_client = ai_client
        self.accumulated_points = []

    def extract_key_points(
        self,
        transcript: str,
        num_points: int = 10
    ) -> str:
        """
        Extract key points from transcript.
        Uses chunking for long transcripts.

        Args:
            transcript: Full transcript text
            num_points: Number of key points to extract

        Returns:
            Markdown formatted key points
        """
        # Check if chunking is needed
        if len(transcript) <= self.CHUNK_SIZE:
            return self._extract_single_chunk(transcript, num_points)
        else:
            return self._extract_with_chunking(transcript, num_points)

    def _extract_with_chunking(
        self,
        transcript: str,
        num_points: int = 10
    ) -> str:
        """
        Extract key points from long transcripts in chunks.
        """
        # Split into chunks
        chunks = self._create_chunks(transcript)
        all_key_points = []

        for i, chunk in enumerate(chunks):
            print(f"Extracting key points from chunk {i+1}/{len(chunks)}...")

            # For each chunk, extract key points
            chunk_prompt = f"""你是一个专业的访谈/演讲内容分析师。请从以下内容片段中提取关键观点。

要求：
1. 按主题/话题分段
2. 每个关键观点用清晰的标题概括
3. 包含该观点在内容中的时间戳 [MM:SS]
4. 用中英文双语呈现

内容片段：
{chunk}

请以Markdown格式输出关键观点："""

            chunk_points = self.ai_client.chat(chunk_prompt, max_tokens=4000)
            all_key_points.append(chunk_points)

        # Combine all key points and summarize
        combined = "\n\n---\n\n".join(all_key_points)

        # Final synthesis prompt
        final_prompt = f"""请将以下从长视频不同片段中提取的关键观点进行整合、去重和归纳，输出最终的结构化关键观点：

{combined}

请以Markdown格式输出最终的 ## 关键观点，合并相似内容，保持中英双语。"""

        return self.ai_client.chat(final_prompt, max_tokens=6000)

    def _create_chunks(self, text: str) -> List[str]:
        """
        Create chunks from text.
        """
        chunks = []
        start = 0

        while start < len(text):
            end = start + self.CHUNK_SIZE
            # Try to break at paragraph boundary
            if end < len(text):
                paragraph_break = text.rfind('\n\n', start, end)
                if paragraph_break > start:
                    end = paragraph_break

            chunks.append(text[start:end])
            start = end

        return chunks

    def _extract_single_chunk(
        self,
        transcript: str,
        num_points: int = 10
    ) -> str:
        """
        Extract key points from a single chunk.
        """
        prompt = f"""你是一个专业的访谈/演讲内容分析师。请从以下内容中提取关键观点。

要求：
1. 按主题/话题分段
2. 每个关键观点用清晰的标题概括
3. 包含该观点在内容中的时间戳 [MM:SS]
4. 用中英文双语呈现
5. 总结核心论点和洞见

内容：
{transcript}

请以Markdown格式输出：
## 关键观点

### 观点 1: [主题标题]
- 时间戳: [MM:SS]
- 中文: [核心观点]
- English: [Core point]

(以此类推)"""

        return self.ai_client.chat(prompt, max_tokens=6000)

    def analyze_structure(self, transcript: str) -> Dict[str, any]:
        """
        Analyze the structure of the transcript.

        Returns:
            Dict with topics, speakers, and summary
        """
        # Use chunking for long transcripts
        if len(transcript) > self.CHUNK_SIZE:
            chunks = self._create_chunks(transcript)
            # Analyze first chunk for structure
            transcript = chunks[0] + "\n\n[... 内容过长，仅分析开头部分 ...]"

        prompt = f"""分析以下访谈/演讲内容的结构：

1. 主要话题/主题有哪些？
2. 发言者的数量和身份（如果能识别）
3. 内容概要（2-3句话）

内容：
{transcript}

请用JSON格式返回：
{{
  "topics": ["话题1", "话题2", ...],
  "speakers": ["发言者1", "发言者2", ...],
  "summary": "内容概要"
}}"""

        return self.ai_client.chat(prompt)

    def extract_metadata(self, transcript: str, video_title: str) -> dict:
        """
        Extract metadata: artist name and keywords/tags from transcript and title.

        Returns:
            Dict with 'artist' (str or None) and 'keywords' (list)
        """
        # Use a portion of transcript for analysis
        analysis_text = transcript[:5000] if len(transcript) > 5000 else transcript

        prompt = f"""你是一个专业的音乐访谈分析师。请根据以下访谈的标题和内容，提取元信息。

标题：{video_title}

内容（部分）：
{analysis_text}

请分析并返回以下信息（用JSON格式）：
{{
  "artist": "受访音乐人的名字（如果无法识别则返回null）",
  "keywords": ["关键词1", "关键词2", "关键词3", "关键词4", "关键词5"],
  "reason": "简短解释你的判断理由"
}}

要求：
1. artist：基于标题和内容判断受访者是谁，只返回名字
2. keywords：5个最能代表本期访谈主题的关键词/标签（如：Kpop、完美主义、自我否定、不安全感、成长经历等）
3. keywords 不能包含逗号

请直接返回JSON，不要有其他文字："""

        response = self.ai_client.chat(prompt, max_tokens=500)

        # Parse JSON response
        import json
        import re

        # Extract JSON from response
        json_match = re.search(r'\{.*\}', response, re.DOTALL)
        if json_match:
            try:
                data = json.loads(json_match.group())
                artist = data.get('artist')
                # Clean artist name
                if artist and artist.lower() != 'null' and artist != '无':
                    # Remove quotes if present
                    artist = artist.strip('"\'')
                else:
                    artist = None

                keywords = data.get('keywords', [])
                # Clean keywords - remove commas and quotes
                cleaned_keywords = []
                for k in keywords:
                    k = str(k).replace(',', '').replace('"', '').replace("'", "").strip()
                    if k and len(k) <= 50:
                        cleaned_keywords.append(k)

                return {
                    'artist': artist,
                    'keywords': cleaned_keywords[:10]
                }
            except json.JSONDecodeError:
                pass

        # Fallback: return empty
        return {
            'artist': None,
            'keywords': []
        }


def extract_key_points(
    transcript: str,
    ai_client: AIClient
) -> str:
    """
    Convenience function to extract key points.

    Returns:
        Markdown formatted key points
    """
    extractor = KeyPointExtractor(ai_client)
    return extractor.extract_key_points(transcript)


def extract_metadata(
    transcript: str,
    video_title: str,
    ai_client: AIClient
) -> dict:
    """
    Extract metadata from transcript and title:
    - Artist/interviewee name
    - Keywords/tags

    Returns:
        Dict with 'artist' and 'keywords'
    """
    extractor = KeyPointExtractor(ai_client)
    return extractor.extract_metadata(transcript, video_title)
