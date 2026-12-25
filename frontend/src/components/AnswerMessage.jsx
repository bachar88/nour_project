import { useEffect, useState } from "react";
import { api } from "../api.js";
import { Icon } from "./Icons.jsx";
import { BOOK_STYLE } from "../highlight.jsx";
import { useI18n } from "../i18n.jsx";

// Translations of Arabic texts, shared by all answers while the page is open: "lang|text" → translation.
const cache = new Map();
const listeners = new Set();   // every answer re-renders when a translation arrives

/** Translate Arabic `texts` into `lang` (en | fr) through /api/translate, once per text.
 *  Returns {text → translation | null (loading) | false (failed)}. Arabic interface: nothing to do. */
function useTranslations(texts, lang, enabled = true) {
  const [, setTick] = useState(0);
  const wanted = enabled && lang !== "ar" ? texts.filter(Boolean) : [];
  const key = wanted.join("\u0001");

  useEffect(() => {
    const refresh = () => setTick((n) => n + 1);
    listeners.add(refresh);
    return () => listeners.delete(refresh);
  }, []);

  useEffect(() => {
    const todo = [...new Set(wanted)].filter((t) => !cache.has(`${lang}|${t}`));
    if (!todo.length) return;
    todo.forEach((t) => cache.set(`${lang}|${t}`, null));
    api.translate(todo, lang)
      .then(({ translations }) => todo.forEach((t, i) => cache.set(`${lang}|${t}`, translations[i] || false)))
      .catch(() => todo.forEach((t) => cache.set(`${lang}|${t}`, false)))
      .finally(() => listeners.forEach((refresh) => refresh()));
  }, [key, lang]); // eslint-disable-line react-hooks/exhaustive-deps

  return Object.fromEntries(wanted.map((t) => [t, cache.get(`${lang}|${t}`) ?? null]));
}

export function Translation({ value }) {
  const { t } = useI18n();
  if (value === undefined) return null;
  return (
    <div className={`translation ${value ? "" : "muted"}`}>
      <p dir="auto">{value === null ? t("translating") : value === false ? t("translationFailed") : value}</p>
      {value && <small>{t("translationNote")}</small>}
    </div>
  );
}

function GroundingBadge({ found }) {
  const { t } = useI18n();
  return found ? (
    <span className="badge ok" title={t("ev.foundTitle")}>
      <Icon.Check width={14} height={14} /> {t("ev.found")}
    </span>
  ) : (
    <span className="badge warn" title={t("ev.missingTitle")}>
      <Icon.Alert width={14} height={14} /> {t("ev.missing")}
    </span>
  );
}

function EvidenceCard({ ev, passage, translation, onOpen }) {
  const { t } = useI18n();
  const bookKey = passage?.book_key;
  return (
    <article className={`source-card ${ev.found ? "" : "unverified"}`}>
      <header className="source-head">
        <span className={`tag ${BOOK_STYLE[bookKey] || "tag-maroon"}`}>{passage?.book || t("source")}</span>
        <GroundingBadge found={ev.found} />
      </header>
      <p className="source-text" dir="rtl" lang="ar">«{ev.quote}»</p>
      <Translation value={translation} />
      {passage && (
        <p className="source-meta">
          <bdi>{passage.author} — {passage.bab_title}</bdi> · {t("number")} {passage.unit_number}
        </p>
      )}
      {ev.found && ev.unit_key && (
        <div className="source-actions">
          <button className="btn btn-primary" onClick={() => onOpen({
            bookKey, babIndex: passage.bab_index, unitKey: ev.unit_key, spans: ev.spans,
          })}>
            <Icon.BookOpen width={16} height={16} /> {t("openInBook")}
          </button>
        </div>
      )}
    </article>
  );
}

const short = (text, n) => (text.length > n ? text.slice(0, n) + "…" : text);

export default function AnswerMessage({ result, onOpen, onSave, isSaved, children }) {
  const { t, lang } = useI18n();
  const [showSources, setShowSources] = useState(false);
  const abstained = Boolean(result.abstained);
  const translated = lang !== "ar";

  // Quotes: the answer already carries their translation when it was asked in this language.
  const fromAnswer = (ev) => (result.lang === lang && ev.translation) || null;
  const quoteTr = useTranslations(result.evidence.filter((ev) => !fromAnswer(ev)).map((ev) => ev.quote), lang);
  // Passages: translated when the list is opened (each translation is paid for on the server once).
  const passageTr = useTranslations(result.passages.map((p) => p.text), lang, showSources);

  return (
    <div className="msg assistant">
      {abstained ? (
        <div className="abstain">
          <Icon.BookOpen />
          <div>
            <strong>{t("abstain.title")}</strong>
            <p>{result.abstained === "retrieval" ? t("abstain.retrieval") : t("abstain.model")}</p>
          </div>
        </div>
      ) : (
        <>
          <p className="answer-text" dir="auto">{result.answer}</p>
          {result.grounding === "no_quote" && (
            <p className="note warn"><Icon.Alert width={16} height={16} /> {t("noQuote")}</p>
          )}
          {result.evidence.map((ev, i) => (
            <EvidenceCard key={i} ev={ev} passage={result.passages[(ev.passage || 1) - 1]} onOpen={onOpen}
                          translation={translated ? (fromAnswer(ev) ?? quoteTr[ev.quote]) : undefined} />
          ))}
        </>
      )}

      <footer className="msg-footer">
        {result.passages.length > 0 && (
          <button className="btn btn-ghost" onClick={() => setShowSources((v) => !v)} aria-expanded={showSources}>
            {t("passages", { n: result.passages.length })}
            <Icon.ChevronDown width={16} height={16} className={showSources ? "flip" : ""} />
          </button>
        )}
        {!abstained && (
          <button className={`btn btn-outline ${isSaved ? "saved" : ""}`} onClick={onSave}>
            {isSaved ? <Icon.BookmarkFilled width={16} height={16} /> : <Icon.Bookmark width={16} height={16} />}
            {isSaved ? t("saved") : t("save")}
          </button>
        )}
      </footer>

      {children}

      {showSources && (
        <ol className="passages">
          {result.passages.map((p, i) => (
            <li key={p.unit_key + i}>
              <div className="passage-head">
                <span className={`tag small ${BOOK_STYLE[p.book_key] || "tag-maroon"}`}>{p.book}</span>
                <span className="passage-bab" dir="rtl" lang="ar">{p.bab_title}</span>
                <span className="score" title={t("scoreTitle")}>{Math.round(p.score * 100)}%</span>
              </div>
              <p dir="rtl" lang="ar">{short(p.text, 320)}</p>
              {translated && (
                <Translation value={typeof passageTr[p.text] === "string" ? short(passageTr[p.text], 480)
                                                                           : passageTr[p.text]} />
              )}
              <button className="link" onClick={() => onOpen({ bookKey: p.book_key, babIndex: p.bab_index, unitKey: p.unit_key, spans: [] })}>
                {t("openInBook")}
              </button>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
