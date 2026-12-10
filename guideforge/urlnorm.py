"""Stable identities independent of share links and tracking."""
from pathlib import Path
from collections.abc import Callable
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

def normalize_url(url: str) -> tuple[str, str]:
    parts = urlsplit(url.strip())
    if parts.scheme.lower() not in {"http", "https"} or not parts.hostname or parts.username or parts.password:
        raise ValueError("Expected an HTTP(S) video URL without credentials")
    host = parts.hostname.lower()
    netloc = host + (f":{parts.port}" if parts.port else "")
    path = parts.path.rstrip("/")
    params = [(k,v) for k,v in parse_qsl(parts.query, keep_blank_values=True) if not k.lower().startswith("utm_") and k.lower() not in {"igsh", "igshid", "fbclid", "si", "feature", "ref"}]
    bits = path.strip("/").split("/")
    domain = host.removeprefix("www.").removeprefix("m.")
    platform, identity = "other", ""
    if domain in {"youtube.com", "youtu.be"}:
        identity = bits[0] if domain == "youtu.be" else (bits[1] if bits[0] in {"shorts", "embed"} and len(bits)>1 else dict(params).get("v", ""))
        if identity:
            platform, netloc, path, params = "youtube", "www.youtube.com", "/watch", [("v",identity)]
    elif domain == "instagram.com" and len(bits)>1 and bits[0] in {"reel", "reels", "p", "tv"}:
        platform, identity = "instagram", bits[1]
    elif domain in {"facebook.com", "fb.watch"}:
        if domain == "fb.watch":
            platform, identity = "facebook", bits[0]
        elif "reel" in bits or "videos" in bits:
            marker = "reel" if "reel" in bits else "videos"
            i = bits.index(marker)
            if len(bits)>i+1:
                platform, identity = "facebook", bits[i+1]
        elif dict(params).get("v"):
            platform, identity = "facebook", dict(params)["v"]
    elif domain == "tiktok.com" and "video" in bits and len(bits)>bits.index("video")+1:
        platform, identity = "tiktok", bits[bits.index("video")+1]
    clean = urlunsplit((parts.scheme.lower(), netloc, path, urlencode(sorted(params)), ""))
    return clean, f"{platform}:{identity or clean}"


def file_fingerprint(path: "Path") -> str:
    import hashlib
    with path.open("rb") as stream:
        first = stream.read(1024*1024)
    return hashlib.sha256(str(path.stat().st_size).encode("utf-8")+first).hexdigest()[:16]


def normalize_source(arg: str, *, file_resolver: "Callable[[str], Path | None] | None" = None, fingerprint: "Callable[[Path], str] | None" = None) -> tuple[str, str, str]:
    from guideforge.platform_utils import existing_source_file, looks_like_file_path
    from guideforge.errors import SourceError
    path = (file_resolver or existing_source_file)(arg)
    if path is not None:
        return str(path), "file:"+(fingerprint or file_fingerprint)(path), "file"
    if looks_like_file_path(arg):
        raise SourceError("Local source file does not exist")
    clean,key = normalize_url(arg)
    return clean,key,"url"
