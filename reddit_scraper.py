import re
import httpx
from deep_translator import GoogleTranslator

# Custom Headers to avoid Reddit's API blocks
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

def format_score(score: int) -> str:
    """Formats raw scores like 15400 into 15.4k."""
    if score >= 1000000:
        return f"{score / 1000000:.1f}m".replace(".0m", "m")
    elif score >= 1000:
        return f"{score / 1000:.1f}k".replace(".0k", "k")
    return str(score)

def clean_reddit_url(url: str) -> str:
    """Cleans up a Reddit URL and appends .json to it."""
    # Strip query parameters
    url = url.split("?")[0]
    # Ensure it ends with /
    if not url.endswith("/"):
        url += "/"
    # Append .json if not present
    if not url.endswith(".json/"):
        if url.endswith(".json"):
            url += "/"
        else:
            url += ".json"
    else:
        url = url[:-1]  # Remove trailing slash after .json
    
    # If the URL doesn't have .json, force replace
    if ".json" not in url:
        url = url.rstrip("/") + ".json"
        
    return url

def translate_text(text: str, target_lang: str = "vi") -> str:
    """Translates text using deep-translator (Google Translate)."""
    if not text or text.strip() == "":
        return ""
    try:
        # Split text if it's too long (Google Translate limits)
        translator = GoogleTranslator(source="auto", target=target_lang)
        # If text is small enough, translate in one go
        if len(text) < 4500:
            return translator.translate(text)
        
        # Split by paragraph
        paragraphs = text.split("\n")
        translated_paragraphs = []
        for p in paragraphs:
            if p.strip():
                translated_paragraphs.append(translator.translate(p))
            else:
                translated_paragraphs.append("")
        return "\n".join(translated_paragraphs)
    except Exception as e:
        print(f"Translation error: {e}")
        return text  # Return original if translation fails

def fetch_reddit_post(url: str, max_comments: int = 5) -> dict:
    """
    Scrapes a Reddit URL by adding .json, parses the post and comments,
    and returns a structured dict with both original and Vietnamese text.
    """
    json_url = clean_reddit_url(url)
    print(f"Fetching JSON from: {json_url}")
    
    with httpx.Client(headers=HEADERS, follow_redirects=True, timeout=15.0) as client:
        response = client.get(json_url)
        if response.status_code != 200:
            raise Exception(f"Failed to fetch Reddit post. Status code: {response.status_code}")
        
        data = response.json()
        
        # Reddit post JSON structure is a list of two items: [post_data, comments_data]
        if not isinstance(data, list) or len(data) < 2:
            raise Exception("Invalid Reddit JSON format received.")
            
        post_listing = data[0]
        comments_listing = data[1]
        
        # Parse post data
        post_node = post_listing["data"]["children"][0]["data"]
        subreddit = post_node.get("subreddit_name_prefixed", "r/Reddit")
        author = "u/" + post_node.get("author", "anonymous")
        score = format_score(post_node.get("score", 0))
        title = post_node.get("title", "")
        selftext = post_node.get("selftext", "")
        
        # Translate post to Vietnamese
        print("Translating post title and content...")
        vi_title = translate_text(title)
        vi_selftext = translate_text(selftext)
        
        # Parse comments
        raw_comments = comments_listing["data"]["children"]
        comments = []
        
        for child in raw_comments:
            if len(comments) >= max_comments:
                break
                
            if child["kind"] != "t1":  # t1 is comment
                continue
                
            c_data = child["data"]
            c_author = "u/" + c_data.get("author", "[deleted]")
            c_body = c_data.get("body", "")
            c_score = format_score(c_data.get("score", 0))
            
            # Filter out deleted comments
            if c_author == "u/[deleted]" or c_body == "[deleted]" or c_body == "[removed]" or not c_body.strip():
                continue
                
            print(f"Translating comment by {c_author}...")
            vi_body = translate_text(c_body)
            
            comments.append({
                "id": c_data.get("id", ""),
                "author": c_author,
                "score": c_score,
                "original_body": c_body,
                "vietnamese_body": vi_body
            })
            
        result = {
            "subreddit": subreddit,
            "author": author,
            "score": score,
            "original": {
                "title": title,
                "selftext": selftext
            },
            "vietnamese": {
                "title": vi_title,
                "selftext": vi_selftext
            },
            "comments": comments
        }
        
        return result

# Simple manual test block
if __name__ == "__main__":
    test_url = "https://www.reddit.com/r/AskReddit/comments/18w9lsl/what_are_some_unwritten_rules_of_society/"
    try:
        res = fetch_reddit_post(test_url, max_comments=2)
        print("Scrape Successful!")
        print(f"Subreddit: {res['subreddit']}")
        print(f"Title (EN): {res['original']['title']}")
        print(f"Title (VI): {res['vietnamese']['title']}")
        print(f"Comments count: {len(res['comments'])}")
    except Exception as e:
        print(f"Test scrape failed: {e}")
