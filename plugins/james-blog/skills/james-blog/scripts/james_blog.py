#!/usr/bin/env python3
"""James 博客图床与封面工具。密钥只读写 ~/.james-blog/config.json，禁止打印 Secret。"""

from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

CONFIG_DIR = Path.home() / ".james-blog"
CONFIG_PATH = CONFIG_DIR / "config.json"
DEFAULT_BLOG_ROOT = Path(r"I:\Blog")
DEFAULT_CDN = "https://imgs.james-blog.top"
DEFAULT_UPLOAD_PATH = "imgs/{md5}.{extName}"
DEFAULT_WATERMARK = {
    "font_path": r"C:\Windows\Fonts\FZSTK.TTF",
    "text": "James的成长之路",
    "color": "rgb(0,0,0)",
    "font_size": 16,
    "position": "rb",
    "min_size": [50, 50],
    "scale_with_image": True,
    "auto_contrast": True,
}


class ConfigError(RuntimeError):
    pass


def _picgo_candidates() -> list[Path]:
    appdata = os.environ.get("APPDATA", "")
    home = Path.home()
    paths = []
    if appdata:
        paths.extend(
            [
                Path(appdata) / "picgo" / "data.json",
                Path(appdata) / "PicGo" / "data.json",
            ]
        )
    paths.extend(
        [
            home / "Library" / "Application Support" / "picgo" / "data.json",
            home / ".config" / "picgo" / "config.json",
            home / ".picgo" / "config.json",
        ]
    )
    seen: set[Path] = set()
    out: list[Path] = []
    for p in paths:
        if p not in seen:
            seen.add(p)
            out.append(p)
    return out


def _first_existing(paths: list[Path]) -> Path | None:
    for p in paths:
        if p.is_file():
            return p
    return None


def load_config(required: bool = True) -> dict[str, Any]:
    if not CONFIG_PATH.is_file():
        if required:
            raise ConfigError(
                f"未找到本地配置 {CONFIG_PATH}。请先运行: python scripts/james_blog.py init --from-picgo"
            )
        return {}
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def save_config(cfg: dict[str, Any]) -> Path:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    else:
        fd = os.open(CONFIG_PATH, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(cfg, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
    return CONFIG_PATH


def mask_secret(value: str | None) -> str:
    if not value:
        return ""
    if len(value) <= 8:
        return "********"
    return value[:4] + "****" + value[-4:]


def parse_rgb(text: str) -> tuple[int, int, int, int]:
    text = (text or "").strip()
    m = re.match(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)(?:\s*,\s*([\d.]+))?\s*\)", text)
    if m:
        r, g, b = int(m.group(1)), int(m.group(2)), int(m.group(3))
        a = int(float(m.group(4)) * 255) if m.group(4) else 255
        return r, g, b, a
    if text.startswith("#") and len(text) in (4, 7):
        h = text[1:]
        if len(h) == 3:
            h = "".join(ch * 2 for ch in h)
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 255
    return 0, 0, 0, 255


def parse_min_size(value: Any) -> tuple[int, int]:
    if isinstance(value, (list, tuple)) and len(value) >= 2:
        return int(value[0]), int(value[1])
    text = str(value or "50*50").replace("x", "*").replace("×", "*")
    parts = text.split("*")
    if len(parts) >= 2:
        return int(parts[0]), int(parts[1])
    return 50, 50


def import_from_picgo(picgo_path: Path | None = None) -> dict[str, Any]:
    path = picgo_path or _first_existing(_picgo_candidates())
    if path is None:
        raise ConfigError(
            "未找到 PicGo 配置。常见路径: %APPDATA%/picgo/data.json 。"
            "也可手动: python scripts/james_blog.py init --access-key-id ... --secret-access-key ... --endpoint ... --bucket ..."
        )
    data = json.loads(path.read_text(encoding="utf-8"))
    picbed = data.get("picBed") or {}
    s3 = picbed.get("aws-s3") or picbed.get("awsS3") or picbed.get("s3") or {}
    if not s3:
        raise ConfigError(f"{path} 中没有 aws-s3 / Cloudflare R2 配置。")
    wm = data.get("picgo-plugin-watermark") or data.get("picgo-plugin-watermark-elec") or {}
    access_key = s3.get("accessKeyID") or s3.get("accessKeyId") or s3.get("accessKey")
    secret = s3.get("secretAccessKey") or s3.get("secretKey")
    if not access_key or not secret:
        raise ConfigError("PicGo aws-s3 缺少 accessKeyID / secretAccessKey。")
    pattern = s3.get("outputURLPattern") or f"{DEFAULT_CDN}/{{path}}"
    return {
        "source": str(path),
        "blog_root": str(DEFAULT_BLOG_ROOT),
        "posts_dir": "source/_posts",
        "cdn_base": DEFAULT_CDN,
        "r2": {
            "access_key_id": access_key,
            "secret_access_key": secret,
            "bucket": s3.get("bucketName") or s3.get("bucket"),
            "region": s3.get("region") or "auto",
            "endpoint": s3.get("endpoint"),
            "upload_path": s3.get("uploadPath") or DEFAULT_UPLOAD_PATH,
            "output_url_pattern": pattern,
        },
        "watermark": {
            "font_path": wm.get("fontFamily") or DEFAULT_WATERMARK["font_path"],
            "text": wm.get("text") or DEFAULT_WATERMARK["text"],
            "color": wm.get("textColor") or DEFAULT_WATERMARK["color"],
            "font_size": int(re.sub(r"[^\d]", "", str(wm.get("fontSize") or "16")) or 16),
            "position": wm.get("position") or "rb",
            "min_size": list(parse_min_size(wm.get("minSize") or "50*50")),
            "scale_with_image": True,
            "auto_contrast": True,
        },
    }


def cmd_init(args: argparse.Namespace) -> int:
    cfg: dict[str, Any] = {}
    if args.from_picgo or not (args.access_key_id and args.secret_access_key):
        try:
            cfg = import_from_picgo(Path(args.picgo) if args.picgo else None)
        except ConfigError as exc:
            if not (args.access_key_id and args.secret_access_key and args.endpoint and args.bucket):
                print(str(exc), file=sys.stderr)
                return 1
    if args.access_key_id:
        cfg.setdefault("r2", {})
        cfg["r2"]["access_key_id"] = args.access_key_id
    if args.secret_access_key:
        cfg.setdefault("r2", {})
        cfg["r2"]["secret_access_key"] = args.secret_access_key
    if args.endpoint:
        cfg.setdefault("r2", {})
        cfg["r2"]["endpoint"] = args.endpoint
    if args.bucket:
        cfg.setdefault("r2", {})
        cfg["r2"]["bucket"] = args.bucket
    if args.blog_root:
        cfg["blog_root"] = args.blog_root
    cfg.setdefault("blog_root", str(DEFAULT_BLOG_ROOT))
    cfg.setdefault("posts_dir", "source/_posts")
    cfg.setdefault("cdn_base", DEFAULT_CDN)
    cfg.setdefault("watermark", dict(DEFAULT_WATERMARK))
    cfg.setdefault("r2", {})
    cfg["r2"].setdefault("region", "auto")
    cfg["r2"].setdefault("upload_path", DEFAULT_UPLOAD_PATH)
    cfg["r2"].setdefault("output_url_pattern", f"{DEFAULT_CDN}/{{path}}")
    missing = [k for k in ("access_key_id", "secret_access_key", "bucket", "endpoint") if not cfg.get("r2", {}).get(k)]
    if missing:
        print(f"缺少 R2 字段: {', '.join(missing)}", file=sys.stderr)
        return 1
    path = save_config(cfg)
    print(f"已保存本地配置: {path}")
    print(f"PicGo 来源: {cfg.get('source') or '(手动)'}")
    print(f"Bucket: {cfg['r2']['bucket']}")
    print(f"Endpoint: {cfg['r2']['endpoint']}")
    print(f"AccessKeyId: {mask_secret(cfg['r2']['access_key_id'])}")
    print("SecretAccessKey: ********")
    return 0


def cmd_show(_args: argparse.Namespace) -> int:
    cfg = load_config()
    r2 = dict(cfg.get("r2") or {})
    r2["access_key_id"] = mask_secret(r2.get("access_key_id"))
    r2["secret_access_key"] = "********" if r2.get("secret_access_key") else ""
    view = dict(cfg)
    view["r2"] = r2
    print(json.dumps(view, ensure_ascii=False, indent=2))
    print(f"\n配置文件: {CONFIG_PATH}")
    return 0


def posts_dir(cfg: dict[str, Any]) -> Path:
    root = Path(cfg.get("blog_root") or DEFAULT_BLOG_ROOT)
    return root / (cfg.get("posts_dir") or "source/_posts")


def cmd_next_abbrlink(_args: argparse.Namespace) -> int:
    cfg = load_config(required=False)
    folder = posts_dir(cfg)
    if not folder.is_dir():
        print(f"文章目录不存在: {folder}", file=sys.stderr)
        return 1
    pattern = re.compile(r"^abbrlink:\s*(\d+)\s*$", re.M)
    max_id = 0
    for md in folder.glob("*.md"):
        text = md.read_text(encoding="utf-8", errors="ignore")
        m = pattern.search(text)
        if m:
            max_id = max(max_id, int(m.group(1)))
    nxt = max_id + 1
    print(str(nxt))
    return 0


def find_cjk_font(preferred: str | None = None) -> str:
    candidates = [
        preferred,
        r"C:\Windows\Fonts\FZSTK.TTF",
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        r"C:\Windows\Fonts\simsun.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    ]
    for p in candidates:
        if p and Path(p).is_file():
            return p
    raise ConfigError("未找到中文字体。请在配置 watermark.font_path 中指定 TTF/TTC。")


def _load_image(path: Path):
    from PIL import Image

    img = Image.open(path)
    if img.mode not in ("RGB", "RGBA"):
        img = img.convert("RGBA")
    return img


def _corner_is_dark(img, position: str, box: int = 80) -> bool:
    w, h = img.size
    rgb = img.convert("RGB")
    if position.endswith("b"):
        top = max(0, h - box)
    else:
        top = 0
    if position.startswith("r"):
        left = max(0, w - box)
    else:
        left = 0
    crop = rgb.crop((left, top, min(w, left + box), min(h, top + box)))
    sample = crop.resize((1, 1)).getpixel((0, 0))
    avg = (sample[0] + sample[1] + sample[2]) / 3
    return avg < 128


def apply_watermark(src: Path, dest: Path | None = None, cfg: dict[str, Any] | None = None) -> Path:
    from PIL import Image, ImageDraw, ImageFont, ImageFilter

    cfg = cfg or load_config(required=False)
    wm = cfg.get("watermark") or DEFAULT_WATERMARK
    img = _load_image(src)
    w, h = img.size
    min_w, min_h = parse_min_size(wm.get("min_size") or [50, 50])
    dest = dest or src
    if w < min_w or h < min_h:
        if dest != src:
            img.save(dest)
        return dest

    text = str(wm.get("text") or DEFAULT_WATERMARK["text"])
    position = str(wm.get("position") or "rb")
    base_size = int(wm.get("font_size") or 16)
    if wm.get("scale_with_image", True):
        font_size = max(base_size, min(48, int(w * 0.018)))
    else:
        font_size = base_size
    font_path = find_cjk_font(wm.get("font_path"))
    try:
        font = ImageFont.truetype(font_path, font_size)
    except OSError:
        font = ImageFont.load_default()

    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad = max(12, int(w * 0.012))
    x = w - tw - pad if position.startswith("r") else pad
    y = h - th - pad if position.endswith("b") else pad

    color = parse_rgb(str(wm.get("color") or "rgb(0,0,0)"))
    if wm.get("auto_contrast", True) and _corner_is_dark(img, position):
        fill = (255, 255, 255, 210)
        shadow = (0, 0, 0, 140)
    else:
        fill = color
        shadow = (255, 255, 255, 90)

    shadow_layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow_layer)
    sdraw.text((x + 1, y + 1), text, font=font, fill=shadow)
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(1.2))
    draw.text((x, y), text, font=font, fill=fill)
    out = Image.alpha_composite(img.convert("RGBA"), shadow_layer)
    out = Image.alpha_composite(out, overlay)
    suffix = dest.suffix.lower()
    if suffix in {".jpg", ".jpeg"}:
        out.convert("RGB").save(dest, quality=92, optimize=True)
    else:
        out.save(dest)
    return dest


def file_md5(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def object_key(cfg: dict[str, Any], path: Path) -> str:
    template = (cfg.get("r2") or {}).get("upload_path") or DEFAULT_UPLOAD_PATH
    ext = path.suffix.lstrip(".").lower() or "png"
    return template.replace("{md5}", file_md5(path)).replace("{extName}", ext)


def public_url(cfg: dict[str, Any], key: str) -> str:
    pattern = (cfg.get("r2") or {}).get("output_url_pattern") or f"{DEFAULT_CDN}/{{path}}"
    cdn = (cfg.get("cdn_base") or DEFAULT_CDN).rstrip("/")
    return pattern.replace("{path}", key).replace("{cdn}", cdn)


def r2_client(cfg: dict[str, Any]):
    import boto3
    from botocore.config import Config

    r2 = cfg.get("r2") or {}
    endpoint = r2.get("endpoint")
    if not endpoint:
        raise ConfigError("配置缺少 r2.endpoint")
    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=r2["access_key_id"],
        aws_secret_access_key=r2["secret_access_key"],
        region_name=r2.get("region") or "auto",
        config=Config(signature_version="s3v4"),
    )


def upload_file(path: Path, cfg: dict[str, Any] | None = None, watermark: bool = True) -> str:
    cfg = cfg or load_config()
    work = path
    tmp: Path | None = None
    if watermark:
        tmp = Path(tempfile.mkstemp(suffix=path.suffix or ".png")[1])
        apply_watermark(path, tmp, cfg)
        work = tmp
    key = object_key(cfg, work)
    ctype = mimetypes.guess_type(str(work))[0] or "application/octet-stream"
    body = work.read_bytes()
    client = r2_client(cfg)
    extra = {"ContentType": ctype}
    try:
        client.put_object(Bucket=cfg["r2"]["bucket"], Key=key, Body=body, **extra)
    except Exception:
        extra["ACL"] = "public-read"
        client.put_object(Bucket=cfg["r2"]["bucket"], Key=key, Body=body, **extra)
    if tmp is not None:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
    return public_url(cfg, key)


def cmd_upload(args: argparse.Namespace) -> int:
    path = Path(args.file)
    if not path.is_file():
        print(f"文件不存在: {path}", file=sys.stderr)
        return 1
    url = upload_file(path, watermark=not args.no_watermark)
    print(url)
    return 0


def cmd_watermark(args: argparse.Namespace) -> int:
    src = Path(args.file)
    dest = Path(args.out) if args.out else src
    apply_watermark(src, dest)
    print(str(dest))
    return 0


def render_mermaid_png(code: str, dest: Path) -> Path:
    import requests

    code = code.strip()
    last_err: Exception | None = None
    try:
        resp = requests.post(
            "https://kroki.io/mermaid/png",
            data=code.encode("utf-8"),
            headers={"Content-Type": "text/plain"},
            timeout=60,
        )
        if resp.status_code == 200 and resp.content[:8] == b"\x89PNG\r\n\x1a\n":
            dest.write_bytes(resp.content)
            return dest
        last_err = RuntimeError(f"kroki HTTP {resp.status_code}")
    except Exception as exc:  # noqa: BLE001
        last_err = exc

    import base64

    b64 = base64.urlsafe_b64encode(code.encode("utf-8")).decode("ascii")
    try:
        resp = requests.get(f"https://mermaid.ink/img/{b64}", timeout=60)
        if resp.status_code == 200 and resp.content:
            dest.write_bytes(resp.content)
            return dest
        last_err = RuntimeError(f"mermaid.ink HTTP {resp.status_code}")
    except Exception as exc:  # noqa: BLE001
        last_err = exc
    raise ConfigError(f"Mermaid 渲染失败: {last_err}")


MERMAID_RE = re.compile(r"```mermaid[^\n]*\n(.*?)```", re.DOTALL | re.IGNORECASE)


def process_markdown(md_path: Path, inplace: bool = True) -> tuple[Path, list[str]]:
    cfg = load_config()
    text = md_path.read_text(encoding="utf-8")
    urls: list[str] = []

    def repl(match: re.Match[str]) -> str:
        code = match.group(1)
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as fh:
            tmp = Path(fh.name)
        try:
            render_mermaid_png(code, tmp)
            url = upload_file(tmp, cfg, watermark=True)
            urls.append(url)
            return f"![]({url})"
        finally:
            tmp.unlink(missing_ok=True)

    new_text, n = MERMAID_RE.subn(repl, text)
    if n == 0:
        return md_path, urls
    target = md_path if inplace else md_path.with_suffix(".processed.md")
    target.write_text(new_text, encoding="utf-8")
    return target, urls


def cmd_mermaid(args: argparse.Namespace) -> int:
    if args.code:
        dest = Path(args.out or "mermaid.png")
        render_mermaid_png(args.code, dest)
        if args.upload:
            print(upload_file(dest, watermark=not args.no_watermark))
        else:
            print(str(dest))
        return 0
    if not args.file:
        print("需要 --file 或 --code", file=sys.stderr)
        return 1
    path, urls = process_markdown(Path(args.file), inplace=not args.stdout)
    if args.stdout:
        print(path.read_text(encoding="utf-8"))
    else:
        print(str(path))
        for u in urls:
            print(u)
    return 0


def _wrap_text(text: str, font, max_width: int) -> list[str]:
    from PIL import ImageDraw, Image

    probe = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    lines: list[str] = []
    for raw in text.splitlines() or [text]:
        current = ""
        for ch in raw:
            trial = current + ch
            bbox = probe.textbbox((0, 0), trial, font=font)
            if bbox[2] - bbox[0] <= max_width:
                current = trial
            else:
                if current:
                    lines.append(current)
                current = ch
        if current:
            lines.append(current)
    return lines or [text]


def write_cover_svg(title: str, dest: Path, subtitle: str = "") -> Path:
    def esc(s: str) -> str:
        return (
            s.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
        )

    svg = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="900" viewBox="0 0 1600 900">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#070d1a"/>
      <stop offset="55%" stop-color="#12203a"/>
      <stop offset="100%" stop-color="#1d3b5c"/>
    </linearGradient>
  </defs>
  <rect width="1600" height="900" fill="url(#bg)"/>
  <g fill="none" stroke="#5eead4" stroke-opacity="0.18" stroke-width="1.5">
    <path d="M80 80 H1520 V820 H80 Z"/>
    <path d="M120 120 H1480 V780 H120 Z"/>
  </g>
  <g fill="#22d3ee" fill-opacity="0.12">
    <circle cx="220" cy="210" r="90"/>
    <circle cx="1380" cy="680" r="120"/>
    <circle cx="1260" cy="180" r="46"/>
  </g>
  <text x="160" y="250" fill="#67e8f9" font-size="28" font-family="Microsoft YaHei, PingFang SC, sans-serif">James的成长之路</text>
  <text x="160" y="430" fill="#f8fafc" font-size="64" font-family="Microsoft YaHei, PingFang SC, sans-serif">{esc(title)}</text>
  <text x="160" y="520" fill="#94a3b8" font-size="32" font-family="Microsoft YaHei, PingFang SC, sans-serif">{esc(subtitle)}</text>
  <rect x="160" y="720" width="180" height="8" rx="4" fill="#22d3ee"/>
</svg>
'''
    dest.write_text(svg, encoding="utf-8")
    return dest


def rasterize_cover(title: str, dest: Path, subtitle: str = "") -> Path:
    from PIL import Image, ImageDraw, ImageFont, ImageFilter

    w, h = 1600, 900
    top = Image.new("RGB", (w, h), "#070d1a")
    bottom = Image.new("RGB", (w, h), "#1d3b5c")
    mask = Image.linear_gradient("L").resize((w, h)).rotate(-35, expand=True).resize((w, h))
    img = Image.composite(bottom, top, mask)
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.ellipse((130, 120, 310, 300), fill=(34, 211, 238, 28))
    od.ellipse((1260, 560, 1500, 800), fill=(94, 234, 212, 24))
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGBA")
    glow = img.filter(ImageFilter.GaussianBlur(0.4))
    draw = ImageDraw.Draw(glow)
    draw.rectangle((80, 80, 1520, 820), outline=(94, 234, 212, 70), width=2)
    font_path = find_cjk_font()
    brand = ImageFont.truetype(font_path, 28)
    title_font = ImageFont.truetype(font_path, 54)
    sub_font = ImageFont.truetype(font_path, 28)
    draw.text((160, 210), "James的成长之路", font=brand, fill=(103, 232, 249, 255))
    y = 340
    for line in _wrap_text(title, title_font, 1240):
        draw.text((160, y), line, font=title_font, fill=(248, 250, 252, 255))
        y += 70
    if subtitle:
        draw.text((160, y + 10), subtitle, font=sub_font, fill=(148, 163, 184, 255))
    draw.rectangle((160, 720, 340, 728), fill=(34, 211, 238, 255))
    dest.parent.mkdir(parents=True, exist_ok=True)
    glow.convert("RGB").save(dest, quality=92)
    return dest


def cmd_cover(args: argparse.Namespace) -> int:
    dest = Path(args.out)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.suffix.lower() == ".svg":
        write_cover_svg(args.title, dest, args.subtitle or "")
        png = dest.with_suffix(".png")
        rasterize_cover(args.title, png, args.subtitle or "")
        if args.upload:
            print(upload_file(png, watermark=not args.no_watermark))
        else:
            print(str(png))
        return 0
    rasterize_cover(args.title, dest, args.subtitle or "")
    svg_path = dest.with_suffix(".svg")
    write_cover_svg(args.title, svg_path, args.subtitle or "")
    if args.upload:
        print(upload_file(dest, watermark=not args.no_watermark))
    else:
        print(str(dest))
    return 0


def cmd_fetch(args: argparse.Namespace) -> int:
    import requests

    url = args.url
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        print("只允许 http/https URL", file=sys.stderr)
        return 1
    resp = requests.get(url, timeout=60, headers={"User-Agent": "james-blog-skill/1.0"})
    resp.raise_for_status()
    dest = Path(args.out) if args.out else Path(tempfile.mkstemp(suffix=_guess_ext(resp, parsed.path))[1])
    dest.write_bytes(resp.content)
    if args.upload:
        print(upload_file(dest, watermark=not args.no_watermark))
    else:
        print(str(dest))
    return 0


def _guess_ext(resp, path: str) -> str:
    ctype = (resp.headers.get("Content-Type") or "").split(";")[0].strip()
    mapping = {
        "image/png": ".png",
        "image/jpeg": ".jpg",
        "image/webp": ".webp",
        "image/svg+xml": ".svg",
        "image/gif": ".gif",
    }
    if ctype in mapping:
        return mapping[ctype]
    suffix = Path(path).suffix
    return suffix if suffix else ".png"


def cmd_doctor(_args: argparse.Namespace) -> int:
    ok = True
    if CONFIG_PATH.is_file():
        print(f"[ok] 配置: {CONFIG_PATH}")
        cfg = load_config(required=False)
    else:
        print(f"[missing] 配置: {CONFIG_PATH}")
        print("         运行: python scripts/james_blog.py init --from-picgo")
        return 1
    blog = Path(cfg.get("blog_root") or DEFAULT_BLOG_ROOT)
    folder = posts_dir(cfg)
    print(f"[{'ok' if blog.is_dir() else 'missing'}] blog_root: {blog}")
    print(f"[{'ok' if folder.is_dir() else 'missing'}] posts_dir: {folder}")
    if not folder.is_dir():
        ok = False
    try:
        font = find_cjk_font((cfg.get("watermark") or {}).get("font_path"))
        print(f"[ok] font: {font}")
    except ConfigError as exc:
        print(f"[missing] font: {exc}")
        ok = False
    r2 = cfg.get("r2") or {}
    print(f"[ok] bucket: {r2.get('bucket')}")
    print(f"[ok] endpoint: {r2.get('endpoint')}")
    print(f"[ok] access_key_id: {mask_secret(r2.get('access_key_id'))}")
    picgo = _first_existing(_picgo_candidates())
    print(f"[{'ok' if picgo else 'missing'}] picgo: {picgo or 'not found'}")
    try:
        import boto3  # noqa: F401
        from PIL import Image  # noqa: F401
        import requests  # noqa: F401

        print("[ok] python deps: boto3 / Pillow / requests")
    except ImportError as exc:
        print(f"[missing] python deps: {exc}")
        print("         pip install -r scripts/requirements.txt")
        ok = False
    return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="James 博客封面 / 水印 / Cloudflare R2 工具")
    sub = p.add_subparsers(dest="cmd", required=True)

    init = sub.add_parser("init", help="初次配置，从 PicGo 导入或手动写入本地密钥")
    init.add_argument("--from-picgo", action="store_true", help="从本机 PicGo data.json 导入")
    init.add_argument("--picgo", help="PicGo data.json 路径")
    init.add_argument("--blog-root", help="Hexo 根目录，默认 I:\\Blog")
    init.add_argument("--access-key-id")
    init.add_argument("--secret-access-key")
    init.add_argument("--endpoint")
    init.add_argument("--bucket")
    init.set_defaults(func=cmd_init)

    show = sub.add_parser("show", help="打印本地配置（密钥已脱敏）")
    show.set_defaults(func=cmd_show)

    doctor = sub.add_parser("doctor", help="检查配置、字体、博客目录和依赖")
    doctor.set_defaults(func=cmd_doctor)

    nxt = sub.add_parser("next-abbrlink", help="扫描 _posts 得到下一个 abbrlink")
    nxt.set_defaults(func=cmd_next_abbrlink)

    up = sub.add_parser("upload", help="加水印并上传到 R2，打印公开 URL")
    up.add_argument("file")
    up.add_argument("--no-watermark", action="store_true")
    up.set_defaults(func=cmd_upload)

    wm = sub.add_parser("watermark", help="仅本地加水印")
    wm.add_argument("file")
    wm.add_argument("--out")
    wm.set_defaults(func=cmd_watermark)

    cover = sub.add_parser("cover", help="生成 SVG+PNG 封面")
    cover.add_argument("--title", required=True)
    cover.add_argument("--subtitle", default="")
    cover.add_argument("--out", required=True)
    cover.add_argument("--upload", action="store_true")
    cover.add_argument("--no-watermark", action="store_true")
    cover.set_defaults(func=cmd_cover)

    md = sub.add_parser("mermaid", help="把 mermaid 渲染成图并可选替换进 Markdown")
    md.add_argument("--file", help="含 mermaid 代码块的 Markdown")
    md.add_argument("--code", help="直接传入 mermaid 源码")
    md.add_argument("--out", help="--code 时的输出 PNG 路径")
    md.add_argument("--upload", action="store_true")
    md.add_argument("--stdout", action="store_true")
    md.add_argument("--no-watermark", action="store_true")
    md.set_defaults(func=cmd_mermaid)

    fetch = sub.add_parser("fetch", help="下载公开图片，可选加水印上传")
    fetch.add_argument("url")
    fetch.add_argument("--out")
    fetch.add_argument("--upload", action="store_true")
    fetch.add_argument("--no-watermark", action="store_true")
    fetch.set_defaults(func=cmd_fetch)
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except ConfigError as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
