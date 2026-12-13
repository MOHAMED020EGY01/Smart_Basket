import React, { useState, useEffect } from "react";
import {
  ListBullets,
  Plus,
  MapPin,
  DiceFive,
  X,
  MagnifyingGlass,
  PencilSimple,
  SlidersHorizontal,
  CheckCircle,
  WarningCircle,
  Sparkle,
} from "@phosphor-icons/react";
import { Basket } from "../types";

function formatRelativeTime(seconds: number | undefined | null): string {
  if (seconds == null) return "غير متوفر";
  if (seconds < 60) return "الآن";
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) {
    if (minutes === 1) return "قبل دقيقة";
    if (minutes === 2) return "قبل دقيقتين";
    if (minutes <= 10) return `قبل ${minutes} دقائق`;
    return `قبل ${minutes} دقيقة`;
  }
  const hours = Math.floor(minutes / 60);
  if (hours < 24) {
    if (hours === 1) return "قبل ساعة";
    if (hours === 2) return "قبل ساعتين";
    if (hours <= 10) return `قبل ${hours} ساعات`;
    return `قبل ${hours} ساعة`;
  }
  const days = Math.floor(hours / 24);
  if (days === 1) return "قبل يوم";
  if (days === 2) return "قبل يومين";
  if (days <= 10) return `قبل ${days} أيام`;
  return `قبل ${days} يوم`;
}

function getFillProgressColor(pct: number): string {
  if (pct >= 90) return "#dc2626"; // red (>90%)
  if (pct >= 60) return "#d97706"; // yellow / amber (60-90%)
  return "#16a34a"; // green (<60%)
}

interface TableProps {
  baskets: Basket[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  filter: string;
  setFilter: (f: string) => void;
  sortKey: string;
  setSortKey: (k: string) => void;
  onRefresh?: () => void;
}

export const BasketListTable: React.FC<TableProps> = ({
  baskets,
  selectedId,
  onSelect,
  filter,
  setFilter,
  sortKey,
  setSortKey,
  onRefresh,
}) => {
  const [showAddModal, setShowAddModal] = useState(false);
  const [searchTerm, setSearchTerm] = useState("");
  const [newId, setNewId] = useState("");
  const [newName, setNewName] = useState("");
  const [newLocation, setNewLocation] = useState("");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Close modal on Escape key
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && showAddModal) {
        setShowAddModal(false);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [showAddModal]);

  const generateRandomId = () => {
    const chars = "0123456789ABCDEF";
    let res = "SC-";
    for (let i = 0; i < 6; i++) {
      res += chars[Math.floor(Math.random() * chars.length)];
    }
    setNewId(res);
  };

  const handleCreateBasket = async (e: React.FormEvent) => {
    e.preventDefault();
    const cleanId = newId.trim().toUpperCase();
    if (!/^SC-[0-9A-F]{6}$/i.test(cleanId)) {
      setErrorMsg("يجب أن يبدأ المعرف بـ SC- متبوعاً بـ 6 خانات Hex (مثال: SC-5368F0)");
      return;
    }

    setIsSubmitting(true);
    setErrorMsg(null);
    try {
      const res = await fetch("/api/baskets", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          basket_id: cleanId,
          name: newName.trim(),
          location: newLocation.trim(),
        }),
      });

      if (res.ok) {
        setShowAddModal(false);
        setNewId("");
        setNewName("");
        setNewLocation("");
        if (onRefresh) onRefresh();
        onSelect(cleanId);
      } else {
        const err = await res.json();
        setErrorMsg(err.detail || "تعذر إضافة السلة");
      }
    } catch {
      setErrorMsg("حدث خطأ في الاتصال بالخادم");
    } finally {
      setIsSubmitting(false);
    }
  };

  // Locating Basket Flash
  const [locatingId, setLocatingId] = useState<string | null>(null);
  const [locateFeedback, setLocateFeedback] = useState<string | null>(null);

  const handleLocateBasket = async (basketId: string) => {
    setLocatingId(basketId);
    try {
      const res = await fetch(`/api/baskets/${basketId}/locate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: "blink" }),
      });
      if (res.ok) {
        setLocateFeedback(`✨ تم إرسال وميض الفلاش لتحديد موقع السلة (${basketId})`);
      } else {
        setLocateFeedback(`⚠️ تعذر تشغيل وميض الفلاش للسلة`);
      }
    } catch {
      setLocateFeedback(`⚠️ خطأ في الاتصال بالشبكة`);
    }
    setTimeout(() => setLocatingId(null), 3500);
    setTimeout(() => setLocateFeedback(null), 5000);
  };

  // Search and Filter logic
  const cleanSearch = searchTerm.trim().toLowerCase();

  const filteredBaskets = baskets.filter((b) => {
    const isOnline = b.is_online || b.online;
    const isFull = (b.fill_pct || 0) >= 90;

    // Status filter
    if (filter === "online" && !isOnline) return false;
    if (filter === "offline" && isOnline) return false;
    if (filter === "full" && !isFull) return false;

    // Text search filter (matches name, ID, or location)
    if (cleanSearch !== "") {
      const nameMatch = (b.name || "").toLowerCase().includes(cleanSearch);
      const idMatch = (b.id || "").toLowerCase().includes(cleanSearch);
      const locMatch = (b.location || "").toLowerCase().includes(cleanSearch);
      if (!nameMatch && !idMatch && !locMatch) return false;
    }

    return true;
  });

  const sortedBaskets = [...filteredBaskets].sort((a, b) => {
    if (sortKey === "fill_desc") {
      const maxA = Math.max(a.fill_door1 || 0, a.fill_door2 || 0, a.fill_door3 || 0);
      const maxB = Math.max(b.fill_door1 || 0, b.fill_door2 || 0, b.fill_door3 || 0);
      return maxB - maxA;
    }
    return (b.last_seen || 0) - (a.last_seen || 0);
  });

  return (
    <div className="sanaa-card">
      {/* ── Card Header Strip ── */}
      <div className="card-header-strip" style={{ flexWrap: "wrap", gap: "12px", alignItems: "center" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
          <div className="card-header-title">
            <ListBullets size={22} weight="duotone" />
            <span>قائمة السلال</span>
          </div>
          <span
            className="mono-val"
            style={{
              fontSize: "12px",
              fontWeight: 700,
              color: "var(--dim)",
              background: "#EAF0E3",
              padding: "2px 8px",
              borderRadius: "6px",
            }}
          >
            {sortedBaskets.length} / {baskets.length}
          </span>
        </div>

        {/* Add Basket Button */}
        <button
          className="btn"
          style={{
            minHeight: "38px",
            padding: "6px 14px",
            fontSize: "13.5px",
            borderRadius: "10px",
            display: "inline-flex",
            alignItems: "center",
            gap: "6px",
            marginInlineStart: "auto",
          }}
          onClick={() => {
            setShowAddModal(true);
            setErrorMsg(null);
          }}
          title="إضافة سلة ذكية جديدة"
        >
          <Plus size={18} weight="bold" />
          <span>إضافة سلة</span>
        </button>
      </div>

      {/* ── Search and Filter Controls Toolbar ── */}
      <div
        style={{
          padding: "12px 16px",
          borderBottom: "1px solid var(--line)",
          background: "#FAFBF8",
          display: "flex",
          flexWrap: "wrap",
          gap: "12px",
          alignItems: "center",
          justifyContent: "space-between",
        }}
      >
        {/* Instant Search Box */}
        <div className="search-bar-wrapper">
          <div className="search-icon-pos">
            <MagnifyingGlass size={18} weight="duotone" />
          </div>
          <input
            type="text"
            className="search-input"
            placeholder="ابحث باسم السلة، الكود (SC-...)، أو الموقع..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
          />
          {searchTerm && (
            <button
              type="button"
              className="search-clear-btn"
              onClick={() => setSearchTerm("")}
              title="مسح البحث"
            >
              <X size={15} weight="bold" />
            </button>
          )}
        </div>

        {/* Filter & Sort Controls */}
        <div style={{ display: "flex", alignItems: "center", gap: "10px", flexWrap: "wrap" }}>
          {/* Status Segmented Buttons */}
          <div className="segmented-group" role="group" aria-label="تصفية الحالة">
            {[
              { key: "all", label: "الكل" },
              { key: "online", label: "متصلة" },
              { key: "full", label: "ممتلئة" },
              { key: "offline", label: "غير متصلة" },
            ].map(({ key, label }) => (
              <button
                key={key}
                className={`seg-btn ${filter === key ? "active" : ""}`}
                onClick={() => setFilter(key)}
              >
                {label}
              </button>
            ))}
          </div>

          {/* Sort Segmented Buttons */}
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

      {/* ── Table Content ── */}
      <div className="card-body" style={{ padding: 0 }}>
        {locateFeedback && (
          <div
            style={{
              background: "#FEFCE8",
              color: "#854D0E",
              borderBottom: "1px solid #FEF08A",
              padding: "10px 18px",
              fontSize: "14px",
              fontWeight: 700,
              display: "flex",
              alignItems: "center",
              gap: "8px",
              animation: "modalFadeIn 0.2s ease",
            }}
          >
            <Sparkle size={18} weight="fill" color="#D4A52F" />
            <span>{locateFeedback}</span>
          </div>
        )}
        <div className="basket-table-wrapper">
          <table className="basket-table" id="baskets-table">
            <thead>
              <tr>
                <th>السلة (Basket)</th>
                <th>الحالة</th>
                <th style={{ minWidth: "220px" }}>كلاس كل باب وامتلاؤه</th>
                <th style={{ minWidth: "150px" }}>مؤشر الامتلاء</th>
                <th>آخر ظهور</th>
                <th style={{ textAlign: "center", width: "90px" }}>إجراءات</th>
              </tr>
            </thead>
            <tbody>
              {sortedBaskets.map((b) => {
                const isSelected = b.id === selectedId;
                const isOnline = b.is_online || b.online;
                const door1Fill = Math.min(100, Math.round(b.fill_door1 || 0));
                const door2Fill = Math.min(100, Math.round(b.fill_door2 || 0));
                const door3Fill = Math.min(100, Math.round(b.fill_door3 || 0));
                const maxFill = Math.max(door1Fill, door2Fill, door3Fill);
                const progressColor = getFillProgressColor(maxFill);

                const getBarClass = (fill: number, baseClass: string) => {
                  if (fill >= 90) return "fill-danger";
                  if (fill >= 60) return "fill-warn";
                  return baseClass;
                };
                const doorMeters = [
                  { key: "door1", label: "باب 1", fill: door1Fill, color: "fill-door1" },
                  { key: "door2", label: "باب 2", fill: door2Fill, color: "fill-door2" },
                  { key: "door3", label: "باب 3", fill: door3Fill, color: "fill-door3" },
                ] as const;

                return (
                  <tr
                    key={b.id}
                    className={`${isSelected ? "selected-row" : ""} ${!isOnline ? "offline-row" : ""}`}
                    onClick={() => onSelect(b.id)}
                    style={{ cursor: "pointer" }}
                  >
                    <td>
                      <div className="basket-cell-name">
                        <div className="basket-primary-title">
                          {b.name && b.name.trim() !== "" ? b.name : `سلة ${b.id}`}
                        </div>
                        <div className="basket-meta-row">
                          <span
                            className="basket-id-badge"
                            title={`عنوان IP: ${b.ip || "0.0.0.0"}`}
                          >
                            {b.id}
                          </span>
                          {b.location && (
                            <span className="basket-location-tag">
                              <MapPin size={14} weight="fill" />
                              <span>{b.location}</span>
                            </span>
                          )}
                        </div>
                      </div>
                    </td>
                    <td>
                      <span className={`status-chip ${isOnline ? "online" : "offline"}`}>
                        {isOnline ? "متصل" : "غير متصل"}
                      </span>
                    </td>
                    <td>
                      <div className="basket-door-meters">
                        {doorMeters.map(({ key, label, fill, color }) => {
                          const className = b.door_mapping?.[key] || null;
                          return (
                            <div
                              className="basket-door-meter"
                              key={key}
                              title={`${label}: ${className || "غير معيّن"} — ${fill}%`}
                            >
                              <span className="basket-door-meter-label">{label}</span>
                              <span className="basket-door-meter-class">
                                {className || "غير معيّن"}
                              </span>
                              <div className="single-bar-track">
                                <div
                                  className={`single-bar-fill ${getBarClass(fill, color)}`}
                                  style={{ width: `${fill}%` }}
                                />
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    </td>
                    <td>
                      <div style={{ display: "flex", alignItems: "center", gap: "10px", minWidth: "130px" }}>
                        <div style={{ flex: 1, height: "10px", backgroundColor: "var(--track)", borderRadius: "99px", overflow: "hidden" }}>
                          <div
                            style={{
                              width: `${maxFill}%`,
                              height: "100%",
                              backgroundColor: progressColor,
                              borderRadius: "99px",
                              transition: "width 0.3s ease",
                            }}
                          />
                        </div>
                        <span
                          className="mono-val"
                          style={{
                            fontSize: "15px",
                            fontWeight: 800,
                            color: progressColor,
                            minWidth: "44px",
                            textAlign: "left",
                          }}
                        >
                          {maxFill}%
                        </span>
                      </div>
                    </td>
                    <td style={{ fontSize: "14.5px", color: "var(--dim)", whiteSpace: "nowrap" }}>
                      {formatRelativeTime(b.seconds_since_seen)}
                    </td>
                    <td style={{ textAlign: "center" }}>
                      <div style={{ display: "inline-flex", alignItems: "center", gap: "6px" }}>
                        <button
                          type="button"
                          className={`icon-action-btn ${locatingId === b.id ? "active" : ""}`}
                          style={{
                            width: "36px",
                            height: "36px",
                            color: locatingId === b.id ? "#D4A52F" : undefined,
                            borderColor: locatingId === b.id ? "#D4A52F" : undefined,
                            background: locatingId === b.id ? "#FEFCE8" : undefined,
                          }}
                          onClick={(e) => {
                            e.stopPropagation();
                            handleLocateBasket(b.id);
                          }}
                          title={`وميض فلاش الكاميرا لتحديد موقع سلة ${b.name || b.id} بصرياً`}
                        >
                          <Sparkle size={17} weight={locatingId === b.id ? "fill" : "duotone"} />
                        </button>
                        <button
                          type="button"
                          className={`icon-action-btn ${isSelected ? "active" : ""}`}
                          style={{ width: "36px", height: "36px" }}
                          onClick={(e) => {
                            e.stopPropagation();
                            onSelect(b.id);
                          }}
                          title={`عرض وتعديل سلة ${b.name || b.id}`}
                        >
                          <PencilSimple size={18} weight="duotone" />
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
              {sortedBaskets.length === 0 && (
                <tr>
                  <td colSpan={6} style={{ textAlign: "center", padding: "40px 16px", color: "var(--dim)" }}>
                    <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: "8px" }}>
                      <MagnifyingGlass size={32} weight="duotone" color="var(--dim)" />
                      <div style={{ fontSize: "15px", fontWeight: 700, color: "var(--ink)" }}>
                        {searchTerm ? `لا توجد نتائج تطابق "${searchTerm}"` : "لا توجد سلال مطابقة للتصفية"}
                      </div>
                      {searchTerm && (
                        <button
                          type="button"
                          className="btn-ghost"
                          style={{ fontSize: "13px", minHeight: "36px", marginTop: "4px" }}
                          onClick={() => setSearchTerm("")}
                        >
                          مسح عبارة البحث
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* ── High-Quality Animated Add Basket Modal ── */}
      {showAddModal && (
        <div
          className="modal-overlay"
          onClick={(e) => {
            if (e.target === e.currentTarget && !isSubmitting) setShowAddModal(false);
          }}
        >
          <div className="modal-dialog">
            <div className="card-header-strip" style={{ padding: "16px 20px" }}>
              <div className="card-header-title">
                <Plus size={20} weight="bold" />
                <span>إضافة سلة ذكية جديدة</span>
              </div>
              <button
                type="button"
                className="search-clear-btn"
                style={{ position: "static", transform: "none", color: "#ffffff", padding: "6px" }}
                onClick={() => setShowAddModal(false)}
                disabled={isSubmitting}
                title="إغلاق النافذة"
              >
                <X size={20} weight="bold" />
              </button>
            </div>

            <form onSubmit={handleCreateBasket} style={{ padding: "22px 24px" }}>
              {errorMsg && (
                <div
                  style={{
                    background: "#FEF2F2",
                    border: "1px solid #FECACA",
                    color: "#B91C1C",
                    padding: "12px 16px",
                    borderRadius: "10px",
                    marginBottom: "16px",
                    fontSize: "13px",
                    fontWeight: 700,
                    display: "flex",
                    alignItems: "center",
                    gap: "8px",
                  }}
                >
                  <WarningCircle size={18} weight="fill" />
                  <span>{errorMsg}</span>
                </div>
              )}

              {/* Basket ID */}
              <div className="form-group" style={{ marginBottom: "16px" }}>
                <label className="form-label">
                  معرف السلة (Basket ID) <span style={{ color: "var(--danger)" }}>*</span>
                </label>
                <div style={{ display: "flex", gap: "8px" }}>
                  <input
                    type="text"
                    value={newId}
                    onChange={(e) => setNewId(e.target.value.toUpperCase())}
                    placeholder="SC-XXXXXX (مثال: SC-5368F0)"
                    required
                    maxLength={9}
                    autoFocus
                    className="form-input mono-val"
                    style={{ flex: 1, fontWeight: 700 }}
                  />
                  <button
                    type="button"
                    className="btn btn-secondary"
                    style={{
                      fontSize: "13px",
                      whiteSpace: "nowrap",
                      padding: "8px 14px",
                      minHeight: "40px",
                      display: "inline-flex",
                      alignItems: "center",
                      gap: "6px",
                      borderRadius: "10px",
                    }}
                    onClick={generateRandomId}
                    title="توليد معرف سلة عشوائي"
                  >
                    <DiceFive size={18} weight="duotone" />
                    <span>توليد كود</span>
                  </button>
                </div>
                <div style={{ fontSize: "12px", color: "var(--dim)", marginTop: "4px" }}>
                  كود الهاردوير الثابت، يطابق بث نقطة وصول الكاميرا <code>SmartBasket-Setup-XXXXXX</code>.
                </div>
              </div>

              {/* Name */}
              <div className="form-group" style={{ marginBottom: "16px" }}>
                <label className="form-label">
                  اسم السلة الودي (Friendly Name)
                </label>
                <input
                  type="text"
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  placeholder="مثلاً: سلة الكافيتريا الرئيسية"
                  className="form-input"
                />
              </div>

              {/* Location */}
              <div className="form-group" style={{ marginBottom: "24px" }}>
                <label className="form-label">
                  الموقع الجغرافي / المبنى (Location)
                </label>
                <input
                  type="text"
                  value={newLocation}
                  onChange={(e) => setNewLocation(e.target.value)}
                  placeholder="مثلاً: مبنى الهندسة - الطابق الأول بجانب المصعد"
                  className="form-input"
                />
              </div>

              {/* Action Buttons */}
              <div style={{ display: "flex", gap: "12px", justifyContent: "flex-end" }}>
                <button
                  type="button"
                  className="btn-ghost"
                  onClick={() => setShowAddModal(false)}
                  disabled={isSubmitting}
                >
                  إلغاء
                </button>
                <button
                  type="submit"
                  className="btn"
                  disabled={isSubmitting}
                  style={{ minHeight: "40px", padding: "10px 20px" }}
                >
                  {isSubmitting ? "جاري الإضافة..." : "✓ حفظ وإضافة السلة"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
