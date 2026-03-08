"""
FastAPI Backend
REST API for the Interview Research Tool.
"""
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, HttpUrl
from pathlib import Path
from typing import Optional, Dict, Any
from concurrent.futures import ThreadPoolExecutor
import uuid
import os
import traceback

# Thread pool for parallel AI processing
executor = ThreadPoolExecutor(max_workers=4)

# Get the project root directory
PROJECT_ROOT = Path(__file__).parent.parent

from services.downloader import VideoDownloader
from services.transcriber import Transcriber
from services.translator import Translator
from services.extractor import KeyPointExtractor, extract_metadata
from services.notion_client import NotionClient
from services.movie_parser import MovieParser
from services.movie_api import MovieAPI
from services.notion_movie_client import NotionMovieClient
from config.settings import NOTION_API_KEY, NOTION_DATABASE_ID, MOVIE_DATABASE_ID, TEMP_DIR, get_ai_client

app = FastAPI(title="Interview Research Tool API")

# Mount static files
app.mount("/static", StaticFiles(directory=str(PROJECT_ROOT / "ui")), name="static")

# In-memory task storage (use Redis for production)
tasks: Dict[str, Dict[str, Any]] = {}


class AnalyzeRequest(BaseModel):
    url: HttpUrl
    save_to_notion: bool = True


class AnalyzeResponse(BaseModel):
    task_id: str
    status: str
    message: str


class MovieAddRequest(BaseModel):
    text: str


class MovieAddResponse(BaseModel):
    success: bool
    notion_url: Optional[str] = None
    movie_info: Optional[Dict[str, Any]] = None
    message: str


@app.get("/")
async def root():
    return FileResponse(str(PROJECT_ROOT / "ui" / "index.html"))


@app.get("/manifest.json")
async def manifest():
    return FileResponse(str(PROJECT_ROOT / "ui" / "manifest.json"), media_type="application/json")


@app.get("/icons/{filename}")
async def icons(filename: str):
    from pathlib import Path
    icon_path = PROJECT_ROOT / "ui" / "icons" / filename
    if not icon_path.exists():
        return {"error": "Not found"}, 404
    # Determine content type
    if filename.endswith('.svg'):
        return FileResponse(str(icon_path), media_type="image/svg+xml")
    return FileResponse(str(icon_path))


@app.post("/analyze", response_model=AnalyzeResponse)
async def analyze_url(request: AnalyzeRequest, background_tasks: BackgroundTasks):
    """
    Analyze a video URL - download, transcribe, translate, extract key points.
    """
    task_id = str(uuid.uuid4())

    # Initialize task
    tasks[task_id] = {
        "status": "pending",
        "url": str(request.url),
        "progress": 0,
        "message": "Starting analysis..."
    }

    # Start background processing
    background_tasks.add_task(
        process_video,
        task_id,
        str(request.url),
        request.save_to_notion
    )

    return AnalyzeResponse(
        task_id=task_id,
        status="pending",
        message="Analysis started. Use /status/{task_id} to check progress."
    )


@app.get("/status/{task_id}")
async def get_status(task_id: str):
    """Get the status of an analysis task."""
    if task_id not in tasks:
        raise HTTPException(status_code=404, detail="Task not found")

    return tasks[task_id]


@app.get("/result/{task_id}")
async def get_result(task_id: str):
    """Get the final result of an analysis task."""
    if task_id not in tasks:
        raise HTTPException(status_code=404, detail="Task not found")

    task = tasks[task_id]
    if task["status"] != "completed":
        raise HTTPException(status_code=400, detail="Task not completed yet")

    return {
        "title": task.get("title"),
        "video_info": task.get("video_info"),
        "transcript": task.get("transcript"),
        "key_points": task.get("key_points"),
        "notion_url": task.get("notion_url"),
    }


async def process_video(task_id: str, url: str, save_to_notion: bool):
    """Background task to process video."""
    try:
        # Update status
        tasks[task_id]["status"] = "processing"
        tasks[task_id]["progress"] = 5
        tasks[task_id]["message"] = "Fetching video info..."

        # Step 1: Get video info
        downloader = VideoDownloader(TEMP_DIR)
        video_info = downloader.get_video_info(url)
        video_duration = video_info.get('duration', 0)

        tasks[task_id]["progress"] = 10
        tasks[task_id]["message"] = f"Downloading audio (video: {video_duration//60}min)..."

        # Step 2: Download audio
        audio_path = downloader.download_audio(url)

        tasks[task_id]["progress"] = 20
        tasks[task_id]["message"] = f"Transcribing audio with Whisper..."

        # Step 3: Transcribe
        try:
            transcriber = Transcriber()
            transcript_result = transcriber.transcribe(audio_path)
        except ImportError as e:
            tasks[task_id]["status"] = "failed"
            tasks[task_id]["message"] = f"Transcription not available: {str(e)}. Install openai-whisper for local development."
            return

        # Get AI client
        ai_client = get_ai_client()

        # Estimate remaining work based on transcript length
        transcript_length = len(transcript_result.get('text', ''))
        tasks[task_id]["progress"] = 30
        tasks[task_id]["message"] = f"Translating transcript ({transcript_length} chars)..."

        # Step 4: Translate
        translator = Translator(ai_client)
        bilingual_transcript = translator.translate_transcript(
            transcript_result["segments"]
        )

        # Update progress based on translation completion
        tasks[task_id]["progress"] = 50
        tasks[task_id]["message"] = "Analyzing content and extracting key points..."

        # Step 5 & 6: Extract key points and metadata in parallel
        extractor = KeyPointExtractor(ai_client)

        # Run both extractions in parallel using thread pool
        future_key_points = executor.submit(extractor.extract_key_points, bilingual_transcript)
        future_metadata = executor.submit(extract_metadata, bilingual_transcript, video_info["title"], ai_client)

        key_points = future_key_points.result()
        metadata = future_metadata.result()
        artist = metadata.get('artist')
        keywords = metadata.get('keywords', [])

        # Calculate estimated content blocks for Notion
        transcript_blocks = len(bilingual_transcript.split('\n\n'))
        key_points_blocks = len(key_points.split('\n'))

        tasks[task_id]["progress"] = 80
        tasks[task_id]["message"] = f"Saving to Notion ({transcript_blocks} transcript blocks + {key_points_blocks} key points)..."

        # Step 7: Save to Notion (if requested)
        notion_url = None
        if save_to_notion and NOTION_API_KEY:
            notion_client = NotionClient(NOTION_API_KEY, NOTION_DATABASE_ID)
            notion_url = notion_client.create_page(
                title=video_info["title"],
                video_info=video_info,
                transcript=bilingual_transcript,
                key_points=key_points,
                keywords=keywords,
                artist=artist
            )

        # Cleanup temp file
        if os.path.exists(audio_path):
            os.remove(audio_path)

        # Mark complete
        tasks[task_id]["status"] = "completed"
        tasks[task_id]["progress"] = 100
        tasks[task_id]["message"] = "Analysis complete!"
        tasks[task_id]["title"] = video_info["title"]
        tasks[task_id]["video_info"] = video_info
        tasks[task_id]["transcript"] = bilingual_transcript
        tasks[task_id]["key_points"] = key_points
        tasks[task_id]["notion_url"] = notion_url

    except Exception as e:
        tasks[task_id]["status"] = "failed"
        tasks[task_id]["message"] = f"Error: {str(e)}"
        print(f"Video processing error: {e}")
        print(traceback.format_exc())


@app.post("/api/movie/add", response_model=MovieAddResponse)
async def add_movie_record(request: MovieAddRequest):
    """
    Add a movie watch record from user text input.
    """
    try:
        # Step 1: Parse user input with AI
        parser = MovieParser()
        parsed_info = parser.parse(request.text)

        if not parsed_info.get("title"):
            return MovieAddResponse(
                success=False,
                message="无法识别电影名称，请输入更明确的观影信息"
            )

        # Step 2: Search movie info from API (optional - can work without it)
        movie_api = MovieAPI()
        movie_info = movie_api.search_movie(parsed_info["title"])

        # If movie info not found, use empty dict (will save basic info only)
        if not movie_info:
            movie_info = {}
            print(f"Movie not found in API: {parsed_info['title']}")

        # Step 3: Save to Notion
        if not MOVIE_DATABASE_ID:
            return MovieAddResponse(
                success=False,
                message="未配置观影数据库 ID，请在 .env 中设置 MOVIE_DATABASE_ID"
            )

        notion_client = NotionMovieClient(NOTION_API_KEY, MOVIE_DATABASE_ID)
        notion_url = notion_client.create_movie_page(parsed_info, movie_info)

        return MovieAddResponse(
            success=True,
            notion_url=notion_url,
            movie_info={
                "title": movie_info.get("title"),
                "rating": parsed_info.get("rating"),
                "genres": movie_info.get("genres"),
            },
            message="观影记录已保存到 Notion"
        )

    except Exception as e:
        # Log the full error for debugging
        print(f"Movie add error: {e}")
        print(traceback.format_exc())
        return MovieAddResponse(
            success=False,
            message=f"处理失败: {str(e)}"
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
