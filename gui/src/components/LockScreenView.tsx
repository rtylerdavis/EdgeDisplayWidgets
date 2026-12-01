import { useMemo } from "react";
import { useTranslation } from "react-i18next";

import { useDraft } from "../lib/useDraft";
import { useStore } from "../store";
import { type LockDraft, LockScreenCard, lockDraftOf } from "./LockScreenCard";
import { SaveBar } from "./SaveBar";

/**
 * The Edge's lock screen, a tab of its own: what it shows while the PC is
 * locked, and the quiet hours in which it goes dark.
 */
export function LockScreenView() {
  const { t } = useTranslation();
  const settings = useStore((s) => s.settings);
  const saveSettings = useStore((s) => s.saveSettings);
  // Memoised: a draft source rebuilt on every render would look like a change.
  const upstream: LockDraft | null = useMemo(
    () => (settings ? lockDraftOf(settings.lock_screen) : null),
    [settings],
  );
  const { draft, dirty, state, edit, reset, save } = useDraft(upstream);
  if (!draft) return null;

  return (
    <div className="view">
      <div className="view-head">
        <h2>{t("lock.title")}</h2>
        <p>{t("lock.help")}</p>
      </div>

      <LockScreenCard value={draft} onChange={(next) => edit(() => next)} />

      <SaveBar
        dirty={dirty}
        state={state}
        onReset={reset}
        onSave={() =>
          void save(async (value: LockDraft) => {
            await saveSettings({ lock_screen: value });
          })
        }
      />
    </div>
  );
}
