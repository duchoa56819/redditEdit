import os
import math
import time
import subprocess
import sys

from moviepy import (
    VideoFileClip,
    ImageClip,
    AudioFileClip,
    CompositeVideoClip,
    CompositeAudioClip,
    concatenate_videoclips,
)
from utils import download_assets, get_random_video_slice

# ---------------------------------------------------------------------------
# TTS via subprocess CLI — avoids all asyncio/event-loop conflicts with FastAPI
# ---------------------------------------------------------------------------

def _clean_text(text: str) -> str:
    """Strip markdown and sanitize quotes for TTS."""
    return (text
            .replace("*", "").replace("_", "").replace("`", "")
            .replace('"', "'").strip())

def generate_tts(text: str, path: str, voice: str = "vi-VN-HoaiMyNeural", retries: int = 3):
    """
    Generate TTS audio by calling the edge-tts CLI as a subprocess.
    This completely avoids asyncio event-loop conflicts inside FastAPI threads.
    """
    clean = _clean_text(text)
    print(f"  Generating TTS: '{clean[:50]}...' → {os.path.basename(path)}")

    # Locate the edge-tts executable inside our venv
    venv_bin = os.path.join(".venv", "Scripts" if sys.platform == "win32" else "bin")
    edge_tts_exe = os.path.join(venv_bin, "edge-tts")
    if sys.platform == "win32":
        edge_tts_exe += ".exe"

    # Fallback: try the module entry-point directly via python -m edge_tts
    use_module = not os.path.exists(edge_tts_exe)

    for attempt in range(retries):
        try:
            if use_module:
                cmd = [sys.executable, "-m", "edge_tts",
                       "--voice", voice, "--text", clean, "--write-media", path]
            else:
                cmd = [edge_tts_exe,
                       "--voice", voice, "--text", clean, "--write-media", path]

            result = subprocess.run(
                cmd, capture_output=True, text=True,
                timeout=45, encoding="utf-8", errors="replace"
            )

            if result.returncode == 0 and os.path.exists(path) and os.path.getsize(path) > 0:
                print(f"    TTS OK ({os.path.getsize(path):,} bytes)")
                return
            else:
                err = result.stderr.strip() or result.stdout.strip() or "empty output"
                raise RuntimeError(f"edge-tts returned code {result.returncode}: {err}")

        except subprocess.TimeoutExpired:
            raise RuntimeError("edge-tts timed out after 45 seconds.")
        except Exception as exc:
            print(f"  TTS attempt {attempt + 1} failed: {exc}")
            if attempt == retries - 1:
                raise
            time.sleep(2 ** attempt)  # 1s, 2s, 4s backoff


# ---------------------------------------------------------------------------
# Background-video helper (handles clip shorter than needed duration)
# ---------------------------------------------------------------------------

def _get_background(duration: float, aspect: str = "9:16") -> VideoFileClip:
    """Return a background VideoFileClip of exactly `duration` seconds.
    Loops the source clip if it is shorter."""
    raw = get_random_video_slice(duration, output_aspect_ratio=aspect)
    # If clip is too short (shouldn't happen after get_random_video_slice, but be safe)
    if raw.duration < duration - 0.1:
        n = math.ceil(duration / raw.duration)
        print(f"  Background clip ({raw.duration:.1f}s) shorter than needed "
              f"({duration:.1f}s) — looping ×{n}")
        raw = concatenate_videoclips([raw] * n).subclipped(0, duration)
    return raw


# ---------------------------------------------------------------------------
# Main generation function
# ---------------------------------------------------------------------------

def generate_reddit_video(
    screenshot_results: list,
    output_filename: str = "final_output.mp4",
    voice: str = "vi-VN-HoaiMyNeural",
    aspect_ratio: str = "9:16",
    include_bg_music: bool = True,
    music_volume: float = 0.05,
    progress_callback=None,
) -> str:
    """
    Compose a Reddit Short video:
    1. Generate Edge-TTS audio for each card.
    2. Screenshot each card (already done — paths are in screenshot_results).
    3. Build background video (looped if necessary).
    4. Overlay cards + mix in Lofi music.
    5. Render final MP4.
    """
    def _cb(msg: str):
        if progress_callback:
            progress_callback(msg)
        print(f"[progress] {msg}")

    os.makedirs("output", exist_ok=True)
    temp_dir = os.path.abspath("output/temp")
    os.makedirs(temp_dir, exist_ok=True)

    # ── 1. Ensure background assets are present ──────────────────────────────
    _cb("Đang kiểm tra tài nguyên hệ thống (video nền & nhạc)...")
    download_assets(progress_callback)

    # ── 2. Generate TTS for every card ───────────────────────────────────────
    _cb("Đang tạo lồng tiếng Việt (Microsoft Edge TTS)...")
    total_duration = 0.0
    # NOTE: text truncation is now done upstream in server.py _truncate()
    # so item["text"] already matches exactly what's shown on the card screenshot.
    for idx, item in enumerate(screenshot_results):
        audio_name = f"tts_{item['type']}_{item.get('index', idx)}.mp3"
        audio_path = os.path.join(temp_dir, audio_name)
        generate_tts(item["text"], audio_path, voice)
        ac = AudioFileClip(audio_path)
        dur = ac.duration
        ac.close()
        item["audio_path"] = audio_path
        item["duration"] = dur
        total_duration += dur
    print(f"Total TTS duration: {total_duration:.2f}s")

    # ── 3. Background video (looped if shorter than total_duration) ───────────
    _cb(f"Đang chuẩn bị nền Minecraft ({total_duration:.1f}s)...")
    bg_clip = _get_background(total_duration, aspect_ratio)

    # ── 4. Build card overlays + per-card audio clips ─────────────────────────
    _cb("Đang ghép thẻ Reddit lên video nền...")
    card_overlays = []
    tts_clips = []
    t = 0.0

    # Video frame dimensions (after crop)
    vid_w, vid_h = bg_clip.size
    # Card should fill 92% of video width (4% padding each side)
    card_target_w = int(vid_w * 0.92)
    # Place card in upper-center: 5% from top so background shows below
    card_y_pos = int(vid_h * 0.05)

    for item in screenshot_results:
        dur = item["duration"]

        # Load card image and resize to fit video width
        raw_card = ImageClip(item["image_path"])
        orig_w, orig_h = raw_card.size
        if orig_w > card_target_w:
            scale = card_target_w / orig_w
            new_w = card_target_w
            new_h = int(orig_h * scale)
            try:
                raw_card = raw_card.resized((new_w, new_h))
            except Exception:
                raw_card = raw_card.resize((new_w, new_h))  # v1 fallback

        # Position: horizontally centered, vertically offset from top
        card_x = (vid_w - raw_card.size[0]) // 2
        img = (raw_card
               .with_duration(dur)
               .with_position((card_x, card_y_pos))
               .with_start(t))
        card_overlays.append(img)

        # Audio segment placed at same start time
        ac = AudioFileClip(item["audio_path"]).with_start(t)
        tts_clips.append(ac)
        t += dur

    # ── 5. Mix audio: voiceover + optional Lofi ───────────────────────────────
    audio_tracks = list(tts_clips)
    lofi_clip = None
    music_path = "music/lofi_music.mp3"
    if include_bg_music and os.path.exists(music_path) and os.path.getsize(music_path) > 100_000:
        try:
            lofi_raw = AudioFileClip(music_path)
            # Crop or loop to total duration
            if lofi_raw.duration >= total_duration:
                lofi_clip = lofi_raw.subclipped(0, total_duration)
            else:
                n = math.ceil(total_duration / lofi_raw.duration)
                from moviepy import concatenate_audioclips
                lofi_clip = concatenate_audioclips([lofi_raw] * n).subclipped(0, total_duration)
            lofi_clip = lofi_clip.with_volume_scaled(music_volume)
            audio_tracks.append(lofi_clip)
            print(f"  Lofi music added at {music_volume*100:.0f}% volume.")
        except Exception as exc:
            print(f"  Lofi music skipped: {exc}")

    final_audio = CompositeAudioClip(audio_tracks)

    # ── 6. Composite video ────────────────────────────────────────────────────
    final_video = CompositeVideoClip([bg_clip] + card_overlays)
    final_video = final_video.with_audio(final_audio)

    # ── 7. Render ─────────────────────────────────────────────────────────────
    output_path = os.path.abspath(os.path.join("output", output_filename))
    _cb("Đang render video hoàn chỉnh... (có thể mất 30-60 giây)")
    print(f"Writing to: {output_path}")
    final_video.write_videofile(
        output_path,
        fps=24,
        codec="libx264",
        audio_codec="aac",
        temp_audiofile=os.path.join(temp_dir, "temp_audio.m4a"),
        remove_temp=True,
        logger=None,       # suppress verbose progress bars in server logs
    )

    # ── 8. Clean up ───────────────────────────────────────────────────────────
    for clip in [final_video, bg_clip] + card_overlays + tts_clips:
        try:
            clip.close()
        except Exception:
            pass
    if lofi_clip:
        try:
            lofi_clip.close()
        except Exception:
            pass

    print("Video generation complete!")
    return output_path


if __name__ == "__main__":
    pass
