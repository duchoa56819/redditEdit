import os
import hashlib
from jinja2 import Template
from playwright.sync_api import sync_playwright

# List of 8 curated vibrant gradients for user avatars
AVATAR_GRADIENTS = [
    "linear-gradient(135deg, #FF6B6B 0%, #FF8E53 100%)",  # Warm Sunset
    "linear-gradient(135deg, #4FACFE 0%, #00F2FE 100%)",  # Bright Cyan
    "linear-gradient(135deg, #43E97B 0%, #38F9D7 100%)",  # Emerald Splash
    "linear-gradient(135deg, #FA709A 0%, #FEE140 100%)",  # Pink Lemonade
    "linear-gradient(135deg, #30CFD0 0%, #330867 100%)",  # Deep Purple-Teal
    "linear-gradient(135deg, #FF3CAC 0%, #784BA0 50%, #2B86C5 100%)", # Royal Glow
    "linear-gradient(135deg, #A18CD1 0%, #FBC2EB 100%)",  # Pastel Lilac
    "linear-gradient(135deg, #F857A6 0%, #FF5858 100%)"   # Coral Pink
]

def get_avatar_gradient(name: str) -> str:
    """Generates a consistent, unique gradient for any string using MD5 hashing."""
    hasher = hashlib.md5(name.encode("utf-8"))
    hash_val = int(hasher.hexdigest(), 16)
    idx = hash_val % len(AVATAR_GRADIENTS)
    return AVATAR_GRADIENTS[idx]

class RedditCardRenderer:
    def __init__(self, template_path: str = "templates/reddit_card.html"):
        self.template_path = template_path
        if not os.path.exists(self.template_path):
            raise FileNotFoundError(f"Template file not found: {self.template_path}")
            
        with open(self.template_path, "r", encoding="utf-8") as f:
            self.template_content = f.read()
            
        self.template = Template(self.template_content)

    def render_html(self, data: dict, is_comment: bool = False) -> str:
        """Renders the HTML string using the Jinja2 template with the provided data."""
        if is_comment:
            author = data.get("author", "u/user")
            context = {
                "is_comment": True,
                "author": author,
                "avatar_bg": get_avatar_gradient(author),
                "body": data.get("vietnamese_body", data.get("original_body", "")),
                "score": data.get("score", "1")
            }
        else:
            subreddit = data.get("subreddit", "r/Reddit")
            author = data.get("author", "u/user")
            context = {
                "is_comment": False,
                "subreddit": subreddit,
                "author": author,
                "avatar_bg": get_avatar_gradient(subreddit),
                "title": data.get("vietnamese", {}).get("title", data.get("original", {}).get("title", "")),
                "body": data.get("vietnamese", {}).get("selftext", data.get("original", {}).get("selftext", "")),
                "score": data.get("score", "1")
            }
        return self.template.render(**context)

    def generate_screenshots(self, reddit_data: dict, output_dir: str = "output/temp",
                              card_width: int = 520) -> list:
        """
        Takes a fully populated scraped Reddit data dictionary and generates
        individual PNG screenshots of the Post card and selected Comment cards.
        card_width: viewport width in CSS pixels. Use 520 for 9:16 vertical,
                    800 for 16:9 horizontal. The card HTML uses width:100% so
                    it will fill the viewport naturally.
        Returns a list of dictionaries with image file paths.
        """
        os.makedirs(output_dir, exist_ok=True)
        results = []

        print("Initializing Playwright browser context...")
        with sync_playwright() as p:
            # Launch headless Chromium
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                viewport={"width": card_width, "height": 2400},
                device_scale_factor=2  # High-DPI for sharp, premium elements
            )
            page = context.new_page()

            # 1. Render and screenshot the main POST CARD
            print("Rendering Post Card HTML...")
            post_html = self.render_html(reddit_data, is_comment=False)
            
            # Use 'set_content' to load raw HTML string directly
            page.set_content(post_html)
            # Wait for Google Fonts to be fully loaded so typography renders correctly
            page.evaluate("document.fonts.ready")
            
            post_image_path = os.path.abspath(os.path.join(output_dir, "post_card.png"))
            card_element = page.locator("#card-container")
            
            print(f"Saving Post Card screenshot to {post_image_path}...")
            card_element.screenshot(
                path=post_image_path,
                omit_background=True  # Dynamic transparent background overlay!
            )
            
            results.append({
                "type": "post",
                "image_path": post_image_path,
                # We also return the text that will be read by TTS
                "text": reddit_data["vietnamese"]["title"] + ("\n" + reddit_data["vietnamese"]["selftext"] if reddit_data["vietnamese"]["selftext"] else "")
            })

            # 2. Render and screenshot each COMMENT CARD
            for idx, comment in enumerate(reddit_data.get("comments", [])):
                print(f"Rendering Comment Card {idx+1}...")
                comment_html = self.render_html(comment, is_comment=True)
                
                page.set_content(comment_html)
                page.evaluate("document.fonts.ready")
                
                comment_image_path = os.path.abspath(os.path.join(output_dir, f"comment_card_{idx+1}.png"))
                card_element = page.locator("#card-container")
                
                print(f"Saving Comment Card {idx+1} screenshot to {comment_image_path}...")
                card_element.screenshot(
                    path=comment_image_path,
                    omit_background=True
                )
                
                results.append({
                    "type": "comment",
                    "index": idx + 1,
                    "image_path": comment_image_path,
                    "text": comment["vietnamese_body"]
                })

            browser.close()
            
        print("Playwright screenshotting process completed!")
        return results

# Simple manual test block
if __name__ == "__main__":
    # Test data
    sample_data = {
        "subreddit": "r/AskReddit",
        "author": "u/AestheticCreator",
        "score": "12.5k",
        "original": {
            "title": "What's the best life advice you ever received?",
            "selftext": "For me, it was to learn how to say no."
        },
        "vietnamese": {
            "title": "Lời khuyên cuộc sống tốt nhất bạn từng nhận được là gì?",
            "selftext": "Đối với tôi, đó là học cách nói không."
        },
        "comments": [
            {
                "author": "u/Wiseman99",
                "score": "4.2k",
                "original_body": "Don't take advice from people who aren't where you want to be.",
                "vietnamese_body": "Đừng nhận lời khuyên từ những người không ở vị trí mà bạn muốn hướng tới."
            }
        ]
    }
    
    try:
        renderer = RedditCardRenderer()
        imgs = renderer.generate_screenshots(sample_data)
        print("Renderer works perfectly!")
        for img in imgs:
            print(f"Generated: {img['type']} -> {img['image_path']}")
    except Exception as e:
        print(f"Renderer test failed: {e}")
