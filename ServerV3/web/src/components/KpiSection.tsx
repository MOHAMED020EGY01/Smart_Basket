import React from "react";
import { Recycle, WifiHigh, WarningOctagon, WifiSlash, TrendUp } from "@phosphor-icons/react";
import { Basket, FleetSummary } from "../types";

interface KpiProps {
  summary: FleetSummary | null;
  baskets: Basket[];
}

export const KpiSection: React.FC<KpiProps> = ({ summary, baskets }) => {
  const totalBaskets = baskets.length;
  const onlineBaskets = baskets.filter((b) => b.is_online || b.online).length;
  const fullBaskets = baskets.filter((b) => (b.fill_pct || 0) >= 90).length;
  const offlineBaskets = totalBaskets - onlineBaskets;

  const totalAccepted = baskets.reduce(
    (acc, b) => acc + (b.count_door1 || 0) + (b.count_door2 || 0) + (b.count_door3 || 0),
    0
  );
  const totalRejected = baskets.reduce((acc, b) => acc + (b.count_reject || 0), 0);
  const totalItems = totalAccepted + totalRejected;
  const acceptanceRate = totalItems > 0 ? Math.round((totalAccepted / totalItems) * 100) : 100;

  return (
    <section aria-labelledby="sec-01-title">
      <div className="section-header">
        <div className="sec-num">01</div>
        <div className="sec-en">OVERVIEW</div>
        <h2 id="sec-01-title" className="sec-ar">
          نظرة عامة
        </h2>
        <div className="sec-rule"></div>
      </div>

      <div className="overview-kpis">
        <div className="kpi-card">
          <div className="kpi-badge badge-items">
            <Recycle size={28} weight="duotone" />
          </div>
          <div className="kpi-data">
            <span className="kpi-label">المفرزات اليوم</span>
            <div style={{ display: "flex", alignItems: "baseline", gap: "6px" }}>
              <span className="kpi-num num-neutral">{summary?.items_today ?? totalAccepted}</span>
              <span style={{ fontSize: "12px", color: "var(--leaf)", display: "inline-flex", alignItems: "center", gap: "2px", fontWeight: 700 }}>
                <TrendUp size={14} weight="bold" /> +12%
              </span>
            </div>
            <span className="kpi-sub">عنصر تم تصنيفه وفرزه</span>
          </div>
        </div>

        <div className="kpi-card">
          <div className="kpi-badge badge-online">
            <WifiHigh size={28} weight="duotone" />
          </div>
          <div className="kpi-data">
            <span className="kpi-label">السلال المتصلة</span>
            <span className="kpi-num num-online">
              {onlineBaskets} / {totalBaskets}
            </span>
            <span className="kpi-sub">تعمل وترسل تحديثات</span>
          </div>
        </div>

        <div className={`kpi-card ${fullBaskets > 0 ? "has-problem-full" : ""}`}>
          <div className="kpi-badge badge-full">
            <WarningOctagon size={28} weight="duotone" />
          </div>
          <div className="kpi-data">
            <span className="kpi-label">تحتاج تفريغ (حرجة)</span>
            <span className="kpi-num num-full">{fullBaskets}</span>
            <span className="kpi-sub">تجاوزت سعة الامتلاء 90%</span>
          </div>
        </div>

        <div className={`kpi-card ${offlineBaskets > 0 ? "has-problem-offline" : ""}`}>
          <div className="kpi-badge badge-offline">
            <WifiSlash size={28} weight="duotone" />
          </div>
          <div className="kpi-data">
            <span className="kpi-label">سلال غير متصلة</span>
            <span className="kpi-num num-danger">{offlineBaskets}</span>
            <span className="kpi-sub">انقطع اتصالها بالخادم</span>
          </div>
        </div>
      </div>

      <div className="highlight-bar">
        <div className="hl-item">
          <span className="hl-label">معدل قبول الفرز</span>
          <span className="hl-num">{acceptanceRate}%</span>
        </div>
        <div className="hl-item">
          <span className="hl-label">العناصر المقبولة</span>
          <span className="hl-num">{totalAccepted}</span>
        </div>
        <div className="hl-item">
          <span className="hl-label">العناصر المرفوضة</span>
          <span className="hl-num">{totalRejected}</span>
        </div>
        <div className="hl-item">
          <span className="hl-label">آخر مزامنة للأسطول</span>
          <span className="hl-num mono-val" style={{ fontSize: "20px" }}>
            {summary?.server_time
              ? new Date(summary.server_time * 1000).toLocaleTimeString("en-US", { hour12: false })
              : "الآن"}
          </span>
        </div>
      </div>
    </section>
  );
};
