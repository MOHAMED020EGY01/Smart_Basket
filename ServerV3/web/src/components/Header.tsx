import React from "react";
import { Icon } from "./SvgIcons";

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
          <Icon name="warning" />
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
              style={{ background: "transparent", border: "none", cursor: "pointer" }}
            >
              <Icon name="box" />
              <span>لوحة الأسطول</span>
            </button>
            <button
              onClick={() => onTabChange("test")}
              className={`banner-link ${currentTab === "test" ? "active" : ""}`}
              style={{ background: "transparent", border: "none", cursor: "pointer" }}
            >
              <Icon name="chip" />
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
