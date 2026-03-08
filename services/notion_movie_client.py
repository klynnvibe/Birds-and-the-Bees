"""
Notion Movie Client Service
Saves movie watch records to Notion database.
"""
from notion_client import Client
from typing import Dict, Any, Optional, List
from datetime import datetime
from config.settings import NOTION_API_KEY, MOVIE_DATABASE_ID


# Star rating mapping
STAR_RATINGS = {
    1: "⭐️",
    2: "⭐️⭐️",
    3: "⭐️⭐️⭐️",
    4: "⭐️⭐️⭐️⭐️",
    5: "⭐️⭐️⭐️⭐️⭐️"
}


class NotionMovieClient:
    """Notion client for movie watch records."""

    def __init__(
        self,
        api_key: str = NOTION_API_KEY,
        database_id: str = MOVIE_DATABASE_ID
    ):
        self.client = Client(auth=api_key)
        self.database_id = database_id

    def create_movie_page(
        self,
        parsed_info: Dict[str, Any],
        movie_info: Dict[str, Any]
    ) -> str:
        """Create a new movie record in Notion."""
        properties = self._build_properties(parsed_info, movie_info)

        # Get poster URL for cover
        poster_url = movie_info.get("poster_path")

        # Build cover object if poster exists
        cover = None
        if poster_url:
            cover = {"type": "external", "external": {"url": poster_url}}

        # Create page with cover
        page = self.client.pages.create(
            parent={"database_id": self.database_id},
            properties=properties,
            cover=cover
        )
        page_id = page['id']

        # Add review as page content
        review = parsed_info.get("review", "")
        if review:
            self._add_review_content(page_id, review)

        return f"https://notion.so/{page['id'].replace('-', '')}"

    def _add_review_content(self, page_id: str, review: str):
        """Add review as page content."""
        self.client.blocks.children.append(
            block_id=page_id,
            children=[
                {
                    "object": "block",
                    "type": "heading_2",
                    "heading_2": {
                        "rich_text": [{"text": {"content": "观后感"}}]
                    }
                },
                {
                    "object": "block",
                    "type": "paragraph",
                    "paragraph": {
                        "rich_text": [{"text": {"content": review}}]
                    }
                }
            ]
        )

    def _build_properties(
        self,
        parsed_info: Dict[str, Any],
        movie_info: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Build Notion properties from parsed and movie info."""
        properties = {}

        # 片名 (Name - Title) - 格式: 中文 / English
        chinese_title = parsed_info.get("title") or movie_info.get("title", "")
        english_title = movie_info.get("original_title")

        if chinese_title and english_title and chinese_title != english_title:
            full_title = f"{chinese_title} / {english_title}"
        elif english_title:
            full_title = english_title
        else:
            full_title = chinese_title

        properties["片名"] = {"title": [{"text": {"content": full_title}}]}

        # 类型 (Type - Select)
        media_type = parsed_info.get("media_type", "电影")
        type_map = {"电影": "电影", "剧集": "剧集", "综艺": "综艺"}
        properties["类型"] = {"select": {"name": type_map.get(media_type, "电影")}}

        # 标签 (Tags - Multi-select)
        genres = movie_info.get("genres", [])
        if genres:
            properties["标签"] = {"multi_select": [{"name": g} for g in genres]}

        # 上映日 (Release Date - Date)
        release_date = movie_info.get("release_date")
        if release_date:
            properties["上映日"] = {"date": {"start": release_date}}

        # 观看日 (Watch Date - Date)
        watch_date = parsed_info.get("watch_date")
        if watch_date:
            properties["观看日"] = {"date": {"start": watch_date}}

        # 喜欢 (Rating - Select)
        rating = parsed_info.get("rating", 3)
        star_rating = STAR_RATINGS.get(rating, "⭐️⭐️⭐️")
        properties["喜欢"] = {"select": {"name": star_rating}}

        # 地区 (Country - Multi-select)
        countries = movie_info.get("countries", [])
        if countries:
            properties["地区"] = {"multi_select": [{"name": c} for c in countries]}

        # 导演 (Director - Multi-select)
        director = movie_info.get("director")
        if director:
            properties["导演"] = {"multi_select": [{"name": director}]}

        # 主演 (Cast - Multi-select)
        cast = movie_info.get("cast", [])
        if cast:
            properties["主演"] = {"multi_select": [{"name": c} for c in cast[:10]]}

        # 制作/发行 (Studio - Multi-select)
        production_companies = movie_info.get("production_companies", [])
        if production_companies:
            properties["制作/发行"] = {"multi_select": [{"name": c} for c in production_companies[:5]]}

        # 简介 (Overview - Text)
        overview = movie_info.get("overview")
        if overview:
            properties["简介"] = {"rich_text": [{"text": {"content": overview[:2000]}}]}

        # 链接 (Link - URL)
        links = []
        if movie_info.get("imdb_id"):
            links.append(f"https://www.imdb.com/title/{movie_info.get('imdb_id')}")
        if movie_info.get("tmdb_id"):
            if movie_info.get("source") == "tmdb":
                links.append(f"https://www.themoviedb.org/tv/{movie_info.get('tmdb_id')}")
            else:
                links.append(f"https://www.themoviedb.org/movie/{movie_info.get('tmdb_id')}")
        if movie_info.get("douban_id"):
            links.append(f"https://movie.douban.com/subject/{movie_info.get('douban_id')}/")
        if links:
            properties["链接"] = {"url": links[0]}

        # 记录时间 (Record Time - Date)
        properties["记录时间"] = {"date": {"start": datetime.now().strftime("%Y-%m-%d")}}

        return properties


def save_movie_record(
    parsed_info: Dict[str, Any],
    movie_info: Dict[str, Any],
    api_key: str = NOTION_API_KEY,
    database_id: str = MOVIE_DATABASE_ID
) -> str:
    """Save movie record to Notion."""
    client = NotionMovieClient(api_key, database_id)
    return client.create_movie_page(parsed_info, movie_info)
