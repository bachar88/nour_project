import { Icon } from "./Icons.jsx";
import { useI18n } from "../i18n.jsx";

const NAV = [
  { key: "chat", label: "nav.chat", icon: Icon.Chat },
  { key: "library", label: "nav.library", icon: Icon.Library },
  { key: "saved", label: "nav.saved", icon: Icon.Bookmark },
];

export default function Sidebar({ view, onChange, savedCount, onNewChat }) {
  const { t } = useI18n();
  return (
    <aside className="sidebar">
      <div className="brand">
        <Icon.Lantern className="brand-icon" width={46} height={46} />
        <span className="brand-name">{t("brand")}</span>
      </div>

      <nav className="nav">
        {NAV.map(({ key, label, icon: I }) => (
          <button key={key} className={`nav-item ${view === key ? "active" : ""}`}
                  onClick={() => onChange(key)} aria-current={view === key ? "page" : undefined}>
            <I />
            <span>{t(label)}</span>
            {key === "saved" && savedCount > 0 && <span className="nav-count">{savedCount}</span>}
          </button>
        ))}
      </nav>

      <button className="new-chat" onClick={onNewChat}>
        <Icon.Plus width={18} height={18} />
        <span>{t("newChat")}</span>
      </button>

      <div className="sidebar-footer">
        <div className="avatar"><Icon.User /></div>
        <div className="footer-text">
          <span>{t("footer.madhhab")}</span>
          <small>{t("footer.book")}</small>
        </div>
      </div>
    </aside>
  );
}
