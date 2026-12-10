"""Public image hosting on the repo's own "media" branch (update 19).

Instagram and Threads need a public URL for every card. Until update 19 each card was uploaded to
the Facebook Page as a hidden photo to get one, hundreds of uploads a day, which tripped
Facebook's "We limit how often you can post" spam limit for the Page.

Now the cards go to a `media` branch of this (public) repo and are served from
raw.githubusercontent.com. The branch is a single commit, force-pushed each time, holding only the
last few hours of cards, so the repo doesn't grow.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import config

BRANCH = "media"
REPO_DIR = Path(__file__).resolve().parent.parent


def _git(*args: str, cwd: Path) -> str:
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=90)
    if r.returncode:
        raise RuntimeError(f"git {args[0]} failed: {(r.stderr or r.stdout).strip()[:200]}")
    return r.stdout.strip()


def available() -> bool:
    return (getattr(config, "MEDIA_HOST", "facebook") == "github"
            and bool(os.environ.get("GITHUB_REPOSITORY")) and (REPO_DIR / ".git").exists())


def base_url() -> str:
    return f"https://raw.githubusercontent.com/{os.environ['GITHUB_REPOSITORY']}/{BRANCH}/"


def publish(files: dict[str, bytes], keep_hours: float | None = None) -> str:
    """Adds files (name -> bytes) to the media branch, drops ones older than keep_hours, pushes.
    Returns the base URL. Raises on any git problem (caller falls back to Facebook hosting)."""
    keep = (keep_hours or getattr(config, "MEDIA_KEEP_HOURS", 6)) * 3600
    remote = _git("config", "--get", "remote.origin.url", cwd=REPO_DIR)
    auth = []
    try:                                    # actions/checkout stores the job token as an http header
        hdr = _git("config", "--get", "http.https://github.com/.extraheader", cwd=REPO_DIR)
        auth = ["-c", f"http.https://github.com/.extraheader={hdr}"]
    except RuntimeError:
        pass
    work = Path(tempfile.mkdtemp(prefix="nbn-media-"))
    try:
        _git("init", "-q", cwd=work)
        _git("config", "user.name", "newsbot", cwd=work)
        _git("config", "user.email", "newsbot@users.noreply.github.com", cwd=work)
        _git("checkout", "-q", "--orphan", BRANCH, cwd=work)
        now = time.time()
        try:                                # keep recent cards (Meta may still be fetching them)
            _git(*auth, "fetch", "-q", "--depth=1", remote, BRANCH, cwd=work)
            _git("checkout", "-q", "FETCH_HEAD", "--", ".", cwd=work)
        except RuntimeError:
            pass                            # first run: no media branch yet
        for p in work.glob("*.jpg"):
            try:
                ts = int(p.name.split("-", 1)[0])
            except ValueError:
                ts = 0
            if ts < now - keep:
                p.unlink()
        for name, data in files.items():
            (work / name).write_bytes(data)
        _git("add", "-A", ".", cwd=work)
        _git("commit", "-q", "-m", "cards [skip ci]", "--allow-empty", cwd=work)
        _git(*auth, "push", "-q", "-f", remote, f"HEAD:{BRANCH}", cwd=work)
        return base_url()
    finally:
        shutil.rmtree(work, ignore_errors=True)
