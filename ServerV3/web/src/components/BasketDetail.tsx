import React, { useState, useEffect } from "react";
import {
  Trash,
  PencilSimple,
  FloppyDisk,
  X,
  MapPin,
  Broom,
  WarningCircle,
  GearSix,
  ChartBar,
  TrashSimple,
  Archive,
  Sparkle,
} from "@phosphor-icons/react";
import { Basket } from "../types";
import { BasketConfigTab } from "./BasketConfigTab";

type BinKey = "door1" | "door2" | "door3" | string;

interface DetailProps {
  basket: Basket | undefined;
  onMarkEmptied: (id: string, binType?: BinKey) => void;
  onRefresh?: () => void;
  onDeleted?: (id: string) => void;
  onRenamed?: (newId: string) => void;
}

export const BasketDetail: React.FC<DetailProps> = ({
  basket,
  onMarkEmptied,
  onRefresh,
  onDeleted,
  onRenamed,
}) => {
  const [activeTab, setActiveTab] = useState<"stats" | "config">("stats");
  const [isEditingMeta, setIsEditingMeta] = useState(false);
  const [idVal, setIdVal] = useState(basket?.id || "");
  const [nameVal, setNameVal] = useState(basket?.name || "");
  const [locVal, setLocVal] = useState(basket?.location || "");
  const [savingMeta, setSavingMeta] = useState(false);
  const [metaMsg, setMetaMsg] = useState<{ text: string; ok: boolean } | null>(
    null,
  );

  // Delete modal state
  const [showDeleteModal, setShowDeleteModal] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);

  useEffect(() => {
    if (basket) {
      setIdVal(basket.id || "");
      setNameVal(basket.name || "");
      setLocVal(basket.location || "");
      setIsEditingMeta(false);
      setMetaMsg(null);
      setShowDeleteModal(false);
    }
  }, [basket?.id, basket?.name, basket?.location]);

  const [isLocating, setIsLocating] = useState<boolean>(false);

  const handleLocate = async () => {
    if (!basket) return;
    setIsLocating(true);
    setMetaMsg({
      text: "✨ جاري إرسال وميض الفلاش لتحديد موقع السلة...",
      ok: true,
    });
    try {
      const res = await fetch(`/api/baskets/${basket.id}/locate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: "blink" }),
      });
      if (res.ok) {
        setMetaMsg({
          text: `✨ تم إرسال وميض الفلاش بنجاح إلى السلة ${basket.id}`,
          ok: true,
        });
      } else {
        setMetaMsg({ text: "تعذر إرسال وميض الفلاش", ok: false });
      }
    } catch {
      setMetaMsg({ text: "خطأ في الاتصال بالشبكة", ok: false });
    }
    setTimeout(() => setIsLocating(false), 3500);
    setTimeout(() => setMetaMsg(null), 5000);
  };

  const handleSaveMeta = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!basket) return;

    const cleanNewId = idVal.trim().toUpperCase();
    if (!/^SC-[0-9A-F]{6}$/i.test(cleanNewId)) {
      setMetaMsg({
        text: "يجب أن يتطابق معرف السلة مع النمط SC-XXXXXX (مثال: SC-5368F0)",
        ok: false,
      });
      return;
    }

    setSavingMeta(true);
    setMetaMsg(null);
    try {
      const payload: {
        name: string;
        location: string;
        new_basket_id?: string;
      } = {
        name: nameVal.trim(),
        location: locVal.trim(),
      };
      if (cleanNewId !== basket.id) {
        payload.new_basket_id = cleanNewId;
      }

      const res = await fetch(`/api/baskets/${basket.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      if (res.ok) {
        const data = await res.json();
        setIsEditingMeta(false);
        setMetaMsg({ text: "✓ تم حفظ التعديلات بنجاح", ok: true });
        if (cleanNewId !== basket.id && onRenamed) {
          onRenamed(cleanNewId);
        } else if (onRefresh) {
          onRefresh();
        }
        setTimeout(() => setMetaMsg(null), 3000);
      } else {
        const err = await res.json().catch(() => ({}));
        setMetaMsg({ text: err.detail || "تعذر الحفظ", ok: false });
      }
    } catch {
      setMetaMsg({ text: "خطأ في الاتصال بالخادم", ok: false });
    } finally {
      setSavingMeta(false);
    }
  };

  const handleDeleteBasket = async () => {
    if (!basket) return;
    setIsDeleting(true);
    try {
      const res = await fetch(`/api/baskets/${basket.id}`, {
        method: "DELETE",
      });
      if (res.ok) {
        setShowDeleteModal(false);
        if (onDeleted) {
          onDeleted(basket.id);
        } else if (onRefresh) {
          onRefresh();
        }
      } else {
        const err = await res.json().catch(() => ({}));
        alert(err.detail || "تعذر حذف السلة من الخادم");
      }
    } catch {
      alert("حدث خطأ في الاتصال أثناء حذف السلة");
    } finally {
      setIsDeleting(false);
    }
  };

  if (!basket) {
    return (
      <div className="sanaa-card">
        <div
          className="card-body"
          style={{ textAlign: "center", padding: "48px", color: "var(--dim)" }}
        >
          اختر سلة من القائمة لعرض تفاصيلها
        </div>
      </div>
    );
  }

  const isOnline = basket.is_online || basket.online;
  const isHigh =
    (basket.fill_door1 || 0) >= 80 ||
    (basket.fill_door2 || 0) >= 80 ||
    (basket.fill_door3 || 0) >= 80;

  const getGaugeLabel = (
    door: "door1" | "door2" | "door3",
    fallback: string,
  ) => {
    const selectedClass = basket.door_mapping?.[door]?.trim();
    return selectedClass ? selectedClass.toUpperCase() : fallback;
  };

  const renderGauge = (
    binKey: BinKey,
    label: string,
    pct: number | undefined,
    count: number,
    capacity: number,
    color: string,
  ) => {
    const radius = 46;
    const circ = 2 * Math.PI * radius;
    const safePct = Math.min(100, Math.max(0, pct || 0));
    const offset = circ - (safePct / 100) * circ;

    return (
      <div className="ring-box">
        <div className="ring-svg-wrapper">
          <svg
            className="ring-svg"
            viewBox="0 0 110 110"
            role="img"
            aria-label={label}
          >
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
          <div className="ring-center-pct mono-val">{Math.round(safePct)}%</div>
        </div>
        <div className="ring-title" style={{ color }}>
          {label}
        </div>
        <div className="ring-count mono-val">
          {count || 0} / {capacity || 5}
        </div>
        <button
          className="btn btn-secondary"
          style={{
            marginTop: "6px",
            minHeight: "34px",
            padding: "4px 12px",
            fontSize: "12px",
            width: "100%",
            display: "inline-flex",
            alignItems: "center",
            justifyContent: "center",
            gap: "4px",
          }}
          onClick={() => onMarkEmptied(basket.id, binKey)}
          title={`تفريغ ${label}`}
        >
          <Broom size={14} weight="duotone" />
          <span>تفريغ</span>
        </button>
      </div>
    );
  };

  const classNamesAr: Record<string, string> = {
    door1: "الباب الأول (Door 1)",
    door2: "الباب الثاني (Door 2)",
    door3: "الباب الثالث (Door 3)",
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
          <Archive size={22} weight="duotone" />
          <span>تفاصيل السلة ({basket.name || basket.id})</span>
        </div>
        <span className={`status-chip ${isOnline ? "online" : "offline"}`}>
          {isOnline ? "متصل" : "غير متصل"}
        </span>
      </div>

      {/* Tab switcher */}
      <div
        style={{
          display: "flex",
          gap: "8px",
          padding: "12px 16px 0",
          borderBottom: "1px solid var(--line)",
          marginBottom: "0",
          backgroundColor: "#fafcf8",
        }}
      >
        <button
          className={activeTab === "stats" ? "btn" : "btn btn-secondary"}
          style={{
            flex: 1,
            padding: "8px",
            fontSize: "0.85rem",
            display: "inline-flex",
            alignItems: "center",
            justifyContent: "center",
            gap: "6px",
          }}
          onClick={() => setActiveTab("stats")}
          aria-selected={activeTab === "stats"}
        >
          <ChartBar size={16} weight="duotone" />
          <span>إحصائيات (Stats)</span>
        </button>
        <button
          className={activeTab === "config" ? "btn" : "btn btn-secondary"}
          style={{
            flex: 1,
            padding: "8px",
            fontSize: "0.85rem",
            display: "inline-flex",
            alignItems: "center",
            justifyContent: "center",
            gap: "6px",
          }}
          onClick={() => setActiveTab("config")}
          aria-selected={activeTab === "config"}
        >
          <GearSix size={16} weight="duotone" />
          <span>إعدادات (Config)</span>
        </button>
      </div>

      <div className="card-body">
        {activeTab === "stats" ? (
          <>
            {/* Basket Location & Identity Bar */}
            <div
              style={{
                background: "var(--cream)",
                border: "1px solid var(--line)",
                borderRadius: "var(--radius-card)",
                padding: "14px 16px",
                marginBottom: "16px",
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                flexWrap: "wrap",
                gap: "10px",
              }}
            >
              <div>
                <div
                  style={{ display: "flex", alignItems: "center", gap: "8px" }}
                >
                  <MapPin size={20} weight="fill" color="var(--g7)" />
                  <span
                    style={{
                      fontWeight: 800,
                      fontSize: "1.1rem",
                      color: "var(--ink)",
                    }}
                  >
                    {basket.location ? basket.location : "لم يتم تحديد الموقع"}
                  </span>
                </div>
                <div
                  style={{
                    fontSize: "0.95rem",
                    color: "var(--dim)",
                    marginTop: "5px",
                    display: "flex",
                    alignItems: "center",
                    gap: "8px",
                    flexWrap: "wrap",
                  }}
                >
                  <span>
                    الاسم:{" "}
                    <strong style={{ color: "var(--ink)" }}>
                      {basket.name || "سلة ذكية"}
                    </strong>
                  </span>
                  <span>&bull;</span>
                  <span>المعرف:</span>
                  <code
                    className="mono-val"
                    style={{
                      fontWeight: 800,
                      color: "var(--g8)",
                      fontSize: "14px",
                      background: "#EAF0E3",
                      padding: "2px 8px",
                      borderRadius: "6px",
                    }}
                  >
                    {basket.id}
                  </code>
                </div>
              </div>
              <div
                style={{ display: "flex", gap: "8px", alignItems: "center" }}
              >
                <button
                  type="button"
                  className={`icon-action-btn ${isLocating ? "active" : ""}`}
                  style={{
                    color: isLocating ? "#D4A52F" : "var(--g8)",
                    borderColor: isLocating ? "#D4A52F" : undefined,
                    background: isLocating ? "#FEFCE8" : undefined,
                  }}
                  onClick={handleLocate}
                  title="وميض فلاش الكاميرا لتحديد موقع السلة بصرياً"
                  aria-label="تحديد موقع السلة"
                >
                  <Sparkle size={18} weight={isLocating ? "fill" : "duotone"} />
                </button>
                <button
                  type="button"
                  className={`icon-action-btn ${isEditingMeta ? "active" : ""}`}
                  onClick={() => setIsEditingMeta(!isEditingMeta)}
                  title={
                    isEditingMeta
                      ? "إغلاق وضع التعديل"
                      : "تعديل بيانات وهوية السلة"
                  }
                  aria-label="تعديل السلة"
                >
                  <PencilSimple
                    size={18}
                    weight={isEditingMeta ? "fill" : "duotone"}
                  />
                </button>
                <button
                  type="button"
                  className="icon-action-btn"
                  style={{ color: "var(--danger)" }}
                  onClick={() => setShowDeleteModal(true)}
                  title="حذف السلة نهائياً من الأسطول"
                  aria-label="حذف السلة"
                >
                  <TrashSimple size={18} weight="bold" />
                </button>
              </div>
            </div>

            {/* Inline Real Form Edit Panel - Point 7 */}
            {isEditingMeta && (
              <form
                onSubmit={handleSaveMeta}
                style={{
                  background: "var(--card)",
                  border: "1px solid var(--leaf)",
                  borderRadius: "var(--radius-card)",
                  padding: "16px",
                  marginBottom: "16px",
                  boxShadow: "var(--shadow-card)",
                }}
              >
                <div
                  style={{
                    fontSize: "0.9rem",
                    fontWeight: 700,
                    color: "var(--ink)",
                    marginBottom: "12px",
                  }}
                >
                  ✏️ تعديل بيانات وهوية السلة:
                </div>

                {/* ID input */}
                <div className="form-group">
                  <label className="form-label">معرف السلة (Basket ID)</label>
                  <input
                    type="text"
                    value={idVal}
                    onChange={(e) => setIdVal(e.target.value.toUpperCase())}
                    placeholder="SC-XXXXXX"
                    required
                    maxLength={9}
                    className="form-input mono-val"
                    style={{ fontWeight: 700 }}
                  />
                  <span style={{ fontSize: "0.75rem", color: "var(--dim)" }}>
                    تنبيه: تغيير المعرف سيُحدّث المفتاح الأساسي للسلة وسجلاتها
                    في الخادم.
                  </span>
                </div>

                {/* Name input */}
                <div className="form-group">
                  <label className="form-label">
                    اسم السلة (Friendly Name)
                  </label>
                  <input
                    type="text"
                    value={nameVal}
                    onChange={(e) => setNameVal(e.target.value)}
                    placeholder="مثلاً: سلة الكافيتريا"
                    className="form-input"
                  />
                </div>

                {/* Location input */}
                <div className="form-group" style={{ marginBottom: "16px" }}>
                  <label className="form-label">
                    الموقع / العنوان (Location)
                  </label>
                  <input
                    type="text"
                    value={locVal}
                    onChange={(e) => setLocVal(e.target.value)}
                    placeholder="مثلاً: المبنى الرئيسي - الدور الثاني"
                    className="form-input"
                  />
                </div>

                <div
                  style={{
                    display: "flex",
                    justifyContent: "flex-end",
                    gap: "8px",
                  }}
                >
                  <button
                    type="button"
                    className="btn-ghost"
                    onClick={() => setIsEditingMeta(false)}
                  >
                    إلغاء
                  </button>
                  <button
                    type="submit"
                    className="btn"
                    disabled={savingMeta}
                    style={{
                      display: "inline-flex",
                      alignItems: "center",
                      gap: "6px",
                    }}
                  >
                    <FloppyDisk size={16} weight="bold" />
                    <span>
                      {savingMeta ? "جاري الحفظ..." : "حفظ التعديلات"}
                    </span>
                  </button>
                </div>
              </form>
            )}

            {metaMsg && (
              <div
                style={{
                  padding: "10px 14px",
                  borderRadius: "10px",
                  background: metaMsg.ok ? "var(--g8)" : "#c0392b",
                  color: "#fff",
                  fontSize: "0.85rem",
                  marginBottom: "14px",
                  textAlign: "center",
                  fontWeight: 600,
                }}
              >
                {metaMsg.text}
              </div>
            )}

            {isHigh && (
              <div
                className="gold-note-bar"
                style={{ display: "flex", gap: "10px", alignItems: "center" }}
              >
                <WarningCircle size={22} weight="fill" />
                <span>
                  تنبيه: اقتربت إحدى حاويات السلة من السعة القصوى (&ge;80%).
                  يُرجى الجدولة للتفريغ.
                </span>
              </div>
            )}

            {/* 3 Ring Gauges for DOOR 1, DOOR 2, DOOR 3 */}
            <div className="detail-rings-container">
              {renderGauge(
                "door1",
                getGaugeLabel("door1", "الباب الأول (Door 1)"),
                basket.fill_door1,
                basket.count_door1,
                basket.capacity_door1,
                "var(--color-door1)",
              )}
              {renderGauge(
                "door2",
                getGaugeLabel("door2", "الباب الثاني (Door 2)"),
                basket.fill_door2,
                basket.count_door2,
                basket.capacity_door2,
                "var(--color-door2)",
              )}
              {renderGauge(
                "door3",
                getGaugeLabel("door3", "الباب الثالث (Door 3)"),
                basket.fill_door3,
                basket.count_door3,
                basket.capacity_door3,
                "var(--color-door3)",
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
                  {basket.uptime_s
                    ? `${Math.round(basket.uptime_s / 60)} دقيقة`
                    : "-"}
                </span>
              </div>
              <div className="spec-row">
                <span className="spec-name">إشارة الواي فاي (RSSI):</span>
                <span className="spec-val mono-val">
                  {basket.rssi ? `${basket.rssi} dBm` : "-"}
                </span>
              </div>
              <div className="spec-row">
                <span className="spec-name">إصدار الفيرموير:</span>
                <span className="spec-val mono-val">
                  {basket.fw_version || "3.0.0"}
                </span>
              </div>
            </div>

            {/* Action Button */}
            <button
              className="btn"
              style={{
                width: "100%",
                marginTop: "16px",
                display: "inline-flex",
                alignItems: "center",
                justifyContent: "center",
                gap: "8px",
              }}
              onClick={() => onMarkEmptied(basket.id)}
            >
              <Broom size={18} weight="duotone" />
              <span>تفريغ جميع الحاويات (Empty All)</span>
            </button>
          </>
        ) : (
          <BasketConfigTab basketId={basket.id} onSaved={onRefresh} />
        )}
      </div>

      {/* ── Delete Confirmation Modal ── */}
      {showDeleteModal && (
        <div
          className="modal-overlay"
          onClick={(e) => {
            if (e.target === e.currentTarget) setShowDeleteModal(false);
          }}
        >
          <div className="modal-dialog">
            <div
              className="card-header-strip"
              style={{ backgroundColor: "var(--danger)" }}
            >
              <div className="card-header-title">
                <Trash size={22} weight="bold" />
                <span>تأكيد حذف السلة</span>
              </div>
              <button
                className="btn-ghost"
                style={{ padding: "4px", color: "#fff" }}
                onClick={() => setShowDeleteModal(false)}
              >
                <X size={20} weight="bold" />
              </button>
            </div>

            <div style={{ padding: "22px" }}>
              <div
                style={{
                  fontSize: "1rem",
                  fontWeight: 700,
                  color: "var(--ink)",
                  marginBottom: "8px",
                }}
              >
                هل أنت متأكد من حذف السلة{" "}
                <code className="mono-val" style={{ color: "var(--danger)" }}>
                  {basket.id}
                </code>{" "}
                ({basket.name || "سلة ذكية"})؟
              </div>
              <p
                style={{
                  fontSize: "0.85rem",
                  color: "var(--dim)",
                  lineHeight: 1.5,
                  marginBottom: "20px",
                }}
              >
                سيتم مسح سجلات السلة، وإحصائياتها، والتهيئة الخاصة بها نهائياً
                من قاعدة بيانات الأسطول. هذا الإجراء لا يمكن التراجع عنه.
              </p>

              <div
                style={{
                  display: "flex",
                  gap: "10px",
                  justifyContent: "flex-end",
                }}
              >
                <button
                  type="button"
                  className="btn-ghost"
                  onClick={() => setShowDeleteModal(false)}
                  disabled={isDeleting}
                >
                  إلغاء
                </button>
                <button
                  type="button"
                  className="btn btn-danger"
                  onClick={handleDeleteBasket}
                  disabled={isDeleting}
                  style={{
                    display: "inline-flex",
                    alignItems: "center",
                    gap: "6px",
                  }}
                >
                  <Trash size={16} weight="bold" />
                  <span>
                    {isDeleting ? "جاري الحذف..." : "نعم، احذف السلة"}
                  </span>
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
