#!/usr/bin/env python3
"""Add a playlist URL (env SOURCE_URL) to config/sources.json."""
import hashlib, json, os, pathlib, sys, urllib.parse

PATH = pathlib.Path(__file__).resolve().parent.parent / "config" / "sources.json"

def add(sources, url):
    p = urllib.parse.urlsplit(url)
    if p.scheme not in ("http", "https") or not p.netloc or p.username or any(c.isspace() for c in url):
        raise ValueError("invalid URL")
    if any(s["url"] == url for s in sources):
        return False
    name = "user-" + hashlib.sha1(url.encode()).hexdigest()[:8]
    sources.append({"name": name, "url": url, "repo": url, "license": "غير معروف"})
    return True

if __name__ == "__main__":
    url = os.environ.get("SOURCE_URL", "").strip()
    if url:
        sources = json.loads(PATH.read_text(encoding="utf-8"))
        try:
            added = add(sources, url)
        except ValueError as e:
            sys.exit(str(e))
        if added:
            PATH.write_text(json.dumps(sources, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("added" if added else "already listed")
