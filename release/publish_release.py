#!/usr/bin/env python3
"""Fast publish for the Mint 11 card site: one release asset + one tiny commit.

Usage (on CT's machine, after build.py has written pages/ and the tarball):

    GITHUB_TOKEN=... python3 release/publish_release.py dist/site.tar.gz

It makes three GitHub API calls on paulfrank069-rgb/mint11-cardsite-v7k2nq:
  1. POST   /repos/{repo}/releases                      create release "site-<UTC time>-<sha8>"
  2. POST   uploads.github.com/.../releases/{id}/assets upload site.tar.gz (binary, not committed)
  3. PUT    /repos/{repo}/contents/release/SITE_RELEASE.txt on era-filter-1127
Call 3's push triggers pages.yml, which downloads the asset, checks sha256 and size,
adds money/ and data/, and force-pushes the published branch. Then trigger sync.yml on
the host repo exactly as today.

The token needs contents:write on the source repo. It is read from GITHUB_TOKEN or
GH_TOKEN and never printed. Python standard library only.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPO = os.environ.get("SITE_REPO", "paulfrank069-rgb/mint11-cardsite-v7k2nq")
BRANCH = "era-filter-1127"  # never main
POINTER = "release/SITE_RELEASE.txt"
API = "https://api.github.com"


def _req(method, url, token, data=None, headers=None, timeout=120):
    h = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
         "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "site-publisher"}
    if data is not None and not callable(data):
        h["Content-Type"] = "application/json"
    h.update(headers or {})
    for attempt in range(4):
        body = data() if callable(data) else data
        r = urllib.request.Request(url, data=body, method=method, headers=h)
        try:
            with urllib.request.urlopen(r, timeout=timeout) as resp:
                raw = resp.read()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            if e.code == 404 and method == "GET":
                return None
            if e.code >= 500 and attempt < 3:
                time.sleep(2 ** attempt * 3)
                continue
            raise SystemExit(f"{method} {url.split('?')[0]} -> HTTP {e.code}: {e.read()[:300]!r}")
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt < 3:
                time.sleep(2 ** attempt * 3)
                continue
            raise SystemExit(f"{method} {url.split('?')[0]} failed: {e}")


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    tar = Path(sys.argv[1])
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        raise SystemExit("Set GITHUB_TOKEN (contents:write on the source repo).")
    size = tar.stat().st_size
    h = hashlib.sha256()
    with tar.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    sha = h.hexdigest()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    tag = f"site-{stamp}-{sha[:8]}"
    t0 = time.time()

    # 1. release (prerelease, never "latest"; points at era-filter-1127, never main)
    rel = _req("POST", f"{API}/repos/{REPO}/releases", token, json.dumps({
        "tag_name": tag, "target_commitish": BRANCH, "name": f"Site pack {sha[:8]} ({stamp} UTC)",
        "body": f"sha256={sha}\nbytes={size}\n", "draft": False, "prerelease": True, "make_latest": "false",
    }).encode())
    print(f"1/3 release {tag} created")

    # 2. asset upload (streamed from disk)
    up = rel["upload_url"].split("{")[0] + "?name=site.tar.gz"
    asset = _req("POST", up, token, data=lambda: tar.open("rb"),
                 headers={"Content-Type": "application/gzip", "Content-Length": str(size)}, timeout=1800)
    if asset.get("size") != size:
        raise SystemExit(f"Upload size mismatch: {asset.get('size')} != {size}")
    print(f"2/3 asset uploaded ({size:,} bytes, {time.time() - t0:.0f}s so far)")

    # 3. pointer commit on era-filter-1127 -> triggers pages.yml
    text = f"tag={tag}\nasset=site.tar.gz\nsha256={sha}\nbytes={size}\nbuilt_utc={stamp}\n"
    cur = _req("GET", f"{API}/repos/{REPO}/contents/{POINTER}?ref={BRANCH}", token)
    payload = {"message": f"Publish site from release {tag}", "branch": BRANCH,
               "content": base64.b64encode(text.encode()).decode()}
    if cur and cur.get("sha"):
        payload["sha"] = cur["sha"]
    res = _req("PUT", f"{API}/repos/{REPO}/contents/{POINTER}", token, json.dumps(payload).encode())
    print(f"3/3 pointer committed {res['commit']['sha']} ({time.time() - t0:.0f}s total)")
    print("pages.yml is now publishing; then trigger sync.yml on the host repo as usual.")


if __name__ == "__main__":
    main()
