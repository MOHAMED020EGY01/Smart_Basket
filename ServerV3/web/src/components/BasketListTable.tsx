import React from "react";
import { Icon } from "./SvgIcons";
import { Basket } from "../types";

interface TableProps {
  baskets: Basket[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  filter: string;
  setFilter: (f: string) => void;
  sortKey: string;
  setSortKey: (k: string) => void;
}

export const BasketListTable: React.FC<TableProps> = ({
  baskets,
  selectedId,
  onSelect,
  filter,
  setFilter,
  sortKey,
  setSortKey,
}) => {
  const filteredBaskets = baskets.filter((b) => {
    const isOnline = b.is_online || b.online;
    const isFull = (b.fill_pct || 0) >= 90;
    if (filter === "online") return isOnline;
    if (filter === "offline") return !isOnline;
    if (filter === "full") return isFull;
    return true;
  });

  const sortedBaskets = [...filteredBaskets].sort((a, b) => {
    if (sortKey === "fill_desc") {
      const maxA = Math.max(a.fill_can || 0, a.fill_glass || 0, a.fill_bottle || 0);
      const maxB = Math.max(b.fill_can || 0, b.fill_glass || 0, b.fill_bottle || 0);
      return maxB - maxA;
    }
    return (b.last_seen || 0) - (a.last_seen || 0);
  });

  return (
    <div className="sanaa-card">
      <div className="card-header-strip">
        <div className="card-header-title">
          <Icon name="list" />
          <span>قائمة السلال</span>
        </div>
        <div className="table-controls">
          <div className="filter-scroll-wrapper">
            <div className="segmented-group" role="group" aria-label="تصفية الحالة">
              {["all", "online", "full", "offline"].map((f) => (
                <button
                  key={f}
                  className={`seg-btn ${filter === f ? "active" : ""}`}
                  onClick={() => setFilter(f)}
                >
                  {f === "all"
                    ? "الكل"
                    : f === "online"
                    ? "متصلة"
                    : f === "full"
                    ? "ممتلئة"
                    : "غير متصلة"}
                </button>
              ))}
            </div>
          </div>

          <div className="sort-controls">
            <div className="segmented-group sort-desktop" role="group" aria-label="ترتيب السلال">
              <button
                className={`seg-btn ${sortKey === "last_seen" ? "active" : ""}`}
                onClick={() => setSortKey("last_seen")}
              >
                الأحدث
              </button>
              <button
                className={`seg-btn ${sortKey === "fill_desc" ? "active" : ""}`}
                onClick={() => setSortKey("fill_desc")}
              >
                الامتلاء
              </button>
            </div>
          </div>
        </div>
      </div>

      <div className="card-body" style={{ padding: 0 }}>
        <div className="basket-table-wrapper">
          <table className="basket-table" id="baskets-table">
            <thead>
              <tr>
                <th>السلة (Basket)</th>
                <th>الحالة</th>
                <th>مستويات الامتلاء (C | G | B)</th>
                <th className="col-max-pct">أعلى نسبة</th>
                <th>آخر ظهور</th>
              </tr>
            </thead>
            <tbody>
              {sortedBaskets.map((b) => {
                const isSelected = b.id === selectedId;
                const isOnline = b.is_online || b.online;
                const canFill = Math.min(100, Math.round(b.fill_can || 0));
                const glassFill = Math.min(100, Math.round(b.fill_glass || 0));
                const bottleFill = Math.min(100, Math.round(b.fill_bottle || 0));
                const maxFill = Math.max(canFill, glassFill, bottleFill);

                const getBarClass = (fill: number, baseClass: string) => {
                  if (fill >= 90) return "fill-danger";
                  if (fill >= 80) return "fill-warn";
                  return baseClass;
                };

                return (
                  <tr
                    key={b.id}
                    className={isSelected ? "selected-row" : ""}
                    onClick={() => onSelect(b.id)}
                    style={{ cursor: "pointer" }}
                  >
                    <td>
                      <div className="basket-cell-name">
                        <strong>{b.name || b.id}</strong>
                        <span className="mono-val" style={{ fontSize: "11px", color: "var(--dim)" }}>
                          {b.ip || "192.168.x.x"}
                        </span>
                      </div>
                    </td>
                    <td>
                      <span className={`status-chip ${isOnline ? "online" : "offline"}`}>
                        {isOnline ? "متصل" : "غير متصل"}
                      </span>
                    </td>
                    <td>
                      <div className="mini-bars-group" style={{ display: "flex", gap: "6px" }}>
                        <div className="single-bar-track" title={`Can: ${canFill}%`}>
                          <div
                            className={`single-bar-fill ${getBarClass(canFill, "fill-can")}`}
                            style={{ width: `${canFill}%` }}
                          />
                        </div>
                        <div className="single-bar-track" title={`Glass: ${glassFill}%`}>
                          <div
                            className={`single-bar-fill ${getBarClass(glassFill, "fill-glass")}`}
                            style={{ width: `${glassFill}%` }}
                          />
                        </div>
                        <div className="single-bar-track" title={`Bottle: ${bottleFill}%`}>
                          <div
                            className={`single-bar-fill ${getBarClass(bottleFill, "fill-bottle")}`}
                            style={{ width: `${bottleFill}%` }}
                          />
                        </div>
                      </div>
                    </td>
                    <td className="col-max-pct">
                      <strong
                        style={{
                          color:
                            maxFill >= 90
                              ? "var(--danger)"
                              : maxFill >= 80
                              ? "var(--warning)"
                              : "var(--g8)",
                        }}
                      >
                        {maxFill}%
                      </strong>
                    </td>
                    <td style={{ fontSize: "12px", color: "var(--dim)" }}>
                      {b.seconds_since_seen != null
                        ? b.seconds_since_seen < 60
                          ? "الآن"
                          : `${Math.round(b.seconds_since_seen / 60)} دقيقة`
                        : "غير متوفر"}
                    </td>
                  </tr>
                );
              })}
              {sortedBaskets.length === 0 && (
                <tr>
                  <td colSpan={5} style={{ textAlign: "center", padding: "24px", color: "var(--dim)" }}>
                    لا توجد سلال مطابقة للتصفية المحددة.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
