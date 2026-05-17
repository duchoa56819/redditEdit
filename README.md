# 🎬 Reddit Video Studio

Tự động chuyển bài đăng Reddit thành video Shorts lồng tiếng Việt với nền Minecraft và nhạc Lofi.

## ✨ Tính năng

- 🔍 **Cào dữ liệu Reddit** tự động — không cần API key
- 🌐 **Dịch tiếng Việt** tự động + cho phép chỉnh sửa trước khi dựng
- 🗣️ **Lồng tiếng** bằng Microsoft Edge TTS Neural (giọng Hoài My / Nam Minh)
- 🎮 **Nền Minecraft** ngẫu nhiên, tự động cắt dọc 9:16 hoặc ngang 16:9
- 🎵 **Nhạc nền Lofi** trộn tự động, chỉnh âm lượng linh hoạt
- 🖥️ **Web UI** hiện đại, dark mode, glassmorphism

## 🚀 Cài đặt

### Yêu cầu
- Python 3.10+
- Git

### Các bước

```bash
# 1. Clone repo
git clone https://github.com/duchoa56819/redditEdit
cd redditEdit

# 2. Tạo virtual environment
python -m venv .venv

# 3. Cài đặt thư viện
.venv\Scripts\pip install -r requirements.txt   # Windows
# hoặc
.venv/bin/pip install -r requirements.txt        # Mac/Linux

# 4. Cài trình duyệt Playwright (để chụp thẻ Reddit)
.venv\Scripts\python -m playwright install chromium
```

## ▶️ Chạy ứng dụng

```bash
# Windows: nhấp đúp vào run.bat
# Hoặc chạy thủ công:
.venv\Scripts\python server.py
```

Mở trình duyệt tại: **http://127.0.0.1:8000**

## 📖 Hướng dẫn sử dụng

1. **Dán link Reddit** vào ô tìm kiếm (bất kỳ bài đăng nào)
2. **Chọn số bình luận** muốn đưa vào video (1–5)
3. Bấm **"Quét Dữ Liệu"** — hệ thống tự dịch sang tiếng Việt
4. **Kiểm tra / sửa** bản dịch nếu cần
5. Chọn **giọng đọc**, **khung hình** (9:16 Shorts hoặc 16:9 YouTube), **âm lượng nhạc**
6. Bấm **"Bắt đầu dựng và xuất Video"** — chờ ~60 giây
7. **Xem trước** và **tải video** về máy

> ℹ️ Lần đầu chạy sẽ tải video nền (~5MB) — từ lần 2 trở đi nhanh hơn vì đã cache.

## 🛠️ Công nghệ

| Thành phần | Thư viện |
|---|---|
| Web server | FastAPI + Uvicorn |
| Dịch thuật | deep-translator (Google Translate) |
| Chụp thẻ Reddit | Playwright (headless Chromium) |
| Lồng tiếng | Microsoft Edge TTS (`edge-tts`) |
| Dựng video | MoviePy 2.x + FFmpeg |
| Tải assets | yt-dlp + httpx |
| Template | Jinja2 |

## 📁 Cấu trúc

```
redditEdit/
├── server.py              # FastAPI server
├── reddit_scraper.py      # Cào & dịch Reddit
├── reddit_renderer.py     # Chụp thẻ Reddit (Playwright)
├── video_generator.py     # Dựng video (MoviePy)
├── utils.py               # Tải assets, cắt video nền
├── templates/
│   └── reddit_card.html   # Template thẻ Reddit đẹp
├── static/
│   ├── index.html         # Web UI
│   ├── style.css          # Dark glassmorphic styles
│   └── app.js             # Frontend logic
├── requirements.txt
└── run.bat                # Launcher Windows
```

## 📝 Lưu ý

- Video nền và nhạc sẽ được tải vào thư mục `backgrounds/` và `music/` (không được commit lên git)
- Video output lưu tại `output/` (không được commit lên git)
- Hỗ trợ link từ tất cả subreddit công khai

## 📄 License

MIT License
