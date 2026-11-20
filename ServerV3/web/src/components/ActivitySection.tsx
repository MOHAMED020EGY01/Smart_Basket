import React from "react";
import { Icon } from "./SvgIcons";
import { HistoryPoint, FleetEvent } from "../types";

interface ActivityProps {
  historyData: HistoryPoint[];
  events: FleetEvent[];
}

export const ActivitySection: React.FC<ActivityProps> = ({ historyData, events }) => {
  const maxBarValue = Math.max(...(historyData?.map((d) => d.total || 0) || [1]), 10);

  return (
    <section aria-labelledby="sec-03-title">
      <div className="section-header">
        <div className="sec-num">03</div>
        <div className="sec-en">ACTIVITY</div>
        <h2 id="sec-03-title" className="sec-ar">
          النشاط والإحصائيات
        </h2>
        <div className="sec-rule"></div>
      </div>

      <div className="activity-grid">
        {/* Hourly Bars Card */}
        <div className="sanaa-card">
          <div className="card-header-strip">
            <div className="card-header-title">
              <Icon name="bars" />
              <span>معدل الفرز خلال 24 ساعة الماضية</span>
            </div>
            <div className="card-header-caption">تحديث ساعي تراكمي</div>
          </div>
          <div className="card-body">
            <div className="hourly-chart-box" style={{ height: "220px", display: "flex", alignItems: "flex-end", gap: "8px", padding: "16px 8px" }}>
              {(historyData || []).map((h, i) => {
                const heightPct = Math.min(100, Math.max(8, ((h.total || 0) / maxBarValue) * 100));
                return (
                  <div
                    key={i}
                    style={{
                      flex: 1,
                      display: "flex",
                      flexDirection: "column",
                      alignItems: "center",
                      height: "100%",
                      justifyContent: "flex-end",
                    }}
                    title={`${h.hour}: ${h.total || 0} عنصر`}
                  >
                    <div
                      style={{
                        width: "100%",
                        height: `${heightPct}%`,
                        background: h.total > 0 ? "var(--g8, #27272A)" : "var(--line, #E5E7EB)",
                        borderRadius: "4px 4px 0 0",
                        transition: "height 0.3s ease",
                      }}
                    />
                    <span style={{ fontSize: "10px", color: "var(--dim, #71717A)", marginTop: "6px" }}>
                      {h.hour}
                    </span>
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        {/* Events Log Card */}
        <div className="sanaa-card">
          <div className="card-header-strip">
            <div className="card-header-title">
              <Icon name="list" />
              <span>سجل الأحداث المباشر (Audit Log)</span>
            </div>
          </div>
          <div className="card-body">
            <div className="events-box" style={{ maxHeight: "240px", overflowY: "auto" }}>
              {events && events.length > 0 ? (
                events.map((ev, idx) => {
                  let dotColor = "var(--dim)";
                  let desc = `حدث (${ev.kind})`;

                  if (ev.kind === "sort") {
                    if (ev.cls === "can") {
                      dotColor = "var(--color-can)";
                      desc = `فرز علبة معدنية (+${ev.delta || 1})`;
                    } else if (ev.cls === "glass") {
                      dotColor = "var(--color-glass)";
                      desc = `فرز قارورة زجاجية (+${ev.delta || 1})`;
                    } else if (ev.cls === "bottle") {
                      dotColor = "var(--color-bottle)";
                      desc = `فرز زجاجة (+${ev.delta || 1})`;
                    }
                  } else if (ev.kind === "reject") {
                    dotColor = "var(--danger)";
                    desc = `رفض عنصر غير مصنف (+${ev.delta || 1})`;
                  } else if (ev.kind === "boot") {
                    dotColor = "#718096";
                    desc = `إعادة تشغيل الجهاز (Boot #${ev.value || 1})`;
                  }

                  const timeStr = ev.ts ? new Date(ev.ts * 1000).toLocaleTimeString("ar-EG") : "";

                  return (
                    <div
                      key={idx}
                      style={{
                        display: "flex",
                        alignItems: "center",
                        gap: "12px",
                        padding: "8px 12px",
                        borderBottom: "1px solid var(--line, #E5E7EB)",
                        fontSize: "13px",
                      }}
                    >
                      <span
                        style={{
                          width: "8px",
                          height: "8px",
                          borderRadius: "50%",
                          background: dotColor,
                          flexShrink: 0,
                        }}
                      />
                      <span style={{ flex: 1, fontWeight: 600 }}>{desc}</span>
                      <span className="mono-val" style={{ fontSize: "11px", color: "var(--dim)" }}>
                        {timeStr}
                      </span>
                    </div>
                  );
                })
              ) : (
                <div style={{ textAlign: "center", color: "var(--dim)", padding: "24px" }}>
                  لا توجد أحداث مسجلة مؤخراً
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
};
