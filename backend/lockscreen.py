"""The lock screen's wallpapers: images the settings window uploads.

They live in one folder of their own, under the data directory the plugins
use too (`~/.local/share/edge-dashboard/lockscreen`), named by their content:
the first 16 hex digits of the SHA-256 and the type. The same image uploaded
twice is one file, and a name says nothing about where it came from.

Only PNG, JPEG and WebP are kept, recognised by their first bytes rather than
by a name or a header someone sent. The config lists names, never paths, and
`path_of` accepts nothing but a name of the shape this module hands out, so
neither the config nor a request can point anything at another file.
"""

from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path

#: An upload larger than this is refused; a 2560x720 photo is far smaller.
MAX_BYTES = 30 * 1024 * 1024
NAME = re.compile(r"^[0-9a-f]{16}\.(png|jpg|webp)$")
MEDIA_TYPES = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}


def folder() -> Path:
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "edge-dashboard" / "lockscreen"


def kind_of(data: bytes) -> str | None:
    """The image type by its first bytes: png, jpg, webp, or None."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def store(data: bytes) -> str:
    """Keep an image and return its name. Raises ValueError for anything else."""
    if len(data) > MAX_BYTES:
        raise ValueError("too large")
    kind = kind_of(data)
    if kind is None:
        raise ValueError("not a PNG, JPEG or WebP image")
    name = f"{hashlib.sha256(data).hexdigest()[:16]}.{kind}"
    target = folder() / name
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        draft = target.with_suffix(".part")
        draft.write_bytes(data)
        os.replace(draft, target)
    return name


def path_of(name: str) -> Path | None:
    """The file for a name this module handed out, if it is there."""
    if not NAME.match(name or ""):
        return None
    path = folder() / name
    return path if path.is_file() else None


def media_type(name: str) -> str:
    return MEDIA_TYPES.get(name.rsplit(".", 1)[-1], "application/octet-stream")


def remove(name: str) -> bool:
    path = path_of(name)
    if path is None:
        return False
    path.unlink(missing_ok=True)
    return True
