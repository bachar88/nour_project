import { useEffect, useRef, useState } from "react";
import { Icon } from "./Icons.jsx";
import AnswerMessage from "./AnswerMessage.jsx";
import FeedbackBar from "./FeedbackBar.jsx";
import { SUGGESTIONS, useI18n } from "../i18n.jsx";

export default function ChatPanel({
  messages, loading, onAsk, madhahib, madhhab, onMadhhab, onOpen, onSave, savedIds,
  picks = {}, onPick, onClearPick, onFeedback,
}) {
  const { t, lang, locale } = useI18n();
  const time = (iso) => new Date(iso).toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit" });
  const [draft, setDraft] = useState("");
  const endRef = useRef(null);
  const [before, risala, middle, akhdari, after] = t("chat.emptyText");

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages.length, loading]);

  function submit(e) {
    e?.preventDefault();
    const q = draft.trim();
    if (q.length < 2 || loading) return;
    onAsk(q);
    setDraft("");
  }

  return (
    <section className="panel chat">
      <div className="chips" role="tablist" aria-label={t("chat.madhhab")}>
        {madhahib.map((m) => (
          <button key={m.key} role="tab" aria-selected={madhhab === m.key}
                  className={`chip ${madhhab === m.key ? "active" : ""}`}
                  disabled={!m.available} onClick={() => onMadhhab(m.key)}
                  title={m.available ? "" : t("chat.soon")}>
            {t(`madhhab.${m.key}`)}{!m.available && <small> · {t("chat.soon")}</small>}
          </button>
        ))}
      </div>

      <div className="messages">
        {messages.length === 0 && (
          <div className="empty">
            <Icon.Lantern width={56} height={56} className="empty-icon" />
            <h2>{t("chat.emptyTitle")}</h2>
            <p>{before}<b>{risala}</b>{middle}<b>{akhdari}</b>{after}</p>
            <div className="suggestions">
              {SUGGESTIONS.map((s) => (
                <button key={s.ar} className="suggestion" onClick={() => onAsk(s.ar, s[lang] || s.ar)}>{s[lang] || s.ar}</button>
              ))}
            </div>
          </div>
        )}

        {messages.map((m) => {
          if (m.role === "user") {
            return (
              <div key={m.id} className="msg user">
                <div className="bubble" dir="auto">{m.text}</div>
                <time>{time(m.time)}</time>
              </div>
            );
          }
          if (m.role === "error") {
            return (
              <div key={m.id} className="msg error"><Icon.Alert /> {m.text}</div>
            );
          }
          return (
            <AnswerMessage key={m.id} result={m.result} onOpen={onOpen}
                           onSave={() => onSave(m)} isSaved={savedIds.has(m.id)}>
              <FeedbackBar msg={m} picked={picks[m.id]} onPick={() => onPick(m)}
                           onClearPick={() => onClearPick(m.id)}
                           onSend={(rating, extra) => onFeedback(m, rating, extra)} />
            </AnswerMessage>
          );
        })}

        {loading && (
          <div className="msg assistant typing" aria-live="polite">
            <span className="dots"><i /><i /><i /></span> {t("chat.typing")}
          </div>
        )}
        <div ref={endRef} />
      </div>

      <form className="composer" onSubmit={submit}>
        <textarea rows={1} value={draft} placeholder={t("chat.placeholder")} dir="auto"
                  onChange={(e) => setDraft(e.target.value)}
                  onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) submit(e); }}
                  aria-label={t("chat.input")} />
        <button className="send" type="submit" disabled={loading || draft.trim().length < 2} aria-label={t("chat.send")}>
          <Icon.Send className="ltr-mirror" />
        </button>
      </form>
    </section>
  );
}
