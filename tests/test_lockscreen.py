"""The lock screen: its settings, and the wallpapers the settings window uploads."""

from __future__ import annotations

import struct
import zlib

import pytest
from pydantic import ValidationError

from backend import lockscreen
from backend.config import LockScreenConfig


def png(width: int = 4, height: int = 2, shade: int = 0) -> bytes:
    """A real, tiny PNG."""
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    rows = b"".join(b"\x00" + bytes([shade, shade, shade]) * width for _ in range(height))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


@pytest.fixture
def data_home(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    return tmp_path / "data" / "edge-dashboard" / "lockscreen"


def test_defaults_keep_the_edge_dark_on_lock():
    cfg = LockScreenConfig()
    assert cfg.enabled is False
    assert (cfg.quiet_start, cfg.quiet_end, cfg.quiet_off_minutes) == ("23:00", "08:00", 30)
    assert cfg.weather == "today" and cfg.wallpapers == []
    assert cfg.panel == 35, "a box under the text unless switched off"
    with pytest.raises(ValidationError):
        LockScreenConfig(panel=95)


def test_times_and_names_are_checked():
    assert LockScreenConfig(quiet_start="7:5").quiet_start == "07:05"
    for bad in ("24:00", "12:60", "noon", "1230"):
        with pytest.raises(ValidationError):
            LockScreenConfig(quiet_end=bad)
    # Names only: nothing may point the kiosk at another file.
    cfg = LockScreenConfig(wallpapers=["0123456789abcdef.png", "../etc/passwd", "a/b.jpg", ".hidden", ""])
    assert cfg.wallpapers == ["0123456789abcdef.png"]
    with pytest.raises(ValidationError):
        LockScreenConfig(weather="radar")


def test_store_recognises_images_by_their_bytes(data_home):
    name = lockscreen.store(png())
    assert lockscreen.NAME.match(name) and name.endswith(".png")
    assert lockscreen.store(png()) == name, "the same image is one file"
    assert lockscreen.path_of(name) == data_home / name
    assert lockscreen.kind_of(b"\xff\xd8\xff\xe0rest") == "jpg"
    assert lockscreen.kind_of(b"RIFF\x00\x00\x00\x00WEBPVP8 ") == "webp"
    for bad in (b"GIF89a....", b"<svg/>", b"#!/bin/sh\n"):
        with pytest.raises(ValueError):
            lockscreen.store(bad)
    for name_bad in ("../config.yaml", "0123456789abcdef.svg", "x.png", ""):
        assert lockscreen.path_of(name_bad) is None
    assert lockscreen.remove(name) and lockscreen.path_of(name) is None


def test_upload_serve_and_delete(tmp_path, monkeypatch, data_home):
    from fastapi.testclient import TestClient

    from backend import main as main_mod

    monkeypatch.setattr(main_mod, "LOCAL_CONFIG", tmp_path / "config.local.yaml")
    cfg = tmp_path / "c.yaml"
    cfg.write_text("server: { host: 127.0.0.1, port: 8765 }\nmodules: {}\npages: []\n")
    with TestClient(main_mod.create_app(cfg)) as client:
        first = client.post("/api/lockscreen/wallpapers", content=png(shade=10),
                            headers={"Content-Type": "image/png"})
        assert first.status_code == 200, first.text
        second = client.post("/api/lockscreen/wallpapers", content=png(shade=200))
        names = second.json()["settings"]["lock_screen"]["wallpapers"]
        assert names == [first.json()["name"], second.json()["name"]], "in the order added"
        served = client.get(f"/api/lockscreen/wallpapers/{names[0]}")
        assert served.status_code == 200 and served.headers["content-type"] == "image/png"
        assert served.content == png(shade=10)
        assert client.post("/api/lockscreen/wallpapers", content=b"<svg/>").status_code == 415
        assert client.get("/api/lockscreen/wallpapers/..%2Fconfig.yaml").status_code == 404
        gone = client.delete(f"/api/lockscreen/wallpapers/{names[0]}")
        assert gone.json()["settings"]["lock_screen"]["wallpapers"] == [names[1]]
        assert not (data_home / names[0]).exists()
        # The rest of the lock screen goes through the usual settings save.
        saved = client.post("/api/settings", json={"lock_screen": {"enabled": True, "weather": "hours"}})
        assert saved.json()["settings"]["lock_screen"]["enabled"] is True
        assert saved.json()["settings"]["lock_screen"]["wallpapers"] == [names[1]]
        assert client.post("/api/settings", json={"lock_screen": {"quiet_start": "25:00"}}).status_code == 400
