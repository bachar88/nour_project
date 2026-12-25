import { useState } from "react";
import { Icon } from "./Icons.jsx";
import { useI18n } from "../i18n.jsx";

// 👍 / 👎 under an answer. 👎 opens a small form: what was wrong + "pick the correct sentence"
// in the reader. Reports are stored for review; answers only change after a reviewer accepts them.
export default function FeedbackBar({ msg, picked, onPick, onClearPick, onSend }) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const state = msg.feedback; // undefined | "up" | "down"
  const canPick = msg.result.passages.length > 0;

  async function send(rating) {
    setBusy(true);
    setError("");
    try {
      await onSend(rating, rating === -1 ? { comment: comment.trim() || null, picked } : {});
      setOpen(false);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  if (state) {
    return (
      <p className="feedback-done">
        <Icon.Check width={14} height={14} />
        {state === "up" ? t("fb.thanksUp") : t("fb.thanksDown")}
      </p>
    );
  }

  return (
    <div className="feedback">
      <div className="feedback-row">
        <span className="muted">{t("fb.question")}</span>
        <button className="icon-btn" disabled={busy} onClick={() => send(1)} aria-label={t("fb.right")} title={t("fb.right")}>
          <Icon.ThumbUp width={18} height={18} />
        </button>
        <button className={`icon-btn ${open ? "active" : ""}`} disabled={busy} onClick={() => setOpen((v) => !v)}
                aria-label={t("fb.wrong")} title={t("fb.wrong")} aria-expanded={open}>
          <Icon.ThumbDown width={18} height={18} />
        </button>
      </div>

      {open && (
        <div className="feedback-form">
          <textarea rows={2} value={comment} maxLength={1000} onChange={(e) => setComment(e.target.value)}
                    placeholder={t("fb.comment")} aria-label={t("fb.commentLabel")} dir="auto" />
          {picked ? (
            <div className="picked">
              <span className="muted">{t("fb.picked")}</span>
              <p className="source-text" dir="rtl" lang="ar">«{picked.quote}»</p>
              <button className="link" onClick={onClearPick}>{t("fb.remove")}</button>
            </div>
          ) : canPick ? (
            <button className="btn btn-outline" onClick={onPick}>
              <Icon.Cursor width={16} height={16} /> {t("fb.pick")}
            </button>
          ) : null}
          {error && <p className="note warn"><Icon.Alert width={16} height={16} /> {error}</p>}
          <div className="feedback-actions">
            <button className="btn btn-primary" disabled={busy} onClick={() => send(-1)}>
              {busy ? t("fb.sending") : t("fb.send")}
            </button>
            <button className="btn btn-ghost" onClick={() => setOpen(false)}>{t("cancel")}</button>
          </div>
        </div>
      )}
    </div>
  );
}
