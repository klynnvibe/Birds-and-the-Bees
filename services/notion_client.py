"""
Notion Client Service
Saves transcripts and key points to Notion.
"""
from notion_client import Client
from typing import Dict, Any, Optional, List
from datetime import datetime
from config.settings import NOTION_API_KEY, NOTION_DATABASE_ID

# Notion API limits
MAX_BLOCKS_PER_REQUEST = 100  # Notion API limit
MAX_CHARS_PER_BLOCK = 2000    # Notion paragraph limit


class NotionClient:
    def __init__(
        self,
        api_key: str = NOTION_API_KEY,
        database_id: str = NOTION_DATABASE_ID
    ):
        self.client = Client(auth=api_key)
        self.database_id = database_id

    def create_page(
        self,
        title: str,
        video_info: Dict[str, Any],
        transcript: str,
        key_points: str,
        keywords: Optional[List[str]] = None,
        artist: Optional[str] = None
    ) -> str:
        """
        Create a new Notion page with transcript and key points.
        Uses batch append to handle > 100 blocks.
        """
        # Extract video metadata
        video_url = video_info.get('url', '')
        video_date = video_info.get('upload_date', '')  # Format: YYYY-MM-DD
        if not video_date:
            video_date = datetime.now().strftime('%Y-%m-%d')

        # Build page properties - use actual database properties
        properties = {
            "Title": {"title": [{"text": {"content": title[:100]}}]},
            "Date": {"date": {"start": video_date}},
        }

        # Add URL if exists
        if video_url:
            properties["URL"] = {"url": video_url}

        # Use AI-extracted artist first, fall back to title extraction
        final_artist = artist if artist else self._extract_artist_from_title(title)
        if final_artist:
            properties["Artists"] = {"multi_select": [{"name": final_artist}]}

        # Add keywords as multi_select (remove ALL commas)
        if keywords:
            cleaned_keywords = []
            for k in keywords[:10]:
                # FIRST: Remove ALL commas completely
                k = k.replace(',', '')
                # Then do other cleanup
                k = k.strip()
                k = k.replace('"', '').replace("'", "")
                if k and len(k) <= 50 and len(k) >= 1:
                    cleaned_keywords.append({"name": k})
            if cleaned_keywords:
                properties["Keywords"] = {"multi_select": cleaned_keywords}

        # Create page first
        page = self.client.pages.create(
            parent={"database_id": self.database_id},
            properties=properties
        )
        page_id = page['id']

        # Add content in batches
        self._add_blocks_batch(page_id, [
            {
                "object": "block",
                "type": "heading_2",
                "heading_2": {
                    "rich_text": [{"text": {"content": "📝 转录 (Transcript)"}}]
                }
            }
        ])

        # Add transcript blocks (with 2000 char limit)
        transcript_text_blocks = self._split_text_into_blocks(transcript)
        for block in transcript_text_blocks:
            self._add_blocks_batch(page_id, [block])

        # Add key points
        self._add_blocks_batch(page_id, [
            {
                "object": "block",
                "type": "heading_2",
                "heading_2": {
                    "rich_text": [{"text": {"content": "🎯 关键观点 (Key Points)"}}]
                }
            }
        ])

        key_points_blocks = self._markdown_to_blocks(key_points)
        self._add_blocks_batch(page_id, key_points_blocks)

        return f"https://notion.so/{page_id.replace('-', '')}"

    def _add_blocks_batch(self, page_id: str, blocks: List[dict]):
        """Add blocks in batches of MAX_BLOCKS_PER_REQUEST."""
        # Split into batches
        for i in range(0, len(blocks), MAX_BLOCKS_PER_REQUEST):
            batch = blocks[i:i + MAX_BLOCKS_PER_REQUEST]
            self.client.blocks.children.append(block_id=page_id, children=batch)

    def _split_text_into_blocks(self, text: str, max_chars: int = MAX_CHARS_PER_BLOCK) -> List[dict]:
        """
        Split text into paragraph blocks, respecting 2000 char limit.
        Also handles Notion's 100 block limit per request.
        """
        blocks = []
        paragraphs = text.split('\n\n')  # Split by paragraphs

        for para in paragraphs:
            para = para.strip()
            if not para:
                continue

            # If paragraph is too long, split it further
            if len(para) > max_chars:
                # Split by sentences or lines
                sentences = para.replace('. ', '.|').replace('? ', '?|').replace('! ', '!|').split('|')
                current = ""
                for sent in sentences:
                    if len(current) + len(sent) + 1 > max_chars:
                        if current:
                            blocks.append(self._create_paragraph_block(current))
                        current = sent.strip()
                    else:
                        current = (current + " " + sent.strip()).strip()
                if current:
                    blocks.append(self._create_paragraph_block(current))
            else:
                blocks.append(self._create_paragraph_block(para))

        return blocks

    def _create_paragraph_block(self, text: str) -> dict:
        """Create a paragraph block."""
        return {
            "object": "block",
            "type": "paragraph",
            "paragraph": {
                "rich_text": [{"text": {"content": text}}]
            }
        }

    def _markdown_to_blocks(self, markdown: str) -> list:
        """Convert markdown text to Notion blocks."""
        blocks = []
        lines = markdown.split('\n')

        for line in lines:
            line = line.strip()
            if not line:
                continue

            # Heading detection
            if line.startswith('## '):
                blocks.append({
                    "object": "block",
                    "type": "heading_2",
                    "heading_2": {
                        "rich_text": [{"text": {"content": line[3:]}}]
                    }
                })
            elif line.startswith('### '):
                blocks.append({
                    "object": "block",
                    "type": "heading_3",
                    "heading_3": {
                        "rich_text": [{"text": {"content": line[4:]}}]
                    }
                })
            elif line.startswith('- '):
                blocks.append({
                    "object": "block",
                    "type": "bulleted_list_item",
                    "bulleted_list_item": {
                        "rich_text": [{"text": {"content": line[2:]}}]
                    }
                })
            else:
                blocks.append({
                    "object": "block",
                    "type": "paragraph",
                    "paragraph": {
                        "rich_text": [{"text": {"content": line}}]
                    }
                })

        return blocks

    def _extract_artist_from_title(self, title: str) -> str:
        """
        Extract artist/ interviewees from video title.
        Common patterns:
        - "Artist Name: Interview Title"
        - "Artist Name - Interview Title"
        - "Interview with Artist Name"
        """
        import re

        # Pattern 1: "Artist: Title" or "Artist - Title"
        match = re.match(r'^([^:|-]+)[:|-]', title)
        if match:
            return match.group(1).strip()

        # Pattern 2: "Interview with Artist" or "Interview: Artist"
        match = re.search(r'(?:Interview with|Interview[:\s]|对谈|专访|访谈)\s*([^:|\-]+)', title)
        if match:
            return match.group(1).strip()

        # If no pattern found, return None (user can manually fill)
        return None

    def _format_duration(self, seconds: int) -> str:
        """Format duration in seconds to human readable."""
        if seconds < 60:
            return f"{seconds}s"
        mins = seconds // 60
        secs = seconds % 60
        if mins < 60:
            return f"{mins}m {secs}s"
        hours = mins // 60
        mins = mins % 60
        return f"{hours}h {mins}m"


def save_to_notion(
    title: str,
    video_info: Dict[str, Any],
    transcript: str,
    key_points: str,
    keywords: Optional[List[str]] = None,
    artist: Optional[str] = None,
    api_key: str = NOTION_API_KEY,
    database_id: str = NOTION_DATABASE_ID
) -> str:
    """
    Convenience function to save content to Notion.
    """
    client = NotionClient(api_key, database_id)
    return client.create_page(title, video_info, transcript, key_points, keywords, artist)
