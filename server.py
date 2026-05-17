import os
import threading
from fastapi import FastAPI, BackgroundTasks, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import List, Optional

# Import custom modules
from reddit_scraper import fetch_reddit_post
from reddit_renderer import RedditCardRenderer
from video_generator import generate_reddit_video

app = FastAPI(title="Reddit Video Generator API")

# Global progress state dictionary to track background rendering
PROGRESS_STATE = {
    "status": "idle",       # idle, processing, completed, failed
    "message": "",
    "video_name": "",
    "error": ""
}

# Lock for multi-threaded access to progress state
progress_lock = threading.Lock()

class ScrapeRequest(BaseModel):
    url: str
    max_comments: int = 5

class TextPayload(BaseModel):
    title: str
    selftext: Optional[str] = ""

class CommentPayload(BaseModel):
    author: str
    score: str
    vietnamese_body: str
    original_body: Optional[str] = ""

class GenerateRequest(BaseModel):
    subreddit: str
    author: str
    score: str
    vietnamese: TextPayload
    comments: List[CommentPayload]
    voice: str = "vi-VN-HoaiMyNeural"
    aspect_ratio: str = "9:16"
    include_bg_music: bool = True
    music_volume: float = 0.05

def update_progress(status: str, message: str, video_name: str = "", error: str = ""):
    """Safely updates the global progress dictionary."""
    with progress_lock:
        PROGRESS_STATE["status"] = status
        PROGRESS_STATE["message"] = message
        PROGRESS_STATE["video_name"] = video_name
        PROGRESS_STATE["error"] = error

def _truncate(text: str, max_chars: int) -> str:
    """Trim text at a word boundary so card display and TTS are always in sync."""
    if not text or len(text) <= max_chars:
        return text
    return text[:max_chars].rsplit(" ", 1)[0].rstrip(".,;:") + "..."

def background_video_generation_task(data: GenerateRequest):
    """Heavy lift background thread function that compiles screenshots and composites video."""
    try:
        update_progress("processing", "Đang phân tích nội dung bài viết...")

        # --- Truncate texts BEFORE rendering so card screenshot == TTS text ---
        # ~300 chars ≈ 20-25s reading time per card (good Shorts pacing)
        vi_title   = _truncate(data.vietnamese.title,   300)
        vi_selftext = _truncate(data.vietnamese.selftext or "", 300)

        # Prepare structured dict for renderer
        reddit_payload = {
            "subreddit": data.subreddit,
            "author": data.author,
            "score": data.score,
            "original": {"title": "", "selftext": ""},
            "vietnamese": {
                "title": vi_title,
                "selftext": vi_selftext,
            },
            "comments": []
        }

        for c in data.comments:
            reddit_payload["comments"].append({
                "author": c.author,
                "score": c.score,
                "vietnamese_body": _truncate(c.vietnamese_body, 400),
                "original_body":   c.original_body,
            })

        # 1. Generate screenshots (uses the already-truncated text)
        # Card viewport width: 520 for 9:16 vertical Shorts, 800 for 16:9 horizontal
        card_width = 520 if data.aspect_ratio == "9:16" else 800
        update_progress("processing", "Đang khởi tạo trình duyệt Playwright và chụp ảnh các thẻ Reddit...")
        renderer = RedditCardRenderer()
        screenshot_results = renderer.generate_screenshots(reddit_payload, card_width=card_width)

        # 2. Compile video
        video_name = f"reddit_shorts_{os.urandom(4).hex()}.mp4"

        def local_progress_callback(msg):
            update_progress("processing", msg)

        generate_reddit_video(
            screenshot_results=screenshot_results,
            output_filename=video_name,
            voice=data.voice,
            aspect_ratio=data.aspect_ratio,
            include_bg_music=data.include_bg_music,
            music_volume=data.music_volume,
            progress_callback=local_progress_callback
        )

        # Complete
        update_progress("completed", "Video đã được tạo thành công!", video_name=video_url_for_name(video_name))

    except Exception as e:
        print(f"Background rendering task failed: {e}")
        update_progress("failed", "Có lỗi xảy ra trong quá trình xử lý.", error=str(e))

def video_url_for_name(name: str) -> str:
    """Helper to convert video name to direct static endpoint URL."""
    return f"/output/{name}"

# API Routes

@app.post("/api/scrape")
async def scrape_reddit(payload: ScrapeRequest):
    """Scrapes and translates a Reddit URL, returning raw post and top comments."""
    if not payload.url or "reddit.com" not in payload.url:
        raise HTTPException(status_code=400, detail="Vui lòng cung cấp liên kết Reddit hợp lệ.")
    
    try:
        data = fetch_reddit_post(payload.url, max_comments=payload.max_comments)
        return data
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Không thể cào dữ liệu từ Reddit: {str(e)}")

@app.post("/api/generate")
async def generate_video(payload: GenerateRequest, background_tasks: BackgroundTasks):
    """Triggers the video generation process on a background worker thread."""
    with progress_lock:
        if PROGRESS_STATE["status"] == "processing":
            raise HTTPException(
                status_code=429, 
                detail="Hiện đang có một video khác đang được xử lý. Vui lòng đợi trong giây lát!"
            )
            
    # Reset progress and start background task
    update_progress("processing", "Đang khởi động hệ thống ghép video...")
    background_tasks.add_task(background_video_generation_task, payload)
    
    return {"status": "accepted", "message": "Quá trình tạo video đã được khởi động."}

@app.get("/api/progress")
async def get_progress():
    """Poll endpoint that returns the current video generation progress."""
    with progress_lock:
        return PROGRESS_STATE

@app.post("/api/reset")
async def reset_state():
    """Resets the compiler back to idle state."""
    update_progress("idle", "")
    return {"status": "reset"}

# Serve frontend web interface

# Ensure static and output folders exist
os.makedirs("static", exist_ok=True)
os.makedirs("output", exist_ok=True)

# Mount generated videos output directory
app.mount("/output", StaticFiles(directory="output"), name="output")

# Root path returns our main web app page
@app.get("/")
async def read_root():
    return FileResponse("static/index.html")

# Mount general static assets (app.js, style.css, etc.)
app.mount("/static", StaticFiles(directory="static"), name="static")

if __name__ == "__main__":
    import uvicorn
    # Start the server on port 8000
    uvicorn.run("server:app", host="127.0.0.1", port=8000, reload=True)
