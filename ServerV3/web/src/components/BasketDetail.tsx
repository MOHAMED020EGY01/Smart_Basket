import React from "react";
import { Icon } from "./SvgIcons";
import { Basket } from "../types";

interface DetailProps {
  basket: Basket | undefined;
  onMarkEmptied: (id: string) => void;
}

export const BasketDetail: React.FC<DetailProps> = ({ basket, onMarkEmptied }) => {
  if (!basket) {
    return (
      <div className="sanaa-card">
        <div className="card-body" style={{ textAlign: "center", padding: "48px", color: "var(--dim)" }}>
          اختر سلة من القائمة لعرض تفاصيلها
        </div>
      </div>
    );
  }

  const isOnline = basket.is_online || basket.online;
  const isHigh =
    (basket.fill_can || 0) >= 80 ||
    (basket.fill_glass || 0) >= 80 ||
    (basket.fill_bottle || 0) >= 80;

  const renderGauge = (label: string, pct: number | undefined, count: number, capacity: number, color: string) => {
    const radius = 46;
    const circ = 2 * Math.PI * radius; // ~289.02
    const safePct = Math.min(100, Math.max(0, pct || 0));
    const offset = circ - (safePct / 100) * circ;

    return (
      <div className="ring-box">
        <div className="ring-svg-wrapper">
          <svg className="ring-svg" viewBox="0 0 110 110" role="img" aria-label={label}>
            <circle className="ring-bg" cx="55" cy="55" r={radius} />
            <circle
              className="ring-progress"
              cx="55"
              cy="55"
              r={radius}
              stroke={color}
              strokeDasharray={circ}
              strokeDashoffset={offset}
              style={{ transition: "stroke-dashoffset 0.5s ease" }}
            />
          </svg>
          <div className="ring-center-pct">{Math.round(safePct)}%</div>
        </div>
        <div className="ring-title" style={{ color }}>
          {label}
        </div>
        <div className="ring-count">
          {count || 0} / {capacity || 5}
        </div>
      </div>
    );
  };

  const classNamesAr: Record<string, string> = {
    can: "علب معدنية (CAN)",
    glass: "زجاج (GLASS)",
    bottle: "زجاجات (BOTTLE)",
    reject: "عنصر مرفوض (REJECT)",
    error: "خطأ تصنيف (ERROR)",
  };

  const lastItemText = basket.last_item_class
    ? classNamesAr[basket.last_item_class] || basket.last_item_class
    : "لا يوجد بعد";

  return (
    <div className="sanaa-card" id="basket-detail-card">
      <div className="card-header-strip">
        <div className="card-header-title">
          <Icon name="box" />
          <span>تفاصيل السلة ({basket.name || basket.id})</span>
        </div>
        <span className={`status-chip ${isOnline ? "online" : "offline"}`}>
          {isOnline ? "متصل" : "غير متصل"}
        </span>
      </div>

      <div className="card-body">
        {isHigh && (
          <div className="gold-note-bar" style={{ display: "flex", gap: "8px", alignItems: "center" }}>
            <Icon name="warning" />
            <span>تنبيه: اقتربت إحدى حاويات السلة من السعة القصوى (&gt;=80%). يُرجى الجدولة للتفريغ.</span>
          </div>
        )}

        {/* 3 Ring Gauges for CAN, GLASS, BOTTLE */}
        <div className="detail-rings-container">
          {renderGauge(
            "العلب (CAN)",
            basket.fill_can,
            basket.count_can,
            basket.capacity_can,
            "var(--color-can)"
          )}
          {renderGauge(
            "الزجاج (GLASS)",
            basket.fill_glass,
            basket.count_glass,
            basket.capacity_glass,
            "var(--color-glass)"
          )}
          {renderGauge(
            "الزجاجات (BOTTLE)",
            basket.fill_bottle,
            basket.count_bottle,
            basket.capacity_bottle,
            "var(--color-bottle)"
          )}
        </div>

        {/* Spec Rows */}
        <div className="specs-list">
          <div className="spec-row">
            <span className="spec-name">آخر عنصر تم فرزه:</span>
            <span className="spec-val">{lastItemText}</span>
          </div>
          <div className="spec-row">
            <span className="spec-name">مدة التشغيل الحالية:</span>
            <span className="spec-val mono-val">
              {basket.uptime_s ? `${Math.round(basket.uptime_s / 60)} دقيقة` : "-"}
            </span>
          </div>
          <div className="spec-row">
            <span className="spec-name">إشارة الواي فاي (RSSI):</span>
            <span className="spec-val mono-val">{basket.rssi ? `${basket.rssi} dBm` : "-"}</span>
          </div>
          <div className="spec-row">
            <span className="spec-name">إصدار الفيرموير:</span>
            <span className="spec-val mono-val">{basket.fw_version || "3.0.0"}</span>
          </div>
        </div>

        {/* Action Button */}
        <button
          className="btn"
          style={{ width: "100%", marginTop: "16px" }}
          onClick={() => onMarkEmptied(basket.id)}
        >
          <Icon name="arrow-down-into-box" />
          <span>تم التفريغ (Mark Emptied)</span>
        </button>
      </div>
    </div>
  );
};
