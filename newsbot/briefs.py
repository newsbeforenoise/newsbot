"""Daily market briefs (update 20): fixed-time posts people can build a habit around.

  ☀️ Morning Brief   8:45 AM ET  - how India, Asia and Europe traded overnight + top stories
  🔔 Closing Bell    4:15 PM ET  - how Wall Street closed + oil, gold, bitcoin, rupee + top stories

One branded card plus a caption that ends with a question (comments boost reach). Weekdays only.
Posted to Facebook, Instagram and Threads (Telegram unchanged).
"""
from __future__ import annotations

import io
from datetime import datetime

import config
import images


def _fmt(x: float, dp: int) -> str:
    return f"{x:,.{dp}f}"


def rows_for(spec: dict, quote) -> list[dict]:
    """[{"name","flag","price","pct","dp"}] for the brief's symbols; quote(sym) -> (price, prev, ts)."""
    out = []
    for s in spec["symbols"]:
        q = quote(s["symbol"])
        if not q or not q[1]:
            continue
        price, prev = q[0], q[1]
        out.append({"name": s["name"], "flag": s.get("flag", ""), "price": price,
                    "pct": (price / prev - 1) * 100, "dp": s.get("dp", 2), "symbol": s["symbol"]})
    return out


def headline_of(rows: list[dict], spec: dict) -> str:
    """Hook line from the biggest mover."""
    if not rows:
        return spec["title"]
    big = max(rows[:3], key=lambda r: abs(r["pct"]))     # the headline indices, not VIX/FX
    move = "jumps" if big["pct"] >= 1 else "rises" if big["pct"] > 0 else "slides" if big["pct"] <= -1 else "dips"
    return f"{big['name']} {move} {abs(big['pct']):.1f}%"


def render(spec: dict, rows: list[dict], stories: list[str], now: datetime) -> bytes:
    from PIL import ImageDraw, ImageFont
    W, H, M = images.W, images.H, images.MARGIN
    bold, med = str(images.ASSETS / "Poppins-Bold.ttf"), str(images.ASSETS / "Poppins-Medium.ttf")
    B = lambda s: ImageFont.truetype(bold, s)          # noqa: E731
    Md = lambda s: ImageFont.truetype(med, s)          # noqa: E731
    img = images.background(W, H, "MARKETS", spec["key"] + now.strftime("%d"))
    d = ImageDraw.Draw(img, "RGBA")
    badge = images._badge(46)
    bx = M
    if badge:
        img.paste(badge[0], (M, M - 6), badge[1])
        bx = M + 60
    d.text((bx, M), config.BRAND_NAME.upper(), font=Md(30), fill=config.CARD_TEXT)
    stamp = now.strftime("%a %d %b %Y").upper()
    d.text((W - M - d.textlength(stamp, font=Md(30)), M), stamp, font=Md(30), fill=(170, 170, 170))
    d.line([(M, M + 62), (W - M, M + 62)], fill=(255, 255, 255, 40), width=2)
    d.text((M, M + 100), spec["emoji_text"], font=B(30), fill=config.CARD_ACCENT_MARKETS)
    d.text((M, M + 136), spec["title"], font=B(76), fill=config.CARD_TEXT)
    y = M + 250
    green, red = (70, 220, 140), (255, 95, 95)
    f_name, f_val = Md(40), B(40)
    for r in rows[:8]:
        d.rounded_rectangle([M, y, W - M, y + 64], radius=16, fill=(255, 255, 255, 18))
        d.text((M + 24, y + 9), r["name"], font=f_name, fill=config.CARD_TEXT)
        pct = f"{'+' if r['pct'] >= 0 else '−'}{abs(r['pct']):.2f}%"
        col = green if r["pct"] >= 0 else red
        pw = d.textlength(pct, font=f_val)
        d.text((W - M - 24 - pw, y + 9), pct, font=f_val, fill=col)
        val = _fmt(r["price"], r["dp"])
        d.text((W - M - 24 - pw - 40 - d.textlength(val, font=f_name), y + 9), val, font=f_name,
               fill=(200, 200, 200))
        y += 74
    if stories:
        y += 18
        d.text((M, y), "TOP STORIES", font=B(30), fill=config.CARD_ACCENT_MARKETS)
        y += 50
        f_s = Md(32)
        for s in stories[:3]:
            if y + 44 > H - M - 100:
                break
            line = s
            while d.textlength(line, font=f_s) > W - 2 * M - 40 and " " in line:
                line = line.rsplit(" ", 1)[0]
            if line != s:
                line = line.rstrip(",;:–-") + "…"
            d.text((M, y), "•", font=f_s, fill=config.CARD_ACCENT_MARKETS)
            d.text((M + 36, y), line, font=f_s, fill=config.CARD_TEXT)
            y += 54
    d.line([(M, H - M - 78), (W - M, H - M - 78)], fill=(255, 255, 255, 40), width=2)
    d.text((M, H - M - 44), "Data: Yahoo Finance · Not financial advice", font=Md(28), fill=(170, 170, 170))
    h = config.BRAND_HANDLE
    d.text((W - M - d.textlength(h, font=Md(32)), H - M - 44), h, font=Md(32), fill=config.CARD_TEXT)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=92)
    return buf.getvalue()


def caption(spec: dict, rows: list[dict], stories: list[str], hook: str, question: str) -> dict:
    """{"long": Facebook/Instagram caption, "short": Threads (500 chars)}"""
    def line(r):
        return f"{r['flag']} {r['name']}: {_fmt(r['price'], r['dp'])} ({'+' if r['pct'] >= 0 else ''}{r['pct']:.2f}%)"
    body = [f"{spec['emoji']} {spec['title'].upper()}: {hook}", ""] + [line(r) for r in rows]
    if stories:
        body += ["", "📰 Top stories:"] + [f"• {s}" for s in stories[:3]]
    tags = " ".join(spec.get("tags", []))
    long = "\n".join(body + ["", f"💬 {question}", "", getattr(config, "TELEGRAM_PROMO", ""),
                             tags, "Not financial advice."])
    short_lines = [f"{spec['emoji']} {spec['title']}: {hook}", ""] + [line(r) for r in rows[:6]]
    short = "\n".join(short_lines + ["", f"💬 {question}"])
    if len(short) > 495:
        short = "\n".join(short_lines[:6] + ["", f"💬 {question}"])
    return {"long": long[:2150], "short": short[:495]}
