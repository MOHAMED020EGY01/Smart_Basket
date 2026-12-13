import React from "react";
import { ChartBar, ListDashes } from "@phosphor-icons/react";
import { HistoryPoint, FleetEvent } from "../types";

interface ActivityProps {
  historyData: HistoryPoint[];
  events: FleetEvent[];
}

const formatHistoryHour = (timestamp: number): string =>
  new Date(timestamp * 1000).toLocaleTimeString("en-GB", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });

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
              <ChartBar size={22} weight="duotone" />
              <span>معدل الفرز خلال 24 ساعة الماضية</span>
            </div>
            <div className="card-header-caption">تحديث ساعي تراكمي</div>
          </div>
          <div className="card-body">
            {!historyData || historyData.length === 0 || historyData.every((h) => !h.total) ? (
              <div style={{ textAlign: "center", padding: "48px 16px", color: "var(--dim)", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center" }}>
                <ChartBar size={42} weight="duotone" color="var(--dim)" style={{ marginBottom: "8px", opacity: 0.7 }} />
                <div style={{ fontSize: "15px", fontWeight: 600 }}>لا توجد بيانات خلال آخر 24 ساعة</div>
              </div>
            ) : (
              <div className="hourly-chart-box" style={{ overflowX: "auto", WebkitOverflowScrolling: "touch" }}>
                <div style={{ height: "220px", display: "flex", alignItems: "flex-end", gap: "8px", padding: "16px 8px", minWidth: "520px" }}>
                  {historyData.map((h, i) => {
                    const heightPct = Math.min(100, Math.max(8, ((h.total || 0) / maxBarValue) * 100));
                    const hourLabel = formatHistoryHour(h.timestamp);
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
                        title={`${hourLabel}: ${h.total || 0} عنصر`}
                      >
                        <div
                          style={{
                            width: "100%",
                            height: `${heightPct}%`,
                            background: h.total > 0 ? "var(--g8)" : "#cbd5e1",
                            borderRadius: "4px 4px 0 0",
                            transition: "height 0.3s ease",
                          }}
                        />
                        <span className="mono-val" style={{ fontSize: "12px", color: "var(--dim)", marginTop: "6px" }}>
                          {hourLabel}
                        </span>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Events Log Card */}
        <div className="sanaa-card">
          <div className="card-header-strip">
            <div className="card-header-title">
              <ListDashes size={22} weight="duotone" />
              <span>سجل الأحداث المباشر (Audit Log)</span>
            </div>
          </div>
          <div className="card-body">
            <div className="events-box" style={{ maxHeight: "240px", overflowY: "auto" }}>
              {events && events.length > 0 ? (
                events.map((ev, idx) => {
                  let dotColor = "var(--dim)";
                  let desc = `حدث (${ev.kind})`;

                  if (ev.kind === "sort" || ev.kind?.startsWith("item_")) {
                    if (ev.cls === "door1" || ev.kind === "item_door1") {
                      dotColor = "var(--color-door1)";
                      desc = `إيداع الباب الأول (+${ev.delta || ev.value || 1})`;
                    } else if (ev.cls === "door2" || ev.kind === "item_door2") {
                      dotColor = "var(--color-door2)";
                      desc = `إيداع الباب الثاني (+${ev.delta || ev.value || 1})`;
                    } else if (ev.cls === "door3" || ev.kind === "item_door3") {
                      dotColor = "var(--color-door3)";
                      desc = `إيداع الباب الثالث (+${ev.delta || ev.value || 1})`;
                    }
                  } else if (ev.kind === "reject") {
                    dotColor = "var(--danger)";
                    desc = `رفض عنصر غير مصنف (+${ev.delta || 1})`;
                  } else if (ev.kind === "boot") {
                    dotColor = "#718096";
                    desc = `إعادة تشغيل الجهاز (Boot #${ev.value || 1})`;
                  }

                  const timeStr = ev.ts ? new Date(ev.ts * 1000).toLocaleTimeString("en-US", { hour12: false }) : "";

                  return (
                    <div
                      key={idx}
                      style={{
                        display: "flex",
                        alignItems: "center",
                        gap: "12px",
                        padding: "8px 12px",
                        borderBottom: "1px solid var(--line)",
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
