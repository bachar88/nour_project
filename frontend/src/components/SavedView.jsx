import { Icon } from "./Icons.jsx";
import { BOOK_STYLE } from "../highlight.jsx";
import { useI18n } from "../i18n.jsx";
import { Translation } from "./AnswerMessage.jsx";

export default function SavedView({ saved, onOpen, onRemove }) {
  const { t, locale } = useI18n();
  return (
    <section className="panel saved">
      <h2 className="panel-title"><Icon.Bookmark /> {t("saved.title")}</h2>
      {saved.length === 0 && (
        <div className="empty small">
          <p>{t("saved.empty")}</p>
        </div>
      )}
      <div className="saved-list">
        {saved.map((item) => (
          <article key={item.id} className="saved-card">
            <header>
              <h3 dir="auto">{item.shown || item.question}</h3>
              <button className="icon-btn" onClick={() => onRemove(item.id)} aria-label={t("saved.remove")}>
                <Icon.Trash width={18} height={18} />
              </button>
            </header>
            <p className="answer-text" dir="auto">{item.result.answer}</p>
            {item.result.evidence.filter((e) => e.found).map((ev, i) => {
              const p = item.result.passages[(ev.passage || 1) - 1];
              return (
                <div key={i} className="saved-ev">
                  <span className={`tag small ${BOOK_STYLE[p?.book_key] || "tag-maroon"}`}>{p?.book}</span>
                  <p className="source-text" dir="rtl" lang="ar">«{ev.quote}»</p>
                  {ev.translation && <Translation value={ev.translation} />}
                  <button className="link" onClick={() => onOpen({
                    bookKey: p.book_key, babIndex: p.bab_index, unitKey: ev.unit_key, spans: ev.spans,
                  })}>{t("openInBook")}</button>
                </div>
              );
            })}
            <time>{new Date(item.time).toLocaleDateString(locale)}</time>
          </article>
        ))}
      </div>
    </section>
  );
}
