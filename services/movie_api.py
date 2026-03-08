"""
Movie Data API Service
 and TMDB APIsIntegrates Douban to fetch movie information.
"""
import requests
from typing import Optional, Dict, Any, List
from bs4 import BeautifulSoup
import re
from config.settings import TMDB_API_KEY


class MovieAPI:
    """Movie data service supporting Douban and TMDB."""

    # 国家/地区英文到中文映射
    COUNTRY_MAPPING = {
        "United States of America": "美国",
        "United States": "美国",
        "USA": "美国",
        "US": "美国",
        "United Kingdom": "英国",
        "UK": "英国",
        "Great Britain": "英国",
        "China": "中国",
        "People's Republic of China": "中国",
        "Hong Kong": "香港",
        "Hong Kong SAR, China": "香港",
        "Japan": "日本",
        "South Korea": "韩国",
        "Korea": "韩国",
        "Republic of Korea": "韩国",
        "France": "法国",
        "Germany": "德国",
        "Italy": "意大利",
        "Spain": "西班牙",
        "Canada": "加拿大",
        "Australia": "澳大利亚",
        "India": "印度",
        "Thailand": "泰国",
        "Taiwan": "台湾",
        "Taiwan Province, China": "台湾",
        "Russia": "俄罗斯",
        "Russian Federation": "俄罗斯",
        "Brazil": "巴西",
        "Mexico": "墨西哥",
        "New Zealand": "新西兰",
        "Ireland": "爱尔兰",
        "Netherlands": "荷兰",
        "Sweden": "瑞典",
        "Norway": "挪威",
        "Denmark": "丹麦",
        "Finland": "芬兰",
        "Belgium": "比利时",
        "Switzerland": "瑞士",
        "Austria": "奥地利",
        "Poland": "波兰",
        "Hungary": "匈牙利",
        "Czech Republic": "捷克",
        "Czechia": "捷克",
        "Greece": "希腊",
        "Portugal": "葡萄牙",
        "Argentina": "阿根廷",
        "Chile": "智利",
        "Colombia": "哥伦比亚",
        "Singapore": "新加坡",
        "Malaysia": "马来西亚",
        "Philippines": "菲律宾",
        "Indonesia": "印尼",
        "Vietnam": "越南",
        "Turkey": "土耳其",
        "Israel": "以色列",
        "Egypt": "埃及",
        "South Africa": "南非",
        "Nigeria": "尼日利亚",
        "Iceland": "冰岛",
    }

    # 中文电影名到英文/标准名的映射
    CHINESE_ALIASES = {
        "阿凡达三": "Avatar: The Way of Water",
        "阿凡达2": "Avatar: The Way of Water",
        "阿凡达水之道": "Avatar: The Way of Water",
        "阿凡达": "Avatar",
        "复仇者联盟": "Avengers",
        "复仇者联盟4": "Avengers: Endgame",
        "复联4": "Avengers: Endgame",
        "蜘蛛侠": "Spider-Man",
        "蜘蛛侠：英雄无归": "Spider-Man: No Way Home",
        "流浪地球": "The Wandering Earth",
        "流浪地球2": "The Wandering Earth 2",
        "满江红": "Full River Red",
        "热辣滚烫": "YOLO",
        "第二十条": "Article 20",
        "飞驰人生2": "Pegasus 2",
        "熊出没": "Boonie Bears",
        "暗夜情报员": "The Night Agent",
        "暗夜情报员第三季": "The Night Agent",
        "暗夜情报员第二季": "The Night Agent",
    }

    # 季/部等后缀
    TITLE_SUFFIX_PATTERN = re.compile(r'(第[一二三四五六七八九十]+季|第\d+季|第一季|第二季|第三季|第四季|第五季|第六季|第七季|第八季|第九季|第十季|\s+(S\d+|Season\s*\d+))', re.IGNORECASE)

    def __init__(self, tmdb_api_key: str = TMDB_API_KEY):
        self.tmdb_api_key = tmdb_api_key
        self.douban_headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }

    def search_movie(self, title: str) -> Optional[Dict[str, Any]]:
        """
        Search for a movie by title.
        Uses Douban first, then falls back to TMDB.

        Args:
            title: Movie title to search

        Returns:
            Movie info dict or None if not found
        """
        # Check alias first
        search_title = self.CHINESE_ALIASES.get(title, title)

        # Try Douban first
        movie_info = self._search_douban(search_title)
        if movie_info:
            return movie_info

        # Fall back to TMDB (try TV first, then movie)
        if self.tmdb_api_key:
            # Try TV search first
            movie_info = self._search_tmdb_tv(search_title)
            if movie_info:
                return movie_info
            # Then try movie search
            movie_info = self._search_tmdb(search_title)
            if movie_info:
                return movie_info

        # Try original title if alias was used
        if search_title != title:
            # Try TV first
            movie_info = self._search_tmdb_tv(title)
            if movie_info:
                return movie_info
            movie_info = self._search_tmdb(title)
            if movie_info:
                return movie_info

        # Try cleaning up title (remove season info) and search again
        cleaned_title = self.TITLE_SUFFIX_PATTERN.sub('', title).strip()
        if cleaned_title != title:
            # Check if cleaned title has alias
            alias_title = self.CHINESE_ALIASES.get(cleaned_title, cleaned_title)

            if self.tmdb_api_key:
                movie_info = self._search_tmdb(alias_title)
                if movie_info:
                    return movie_info
                movie_info = self._search_tmdb_tv(alias_title)
                if movie_info:
                    return movie_info

        return None

    def _search_douban(self, title: str) -> Optional[Dict[str, Any]]:
        """
        Search movie using Douban web scraping.
        Scrapes Douban search results to get movie info.
        """
        try:
            # Search for movie/TV
            search_url = "https://movie.douban.com/subject_search"
            params = {
                "search_text": title,
                "cat": "1002"  # Movies
            }

            response = requests.get(search_url, params=params, headers=self.douban_headers, timeout=10)

            if response.status_code != 200:
                return None

            soup = BeautifulSoup(response.text, 'html.parser')

            # Find first result
            item = soup.select_one('div.item')
            if not item:
                # Try TV shows (电视剧)
                params["cat"] = "1004"
                response = requests.get(search_url, params=params, headers=self.douban_headers, timeout=10)
                if response.status_code == 200:
                    soup = BeautifulSoup(response.text, 'html.parser')
                    item = soup.select_one('div.item')

            if not item:
                return None

            # Get detail link
            link_elem = item.select_one('a.nbg')
            if not link_elem:
                return None

            detail_url = link_elem.get('href')
            if not detail_url:
                return None

            # Extract Douban ID from URL
            douban_id_match = re.search(r'/subject/(\d+)', detail_url)
            if not douban_id_match:
                return None

            douban_id = douban_id_match.group(1)

            # Get details from detail page
            return self._get_douban_details(douban_id)

        except Exception as e:
            print(f"Douban Search Error: {e}")
            return None

    def _get_douban_details(self, douban_id: str) -> Optional[Dict[str, Any]]:
        """
        Get detailed movie information from Douban.
        """
        try:
            detail_url = f"https://movie.douban.com/subject/{douban_id}/"
            response = requests.get(detail_url, headers=self.douban_headers, timeout=10)

            if response.status_code != 200:
                return None

            soup = BeautifulSoup(response.text, 'html.parser')

            # Get title
            title_elem = soup.select_one('h1 span')
            title = title_elem.get_text(strip=True) if title_elem else None

            # Get original title (English title)
            original_title = None
            for span in soup.select('h1 span'):
                if 'title' in span.get('class', []) and span.get_text(strip=True) != title:
                    original_title = span.get_text(strip=True).replace(' / ', '').strip()
                    break

            # Get year
            year = None
            year_elem = soup.select_one('#content h1 .year')
            if year_elem:
                year = year_elem.get_text(strip=True).strip('()')

            # Get poster
            poster_url = None
            poster_elem = soup.select_one('#mainpic img')
            if poster_elem:
                poster_url = poster_elem.get('src')

            # Get info
            info_elem = soup.select_one('#info')
            if not info_elem:
                return None

            info_text = info_elem.get_text('\n', strip=True)

            # Parse director
            director = self._extract_douban_field(info_text, '导演')

            # Parse cast (主演)
            cast = self._extract_douban_list(info_text, '主演')

            # Parse genre (类型)
            genres = self._extract_douban_list(info_text, '类型')

            # Parse country (制片国家/地区)
            countries = self._extract_douban_list(info_text, '制片国家/地区')

            # Parse release date (上映日期)
            release_date = self._extract_douban_field(info_text, '上映日期')

            # Parse runtime (片长)
            runtime_str = self._extract_douban_field(info_text, '片长')
            runtime = None
            if runtime_str:
                runtime_match = re.search(r'(\d+)', runtime_str)
                if runtime_match:
                    runtime = int(runtime_match.group(1))

            # Get Douban rating
            rating = None
            rating_elem = soup.select_one('#interest_sectl .rating_num')
            if rating_elem:
                rating_str = rating_elem.get_text(strip=True)
                try:
                    rating = float(rating_str)
                except:
                    pass

            return {
                "title": title or original_title,
                "original_title": original_title,
                "release_date": release_date[:10] if release_date else (year if year else None),
                "overview": None,
                "genres": genres[:3] if genres else [],
                "director": director[0] if director else None,
                "cast": cast[:5] if cast else [],
                "countries": countries if countries else [],
                "runtime": runtime,
                "rating": rating,
                "poster_path": poster_url,
                "imdb_id": None,
                "tmdb_id": None,
                "douban_id": douban_id,
                "source": "douban"
            }

        except Exception as e:
            print(f"Douban Details Error: {e}")
            return None

    def _extract_douban_field(self, info_text: str, field: str) -> Optional[str]:
        """Extract a single field from Douban info text."""
        pattern = f'{field}:*([^\n]+)'
        match = re.search(pattern, info_text)
        if match:
            return match.group(1).strip()
        return None

    def _extract_douban_list(self, info_text: str, field: str) -> List[str]:
        """Extract a list field from Douban info text."""
        values = []
        pattern = f'{field}:*([^\n]+)'
        match = re.search(pattern, info_text)
        if match:
            value_text = match.group(1).strip()
            # Split by / or ,
            values = [v.strip() for v in value_text.replace('/', ',').split(',') if v.strip()]
        return values

    def _convert_country_to_chinese(self, countries: List[str]) -> List[str]:
        """Convert English country names to Chinese."""
        result = []
        for country in countries:
            chinese_name = self.COUNTRY_MAPPING.get(country, country)
            result.append(chinese_name)
        return result

    def _search_tmdb(self, title: str) -> Optional[Dict[str, Any]]:
        """
        Search movie using TMDB API.

        Args:
            title: Movie title to search

        Returns:
            Movie info dict or None if not found
        """
        if not self.tmdb_api_key:
            return None

        try:
            # Search for movie
            search_url = "https://api.themoviedb.org/3/search/movie"
            params = {
                "api_key": self.tmdb_api_key,
                "query": title,
                "language": "zh-CN"
            }

            response = requests.get(search_url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()

            if not data.get("results"):
                # Try English search
                params["language"] = "en-US"
                response = requests.get(search_url, params=params, timeout=10)
                response.raise_for_status()
                data = response.json()

            if not data.get("results"):
                # Try TV shows
                return self._search_tmdb_tv(title)

            # Get first result
            movie_id = data["results"][0]["id"]
            return self._get_tmdb_details(movie_id)

        except Exception as e:
            print(f"TMDB API Error: {e}")
            return None

    def _search_tmdb_tv(self, title: str) -> Optional[Dict[str, Any]]:
        """Search TV show using TMDB API."""
        try:
            search_url = "https://api.themoviedb.org/3/search/tv"
            params = {
                "api_key": self.tmdb_api_key,
                "query": title,
                "language": "zh-CN"
            }

            response = requests.get(search_url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()

            if not data.get("results"):
                # Try English search
                params["language"] = "en-US"
                response = requests.get(search_url, params=params, timeout=10)
                response.raise_for_status()
                data = response.json()

            if not data.get("results"):
                return None

            # Get first result
            tv_id = data["results"][0]["id"]
            return self._get_tmdb_tv_details(tv_id)

        except Exception as e:
            print(f"TMDB TV Search Error: {e}")
            return None

    def _get_tmdb_tv_details(self, tv_id: int) -> Optional[Dict[str, Any]]:
        """Get detailed TV show information from TMDB."""
        try:
            details_url = f"https://api.themoviedb.org/3/tv/{tv_id}"
            params_zh = {"api_key": self.tmdb_api_key, "language": "zh-CN"}
            params_en = {"api_key": self.tmdb_api_key, "language": "en-US"}

            response = requests.get(details_url, params=params_zh, timeout=10)
            response.raise_for_status()
            details = response.json()

            # Get credits in English for names
            credits_url = f"https://api.themoviedb.org/3/tv/{tv_id}/credits"
            credits_response = requests.get(credits_url, params=params_en, timeout=10)
            credits_response.raise_for_status()
            credits_en = credits_response.json()

            # Also get Chinese credits for genres/countries
            credits_zh_response = requests.get(credits_url, params=params_zh, timeout=10)
            if credits_zh_response.status_code == 200:
                credits_zh = credits_zh_response.json()
            else:
                credits_zh = credits_en

            # Parse creator/director (English names)
            director = None
            for crew in credits_en.get("crew", []):
                if crew.get("job") == "Director":
                    director = crew.get("name")
                    break
            # If no director, use creator
            if not director and credits_en.get("created_by"):
                created_by = credits_en.get("created_by", [])
                if created_by:
                    director = created_by[0].get("name")
            # If still no director, use first Executive Producer
            if not director:
                for crew in credits_en.get("crew", []):
                    if crew.get("job") == "Executive Producer":
                        director = crew.get("name")
                        break

            # Parse cast (English names)
            cast = [actor.get("name") for actor in credits_en.get("cast", [])[:5]]

            # Parse genres (Chinese)
            genres = [genre.get("name") for genre in details.get("genres", [])]

            # Parse production countries (convert to Chinese)
            country_names = [country.get("name") for country in details.get("production_countries", [])]
            countries = self._convert_country_to_chinese(country_names)

            # Parse production companies/networks (English names)
            production_companies = []
            # For TV shows, check networks first (like Netflix)
            for network in details.get("networks", []):
                production_companies.append(network.get("name"))
            # Also check production companies
            for company in details.get("production_companies", []):
                if company.get("name") not in production_companies:
                    production_companies.append(company.get("name"))

            # Parse first air date
            release_date = details.get("first_air_date")

            # Get poster
            poster_path = details.get("poster_path")
            poster_url = f"https://image.tmdb.org/t/p/w500{poster_path}" if poster_path else None

            # Get overview
            overview = details.get("overview")

            return {
                "title": details.get("name") or details.get("original_name"),
                "original_title": details.get("original_name"),
                "release_date": release_date,
                "overview": overview,
                "genres": genres,
                "director": director,
                "cast": cast,
                "countries": countries,
                "runtime": (details.get("episode_run_time") or [None])[0],
                "rating": details.get("vote_average"),
                "poster_path": poster_url,
                "imdb_id": details.get("imdb_id"),
                "tmdb_id": tv_id,
                "production_companies": production_companies,
                "source": "tmdb"
            }

        except Exception as e:
            print(f"TMDB TV Details Error: {e}")
            return None

    def _get_tmdb_details(self, movie_id: int) -> Optional[Dict[str, Any]]:
        """
        Get detailed movie information from TMDB.

        Args:
            movie_id: TMDB movie ID

        Returns:
            Movie details dict
        """
        try:
            # Get movie details
            details_url = f"https://api.themoviedb.org/3/movie/{movie_id}"
            params_zh = {"api_key": self.tmdb_api_key, "language": "zh-CN"}
            params_en = {"api_key": self.tmdb_api_key, "language": "en-US"}

            response = requests.get(details_url, params=params_zh, timeout=10)
            response.raise_for_status()
            details = response.json()

            # Get credits in English for names
            credits_url = f"https://api.themoviedb.org/3/movie/{movie_id}/credits"
            credits_response = requests.get(credits_url, params=params_en, timeout=10)
            credits_response.raise_for_status()
            credits = credits_response.json()

            # Parse director (English name)
            director = None
            for crew in credits.get("crew", []):
                if crew.get("job") == "Director":
                    director = crew.get("name")
                    break

            # Parse cast (top 5 - English names)
            cast = [actor.get("name") for actor in credits.get("cast", [])[:5]]

            # Parse genres (Chinese)
            genres = [genre.get("name") for genre in details.get("genres", [])]

            # Parse production countries (convert to Chinese)
            country_names = [country.get("name") for country in details.get("production_countries", [])]
            countries = self._convert_country_to_chinese(country_names)

            # Parse production companies (English names)
            production_companies = [company.get("name") for company in details.get("production_companies", [])]

            # Build movie info dict
            poster_path = details.get("poster_path")
            poster_url = f"https://image.tmdb.org/t/p/w500{poster_path}" if poster_path else None

            # Get overview
            overview = details.get("overview")

            return {
                "title": details.get("title") or details.get("original_title"),
                "original_title": details.get("original_title"),
                "release_date": details.get("release_date"),
                "overview": overview,
                "genres": genres,
                "director": director,
                "cast": cast,
                "countries": countries,
                "runtime": details.get("runtime"),
                "rating": details.get("vote_average"),
                "poster_path": poster_url,
                "imdb_id": details.get("imdb_id"),
                "tmdb_id": movie_id,
                "production_companies": production_companies,
                "source": "tmdb"
            }

        except Exception as e:
            print(f"TMDB Details Error: {e}")
            return None

    def search_by_imdb(self, imdb_id: str) -> Optional[Dict[str, Any]]:
        """
        Search movie by IMDb ID.

        Args:
            imdb_id: IMDb ID (e.g., tt0499549)

        Returns:
            Movie info dict
        """
        if not self.tmdb_api_key:
            return None

        try:
            url = f"https://api.themoviedb.org/3/find/{imdb_id}"
            params = {
                "api_key": self.tmdb_api_key,
                "external_source": "imdb_id"
            }

            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()

            if not data.get("movie_results"):
                return None

            movie_id = data["movie_results"][0]["id"]
            return self._get_tmdb_details(movie_id)

        except Exception as e:
            print(f"TMDB IMDb Search Error: {e}")
            return None


def get_movie_info(title: str) -> Optional[Dict[str, Any]]:
    """
    Convenience function to search for a movie.

    Args:
        title: Movie title

    Returns:
        Movie info dict or None
    """
    api = MovieAPI()
    return api.search_movie(title)
