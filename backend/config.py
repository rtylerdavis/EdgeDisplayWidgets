"""YAML configuration loader and Pydantic v2 schema."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

LogLevel = Literal["TRACE", "DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


class ServerConfig(BaseModel):
    host: str = "127.0.0.1"
    port: int = Field(default=8765, ge=1, le=65535)


class LoggingConfig(BaseModel):
    """Logging settings.

    The YAML key ``json`` is preserved as an alias for the Python attribute
    ``as_json`` to avoid shadowing ``BaseModel.json``.
    """

    model_config = ConfigDict(populate_by_name=True)

    level: LogLevel = "INFO"
    as_json: bool = Field(default=False, alias="json")


class ModuleConfig(BaseModel):
    """Per-module config block.

    Modules may declare arbitrary additional keys (forwarded as-is via
    ``extra = "allow"``). The Hub passes the dumped dict to the Module
    constructor so each module can pick out what it needs.
    """

    model_config = ConfigDict(extra="allow")

    enabled: bool = True
    interval: float | None = Field(default=None, gt=0)


class WidgetPlacement(BaseModel):
    """One widget instance on a page.

    Two equivalent placement formats are supported:
      • ``area``: a name referencing ``grid.areas`` (legacy CSS-Grid template).
      • ``col`` + ``row`` (+ ``colspan`` + ``rowspan``): direct grid coords,
        1-indexed.

    When ``area`` is set, the page's validator derives col/row/spans from the
    grid template, so consumers can always rely on the numeric fields.
    """

    model_config = ConfigDict(extra="allow")

    id: str
    area: str | None = None
    col: int = Field(default=1, ge=1)
    row: int = Field(default=1, ge=1)
    colspan: int = Field(default=1, ge=1)
    rowspan: int = Field(default=1, ge=1)
    variant: str | None = None
    options: dict[str, Any] = Field(default_factory=dict)


class GridDef(BaseModel):
    columns: str = "1fr"
    rows: str = "1fr"
    areas: list[str] = Field(default_factory=list)


def _compute_area_rects(areas: list[str]) -> dict[str, dict[str, int]]:
    """Return the bounding rectangle (1-indexed) for every named area.

    The format comes from CSS-Grid, where a named area has to form a rectangle.
    That is not enforced again here: a layout that breaks the rule places its
    widgets by the bounding box, which is odd but not fatal, and the layout
    editor writes coordinates rather than areas anyway.
    """
    positions: dict[str, dict[str, int]] = {}
    for r, row_str in enumerate(areas):
        for c, name in enumerate(row_str.split()):
            if not name or name == ".":
                continue
            if name not in positions:
                positions[name] = {"min_r": r, "max_r": r, "min_c": c, "max_c": c}
            else:
                p = positions[name]
                p["min_r"] = min(p["min_r"], r)
                p["max_r"] = max(p["max_r"], r)
                p["min_c"] = min(p["min_c"], c)
                p["max_c"] = max(p["max_c"], c)
    return {
        name: {
            "col": p["min_c"] + 1,
            "row": p["min_r"] + 1,
            "colspan": p["max_c"] - p["min_c"] + 1,
            "rowspan": p["max_r"] - p["min_r"] + 1,
        }
        for name, p in positions.items()
    }


class PageConfig(BaseModel):
    id: str
    title: str = ""
    grid: GridDef
    widgets: list[WidgetPlacement] = Field(default_factory=list)

    @model_validator(mode="after")
    def _resolve_widget_placements(self) -> PageConfig:
        # If a grid.areas template is provided, derive col/row from named
        # areas for any widget that uses the legacy ``area`` field. Once
        # this runs every widget has well-defined numeric placements.
        if self.grid.areas:
            rects = _compute_area_rects(self.grid.areas)
            for w in self.widgets:
                if w.area:
                    if w.area not in rects:
                        raise ValueError(
                            f"page '{self.id}': widget '{w.id}' references "
                            f"undefined area '{w.area}' (known: {sorted(rects)})"
                        )
                    rect = rects[w.area]
                    w.col = rect["col"]
                    w.row = rect["row"]
                    w.colspan = rect["colspan"]
                    w.rowspan = rect["rowspan"]
        return self


LockWeather = Literal["off", "now", "today", "hours", "days"]
LockClock = Literal["system", "24h", "12h"]


class LockScreenConfig(BaseModel):
    """What the Edge shows while the session is locked, instead of going dark.

    Off by default: the Edge then goes dark on lock, as it always has. On, the
    kiosk unloads the dashboard on lock and shows the wallpapers (uploaded in
    the settings window, a slideshow when there are several) with the clock
    and, if asked, the weather. Nothing on it reacts to touch.

    Quiet hours (`quiet_start` to `quiet_end`, possibly across midnight) are
    when a locked Edge goes dark after `quiet_off_minutes`; outside them it
    stays on for as long as the session is locked. The lock watcher in the
    Edge's device setup applies that schedule.
    """

    enabled: bool = False
    clock: LockClock = "system"
    date: bool = True
    seconds: bool = False
    # off, now (the current condition), today (and the high and low),
    # hours (and the next hours), days (and the next days)
    weather: LockWeather = "today"
    #: Files in the lock screen folder (see backend/lockscreen.py), in order.
    wallpapers: list[str] = Field(default_factory=list)
    slideshow_minutes: int = Field(default=5, ge=1, le=1440)
    #: How much the wallpaper is darkened under the text, in percent.
    dim: int = Field(default=25, ge=0, le=80)
    #: A dark box under the clock and under the weather, its strength in
    #: percent (0: none). Keeps them readable over light parts of a picture.
    panel: int = Field(default=35, ge=0, le=90)
    quiet_start: str = "23:00"
    quiet_end: str = "08:00"
    quiet_off_minutes: int = Field(default=30, ge=0, le=720)

    @field_validator("quiet_start", "quiet_end")
    @classmethod
    def _clock_time(cls, value: str) -> str:
        parts = str(value).strip().split(":")
        if len(parts) != 2 or not all(p.isdigit() for p in parts):
            raise ValueError("expected HH:MM")
        hours, minutes = int(parts[0]), int(parts[1])
        if not (0 <= hours < 24 and 0 <= minutes < 60):
            raise ValueError("expected HH:MM")
        return f"{hours:02d}:{minutes:02d}"

    @field_validator("wallpapers")
    @classmethod
    def _plain_names(cls, value: list[str]) -> list[str]:
        # Names of files in one folder, never paths: nothing in the config may
        # point the kiosk at a file elsewhere.
        return [v for v in value if isinstance(v, str) and v and "/" not in v and "\\" not in v and not v.startswith(".")]


class AppConfig(BaseModel):
    server: ServerConfig = Field(default_factory=ServerConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    default_theme: str = "cyberpunk"
    # Interface language of the kiosk. "auto" takes it from `LANG`. It lives in
    # the config rather than in the kiosk's own storage because the settings
    # window is a separate application: it cannot write anything the kiosk
    # keeps to itself, so what the window may change has to be server-side.
    default_language: str = "auto"
    modules: dict[str, ModuleConfig] = Field(default_factory=dict)
    pages: list[PageConfig] = Field(default_factory=list)
    lock_screen: LockScreenConfig = Field(default_factory=LockScreenConfig)

    @model_validator(mode="before")
    @classmethod
    def _rename_nvidia_to_gpu(cls, data: Any) -> Any:
        """`nvidia` became `gpu`, which reads AMD cards as well.

        A config written before keeps working: its `nvidia` block is taken
        over as `gpu`, and the next save writes it under the new name. When
        both are there, `gpu` wins and the old block is dropped.
        """
        if isinstance(data, dict) and isinstance(data.get("modules"), dict):
            modules = dict(data["modules"])
            old = modules.pop("nvidia", None)
            if old is not None and "gpu" not in modules:
                block = dict(old) if isinstance(old, dict) else {}
                # `device_index` counted NVML devices; the tile now picks a
                # card by its PCI address instead.
                block.pop("device_index", None)
                modules["gpu"] = block
            data = {**data, "modules": modules}
        return data

    @model_validator(mode="after")
    def _check_unique_page_ids(self) -> AppConfig:
        ids = [p.id for p in self.pages]
        if len(ids) != len(set(ids)):
            raise ValueError("page ids must be unique")
        return self


def load_config(path: str | Path) -> AppConfig:
    """Load and validate the YAML config file."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"config file not found: {path}")
    with path.open("r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}
    if not isinstance(raw, dict):
        raise ValueError(f"config root must be a mapping, got {type(raw).__name__}")
    return AppConfig.model_validate(raw)
