import React from "react";
import { Warning, Archive, Cpu } from "@phosphor-icons/react";

interface HeaderProps {
  currentTab: "fleet" | "test";
  onTabChange: (tab: "fleet" | "test") => void;
  liveDate: string;
  syncStatus: string;
  isServerDown: boolean;
}

export const Header: React.FC<HeaderProps> = ({
  currentTab,
  onTabChange,
  liveDate,
  syncStatus,
  isServerDown,
}) => {
  return (
    <>
      {isServerDown && (
        <div className="danger-banner" role="alert">
          <Warning size={20} weight="bold" />
          <span>تعذر الاتصال بالخادم. جاري محاولة إعادة الاتصال التلقائي...</span>
        </div>
      )}

      <header className="sanaa-banner">
        <div className="banner-content">
          <h1 className="banner-title">
            لوحة تحكم <em>أسطول السلال الذكية</em>
          </h1>
          <div className="banner-subtitle">
            <span>{liveDate}</span>
            <span>&bull;</span>
            <span>{syncStatus}</span>
          </div>
          <nav className="banner-nav" aria-label="التنقل الرئيسي">
            <button
              onClick={() => onTabChange("fleet")}
              className={`banner-link ${currentTab === "fleet" ? "active" : ""}`}
              style={{ cursor: "pointer", background: currentTab === "fleet" ? undefined : "transparent" }}
            >
              <Archive size={18} weight="duotone" />
              <span>لوحة الأسطول</span>
            </button>
            <button
              onClick={() => onTabChange("test")}
              className={`banner-link ${currentTab === "test" ? "active" : ""}`}
              style={{ cursor: "pointer", background: currentTab === "test" ? undefined : "transparent" }}
            >
              <Cpu size={18} weight="duotone" />
              <span>فحص العتاد والتشخيص</span>
            </button>
          </nav>
        </div>

        <div className="banner-logo-panel">
          <img
            src="/img/sanaa-logo.png"
            alt="شعار صَنْعَة SANAA"
            className="banner-logo-img"
            onError={(e) => {
              const target = e.target as HTMLElement;
              target.style.display = "none";
              if (target.parentElement) {
                target.parentElement.innerHTML =
                  '<div style="font-weight:900; font-size:22px; color:var(--g8); white-space:nowrap;">صَنْعَة | SANAA</div>';
              }
            }}
          />
        </div>
      </header>
    </>
  );
};
