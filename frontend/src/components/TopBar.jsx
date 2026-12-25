import { useState } from "react";
import { Icon } from "./Icons.jsx";
import { LANGS, useI18n } from "../i18n.jsx";

export default function TopBar({ onSearch, health }) {
  const { t, lang, setLang } = useI18n();
  const [q, setQ] = useState("");

  function submit(e) {
    e.preventDefault();
    if (q.trim().length < 2) return;
    onSearch(q.trim());
    setQ("");
  }

  return (
    <header className="topbar">
      <form className="search" onSubmit={submit} role="search">
        <Icon.Search />
        <input value={q} onChange={(e) => setQ(e.target.value)}
               placeholder={t("search.placeholder")} aria-label={t("search.label")} />
      </form>
      <label className="lang-select">
        <Icon.Globe width={18} height={18} aria-hidden="true" />
        <span className="sr-only">{t("lang.label")}</span>
        <select value={lang} onChange={(e) => setLang(e.target.value)} aria-label={t("lang.label")}>
          {LANGS.map((l) => <option key={l.code} value={l.code}>{l.label}</option>)}
        </select>
      </label>
      <div className="status">
        {health === null && <span className="pill muted">{t("status.connecting")}</span>}
        {health === false && <span className="pill danger">{t("status.offline")}</span>}
        {health?.demo && <span className="pill warn" title={t("status.demoTitle")}>{t("status.demo")}</span>}
        {health?.preview && (
          <span className="pill warn" title={t("status.previewTitle")}>{t("status.preview")}</span>
        )}
        {health?.status === "misconfigured" && (
          <span className="pill danger" title={t("status.missing", { vars: (health.missing || []).join(", ") })}>
            {t("status.misconfigured")}
          </span>
        )}
        {health && !health.demo && !health.preview && health.status === "ok" && (
          <span className="pill ok">{t("status.connected")} · {health.llm.replace(/^openai\//, "")}</span>
        )}
      </div>
    </header>
  );
}
