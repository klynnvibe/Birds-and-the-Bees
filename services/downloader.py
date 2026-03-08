"""
Video/Audio Downloader Service
Uses yt-dlp to download videos from YouTube, Bilibili, and other platforms.
"""
import os
import yt_dlp
from typing import Optional, Dict, Any

# Browser to use for cookies (chrome, firefox, safari, edge, brave, opera)
DEFAULT_BROWSER = "chrome"


class VideoDownloader:
    def __init__(self, output_dir: str = "./temp", browser: str = DEFAULT_BROWSER):
        self.output_dir = output_dir
        self.browser = browser
        os.makedirs(output_dir, exist_ok=True)
        self._cookiejar = None

    def _get_cookiejar(self):
        """Load cookies from browser."""
        if self._cookiejar is None:
            try:
                ydl = yt_dlp.YoutubeDL({'cookiesfrombrowser': (self.browser,)})
                self._cookiejar = ydl.cookiejar
                print(f"Loaded cookies from {self.browser}")
            except Exception as e:
                print(f"Failed to load cookies: {e}")
                self._cookiejar = None
        return self._cookiejar

    def get_video_info(self, url: str) -> Dict[str, Any]:
        """Extract video metadata without downloading."""
        cookiejar = self._get_cookiejar()

        ydl_opts = {
            'cookies': cookiejar,
            'quiet': True,
            'no_warnings': True,
            'extractor_args': {
                'youtube': {
                    'player_client': ['android'],
                },
            },
            'referer': 'https://www.youtube.com/',
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            # Extract upload date (format: YYYYMMDD)
            upload_date = info.get('upload_date', '')
            if upload_date and len(upload_date) == 8:
                upload_date = f"{upload_date[:4]}-{upload_date[4:6]}-{upload_date[6:]}"

            return {
                'title': info.get('title', 'Unknown'),
                'duration': info.get('duration', 0),
                'uploader': info.get('uploader', 'Unknown'),
                'url': url,
                'upload_date': upload_date,
            }

    def download_audio(self, url: str, filename: Optional[str] = None) -> str:
        """
        Download audio from video URL.
        Returns path to downloaded audio file.
        """
        if filename is None:
            video_id = self._extract_video_id(url)
            filename = f"{video_id}.mp3"

        output_path = os.path.join(self.output_dir, filename)

        if os.path.exists(output_path):
            return output_path

        cookiejar = self._get_cookiejar()

        ydl_opts = {
            'cookies': cookiejar,
            'format': 'bestaudio/best',
            'outtmpl': os.path.join(self.output_dir, '%(id)s.%(ext)s'),
            'ffmpeg_location': '/opt/homebrew/bin',
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '192',
            }],
            'quiet': True,
            'no_warnings': True,
            'extractor_retries': 3,
            'fragment_retries': 3,
            'socket_timeout': 60,
            'extractor_args': {
                'youtube': {
                    'player_client': ['android'],
                },
            },
            'referer': 'https://www.youtube.com/',
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            video_id = info.get('id')
            audio_path = os.path.join(self.output_dir, f"{video_id}.mp3")

        return audio_path

    def _extract_video_id(self, url: str) -> str:
        """Extract video ID from URL for naming."""
        if 'youtube.com' in url or 'youtu.be' in url:
            if 'v=' in url:
                return url.split('v=')[1].split('&')[0]
            elif 'youtu.be/' in url:
                return url.split('youtu.be/')[1].split('?')[0]
        elif 'bilibili.com' in url:
            if '/video/' in url:
                return url.split('/video/')[1].split('?')[0]
        return str(hash(url))[:10]


def download_audio(url: str, output_dir: str = "./temp") -> tuple[str, Dict[str, Any]]:
    """
    Convenience function to download audio and get video info.
    """
    downloader = VideoDownloader(output_dir)
    info = downloader.get_video_info(url)
    audio_path = downloader.download_audio(url)
    return audio_path, info
