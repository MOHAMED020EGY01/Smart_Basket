import React, { useState, useEffect, useCallback } from "react";
import { BinConfig, ModelInfo } from "../types";

interface BasketConfigTabProps {
  basketId: string;
  onSaved?: () => void;
}

// Palette for unknown classes — cycles if more than 8 classes
const FALLBACK_COLORS = [
  "#4338ca",
  "#92400e",
  "#047857",
  "#b91c1c",
  "#6d28d9",
  "#9d174d",
  "#0f766e",
  "#c2410c",
];

function getClassLabel(cls: string): string {
  return cls.toUpperCase();
}

function getClassColor(cls: string, index: number): string {
  const colorIndex =
    ((index % FALLBACK_COLORS.length) + FALLBACK_COLORS.length) %
    FALLBACK_COLORS.length;
  return FALLBACK_COLORS[colorIndex];
}

const PHYSICAL_DOORS = ["door1", "door2", "door3"] as const;

function modelClassesFor(model?: ModelInfo): string[] {
  return model?.classes ?? [];
}

// Human-readable door labels (Arabic + English)
const DOOR_LABELS: Record<string, string> = {
  door1: "الباب 1 (Door 1)",
  door2: "الباب 2 (Door 2)",
  door3: "الباب 3 (Door 3)",
};

export const BasketConfigTab: React.FC<BasketConfigTabProps> = ({
  basketId,
  onSaved,
}) => {
  const [config, setConfig] = useState<BinConfig | null>(null);
  const [availableModels, setAvailableModels] = useState<ModelInfo[]>([]);
  const [classSearch, setClassSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [toast, setToast] = useState<{ msg: string; ok: boolean } | null>(null);

  const showToast = (msg: string, ok: boolean) => {
    setToast({ msg, ok });
    setTimeout(() => setToast(null), 3000);
  };

  const fetchModels = useCallback(async () => {
    try {
      const res = await fetch("/api/models");
      if (res.ok) {
        const data = await res.json();
        setAvailableModels(data.models || []);
      }
    } catch {
      // Non-blocking fallback
    }
  }, []);

  const fetchConfig = useCallback(async () => {
    setLoading(true);
    try {
      const res = await fetch(`/api/baskets/${basketId}/config`);
      if (res.ok) {
        const data: BinConfig = await res.json();
        setConfig(data);
      } else {
        showToast("تعذر تحميل الإعدادات", false);
      }
    } catch {
      showToast("خطأ في الاتصال بالخادم", false);
    } finally {
      setLoading(false);
    }
  }, [basketId]);

  useEffect(() => {
    fetchConfig();
    fetchModels();
  }, [fetchConfig, fetchModels]);

  const setModel = (modelName: string) => {
    if (!config) return;
    const modelClasses = modelClassesFor(
      availableModels.find((m) => m.name === modelName),
    );
    const newDoorMapping: Record<string, string | null> = {};
    for (const door of PHYSICAL_DOORS) {
      const previousClass = config.door_mapping[door];
      newDoorMapping[door] =
        previousClass && modelClasses.includes(previousClass)
          ? previousClass
          : null;
    }
    const newThresholds = Object.fromEntries(
      modelClasses.map((cls) => [
        cls,
        config.confidence_thresholds[cls] ?? config.default_threshold,
      ]),
    );
    const assignedClasses = [
      ...new Set(Object.values(newDoorMapping).filter(Boolean)),
    ] as string[];
    setClassSearch("");
    setConfig({
      ...config,
      model_name: modelName,
      allowed_classes: assignedClasses,
      door_mapping: newDoorMapping,
      confidence_thresholds: newThresholds,
    });
  };

  const activeClasses = modelClassesFor(
    availableModels.find((m) => m.name === config?.model_name),
  );

  const setDoor = (door: string, className: string) => {
    if (!config) return;
    const door_mapping = {
      ...config.door_mapping,
      [door]: className || null,
    };
    const allowed_classes = [
      ...new Set(Object.values(door_mapping).filter(Boolean)),
    ] as string[];
    setConfig({
      ...config,
      door_mapping,
      allowed_classes,
    });
  };

  const setThreshold = (cls: string, val: number) => {
    if (!config) return;
    // Clamp strictly to [0.0, 1.0] per WEB_UI_RULES
    const clamped = Math.min(1.0, Math.max(0.0, val));
    setConfig({
      ...config,
      confidence_thresholds: {
        ...config.confidence_thresholds,
        [cls]: clamped,
      },
    });
  };

  const setDefaultThreshold = (val: number) => {
    if (!config) return;
    const clamped = Math.min(1.0, Math.max(0.0, val));
    setConfig({ ...config, default_threshold: clamped });
  };

  const handleSave = async () => {
    if (!config) return;
    setSaving(true);
    try {
      // #region debug-point A:save-request
      fetch("http://127.0.0.1:7777/event", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          sessionId: "class-config-not-saved",
          runId: "pre-fix",
          hypothesisId: "A",
          location: "BasketConfigTab.handleSave",
          msg: "[DEBUG] Config save request",
          data: {
            basketId,
            doorMapping: config.door_mapping,
            modelName: config.model_name,
          },
          ts: Date.now(),
        }),
      }).catch(() => {});
      // #endregion
      const res = await fetch(`/api/baskets/${basketId}/config`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          door_mapping: config.door_mapping,
          confidence_thresholds: config.confidence_thresholds,
          default_threshold: config.default_threshold,
          model_name: config.model_name || "best.pt",
        }),
      });
      // #region debug-point B:save-response-status
      fetch("http://127.0.0.1:7777/event", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          sessionId: "class-config-not-saved",
          runId: "pre-fix",
          hypothesisId: "B",
          location: "BasketConfigTab.handleSave",
          msg: "[DEBUG] Config save response",
          data: { basketId, status: res.status, ok: res.ok },
          ts: Date.now(),
        }),
      }).catch(() => {});
      // #endregion
      if (res.ok) {
        const updated: BinConfig = await res.json();
        // #region debug-point B:save-response-mapping
        fetch("http://127.0.0.1:7777/event", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            sessionId: "class-config-not-saved",
            runId: "pre-fix",
            hypothesisId: "B",
            location: "BasketConfigTab.handleSave",
            msg: "[DEBUG] Config save response mapping",
            data: {
              basketId,
              doorMapping: updated.door_mapping,
              allowedClasses: updated.allowed_classes,
            },
            ts: Date.now(),
          }),
        }).catch(() => {});
        // #endregion
        setConfig(updated);
        showToast("✓ تم حفظ الإعدادات بنجاح", true);
        onSaved?.();
      } else {
        showToast("فشل الحفظ — تحقق من الخادم", false);
      }
    } catch (error) {
      // #region debug-point A:save-network-error
      fetch("http://127.0.0.1:7777/event", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          sessionId: "class-config-not-saved",
          runId: "pre-fix",
          hypothesisId: "A",
          location: "BasketConfigTab.handleSave",
          msg: "[DEBUG] Config save threw",
          data: { basketId, error: String(error) },
          ts: Date.now(),
        }),
      }).catch(() => {});
      // #endregion
      showToast("خطأ في الاتصال أثناء الحفظ", false);
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div
        style={{ padding: "24px", textAlign: "center", color: "var(--dim)" }}
      >
        جاري تحميل إعدادات السلة...
      </div>
    );
  }

  if (!config) {
    return (
      <div
        style={{
          padding: "24px",
          textAlign: "center",
          color: "var(--danger, #e53e3e)",
        }}
      >
        تعذر تحميل الإعدادات. حاول مرة أخرى.
        <br />
        <button
          className="btn btn-secondary"
          style={{ marginTop: "12px" }}
          onClick={fetchConfig}
        >
          إعادة المحاولة
        </button>
      </div>
    );
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
      {/* Toast notification */}
      {toast && (
        <div
          role="alert"
          style={{
            padding: "10px 16px",
            borderRadius: "10px",
            background: toast.ok ? "var(--g8, #0F3F2C)" : "#c0392b",
            color: "#fff",
            fontWeight: 600,
            fontSize: "0.9rem",
            textAlign: "center",
          }}
        >
          {toast.msg}
        </div>
      )}

      {/* ── AI Model Selection Card ── */}
      <div
        style={{
          border: "1px solid var(--border, #ccc)",
          borderRadius: "12px",
          padding: "16px",
          background: "var(--card-bg, #fff)",
        }}
      >
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            marginBottom: "8px",
            flexWrap: "wrap",
            gap: "6px",
          }}
        >
          <span
            style={{
              fontWeight: 700,
              fontSize: "0.95rem",
              color: "var(--text)",
            }}
          >
            🧠 نموذج الذكاء الاصطناعي (AI Model)
          </span>
          <span
            style={{
              fontSize: "0.75rem",
              padding: "3px 8px",
              borderRadius: "6px",
              background: "var(--g8, #0F3F2C)",
              color: "#fff",
              fontWeight: 600,
            }}
          >
            {config.model_name || "best.pt"}
          </span>
        </div>
        <p
          style={{
            fontSize: "0.8rem",
            color: "var(--dim)",
            marginTop: 0,
            marginBottom: "12px",
          }}
        >
          الموديل المخصص لتصنيف وفرز النفايات لهذه السلة من مجلد{" "}
          <code>Ai/Model</code>.
        </p>

        <div className="spec-row">
          <span className="spec-name">الموديل المعيّن:</span>
          <select
            value={config.model_name || "best.pt"}
            onChange={(e) => setModel(e.target.value)}
            style={{
              padding: "6px 10px",
              borderRadius: "8px",
              border: "1px solid var(--border)",
              fontWeight: 600,
              fontSize: "0.85rem",
              minWidth: 0,
              maxWidth: "100%",
              background: "var(--surface, #fff)",
              color: "var(--text)",
            }}
          >
            {availableModels.length > 0 ? (
              availableModels.map((m) => (
                <option key={m.name} value={m.name}>
                  {m.name} ({m.classes.length} classes) — {m.size_mb} MB{" "}
                  {m.is_default ? "[افتراضي]" : ""}
                </option>
              ))
            ) : (
              <option value="best.pt">best.pt (النموذج الافتراضي)</option>
            )}
          </select>
        </div>
      </div>

      <div className="bin-config-layout">
        <section
          className="bin-config-doors"
          aria-labelledby="door-config-title"
        >
          <div className="bin-config-section-heading">
            <h3 id="door-config-title">تعيين الكلاسات للأبواب</h3>
            <p>
              كل باب يستقبل كلاسًا واحدًا، ويمكن تكرار الكلاس. عند التكرار يفتح
              الباب الأقل امتلاءً.
            </p>
          </div>
          {PHYSICAL_DOORS.map((door, index) => {
            const selectedClass = config.door_mapping[door] ?? "";
            const classColor = selectedClass
              ? getClassColor(
                  selectedClass,
                  activeClasses.indexOf(selectedClass),
                )
              : "var(--dim)";
            return (
              <div className="bin-config-door-row" key={door}>
                <div className="bin-config-door-title">
                  <span
                    className="bin-config-door-marker"
                    style={{ background: `var(--color-door${index + 1})` }}
                    aria-hidden="true"
                  />
                  <label htmlFor={`class-for-${door}`}>
                    {DOOR_LABELS[door]}
                  </label>
                </div>
                <select
                  id={`class-for-${door}`}
                  className="form-input"
                  value={selectedClass}
                  disabled={activeClasses.length === 0}
                  onChange={(event) => setDoor(door, event.target.value)}
                >
                  <option value="">بدون كلاس</option>
                  {activeClasses.map((cls) => (
                    <option key={cls} value={cls}>
                      {getClassLabel(cls)}
                    </option>
                  ))}
                </select>
                <span
                  className="bin-config-door-assignment"
                  style={{ color: classColor }}
                >
                  {selectedClass
                    ? getClassLabel(selectedClass)
                    : "لن يفتح هذا الباب لأي كلاس"}
                </span>
              </div>
            );
          })}
        </section>

        <section
          className="bin-config-classes"
          aria-labelledby="model-classes-title"
        >
          <div className="bin-config-section-heading">
            <h3 id="model-classes-title">كلاسات الموديل المتاحة</h3>
            <p>{activeClasses.length} كلاس من ناتج الموديل المحدد</p>
          </div>
          {activeClasses.length > 0 && (
            <label className="bin-config-search">
              <span>بحث في الكلاسات</span>
              <input
                className="form-input"
                type="search"
                value={classSearch}
                onChange={(event) => setClassSearch(event.target.value)}
                placeholder="اكتب اسم الكلاس"
              />
            </label>
          )}
          <div className="bin-config-class-list">
            {activeClasses
              .filter((cls) =>
                cls.toLowerCase().includes(classSearch.trim().toLowerCase()),
              )
              .map((cls, index) => {
                const assignedDoors = PHYSICAL_DOORS.filter(
                  (door) => config.door_mapping[door] === cls,
                );
                const threshold =
                  config.confidence_thresholds[cls] ?? config.default_threshold;
                const classColor = getClassColor(cls, index);
                return (
                  <div className="bin-config-class-row" key={cls}>
                    <div className="bin-config-class-heading">
                      <strong style={{ color: classColor }}>
                        {getClassLabel(cls)}
                      </strong>
                      <span>
                        {assignedDoors.length > 0
                          ? assignedDoors
                              .map((door) => DOOR_LABELS[door])
                              .join("، ")
                          : "غير معيّن لأي باب"}
                      </span>
                    </div>
                    <div className="bin-config-threshold">
                      <label htmlFor={`threshold-${index}`}>
                        حد الثقة{" "}
                        <strong>{(threshold * 100).toFixed(0)}%</strong>
                      </label>
                      <input
                        id={`threshold-${index}`}
                        type="range"
                        min={0.5}
                        max={0.95}
                        step={0.01}
                        value={threshold}
                        onChange={(event) =>
                          setThreshold(cls, parseFloat(event.target.value))
                        }
                        style={{ accentColor: classColor }}
                        aria-label={`Confidence threshold for ${cls}`}
                      />
                    </div>
                  </div>
                );
              })}
            {activeClasses.length > 0 &&
              !activeClasses.some((cls) =>
                cls.toLowerCase().includes(classSearch.trim().toLowerCase()),
              ) && (
                <p className="bin-config-empty">لا توجد كلاسات مطابقة للبحث.</p>
              )}
            {activeClasses.length === 0 && (
              <p className="bin-config-empty">
                لم تصل قائمة كلاسات لهذا الموديل. تحقق من تحميل بيانات الموديل
                ثم أعد المحاولة.
              </p>
            )}
          </div>
        </section>
      </div>

      {/* Default threshold */}
      <div
        style={{
          border: "1px dashed var(--dim)",
          borderRadius: "12px",
          padding: "16px",
        }}
      >
        <div className="spec-row" style={{ marginBottom: "8px" }}>
          <span className="spec-name" style={{ fontWeight: 700 }}>
            حد الثقة الافتراضي (Default Threshold):
          </span>
          <span className="spec-val mono-val" style={{ fontWeight: 700 }}>
            {(config.default_threshold * 100).toFixed(0)}%
          </span>
        </div>
        <input
          type="range"
          min={0.5}
          max={0.95}
          step={0.01}
          value={config.default_threshold}
          onChange={(e) => setDefaultThreshold(parseFloat(e.target.value))}
          style={{ width: "100%", accentColor: "var(--g8, #0F3F2C)" }}
          aria-label="Default confidence threshold"
        />
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            fontSize: "0.75rem",
            color: "var(--dim)",
            marginTop: "2px",
          }}
        >
          <span>50%</span>
          <span>95%</span>
        </div>
        <p
          style={{
            fontSize: "0.78rem",
            color: "var(--dim)",
            marginTop: "8px",
            marginBottom: 0,
          }}
        >
          يُطبَّق على أي صنف غير مُعرَّف في القائمة أعلاه.
        </p>
      </div>

      {/* Save button */}
      <button
        className="btn"
        style={{ width: "100%", marginTop: "4px" }}
        onClick={handleSave}
        disabled={saving}
        aria-busy={saving}
      >
        {saving ? "جاري الحفظ..." : "💾 حفظ الإعدادات (Save Config)"}
      </button>
    </div>
  );
};

export default BasketConfigTab;
