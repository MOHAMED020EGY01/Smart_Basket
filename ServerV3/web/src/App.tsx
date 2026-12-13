import React, { useState, useEffect, useCallback } from "react";
import { SvgIcons } from "./components/SvgIcons";
import { Header } from "./components/Header";
import { KpiSection } from "./components/KpiSection";
import { BasketListTable } from "./components/BasketListTable";
import { BasketDetail } from "./components/BasketDetail";
import { ActivitySection } from "./components/ActivitySection";
import { DiagnosticTab } from "./components/DiagnosticTab";
import { Basket, FleetSummary, HistoryPoint, FleetEvent } from "./types";
import "./tokens.css";
import "./dashboard.css";

export const App: React.FC = () => {
  const [currentTab, setCurrentTab] = useState<"fleet" | "test">("fleet");
  const [baskets, setBaskets] = useState<Basket[]>([]);
  const [summary, setSummary] = useState<FleetSummary | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [filter, setFilter] = useState<string>("all");
  const [sortKey, setSortKey] = useState<string>("last_seen");
  const [historyData, setHistoryData] = useState<HistoryPoint[]>([]);
  const [events, setEvents] = useState<FleetEvent[]>([]);
  const [isServerDown, setIsServerDown] = useState<boolean>(false);
  const [liveDate, setLiveDate] = useState<string>("");
  const [syncStatus, setSyncStatus] = useState<string>("جاري المزامنة...");

  // Sync tab with URL route (/test vs /dashboard)
  useEffect(() => {
    const path = window.location.pathname;
    if (path.includes("test")) {
      setCurrentTab("test");
    } else {
      setCurrentTab("fleet");
    }

    const handlePopState = () => {
      if (window.location.pathname.includes("test")) {
        setCurrentTab("test");
      } else {
        setCurrentTab("fleet");
      }
    };
    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, []);

  const handleTabSwitch = (tab: "fleet" | "test") => {
    setCurrentTab(tab);
    const targetUrl = tab === "test" ? "/test" : "/dashboard";
    window.history.pushState({}, "", targetUrl);
  };

  useEffect(() => {
    const updateTime = () => {
      const now = new Date();
      setLiveDate(
        now.toLocaleDateString("ar-EG", {
          weekday: "long",
          year: "numeric",
          month: "long",
          day: "numeric",
        })
      );
    };
    updateTime();
    const t = setInterval(updateTime, 60000);
    return () => clearInterval(t);
  }, []);

  const fetchFleet = useCallback(async () => {
    try {
      const res = await fetch("/api/baskets");
      if (res.ok) {
        const data = await res.json();
        setBaskets(data.baskets || []);
        setSummary(data.summary || null);
        setIsServerDown(false);
        setSyncStatus("متزامن");

        if (!selectedId && data.baskets && data.baskets.length > 0) {
          setSelectedId(data.baskets[0].id);
        }
      } else {
        setIsServerDown(true);
        setSyncStatus("تعذر الاتصال");
      }
    } catch (err) {
      setIsServerDown(true);
      setSyncStatus("تعذر الاتصال");
    }
  }, [selectedId]);

  const fetchBasketActivity = useCallback(async (basketId: string) => {
    if (!basketId) return;
    try {
      const [histRes, evRes] = await Promise.all([
        fetch(`/api/baskets/${basketId}/history?range=24h`),
        fetch(`/api/baskets/${basketId}/events?limit=30`),
      ]);

      if (histRes.ok) {
        const hData = await histRes.json();
        setHistoryData(hData.points || hData.history || []);
      }
      if (evRes.ok) {
        const eData = await evRes.json();
        setEvents(eData.events || []);
      }
    } catch (err) {
      // Ignored
    }
  }, []);

  useEffect(() => {
    fetchFleet();
    const interval = setInterval(fetchFleet, 5000);
    return () => clearInterval(interval);
  }, [fetchFleet]);

  useEffect(() => {
    if (selectedId) {
      fetchBasketActivity(selectedId);
      const interval = setInterval(() => fetchBasketActivity(selectedId), 8000);
      return () => clearInterval(interval);
    }
  }, [selectedId, fetchBasketActivity]);

  const handleMarkEmptied = async (basketId: string) => {
    if (!basketId) return;
    if (!window.confirm("هل أنت متأكد من تصفير سعات الامتلاء لهذه السلة؟")) return;
    try {
      const res = await fetch(`/api/baskets/${basketId}/empty`, { method: "POST" });
      if (res.ok) {
        fetchFleet();
        fetchBasketActivity(basketId);
      }
    } catch (err) {
      console.error("Empty error:", err);
    }
  };

  const selectedBasket = baskets.find((b) => b.id === selectedId) || baskets[0];

  return (
    <div className="sanaa-app-root">
      <SvgIcons />

      <Header
        currentTab={currentTab}
        onTabChange={handleTabSwitch}
        liveDate={liveDate}
        syncStatus={syncStatus}
        isServerDown={isServerDown}
      />

      <main className="dashboard-page" id="dashboard-content">
        {currentTab === "fleet" ? (
          <>
            {/* 01 OVERVIEW */}
            <KpiSection summary={summary} baskets={baskets} />

            {/* 02 FLEET */}
            <section aria-labelledby="sec-02-title">
              <div className="section-header">
                <div className="sec-num">02</div>
                <div className="sec-en">FLEET</div>
                <h2 id="sec-02-title" className="sec-ar">
                  السلال الذكية
                </h2>
                <div className="sec-rule"></div>
              </div>

              <div className="fleet-grid">
                <BasketListTable
                  baskets={baskets}
                  selectedId={selectedId}
                  onSelect={setSelectedId}
                  filter={filter}
                  setFilter={setFilter}
                  sortKey={sortKey}
                  setSortKey={setSortKey}
                />

                <BasketDetail
                  basket={selectedBasket}
                  onMarkEmptied={handleMarkEmptied}
                />
              </div>
            </section>

            {/* 03 ACTIVITY */}
            <ActivitySection historyData={historyData} events={events} />

            {/* Chevron Flow Strip */}
            <div className="chevron-flow" aria-hidden="true">
              <div className="flow-step s1">
                <span>مخلفات</span>
                <span className="flow-step-en">WASTE</span>
              </div>
              <div className="flow-step s2">
                <span>مورد</span>
                <span className="flow-step-en">RESOURCE</span>
              </div>
              <div className="flow-step s3">
                <span>منتج</span>
                <span className="flow-step-en">PRODUCT</span>
              </div>
              <div className="flow-step s4">
                <span>أثر</span>
                <span className="flow-step-en">IMPACT</span>
              </div>
            </div>
          </>
        ) : (
          <DiagnosticTab />
        )}
      </main>

      <footer className="sanaa-footer">
        <div className="footer-brand">
          صَنْعَة | SANAA &bull; نعيد إحياء المخلفات.. لنصنع قيمة.
        </div>
        <div className="footer-quote">
          From Waste &rarr; Resource &rarr; Product &rarr; Impact
        </div>
      </footer>
    </div>
  );
};

export default App;
