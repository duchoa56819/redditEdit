import os
import random
import subprocess
import httpx

try:
    from moviepy.editor import VideoFileClip
except ImportError:
    from moviepy import VideoFileClip

# ---------------------------------------------------------------------------
# Direct CDN video sources (no YouTube dependency — always reliable)
# These are free, royalty-free Minecraft-style gameplay clips from Mixkit / Pexels
# ---------------------------------------------------------------------------
DIRECT_VIDEO_SOURCES = [
    # Mixkit - gaming footage (royalty free)
    "https://assets.mixkit.co/videos/4334/4334-720.mp4",
    "https://assets.mixkit.co/videos/4333/4333-720.mp4",
    "https://assets.mixkit.co/videos/3439/3439-720.mp4",
]

# Lofi background music (direct MP3 — royalty free)
LOFI_DIRECT_SOURCES = [
    "https://www.soundhelix.com/examples/mp3/SoundHelix-Song-1.mp3",
    "https://www.soundhelix.com/examples/mp3/SoundHelix-Song-2.mp3",
]

# Optional: YouTube URLs as last resort (may fail)
MINECRAFT_YT_URL = "https://www.youtube.com/watch?v=n_Dv4JMiwK8"
LOFI_YT_URL = "https://www.youtube.com/watch?v=5qap5aO4i9A"

MIN_VIDEO_SIZE = 500_000   # 500 KB — anything smaller is considered corrupt
MIN_AUDIO_SIZE = 100_000   # 100 KB

def _is_valid_file(path: str, min_size: int) -> bool:
    """Returns True if the file exists and is larger than min_size bytes."""
    return os.path.exists(path) and os.path.getsize(path) >= min_size


def _download_direct(url: str, dest: str, timeout: int = 60) -> bool:
    """Downloads a file via HTTP to dest. Returns True on success."""
    try:
        print(f"  Trying direct download: {url}")
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            with client.stream("GET", url) as response:
                if response.status_code != 200:
                    print(f"  HTTP {response.status_code} — skipping.")
                    return False
                with open(dest, "wb") as f:
                    for chunk in response.iter_bytes(chunk_size=65536):
                        f.write(chunk)
        if _is_valid_file(dest, 1000):
            print(f"  Downloaded OK ({os.path.getsize(dest):,} bytes)")
            return True
        print(f"  File too small after download — discarding.")
        os.remove(dest)
        return False
    except Exception as e:
        print(f"  Direct download error: {e}")
        if os.path.exists(dest):
            os.remove(dest)
        return False


def _download_ytdlp(yt_url: str, dest: str, extra_args: list = None) -> bool:
    """Downloads via yt-dlp. Returns True on success."""
    ytdlp = ".venv\\Scripts\\yt-dlp"
    if not os.path.exists(ytdlp):
        ytdlp = "yt-dlp"   # system PATH fallback
    cmd = [
        ytdlp,
        "-f", "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720][ext=mp4]/best",
        "--no-playlist",
        "--force-overwrites",
        "-o", dest,
        yt_url,
    ]
    if extra_args:
        cmd += extra_args
    try:
        print(f"  Trying yt-dlp: {yt_url}")
        subprocess.run(cmd, check=True, timeout=120)
        return _is_valid_file(dest, MIN_VIDEO_SIZE)
    except Exception as e:
        print(f"  yt-dlp failed: {e}")
        return False


def download_assets(progress_callback=None):
    """
    Downloads background video and music if not already cached as valid files.
    Tries multiple sources with fallbacks.
    """
    os.makedirs("backgrounds", exist_ok=True)
    os.makedirs("music", exist_ok=True)

    bg_path = "backgrounds/minecraft_gameplay.mp4"
    music_path = "music/lofi_music.mp3"

    # ---- Background video ------------------------------------------------
    if not _is_valid_file(bg_path, MIN_VIDEO_SIZE):
        if os.path.exists(bg_path):
            os.remove(bg_path)   # remove corrupt remnant

        if progress_callback:
            progress_callback("Đang tải video nền gameplay (lần đầu tiên, ~30s)...")

        print("Downloading background gameplay video...")
        success = False

        # 1. Try direct CDN sources first (fastest & most reliable)
        for url in DIRECT_VIDEO_SOURCES:
            if _download_direct(url, bg_path, timeout=90):
                success = True
                break

        # 2. Try yt-dlp on YouTube as last resort
        if not success:
            success = _download_ytdlp(MINECRAFT_YT_URL, bg_path,
                                       extra_args=["--download-sections", "*0-300"])

        if not success:
            raise RuntimeError(
                "Không thể tải video nền gameplay. "
                "Vui lòng kiểm tra kết nối internet và thử lại."
            )
        print(f"Background video ready: {os.path.getsize(bg_path):,} bytes")

    # ---- Background music ------------------------------------------------
    if not _is_valid_file(music_path, MIN_AUDIO_SIZE):
        if os.path.exists(music_path):
            os.remove(music_path)

        if progress_callback:
            progress_callback("Đang tải nhạc nền Lofi...")

        print("Downloading background music...")
        success = False

        for url in LOFI_DIRECT_SOURCES:
            if _download_direct(url, music_path, timeout=30):
                success = True
                break

        if not success:
            # yt-dlp audio extraction
            ytdlp = ".venv\\Scripts\\yt-dlp"
            if not os.path.exists(ytdlp):
                ytdlp = "yt-dlp"
            try:
                subprocess.run([
                    ytdlp, "-f", "bestaudio",
                    "-x", "--audio-format", "mp3",
                    "--download-sections", "*0-180",
                    "--force-overwrites",
                    "-o", music_path, LOFI_YT_URL
                ], check=True, timeout=90)
                success = _is_valid_file(music_path, MIN_AUDIO_SIZE)
            except Exception as e:
                print(f"yt-dlp audio failed: {e}")

        if not success:
            print("WARNING: Could not download background music. Video will use voiceover only.")

    if progress_callback:
        progress_callback("Tài nguyên hệ thống đã sẵn sàng!")


def get_random_video_slice(duration: float, output_aspect_ratio: str = "9:16") -> VideoFileClip:
    """
    Loads the cached background video, loops it if necessary to fill `duration`,
    picks a random start point, and crops to the target aspect ratio.
    Uses MoviePy v2 API (subclipped instead of subclip).
    """
    import math
    try:
        from moviepy import concatenate_videoclips as _concat
    except ImportError:
        from moviepy.editor import concatenate_videoclips as _concat

    bg_path = "backgrounds/minecraft_gameplay.mp4"
    if not _is_valid_file(bg_path, MIN_VIDEO_SIZE):
        raise FileNotFoundError(
            "Background video not found or invalid. Run download_assets() first."
        )

    clip = VideoFileClip(bg_path)
    video_duration = clip.duration

    # Loop the clip if it's shorter than what we need
    if video_duration < duration + 2.0:
        n = math.ceil((duration + 2.0) / video_duration)
        print(f"Background clip ({video_duration:.1f}s) too short, looping ×{n}")
        clip = _concat([clip] * n)
        video_duration = clip.duration

    # Safe random start — leave 2s buffer at end
    max_start = max(0.0, video_duration - duration - 1.0)
    start = random.uniform(0.0, max_start)
    end = start + duration

    print(f"Slicing background: {start:.2f}s → {end:.2f}s  (need {duration:.2f}s, have {video_duration:.2f}s)")

    # MoviePy v2 uses subclipped(); fall back to subclip() for v1
    try:
        sub = clip.subclipped(start, end)
    except AttributeError:
        sub = clip.subclip(start, end)

    # Vertical 9:16 center crop
    if output_aspect_ratio == "9:16":
        w, h = sub.size
        target_w = int(h * 9 / 16)
        if target_w % 2 != 0:
            target_w -= 1
        x1 = int((w - target_w) / 2)
        print(f"Center-cropping {w}×{h} → {target_w}×{h} (9:16 vertical)")
        # MoviePy v2 uses cropped(); v1 uses crop()
        try:
            sub = sub.cropped(x1=x1, y1=0, width=target_w, height=h)
        except AttributeError:
            sub = sub.crop(x1=x1, y1=0, width=target_w, height=h)

    return sub


if __name__ == "__main__":
    print("Testing asset download...")
    download_assets(progress_callback=print)
    print("Done.")
