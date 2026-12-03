#!/usr/bin/env python3
"""
fb_reader.py - Extract Facebook post text, images, and video frames for Ming AI.
Supports optional Netscape cookies at /app/workspace/.media/fb_cookies.txt.
"""
import hashlib
import html
import http.cookiejar
import json
import os
import re
import subprocess
import sys
import urllib.request

YTDLP = "/app/workspace/.media/yt-dlp"
MEDIA_DIR = "/app/workspace/.media"
COOKIES_FILE = "/app/workspace/.media/fb_cookies.txt"

def build_opener():
    if os.path.exists(COOKIES_FILE):
        cj = http.cookiejar.MozillaCookieJar(COOKIES_FILE)
        try:
            cj.load(ignore_discard=True, ignore_expires=True)
            return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
        except Exception:
            pass
    return urllib.request.build_opener()

def fetch_og_meta(url):
    opener = build_opener()
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept-Language": "vi-VN,vi;q=0.9,en;q=0.8",
    })
    with opener.open(req, timeout=15) as resp:
        raw = resp.read().decode("utf-8", errors="replace")

    def get_meta(prop):
        m = re.search(rf'<meta[^>]+(?:property|name)=["\']{re.escape(prop)}["\'][^>]+content=["\']([^"\']*)["\']', raw, re.I)
        if not m:
            m = re.search(rf'<meta[^>]+content=["\']([^"\']*)["\'][^>]+(?:property|name)=["\']{re.escape(prop)}["\']', raw, re.I)
        return html.unescape(m.group(1)).strip() if m else ""

    return {
        "title": get_meta("og:title"),
        "description": get_meta("og:description"),
        "image": get_meta("og:image"),
        "url": get_meta("og:url") or url,
    }

def download_file(url, out_path):
    opener = build_opener()
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with opener.open(req, timeout=20) as r, open(out_path, "wb") as f:
        f.write(r.read())

def main():
    if len(sys.argv) < 2:
        print(json.dumps({"status": "error", "error": "Missing Facebook URL"}))
        sys.exit(1)

    url = sys.argv[1].strip()
    h = hashlib.md5(url.encode()).hexdigest()[:10]
    result = {"status": "ok", "url": url, "title": "", "description": "", "images": [], "frames": []}

    cookie_args = ["--cookies", COOKIES_FILE] if os.path.exists(COOKIES_FILE) else []

    # 1. Try yt-dlp for video/reel/post metadata
    try:
        proc = subprocess.run(
            [YTDLP, *cookie_args, "--dump-json", "--no-playlist", "--no-warnings", url],
            capture_output=True, text=True, timeout=30
        )
        if proc.returncode == 0 and proc.stdout.strip():
            info = json.loads(proc.stdout.strip().splitlines()[0])
            result["title"] = info.get("title") or ""
            result["description"] = info.get("description") or ""
            result["uploader"] = info.get("uploader") or ""
            result["duration"] = info.get("duration")
            thumb = info.get("thumbnail")
            if thumb:
                img_path = f"{MEDIA_DIR}/fb_{h}_thumb.jpg"
                try:
                    download_file(thumb, img_path)
                    result["images"].append(img_path)
                except Exception:
                    pass
            vid_path = f"/tmp/fb_{h}.mp4"
            dl = subprocess.run(
                [YTDLP, *cookie_args, "-f", "worst[ext=mp4]/worst", "--max-filesize", "40M", "-o", vid_path, "--no-playlist", url],
                capture_output=True, text=True, timeout=45
            )
            if dl.returncode == 0 and os.path.exists(vid_path):
                subprocess.run(
                    ["ffmpeg", "-y", "-i", vid_path, "-vf", "fps=1/5,scale=640:-1", "-vframes", "3", f"{MEDIA_DIR}/fb_{h}_frame_%d.jpg"],
                    capture_output=True, timeout=20
                )
                for i in range(1, 4):
                    fp = f"{MEDIA_DIR}/fb_{h}_frame_{i}.jpg"
                    if os.path.exists(fp):
                        result["frames"].append(fp)
                try:
                    os.remove(vid_path)
                except Exception:
                    pass
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return
    except Exception:
        pass

    # 2. Fallback to OpenGraph meta
    try:
        og = fetch_og_meta(url)
        result["title"] = og["title"]
        result["description"] = og["description"]
        if og["image"]:
            img_path = f"{MEDIA_DIR}/fb_{h}_og.jpg"
            try:
                download_file(og["image"], img_path)
                result["images"].append(img_path)
            except Exception:
                pass
        if not result["title"] and not result["description"] and not result["images"]:
            print(json.dumps({"status": "blocked", "url": url, "reason": "Bài viết/video Facebook đang ở chế độ riêng tư hoặc thiếu fb_cookies.txt."}, ensure_ascii=False, indent=2))
        else:
            print(json.dumps(result, ensure_ascii=False, indent=2))
    except Exception as e:
        print(json.dumps({"status": "blocked", "url": url, "reason": f"Không thể truy cập link Facebook ({e})."}, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
