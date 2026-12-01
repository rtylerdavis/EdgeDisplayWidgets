import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { API_BASE, ApiError, api } from "../api/client";
import { pick } from "../lib/localized";
import { useStore } from "../store";
import type { LockScreenSettings } from "../types";
import { ModuleSettingsDialog } from "./WidgetsView";

/** Everything but the wallpapers: those are saved the moment they change. */
export type LockDraft = Omit<LockScreenSettings, "wallpapers">;

export const LOCK_DEFAULTS: LockScreenSettings = {
  enabled: false,
  clock: "system",
  date: true,
  seconds: false,
  weather: "today",
  wallpapers: [],
  slideshow_minutes: 5,
  dim: 25,
  panel: 35,
  quiet_start: "23:00",
  quiet_end: "08:00",
  quiet_off_minutes: 30,
};

export function lockDraftOf(value: LockScreenSettings | undefined): LockDraft {
  const { wallpapers: _wallpapers, ...rest } = { ...LOCK_DEFAULTS, ...(value ?? {}) };
  return rest;
}

/**
 * The Edge's lock screen: wallpapers with the clock and the weather while the
 * PC is locked, and the quiet hours in which it goes dark after a while.
 *
 * The settings are the Lock screen view's draft, saved with its Save bar.
 * The images are not: an upload or a removal goes to the backend at once,
 * which keeps the files and the list together, and the draft is left as it
 * is. An upload is a copy (in the dashboard's data folder): the original can
 * go, and removing a picture here deletes only that copy.
 */
export function LockScreenCard({
  value,
  onChange,
}: {
  value: LockDraft;
  onChange: (next: LockDraft) => void;
}) {
  const { t } = useTranslation();
  const wallpapers = useStore((s) => s.settings?.lock_screen?.wallpapers ?? []);
  const adoptSettings = useStore((s) => s.adoptSettings);
  const weather = useStore((s) => s.settings?.modules.weather);
  const weatherMeta = useStore((s) => s.widgetMeta.weather);
  const [weatherOpen, setWeatherOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const picker = useRef<HTMLInputElement>(null);
  const set = <K extends keyof LockDraft>(key: K, v: LockDraft[K]) => onChange({ ...value, [key]: v });

  const upload = async (files: FileList | null) => {
    if (!files?.length) return;
    setBusy(true);
    setError("");
    try {
      for (const file of Array.from(files)) {
        const answer = await api.addLockWallpaper(file);
        adoptSettings(answer.settings);
      }
    } catch (exc) {
      setError(exc instanceof ApiError || exc instanceof Error ? exc.message : String(exc));
    } finally {
      setBusy(false);
      if (picker.current) picker.current.value = "";
    }
  };

  const remove = async (name: string) => {
    setError("");
    try {
      adoptSettings((await api.removeLockWallpaper(name)).settings);
    } catch (exc) {
      setError(exc instanceof ApiError || exc instanceof Error ? exc.message : String(exc));
    }
  };

  return (
    <div className="card">
      <div className="row">
        <label htmlFor="lock-enabled">{t("lock.enabled")}</label>
        <div className="control">
          <input
            id="lock-enabled"
            type="checkbox"
            checked={value.enabled}
            onChange={(e) => set("enabled", e.target.checked)}
          />
          <div className="hint">{t(value.enabled ? "lock.enabled_help" : "lock.disabled_help")}</div>
        </div>
      </div>

      {value.enabled && (
        <>
          <div className="row">
            <label>{t("lock.wallpapers")}</label>
            <div className="control">
              <div className="lock-thumbs">
                {wallpapers.map((name) => (
                  <div key={name} className="lock-thumb">
                    <img src={`${API_BASE}/api/lockscreen/wallpapers/${encodeURIComponent(name)}`} alt="" />
                    <button
                      type="button"
                      className="btn small ghost"
                      title={t("common.remove")}
                      onClick={() => void remove(name)}
                    >
                      ✕
                    </button>
                  </div>
                ))}
              </div>
              <input
                ref={picker}
                type="file"
                accept="image/png,image/jpeg,image/webp"
                multiple
                hidden
                onChange={(e) => void upload(e.target.files)}
              />
              <button type="button" className="btn small" disabled={busy} onClick={() => picker.current?.click()}>
                {busy ? t("lock.uploading") : t("lock.add_images")}
              </button>
              {error && <div className="hint warn">{error}</div>}
              <div className="hint">{t("lock.wallpapers_help")}</div>
            </div>
          </div>

          {wallpapers.length > 1 && (
            <div className="row">
              <label htmlFor="lock-slideshow">{t("lock.slideshow")}</label>
              <div className="control inline">
                <input
                  id="lock-slideshow"
                  type="number"
                  min={1}
                  max={1440}
                  value={value.slideshow_minutes}
                  onChange={(e) => set("slideshow_minutes", Math.max(1, Number(e.target.value) || 1))}
                />
                <span className="muted">{t("lock.minutes")}</span>
              </div>
            </div>
          )}

          <div className="row">
            <label htmlFor="lock-dim">{t("lock.dim")}</label>
            <div className="control inline">
              <input
                id="lock-dim"
                type="range"
                min={0}
                max={80}
                step={5}
                value={value.dim}
                onChange={(e) => set("dim", Number(e.target.value))}
              />
              <span className="muted">{value.dim}%</span>
            </div>
          </div>

          <div className="row">
            <label htmlFor="lock-panel">{t("lock.panel")}</label>
            <div className="control">
              <div className="inline">
                <input
                  id="lock-panel"
                  type="range"
                  min={0}
                  max={90}
                  step={5}
                  value={value.panel}
                  onChange={(e) => set("panel", Number(e.target.value))}
                />
                <span className="muted">{value.panel ? `${value.panel}%` : t("lock.panel_none")}</span>
              </div>
              <div className="hint">{t("lock.panel_help")}</div>
            </div>
          </div>

          <div className="row">
            <label htmlFor="lock-clock">{t("lock.clock")}</label>
            <div className="control">
              <div className="inline">
                <select
                  id="lock-clock"
                  value={value.clock}
                  onChange={(e) => set("clock", e.target.value as LockDraft["clock"])}
                >
                  <option value="system">{t("lock.clock_system")}</option>
                  <option value="24h">{t("lock.clock_24h")}</option>
                  <option value="12h">{t("lock.clock_12h")}</option>
                </select>
                <label className="inline">
                  <input type="checkbox" checked={value.date} onChange={(e) => set("date", e.target.checked)} />
                  {t("lock.date")}
                </label>
                <label className="inline">
                  <input type="checkbox" checked={value.seconds} onChange={(e) => set("seconds", e.target.checked)} />
                  {t("lock.seconds")}
                </label>
              </div>
            </div>
          </div>

          <div className="row">
            <label htmlFor="lock-weather">{t("lock.weather")}</label>
            <div className="control">
              <div className="inline">
                <select
                  id="lock-weather"
                  value={value.weather}
                  onChange={(e) => set("weather", e.target.value as LockDraft["weather"])}
                >
                  {(["off", "now", "today", "hours", "days"] as const).map((mode) => (
                    <option key={mode} value={mode}>
                      {t(`lock.weather_${mode}`)}
                    </option>
                  ))}
                </select>
                <button type="button" className="btn small" onClick={() => setWeatherOpen(true)}>
                  {t("lock.weather_settings")}
                </button>
              </div>
              {value.weather !== "off" && weather && !weather.enabled ? (
                <div className="hint warn">{t("lock.weather_disabled")}</div>
              ) : (
                <div className="hint">
                  {weather?.name
                    ? t("lock.weather_place", { place: String(weather.name) })
                    : t("lock.weather_help")}
                </div>
              )}
              {weatherOpen && (
                <ModuleSettingsDialog
                  title={pick(weatherMeta?.name, "Weather")}
                  modules={["weather"]}
                  page={null}
                  onClose={() => setWeatherOpen(false)}
                />
              )}
            </div>
          </div>

          <div className="row">
            <label htmlFor="lock-quiet-start">{t("lock.quiet")}</label>
            <div className="control">
              <div className="inline">
                <input
                  id="lock-quiet-start"
                  type="time"
                  value={value.quiet_start}
                  onChange={(e) => set("quiet_start", e.target.value || "23:00")}
                />
                <span className="muted">{t("lock.until")}</span>
                <input
                  type="time"
                  value={value.quiet_end}
                  onChange={(e) => set("quiet_end", e.target.value || "08:00")}
                />
                <span className="muted">{t("lock.off_after")}</span>
                <input
                  type="number"
                  min={0}
                  max={720}
                  style={{ width: 80 }}
                  value={value.quiet_off_minutes}
                  onChange={(e) => set("quiet_off_minutes", Math.max(0, Number(e.target.value) || 0))}
                />
                <span className="muted">{t("lock.minutes")}</span>
              </div>
              <div className="hint">{t("lock.quiet_help")}</div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
