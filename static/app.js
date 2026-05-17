document.addEventListener("DOMContentLoaded", () => {
    // DOM Elements
    const redditUrlInput = document.getElementById("reddit-url");
    const scrapeBtn = document.getElementById("scrape-btn");
    const scrapeBtnText = scrapeBtn.querySelector(".btn-text");
    const scrapeBtnLoader = scrapeBtn.querySelector(".button-loader");
    const maxCommentsSelect = document.getElementById("max-comments");
    
    const editorSection = document.getElementById("editor-section");
    const editorSubreddit = document.getElementById("editor-subreddit");
    const editorAuthor = document.getElementById("editor-author");
    const editorScore = document.getElementById("editor-score");
    const editPostTitle = document.getElementById("edit-post-title");
    const editPostBody = document.getElementById("edit-post-body");
    const postBodyGroup = document.getElementById("post-body-group");
    const commentsContainer = document.getElementById("comments-container");
    
    const voiceSelect = document.getElementById("voice-select");
    const musicEnable = document.getElementById("music-enable");
    const musicVolume = document.getElementById("music-volume");
    const volumeValue = document.getElementById("volume-value");
    const volumeSliderGroup = document.getElementById("volume-slider-group");
    
    const generateBtn = document.getElementById("generate-btn");
    const progressModal = document.getElementById("progress-modal");
    const progressTitle = document.getElementById("progress-status-title");
    const progressDesc = document.getElementById("progress-status-desc");
    
    const resultSection = document.getElementById("result-section");
    const videoPlayer = document.getElementById("final-video-player");
    const previewContainer = document.getElementById("preview-container-aspect");
    const downloadLink = document.getElementById("download-link");
    const restartBtn = document.getElementById("restart-btn");

    // Helper: show inline error banner (replaces all alert() calls)
    function showError(msg) {
        clearInterval(progressPollInterval);
        progressModal.classList.add("hidden");
        generateBtn.disabled = false;
        let banner = document.getElementById("error-banner");
        if (!banner) {
            banner = document.createElement("div");
            banner.id = "error-banner";
            banner.style.cssText = `
                background: rgba(239,68,68,0.12); border: 1px solid rgba(239,68,68,0.4);
                border-radius: 14px; padding: 18px 24px; margin-top: 24px;
                color: #fca5a5; font-size: 14px; line-height: 1.6;
                display: flex; gap: 12px; align-items: flex-start;
            `;
            // Insert after editor section
            const ref = document.getElementById("editor-section");
            ref.insertAdjacentElement("afterend", banner);
        }
        banner.innerHTML = `
            <svg style="width:20px;height:20px;fill:#f87171;flex-shrink:0;margin-top:2px" viewBox="0 0 24 24">
                <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm1 15h-2v-2h2v2zm0-4h-2V7h2v6z"/>
            </svg>
            <div><strong style="color:#ef4444">Lỗi xử lý video</strong><br>${msg}<br>
            <small style="color:#9ca3af;margin-top:6px;display:block">Hãy thử bấm "Bắt đầu dựng" lại — lỗi TTS thường tự hết sau 1-2 lần thử lại.</small></div>
        `;
        banner.scrollIntoView({ behavior: "smooth", block: "center" });
        // Auto-reset server state so next attempt works
        fetch("/api/reset", { method: "POST" }).catch(() => {});
    }

    // Scraped Data State
    let currentScrapedData = null;
    let progressPollInterval = null;

    // 1. Manage Music Volume Slider display
    musicVolume.addEventListener("input", (e) => {
        volumeValue.textContent = `${e.target.value}%`;
    });

    musicEnable.addEventListener("change", (e) => {
        if (e.target.checked) {
            volumeSliderGroup.style.opacity = "1";
            musicVolume.disabled = false;
        } else {
            volumeSliderGroup.style.opacity = "0.4";
            musicVolume.disabled = true;
        }
    });

    // 2. Reddit URL Scraping Action
    scrapeBtn.addEventListener("click", async () => {
        const url = redditUrlInput.value.trim();
        if (!url || !url.includes("reddit.com")) {
            alert("Vui lòng nhập đường liên kết (URL) bài đăng Reddit hợp lệ.");
            return;
        }

        // Toggle loading UI
        scrapeBtn.disabled = true;
        scrapeBtnText.textContent = "Đang quét...";
        scrapeBtnLoader.classList.remove("hidden");
        
        // Reset old states
        editorSection.classList.add("hidden");
        resultSection.classList.add("hidden");

        try {
            const maxComments = parseInt(maxCommentsSelect.value);
            const response = await fetch("/api/scrape", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ url: url, max_comments: maxComments })
            });

            if (!response.ok) {
                const errData = await response.json();
                throw new Error(errData.detail || "Không thể quét dữ liệu bài đăng.");
            }

            const data = await response.json();
            currentScrapedData = data;
            
            // Populate Editor Form
            editorSubreddit.textContent = data.subreddit;
            editorAuthor.textContent = data.author;
            editorScore.textContent = `${data.score} votes`;
            
            editPostTitle.value = data.vietnamese.title;
            
            // Manage post body selftext if present
            if (data.vietnamese.selftext && data.vietnamese.selftext.trim() !== "") {
                editPostBody.value = data.vietnamese.selftext;
                postBodyGroup.classList.remove("hidden");
            } else {
                editPostBody.value = "";
                postBodyGroup.classList.add("hidden");
            }
            
            // Render comments list dynamically
            renderCommentsEditor(data.comments);
            
            // Show editor cards & smooth scroll
            editorSection.classList.remove("hidden");
            editorSection.scrollIntoView({ behavior: "smooth", block: "start" });
            
        } catch (error) {
            alert(`Lỗi: ${error.message}`);
        } finally {
            // Restore scrape button state
            scrapeBtn.disabled = false;
            scrapeBtnText.textContent = "Quét Dữ Liệu";
            scrapeBtnLoader.classList.add("hidden");
        }
    });

    // Renders the comments edit cards
    function renderCommentsEditor(comments) {
        commentsContainer.innerHTML = "";
        
        if (comments.length === 0) {
            commentsContainer.innerHTML = `
                <div class="glass-panel" style="padding: 20px; text-align: center; color: var(--text-secondary);">
                    Bài viết không có bình luận hợp lệ nào được tải về.
                </div>
            `;
            return;
        }

        comments.forEach((comment, idx) => {
            const commentCard = document.createElement("div");
            commentCard.className = "editor-card glass-panel";
            commentCard.innerHTML = `
                <div class="card-glow-border"></div>
                <div class="editor-card-header">
                    <div class="editor-meta">
                        <span class="subreddit-tag" style="color: var(--primary-color);">Comment #${idx + 1}</span>
                        <span class="bullet">•</span>
                        <span class="author-tag">${comment.author}</span>
                        <span class="bullet">•</span>
                        <span class="score-tag" style="color: var(--text-secondary);">${comment.score} votes</span>
                    </div>
                    <div class="card-badge orange-badge">BÌNH LUẬN</div>
                </div>
                <div class="editor-card-body">
                    <div class="form-group">
                        <label for="comment-text-${idx}">Nội dung bản dịch bình luận:</label>
                        <textarea id="comment-text-${idx}" rows="3" class="premium-textarea comment-input-field">${comment.vietnamese_body}</textarea>
                    </div>
                    <div style="font-size: 12px; color: var(--text-secondary); font-style: italic; margin-top: 4px; padding-left: 4px; line-height: 1.4;">
                        Bản gốc (EN): ${comment.original_body}
                    </div>
                </div>
            `;
            commentsContainer.appendChild(commentCard);
        });
    }

    // 3. Trigger Video Generation
    generateBtn.addEventListener("click", async () => {
        if (!currentScrapedData) return;

        // Collect all edited textareas
        const titleText = editPostTitle.value.trim();
        const bodyText = editPostBody.value.trim();
        const commentsList = [];
        
        const commentTextareas = commentsContainer.querySelectorAll(".comment-input-field");
        commentTextareas.forEach((textarea, idx) => {
            const origComment = currentScrapedData.comments[idx];
            commentsList.push({
                author: origComment.author,
                score: origComment.score,
                vietnamese_body: textarea.value.trim(),
                original_body: origComment.original_body
            });
        });

        // Studio settings values
        const selectedVoice = voiceSelect.value;
        const selectedRatio = document.querySelector("input[name='aspect-ratio']:checked").value;
        const enableMusic = musicEnable.checked;
        const volumeFactor = parseInt(musicVolume.value) / 100;

        // Assembly payload
        const generatePayload = {
            subreddit: currentScrapedData.subreddit,
            author: currentScrapedData.author,
            score: currentScrapedData.score,
            vietnamese: {
                title: titleText,
                selftext: bodyText
            },
            comments: commentsList,
            voice: selectedVoice,
            aspect_ratio: selectedRatio,
            include_bg_music: enableMusic,
            music_volume: volumeFactor
        };

        // Clear any old error banner
        const oldBanner = document.getElementById("error-banner");
        if (oldBanner) oldBanner.remove();

        // Open progress holographic loading dialog
        progressTitle.textContent = "Đang kết nối tới máy chủ...";
        if (progressDesc) progressDesc.textContent = "Vui lòng không đóng cửa sổ này.";
        progressModal.classList.remove("hidden");
        resultSection.classList.add("hidden");
        generateBtn.disabled = true;

        try {
            const response = await fetch("/api/generate", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(generatePayload)
            });

            if (!response.ok) {
                const errData = await response.json();
                throw new Error(errData.detail || "Không thể khởi động tiến trình dựng video.");
            }

            // Start polling progress from backend worker thread
            startPollingProgress(selectedRatio);

        } catch (error) {
            showError(error.message);
        }
    });

    // 4. Polling Progress from FastAPI server
    function startPollingProgress(aspectRatio) {
        if (progressPollInterval) clearInterval(progressPollInterval);

        progressPollInterval = setInterval(async () => {
            try {
                const response = await fetch("/api/progress");
                const state = await response.json();

                if (state.status === "processing") {
                    // Update holographic modal title
                    progressTitle.textContent = state.message;
                } 
                else if (state.status === "completed") {
                    // Success! Hide modal & display player
                    clearInterval(progressPollInterval);
                    progressModal.classList.add("hidden");
                    generateBtn.disabled = false;
                    
                    // Adjust preview aspect ratio container styling
                    if (aspectRatio === "16:9") {
                        previewContainer.classList.add("horizontal-mode");
                    } else {
                        previewContainer.classList.remove("horizontal-mode");
                    }
                    
                    // Assign video source
                    videoPlayer.querySelector("source").src = state.video_name;
                    videoPlayer.load(); // Refresh video source in HTML5
                    
                    downloadLink.href = state.video_name;
                    
                    // Reveal results & smooth scroll
                    resultSection.classList.remove("hidden");
                    resultSection.scrollIntoView({ behavior: "smooth", block: "start" });
                } 
                else if (state.status === "failed") {
                    showError(state.error || "Lỗi không xác định. Vui lòng thử lại.");
                }
            } catch (err) {
                console.error("Progress poll connection error:", err);
            }
        }, 1500); // Poll once every 1.5 seconds
    }

    // 5. Restart Studio Action
    restartBtn.addEventListener("click", async () => {
        // Reset Server State
        try {
            await fetch("/api/reset", { method: "POST" });
        } catch (e) {
            console.error("Failed to reset server state:", e);
        }

        // Reset UI Elements
        resultSection.classList.add("hidden");
        editorSection.classList.add("hidden");
        redditUrlInput.value = "";
        currentScrapedData = null;
        
        window.scrollTo({ top: 0, behavior: "smooth" });
    });
});
