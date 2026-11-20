import React, { useState, useEffect, useCallback } from "react";
import { Icon } from "./SvgIcons";
import { SwitchState } from "../types";

// ─────────────────────────────────────────────────────────────────────────────
// Types
// ─────────────────────────────────────────────────────────────────────────────

interface TestItem {
  id: string;
  name: string;
  category: "wroom" | "cam" | "sensors" | "actuators" | "comms";
  status: "idle" | "running" | "pass" | "fail";
  message?: string;
  duration_ms?: number;
}

interface DeviceInfo {
  device: string;
  mode?: string;
  fsm_state?: string;
  uptime_s?: number;
  heap_free_bytes?: number;
  camera_ok?: boolean;
  wifi_rssi_dbm?: number;
  wifi_ip?: string;
  psram_found?: boolean;
}

interface DistanceReading {
  avg_cm: number;
  min_cm: number;
  max_cm: number;
  samples_valid: number;
  timeouts: number;
  trigger_state: string;
}

interface AIResult {
  decision: string;
  confidence: number;
}

// ─────────────────────────────────────────────────────────────────────────────
// Initial test list
// ─────────────────────────────────────────────────────────────────────────────

const INITIAL_TESTS: TestItem[] = [
  { id: "wroom_status",      name: "حالة لوحة التحكم WROOM (System Status)",           category: "wroom",     status: "idle" },
  { id: "cam_status",        name: "حالة بوابة الكاميرا CAM (Network Status)",          category: "cam",       status: "idle" },
  { id: "switches",          name: "فحص مفاتيح نهاية المشوار (Limit Switches)",         category: "sensors",   status: "idle" },
  { id: "i2c",               name: "فحص ناقل I2C ووجود الشاشة (I2C Bus Scan)",          category: "sensors",   status: "idle" },
  { id: "distance",          name: "مستشعر المسافة فوق الصوتي (HC-SR04 Distance)",       category: "sensors",   status: "idle" },
  { id: "uart_wroom_to_cam", name: "اتصال تسلسلي WROOM → CAM (UART Ping)",              category: "comms",     status: "idle" },
  { id: "uart_cam_to_wroom", name: "اتصال تسلسلي CAM → WROOM (UART Ping)",              category: "comms",     status: "idle" },
  { id: "lcd",               name: "اختبار إرسال نص لشاشة LCD (Display Preset)",        category: "actuators", status: "idle" },
  { id: "mp3",               name: "اختبار مشغل الصوتيات DFPlayer (MP3 Audio)",         category: "actuators", status: "idle" },
  { id: "server_ai",         name: "اختبار اتصال الذكاء الاصطناعي (Server AI Scan)",    category: "cam",       status: "idle" },
];

const DECISION_COLORS: Record<string, string> = {
  CAN:    "#0D47A1",
  GLASS:  "#00E5FF",
  BOTTLE: "#00E676",
  REJECT: "#F59E0B",
};

const DECISION_AR: Record<string, string> = {
  CAN:    "علبة معدنية (CAN)",
  GLASS:  "زجاجة زجاج (GLASS)",
  BOTTLE: "زجاجة بلاستيك (BOTTLE)",
  REJECT: "مرفوض (REJECT)",
  UNKNOWN:"غير معروف",
};

// ─────────────────────────────────────────────────────────────────────────────
// Styled Button Helper
// ─────────────────────────────────────────────────────────────────────────────
interface ActionBtnProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "danger" | "success" | "warning";
  size?: "sm" | "md" | "lg";
}

const ActionBtn: React.FC<ActionBtnProps> = ({
  variant = "secondary",
  size = "md",
  children,
  style,
  disabled,
  ...props
}) => {
  const baseStyle: React.CSSProperties = {
    display: "inline-flex",
    alignItems: "center",
    justifyContent: "center",
    gap: "8px",
    borderRadius: "8px",
    fontWeight: 700,
    cursor: disabled ? "not-allowed" : "pointer",
    transition: "all 0.2s ease",
    border: "1px solid transparent",
    outline: "none",
    opacity: disabled ? 0.55 : 1,
    whiteSpace: "nowrap",
    userSelect: "none",
    fontSize: size === "sm" ? "12px" : size === "lg" ? "15px" : "13px",
    padding: size === "sm" ? "6px 12px" : size === "lg" ? "10px 20px" : "8px 16px",
    minHeight: size === "sm" ? "32px" : size === "lg" ? "42px" : "36px",
  };

  const variants: Record<string, React.CSSProperties> = {
    primary: {
      background: "#1E3A8A",
      color: "#FFFFFF",
      borderColor: "#1D4ED8",
      boxShadow: "0 2px 4px rgba(30,58,138,0.2)",
    },
    secondary: {
      background: "#FFFFFF",
      color: "#1F2937",
      borderColor: "#D1D5DB",
      boxShadow: "0 1px 2px rgba(0,0,0,0.05)",
    },
    success: {
      background: "#15803D",
      color: "#FFFFFF",
      borderColor: "#16A34A",
      boxShadow: "0 2px 4px rgba(21,128,61,0.2)",
    },
    danger: {
      background: "#B91C1C",
      color: "#FFFFFF",
      borderColor: "#DC2626",
      boxShadow: "0 2px 4px rgba(185,28,28,0.2)",
    },
    warning: {
      background: "#D97706",
      color: "#FFFFFF",
      borderColor: "#F59E0B",
      boxShadow: "0 2px 4px rgba(217,119,6,0.2)",
    },
  };

  return (
    <button
      style={{ ...baseStyle, ...variants[variant], ...style }}
      disabled={disabled}
      {...props}
    >
      {children}
    </button>
  );
};

// ─────────────────────────────────────────────────────────────────────────────
// Component
// ─────────────────────────────────────────────────────────────────────────────

export const DiagnosticTab: React.FC = () => {
  // State
  const [switches, setSwitches]           = useState<Record<string, SwitchState>>({});
  const [frameUrl, setFrameUrl]           = useState<string | null>(null);
  const [isCapturing, setIsCapturing]     = useState<boolean>(false);
  const [logText, setLogText]             = useState<string[]>([]);
  const [servoStatus, setServoStatus]     = useState<string>("");
  const [tests, setTests]                 = useState<TestItem[]>(INITIAL_TESTS);
  const [isRunningAll, setIsRunningAll]   = useState<boolean>(false);
  const [testModeActive, setTestModeActive] = useState<boolean>(false);
  const [lcdText, setLcdText]             = useState<string>("PROCESS");
  const [mp3Track, setMp3Track]           = useState<number>(1);
  const [mp3Vol, setMp3Vol]               = useState<number>(18);

  const [wroomInfo, setWroomInfo]         = useState<DeviceInfo | null>(null);
  const [camInfo, setCamInfo]             = useState<DeviceInfo | null>(null);
  const [distReading, setDistReading]     = useState<DistanceReading | null>(null);
  const [isDistLive, setIsDistLive]       = useState<boolean>(false);
  const [uartPingResult, setUartPingResult] = useState<string | null>(null);
  const [isUartPinging, setIsUartPinging] = useState<boolean>(false);
  const [aiResult, setAiResult]           = useState<AIResult | null>(null);
  const [aiFrame, setAiFrame]             = useState<string | null>(null);
  const [isAiRunning, setIsAiRunning]     = useState<boolean>(false);
  const [i2cResult, setI2cResult]         = useState<string | null>(null);

  const appendLog = (msg: string) => {
    setLogText((prev) => [`[${new Date().toLocaleTimeString("ar-EG")}] ${msg}`, ...prev.slice(0, 100)]);
  };

  // Background polling for switches
  const pollSwitches = useCallback(async () => {
    try {
      const res = await fetch("/api/test/switches");
      if (res.ok) {
        const data = await res.json();
        if (data.details?.switches) setSwitches(data.details.switches);
      }
    } catch (_) {}
  }, []);

  useEffect(() => {
    pollSwitches();
    // Zero background polling in Normal Mode to prevent UART contention!
    // Active polling only occurs when explicitly testing hardware in Test Mode.
    if (!testModeActive) return;
    const interval = setInterval(pollSwitches, 2500);
    return () => clearInterval(interval);
  }, [pollSwitches, testModeActive]);

  // Live distance polling
  useEffect(() => {
    if (!isDistLive) return;
    const interval = setInterval(async () => {
      try {
        const res = await fetch("/api/test/run/distance", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: "{}",
        });
        if (res.ok) {
          const data = await res.json();
          if (data.details) setDistReading(data.details);
        }
      } catch (_) {}
    }, 1200);
    return () => clearInterval(interval);
  }, [isDistLive]);

  // Actions
  const handleEnterTestMode = async () => {
    appendLog("إرسال أمر دخول وضع الاختبار (Enter Test Mode)...");
    try {
      await fetch("/api/test/mode/enter", { method: "POST", headers: { "Content-Type": "application/json" } });
      setTestModeActive(true);
      appendLog("⚠️ تم تفعيل وضع الاختبار: تم إيقاف الـ Workflow لتشغيل التجارب اليدوية بأمان.");
    } catch (err: any) {
      appendLog(`تعذر الدخول لوضع الاختبار: ${err.message}`);
    }
  };

  const handleExitTestMode = async () => {
    appendLog("إرسال أمر الخروج من وضع الاختبار (Exit Test Mode)...");
    try {
      await fetch("/api/test/mode/exit", { method: "POST", headers: { "Content-Type": "application/json" } });
      setTestModeActive(false);
      setIsDistLive(false);
      appendLog("✅ تم إنهاء وضع الاختبار: استئناف عمل السلة كالمعتاد.");
    } catch (err: any) {
      appendLog(`تعذر إنهاء وضع الاختبار: ${err.message}`);
    }
  };

  const handleEmergencyStop = async () => {
    appendLog("🚨 إرسال إيقاف طوارئ فوري (EMERGENCY STOP)!");
    try {
      const res = await fetch("/api/test/stop", { method: "POST" });
      const data = await res.json();
      appendLog(`استجابة الطوارئ: ${data.message || "STOPPED"}`);
    } catch (err: any) {
      appendLog(`خطأ في أمر الطوارئ: ${err.message}`);
    }
  };

  const handleCapture = async (save: boolean = false) => {
    setIsCapturing(true);
    appendLog(save ? "جاري التقاط صورة وحفظها..." : "جاري طلب إطار الكاميرا...");
    try {
      const res = await fetch(`/api/test/camera/frame${save ? "?save=true" : ""}`);
      if (res.ok) {
        const blob = await res.blob();
        setFrameUrl(URL.createObjectURL(blob));
        appendLog("تم استلام إطار الكاميرا بنجاح.");
      } else {
        appendLog(`تعذر التقاط الصورة: HTTP ${res.status}`);
      }
    } catch (err: any) {
      appendLog(`خطأ اتصال بالكاميرا: ${err.message}`);
    } finally {
      setIsCapturing(false);
    }
  };

  const handleServo = async (door: "can" | "glass" | "bottle", action: "open" | "close") => {
    if (!testModeActive) {
      appendLog("⚠️ تنبيه: يرجى الضغط على زر 'دخول وضع الاختبار' أولاً لتشغيل السيرفو.");
      return;
    }
    setServoStatus(`تشغيل سيرفو ${door.toUpperCase()} (${action})...`);
    appendLog(`أمر حركة سيرفو: ${door.toUpperCase()} -> ${action.toUpperCase()}`);
    try {
      const res = await fetch("/api/test/run/servo", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ door, action, max_ms: 3000, force: true }),
      });
      const data = await res.json();
      setServoStatus(`سيرفو ${door}: ${data.ok ? "ناجح" : "فشل"}`);
      appendLog(`نتيجة سيرفو ${door}: ${data.message || (data.ok ? "OK" : "Error")}`);
      pollSwitches();
    } catch (err: any) {
      setServoStatus(`خطأ: ${err.message}`);
      appendLog(`خطأ اتصال بالسيرفو: ${err.message}`);
    }
  };

  const fetchWroomStatus = async () => {
    appendLog("جلب حالة WROOM...");
    try {
      const res = await fetch("/api/test/run/wroom_status", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
      const data = await res.json();
      if (data.details) setWroomInfo(data.details);
      appendLog(`WROOM: ${data.message || (data.ok ? "OK" : "فشل")}`);
    } catch (err: any) {
      appendLog(`خطأ WROOM: ${err.message}`);
    }
  };

  const fetchCamStatus = async () => {
    appendLog("جلب حالة CAM...");
    try {
      const res = await fetch("/api/test/run/cam_status", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
      const data = await res.json();
      if (data.details) setCamInfo(data.details);
      appendLog(`CAM: ${data.message || (data.ok ? "OK" : "فشل")}`);
    } catch (err: any) {
      appendLog(`خطأ CAM: ${err.message}`);
    }
  };

  const fetchDistanceOnce = async () => {
    appendLog("قراءة HC-SR04...");
    try {
      const res = await fetch("/api/test/run/distance", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
      const data = await res.json();
      if (data.details) {
        setDistReading(data.details);
        appendLog(`HC-SR04: ${data.details.avg_cm > 0 ? `${data.details.avg_cm.toFixed(1)} سم` : "timeout — لا قراءة"}`);
      }
    } catch (err: any) {
      appendLog(`خطأ HC-SR04: ${err.message}`);
    }
  };

  const handleUartPing = async () => {
    setIsUartPinging(true);
    setUartPingResult(null);
    appendLog("إرسال UART ping CAM ↔ WROOM...");
    try {
      const res = await fetch("/api/test/run/uart_cam_to_wroom", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
      const data = await res.json();
      const ok = data.ok === true;
      setUartPingResult(ok ? `✅ ناجح — ${data.message}` : `❌ فشل — ${data.message}`);
      appendLog(`UART ping: ${ok ? "ناجح ✓" : "فشل ✗"} (${data.duration_ms || 0}ms)`);
    } catch (err: any) {
      setUartPingResult(`❌ خطأ: ${err.message}`);
      appendLog(`خطأ UART ping: ${err.message}`);
    } finally {
      setIsUartPinging(false);
    }
  };

  const handleAiTest = async () => {
    if (!testModeActive) {
      appendLog("⚠️ يجب تفعيل وضع الاختبار أولاً لتشغيل فحص الذكاء الاصطناعي.");
      return;
    }
    setIsAiRunning(true);
    setAiResult(null);
    setAiFrame(null);
    appendLog("جاري التقاط صورة وإرسالها للذكاء الاصطناعي...");
    try {
      const frameRes = await fetch("/api/test/camera/frame");
      if (frameRes.ok) {
        const blob = await frameRes.blob();
        setAiFrame(URL.createObjectURL(blob));
      }
      const aiRes = await fetch("/api/test/run/server_ai", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
      const data = await aiRes.json();
      if (data.details) {
        setAiResult({ decision: data.details.decision || "UNKNOWN", confidence: data.details.confidence || 0 });
        appendLog(`AI النتيجة: ${DECISION_AR[data.details.decision] || data.details.decision} (ثقة: ${((data.details.confidence || 0) * 100).toFixed(1)}%)`);
      } else {
        appendLog(`AI فشل: ${data.message || "لا استجابة"}`);
      }
    } catch (err: any) {
      appendLog(`خطأ AI: ${err.message}`);
    } finally {
      setIsAiRunning(false);
    }
  };

  const handleI2cScan = async () => {
    appendLog("فحص ناقل I2C...");
    setI2cResult(null);
    try {
      const res = await fetch("/api/test/run/i2c", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
      const data = await res.json();
      const found = data.details?.addresses_found_hex || [];
      const lcdOk = data.details?.lcd_detected;
      setI2cResult(data.ok
        ? `✅ LCD على 0x27: ${lcdOk ? "موجود" : "غير موجود"} | عناوين: ${found.join(", ") || "لا شيء"}`
        : `❌ ${data.message}`);
      appendLog(`I2C: ${data.message} | LCD: ${lcdOk ? "موجود" : "لا"}`);
    } catch (err: any) {
      setI2cResult(`❌ خطأ: ${err.message}`);
      appendLog(`خطأ I2C: ${err.message}`);
    }
  };

  const handleRunSingleTest = async (testId: string) => {
    const readOnlyTests = ["wroom_status", "cam_status", "switches", "i2c", "distance", "uart_wroom_to_cam", "uart_cam_to_wroom"];
    if (!testModeActive && !readOnlyTests.includes(testId)) {
      appendLog("⚠️ تنبيه: يرجى تفعيل وضع الاختبار (Enter Test Mode) لتشغيل هذا الفحص.");
      return;
    }
    setTests((prev) => prev.map((t) => (t.id === testId ? { ...t, status: "running" } : t)));
    appendLog(`بدء فحص: ${testId}...`);
    try {
      let payload: any = {};
      if (testId === "lcd") payload = { preset: lcdText };
      if (testId === "mp3") payload = { track: mp3Track, volume: mp3Vol };

      const res = await fetch(`/api/test/run/${testId}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      const isOk = data.ok === true;
      setTests((prev) =>
        prev.map((t) =>
          t.id === testId
            ? { ...t, status: isOk ? "pass" : "fail", message: data.message, duration_ms: data.duration_ms }
            : t
        )
      );
      appendLog(`فحص ${testId}: ${isOk ? "ناجح ✓" : "فشل ✗"} (${data.duration_ms || 0}ms)`);
      if (testId === "switches" && data.details?.switches) setSwitches(data.details.switches);
      if (testId === "wroom_status" && data.details) setWroomInfo(data.details);
      if (testId === "cam_status" && data.details) setCamInfo(data.details);
      if (testId === "distance" && data.details) setDistReading(data.details);
      if (testId === "i2c") {
        const found = data.details?.addresses_found_hex || [];
        setI2cResult(data.ok ? `✅ LCD: ${data.details?.lcd_detected ? "موجود" : "لا"} | ${found.join(", ") || "لا عناوين"}` : `❌ ${data.message}`);
      }
    } catch (err: any) {
      setTests((prev) => prev.map((t) => (t.id === testId ? { ...t, status: "fail", message: err.message } : t)));
      appendLog(`خطأ في فحص ${testId}: ${err.message}`);
    }
  };

  const handleRunAllTests = async () => {
    if (!testModeActive) {
      appendLog("⚠️ تنبيه: يرجى تفعيل وضع الاختبار (Enter Test Mode) أولاً.");
      return;
    }
    setIsRunningAll(true);
    setTests((prev) => prev.map((t) => ({ ...t, status: "running" })));
    appendLog("🚀 بدء تشغيل كافة الفحوصات (RUN ALL)...");
    try {
      const res = await fetch("/api/test/run-all", { method: "POST", headers: { "Content-Type": "application/json" } });
      const data = await res.json();
      const results = data.results || {};
      setTests((prev) =>
        prev.map((t) => {
          const r = results[t.id];
          if (r) return { ...t, status: r.ok ? "pass" : "fail", message: r.message, duration_ms: r.duration_ms };
          return t;
        })
      );
      appendLog(`اكتملت الفحوصات: ${data.passed || 0}/${data.total_tests || INITIAL_TESTS.length} ناجحة في ${data.total_duration_ms || 0}ms`);
      pollSwitches();
    } catch (err: any) {
      appendLog(`خطأ أثناء تشغيل الفحوصات: ${err.message}`);
      setTests((prev) => prev.map((t) => (t.status === "running" ? { ...t, status: "fail", message: "Connection error" } : t)));
    } finally {
      setIsRunningAll(false);
    }
  };

  const switchKeys = [
    { key: "can_open",     label: "CAN Open (فتح علب)",    pin: 18 },
    { key: "can_close",    label: "CAN Close (غلق علب)",   pin: 19 },
    { key: "glass_open",   label: "GLASS Open (فتح زجاج)",  pin: 23 },
    { key: "glass_close",  label: "GLASS Close (غلق زجاج)", pin: 4  },
    { key: "bottle_open",  label: "BOTTLE Open (فتح بلاستيك)", pin: 13 },
    { key: "bottle_close", label: "BOTTLE Close (غلق بلاستيك)",pin: 14 },
  ];

  const totalPassed = tests.filter((t) => t.status === "pass").length;
  const totalFailed = tests.filter((t) => t.status === "fail").length;

  // ─────────────────────────────────────────────────────────────────────────
  // Inline Card Style (Responsive & Visible)
  // ─────────────────────────────────────────────────────────────────────────
  const cardStyle: React.CSSProperties = {
    background: "#FFFFFF",
    borderRadius: "12px",
    border: "1px solid #E5E7EB",
    boxShadow: "0 1px 3px rgba(0,0,0,0.06)",
    overflow: "hidden",
    display: "flex",
    flexDirection: "column",
  };

  const cardHeaderStyle: React.CSSProperties = {
    padding: "14px 18px",
    background: "#F9FAFB",
    borderBottom: "1px solid #E5E7EB",
    display: "flex",
    alignItems: "center",
    justifyContent: "space-between",
    gap: "12px",
    flexWrap: "wrap",
  };

  const cardBodyStyle: React.CSSProperties = {
    padding: "16px 18px",
    flex: 1,
  };

  return (
    <div style={{ width: "100%", maxWidth: "100%", margin: "0 auto", paddingBottom: "40px", boxSizing: "border-box" }}>
      
      {/* Header */}
      <div style={{ marginBottom: "20px" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "10px", marginBottom: "4px" }}>
          <span style={{ background: "#1E3A8A", color: "#FFF", padding: "2px 8px", borderRadius: "4px", fontSize: "12px", fontWeight: 800 }}>04</span>
          <span style={{ fontSize: "12px", fontWeight: 700, color: "#6B7280", letterSpacing: "1px" }}>DIAGNOSTICS &amp; HARDWARE LAB</span>
        </div>
        <h2 style={{ fontSize: "24px", fontWeight: 800, color: "#111827", margin: 0 }}>مختبر فحص وتشخيص العتاد الكامل</h2>
      </div>

      {/* ── Control Bar ── */}
      <div style={{ ...cardStyle, marginBottom: "24px", padding: "16px 20px" }}>
        <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: "16px" }}>
          
          <div style={{ display: "flex", alignItems: "center", gap: "14px", flexWrap: "wrap" }}>
            <ActionBtn
              variant="primary"
              size="lg"
              onClick={handleRunAllTests}
              disabled={isRunningAll}
            >
              {isRunningAll ? "⏳ جاري فحص المنظومة..." : "▶ تشغيل كافة الفحوصات (Run All)"}
            </ActionBtn>
            <div style={{ fontSize: "14px", fontWeight: 700 }}>
              النتائج: <span style={{ color: "#16A34A" }}>{totalPassed} ناجح</span> |{" "}
              <span style={{ color: totalFailed > 0 ? "#DC2626" : "#6B7280" }}>{totalFailed} فشل</span>
            </div>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: "10px", flexWrap: "wrap" }}>
            {!testModeActive ? (
              <ActionBtn
                variant="warning"
                size="md"
                onClick={handleEnterTestMode}
              >
                ⚙️ دخول وضع الاختبار (Test Mode)
              </ActionBtn>
            ) : (
              <ActionBtn
                variant="success"
                size="md"
                onClick={handleExitTestMode}
              >
                ✓ خروج من وضع الاختبار (استئناف السلة)
              </ActionBtn>
            )}

            <ActionBtn
              variant="danger"
              size="md"
              onClick={handleEmergencyStop}
            >
              🛑 إيقاف طوارئ (STOP)
            </ActionBtn>

            <a
              href="/api/test/report/download/markdown"
              download
              style={{ textDecoration: "none" }}
            >
              <ActionBtn variant="secondary" size="md">
                ⬇ تحميل التقرير (MD)
              </ActionBtn>
            </a>
          </div>

        </div>
      </div>

      {/* ── Automated Tests Suite Grid ── */}
      <div style={{ ...cardStyle, marginBottom: "24px" }}>
        <div style={cardHeaderStyle}>
          <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 700, fontSize: "15px", color: "#111827" }}>
            <Icon name="list" />
            <span>قائمة الفحوصات الآلية للعتاد والشبكة</span>
          </div>
          <span style={{ fontSize: "13px", color: "#6B7280" }}>{INITIAL_TESTS.length} فحوصات قياسية</span>
        </div>
        <div style={cardBodyStyle}>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))", gap: "12px" }}>
            {tests.map((t) => (
              <div
                key={t.id}
                style={{
                  padding: "12px 14px",
                  borderRadius: "8px",
                  border: `1px solid ${t.status === "pass" ? "#BBF7D0" : t.status === "fail" ? "#FECACA" : "#E5E7EB"}`,
                  background: t.status === "pass" ? "#F0FDF4" : t.status === "fail" ? "#FEF2F2" : "#F9FAFB",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                  gap: "10px",
                }}
              >
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ fontWeight: 700, fontSize: "13px", color: "#111827", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                    {t.name}
                  </div>
                  <div style={{ fontSize: "11px", color: t.status === "fail" ? "#DC2626" : "#6B7280", marginTop: "2px" }}>
                    {t.message ? t.message : `ID: ${t.id}`} {t.duration_ms ? `(${t.duration_ms}ms)` : ""}
                  </div>
                </div>

                <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                  <span
                    style={{
                      padding: "4px 8px",
                      borderRadius: "6px",
                      fontSize: "11px",
                      fontWeight: 700,
                      background: t.status === "pass" ? "#DCFCE7" : t.status === "fail" ? "#FEE2E2" : t.status === "running" ? "#FEF3C7" : "#E5E7EB",
                      color: t.status === "pass" ? "#15803D" : t.status === "fail" ? "#B91C1C" : t.status === "running" ? "#B45309" : "#4B5563",
                    }}
                  >
                    {t.status === "pass" ? "ناجح" : t.status === "fail" ? "فشل" : t.status === "running" ? "جاري..." : "انتظار"}
                  </span>
                  <ActionBtn
                    variant="secondary"
                    size="sm"
                    onClick={() => handleRunSingleTest(t.id)}
                    disabled={t.status === "running" || isRunningAll}
                  >
                    فحص
                  </ActionBtn>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* ── Devices Status Row ── */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(340px, 1fr))", gap: "20px", marginBottom: "24px" }}>
        
        {/* WROOM Card */}
        <div style={cardStyle}>
          <div style={cardHeaderStyle}>
            <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 700, fontSize: "14px", color: "#111827" }}>
              <Icon name="chip" />
              <span>لوحة التحكم الرئيسية (ESP32-WROOM)</span>
            </div>
            <ActionBtn variant="secondary" size="sm" onClick={fetchWroomStatus}>تحديث</ActionBtn>
          </div>
          <div style={cardBodyStyle}>
            {wroomInfo ? (
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "10px" }}>
                {[
                  { label: "وضع التشغيل", val: wroomInfo.mode === "test" ? "وضع الاختبار" : "طبيعي" },
                  { label: "حالة الـ FSM", val: wroomInfo.fsm_state || "—" },
                  { label: "وقت العمل (Uptime)", val: wroomInfo.uptime_s !== undefined ? `${wroomInfo.uptime_s}s` : "—" },
                  { label: "الذاكرة الحرة (Heap)", val: wroomInfo.heap_free_bytes !== undefined ? `${Math.round(wroomInfo.heap_free_bytes / 1024)} KB` : "—" },
                ].map(({ label, val }) => (
                  <div key={label} style={{ padding: "10px", background: "#F9FAFB", borderRadius: "8px", border: "1px solid #E5E7EB" }}>
                    <div style={{ fontSize: "11px", color: "#6B7280", marginBottom: "2px" }}>{label}</div>
                    <div style={{ fontWeight: 800, fontSize: "14px", color: "#111827" }}>{val}</div>
                  </div>
                ))}
              </div>
            ) : (
              <div style={{ textAlign: "center", color: "#6B7280", padding: "24px 0", fontSize: "13px" }}>
                اضغط على زر التحديث لجلب حالة WROOM الحالية
              </div>
            )}
          </div>
        </div>

        {/* CAM Card */}
        <div style={cardStyle}>
          <div style={cardHeaderStyle}>
            <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 700, fontSize: "14px", color: "#111827" }}>
              <Icon name="camera" />
              <span>بوابة الكاميرا والشبكة (ESP32-CAM)</span>
            </div>
            <ActionBtn variant="secondary" size="sm" onClick={fetchCamStatus}>تحديث</ActionBtn>
          </div>
          <div style={cardBodyStyle}>
            {camInfo ? (
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "10px" }}>
                {[
                  { label: "حساس الكاميرا", val: camInfo.camera_ok ? "✅ سليم" : "❌ خطأ" },
                  { label: "إشارة Wi-Fi", val: camInfo.wifi_rssi_dbm !== undefined ? `${camInfo.wifi_rssi_dbm} dBm` : "—" },
                  { label: "عنوان IP", val: camInfo.wifi_ip || "—" },
                  { label: "وقت العمل (Uptime)", val: camInfo.uptime_s !== undefined ? `${camInfo.uptime_s}s` : "—" },
                ].map(({ label, val }) => (
                  <div key={label} style={{ padding: "10px", background: "#F9FAFB", borderRadius: "8px", border: "1px solid #E5E7EB" }}>
                    <div style={{ fontSize: "11px", color: "#6B7280", marginBottom: "2px" }}>{label}</div>
                    <div style={{ fontWeight: 800, fontSize: "14px", color: "#111827" }}>{val}</div>
                  </div>
                ))}
              </div>
            ) : (
              <div style={{ textAlign: "center", color: "#6B7280", padding: "24px 0", fontSize: "13px" }}>
                اضغط على زر التحديث لجلب حالة CAM الحالية
              </div>
            )}
          </div>
        </div>

      </div>

      {/* ── Distance Sensor (HC-SR04 with Interrupt) ── */}
      <div style={{ ...cardStyle, marginBottom: "24px" }}>
        <div style={cardHeaderStyle}>
          <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 700, fontSize: "15px", color: "#111827" }}>
            <Icon name="sun" />
            <span>مستشعر المسافة فوق الصوتي HC-SR04 (بنظام Interrupt فوري)</span>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
            <ActionBtn variant="secondary" size="sm" onClick={fetchDistanceOnce}>قراءة فورية واحدة</ActionBtn>
            <ActionBtn
              variant={isDistLive ? "danger" : "success"}
              size="sm"
              onClick={() => setIsDistLive((v) => !v)}
            >
              {isDistLive ? "⏹ إيقاف البث الحي" : "▶ بث حي مستمر (Live)"}
            </ActionBtn>
          </div>
        </div>
        <div style={cardBodyStyle}>
          {distReading ? (
            <div>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "6px" }}>
                <span style={{ fontSize: "20px", fontWeight: 900, color: distReading.avg_cm > 0 && distReading.avg_cm <= 50 ? "#16A34A" : distReading.avg_cm <= 0 ? "#6B7280" : "#D97706" }}>
                  {distReading.avg_cm <= 0 ? "لا يوجد جسم (Out of Range)" : `${distReading.avg_cm.toFixed(1)} سم`}
                </span>
                <span style={{ fontSize: "13px", fontWeight: 700, color: distReading.avg_cm > 0 && distReading.avg_cm <= 50 ? "#16A34A" : "#6B7280" }}>
                  {distReading.avg_cm > 0 && distReading.avg_cm <= 50 ? "🎯 داخل نطاق الكشف (< 50 سم)" : "خارج نطاق الكشف"}
                </span>
              </div>

              {/* Visual Meter Bar */}
              <div style={{ height: "14px", background: "#E5E7EB", borderRadius: "8px", overflow: "hidden", position: "relative", marginBottom: "12px" }}>
                <div
                  style={{
                    height: "100%",
                    width: `${Math.min(100, Math.max(0, (distReading.avg_cm / 150) * 100))}%`,
                    background: distReading.avg_cm > 0 && distReading.avg_cm <= 50 ? "#16A34A" : "#F59E0B",
                    borderRadius: "8px",
                    transition: "width 0.3s ease",
                  }}
                />
              </div>

              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(130px, 1fr))", gap: "10px" }}>
                {[
                  { label: "المتوسط", val: distReading.avg_cm > 0 ? `${distReading.avg_cm.toFixed(1)} cm` : "—" },
                  { label: "أدنى مسافة", val: distReading.min_cm > 0 ? `${distReading.min_cm.toFixed(1)} cm` : "—" },
                  { label: "أقصى مسافة", val: distReading.max_cm > 0 ? `${distReading.max_cm.toFixed(1)} cm` : "—" },
                  { label: "عينات ناجحة", val: `${distReading.samples_valid} عينات` },
                  { label: "Timeouts", val: `${distReading.timeouts}` },
                ].map(({ label, val }) => (
                  <div key={label} style={{ padding: "8px", background: "#F9FAFB", borderRadius: "6px", border: "1px solid #E5E7EB", textAlign: "center" }}>
                    <div style={{ fontSize: "11px", color: "#6B7280" }}>{label}</div>
                    <div style={{ fontWeight: 800, fontSize: "13px", color: "#111827", marginTop: "2px" }}>{val}</div>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div style={{ textAlign: "center", color: "#6B7280", padding: "20px 0", fontSize: "13px" }}>
              اضغط على "قراءة فورية" أو فعّل "البث الحي" لمشاهدة قراءات الحساس اللحظية
            </div>
          )}
        </div>
      </div>

      {/* ── Comms Row (UART & I2C) ── */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(340px, 1fr))", gap: "20px", marginBottom: "24px" }}>
        
        {/* UART Ping */}
        <div style={cardStyle}>
          <div style={cardHeaderStyle}>
            <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 700, fontSize: "14px", color: "#111827" }}>
              <Icon name="terminal" />
              <span>فحص الاتصال التسلسلي (UART CAM ↔ WROOM)</span>
            </div>
          </div>
          <div style={cardBodyStyle}>
            <div style={{ fontSize: "12px", color: "#6B7280", marginBottom: "12px", lineHeight: "1.6" }}>
              اختبار مسار البيانات عبر UART2 (WROOM 16/17) و UART0 (CAM 1/3)
            </div>
            <ActionBtn
              variant="primary"
              size="md"
              style={{ width: "100%", marginBottom: "10px" }}
              onClick={handleUartPing}
              disabled={isUartPinging}
            >
              {isUartPinging ? "جاري الإرسال..." : "📡 إرسال فحص UART Ping الآن"}
            </ActionBtn>
            {uartPingResult && (
              <div style={{ padding: "10px 14px", borderRadius: "8px", fontSize: "13px", fontWeight: 700, background: uartPingResult.startsWith("✅") ? "#F0FDF4" : "#FEF2F2", border: `1px solid ${uartPingResult.startsWith("✅") ? "#BBF7D0" : "#FECACA"}`, color: uartPingResult.startsWith("✅") ? "#15803D" : "#B91C1C" }}>
                {uartPingResult}
              </div>
            )}
          </div>
        </div>

        {/* I2C Scan */}
        <div style={cardStyle}>
          <div style={cardHeaderStyle}>
            <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 700, fontSize: "14px", color: "#111827" }}>
              <Icon name="chip" />
              <span>فحص ناقل الشاشة (I2C Bus Scan)</span>
            </div>
          </div>
          <div style={cardBodyStyle}>
            <div style={{ fontSize: "12px", color: "#6B7280", marginBottom: "12px", lineHeight: "1.6" }}>
              البحث التلقائي عن شاشة LCD 0x27 على الـ pins 21(SDA) و 22(SCL)
            </div>
            <ActionBtn
              variant="primary"
              size="md"
              style={{ width: "100%", marginBottom: "10px" }}
              onClick={handleI2cScan}
            >
              🔍 بدء مسح ناقل I2C
            </ActionBtn>
            {i2cResult && (
              <div style={{ padding: "10px 14px", borderRadius: "8px", fontSize: "13px", fontWeight: 700, background: i2cResult.startsWith("✅") ? "#F0FDF4" : "#FEF2F2", border: `1px solid ${i2cResult.startsWith("✅") ? "#BBF7D0" : "#FECACA"}`, color: i2cResult.startsWith("✅") ? "#15803D" : "#B91C1C" }}>
                {i2cResult}
              </div>
            )}
          </div>
        </div>

      </div>

      {/* ── AI Vision & Classification Test ── */}
      <div style={{ ...cardStyle, marginBottom: "24px" }}>
        <div style={cardHeaderStyle}>
          <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 700, fontSize: "15px", color: "#111827" }}>
            <Icon name="box" />
            <span>اختبار منظومة الذكاء الاصطناعي والكاميرا (AI Pipeline Test)</span>
          </div>
          {!testModeActive && (
            <span style={{ fontSize: "11px", fontWeight: 700, color: "#92400E", background: "#FEF3C7", padding: "4px 8px", borderRadius: "6px" }}>
              ⚠️ يتطلب تفعيل وضع الاختبار
            </span>
          )}
        </div>
        <div style={cardBodyStyle}>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", gap: "20px", alignItems: "start" }}>
            
            {/* Control & Result */}
            <div>
              <div style={{ fontSize: "13px", color: "#6B7280", marginBottom: "14px", lineHeight: "1.6" }}>
                يلتقط إطاراً من كاميرا الـ ESP32-CAM، ويرفعه لخادم الـ AI عبر الشبكة، ويعرض التصنيف الحقيقي لنموذج YOLO.
              </div>

              <ActionBtn
                variant="primary"
                size="lg"
                style={{ width: "100%", marginBottom: "16px" }}
                onClick={handleAiTest}
                disabled={isAiRunning || !testModeActive}
              >
                {isAiRunning ? "⏳ جاري المعالجة بالذكاء الاصطناعي..." : "🤖 التقاط صورة وفحصها بالذكاء الاصطناعي"}
              </ActionBtn>

              {aiResult && (
                <div style={{ padding: "16px", borderRadius: "10px", border: `2px solid ${DECISION_COLORS[aiResult.decision] || "#D1D5DB"}`, background: "#F9FAFB", textAlign: "center" }}>
                  <div style={{ fontSize: "24px", fontWeight: 900, color: DECISION_COLORS[aiResult.decision] || "#111827", marginBottom: "4px" }}>
                    {DECISION_AR[aiResult.decision] || aiResult.decision}
                  </div>
                  <div style={{ fontSize: "13px", color: "#6B7280", marginBottom: "10px" }}>
                    نسبة الثقة: <strong>{((aiResult.confidence || 0) * 100).toFixed(1)}%</strong>
                  </div>
                  <div style={{ height: "10px", background: "#E5E7EB", borderRadius: "5px", overflow: "hidden" }}>
                    <div style={{ height: "100%", width: `${(aiResult.confidence || 0) * 100}%`, background: DECISION_COLORS[aiResult.decision] || "#16A34A", borderRadius: "5px", transition: "width 0.4s ease" }} />
                  </div>
                </div>
              )}
            </div>

            {/* Visual Preview */}
            <div style={{ height: "220px", background: "#111827", borderRadius: "8px", overflow: "hidden", display: "flex", alignItems: "center", justifyContent: "center" }}>
              {aiFrame ? (
                <img src={aiFrame} alt="AI Frame" style={{ width: "100%", height: "100%", objectFit: "contain" }} />
              ) : (
                <div style={{ color: "#9CA3AF", textAlign: "center", fontSize: "13px" }}>
                  <Icon name="camera" style={{ fontSize: "32px", display: "block", margin: "0 auto 8px" }} />
                  ستظهر صورة الفحص هنا فور التقاطها
                </div>
              )}
            </div>

          </div>
        </div>
      </div>

      {/* ── Actuators & Hardware Interactive Widgets ── */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(340px, 1fr))", gap: "20px", marginBottom: "24px" }}>
        
        {/* Limit Switches Live */}
        <div style={cardStyle}>
          <div style={cardHeaderStyle}>
            <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 700, fontSize: "14px", color: "#111827" }}>
              <Icon name="chip" />
              <span>مفاتيح نهاية المشوار (Limit Switches)</span>
            </div>
            <ActionBtn variant="secondary" size="sm" onClick={pollSwitches}>تحديث</ActionBtn>
          </div>
          <div style={cardBodyStyle}>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "10px" }}>
              {switchKeys.map((sw) => {
                const isPressed = switches[sw.key]?.pressed;
                return (
                  <div
                    key={sw.key}
                    style={{
                      padding: "10px",
                      borderRadius: "8px",
                      border: `1px solid ${isPressed ? "#86EFAC" : "#E5E7EB"}`,
                      background: isPressed ? "#F0FDF4" : "#F9FAFB",
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "space-between",
                    }}
                  >
                    <div>
                      <div style={{ fontWeight: 700, fontSize: "12px", color: "#111827" }}>{sw.label}</div>
                      <div style={{ fontSize: "10px", color: "#6B7280" }}>GPIO {sw.pin}</div>
                    </div>
                    <span
                      style={{
                        width: "12px",
                        height: "12px",
                        borderRadius: "50%",
                        background: isPressed ? "#16A34A" : "#D1D5DB",
                        boxShadow: isPressed ? "0 0 8px #16A34A" : "none",
                      }}
                    />
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        {/* Camera Live Stream/Snap */}
        <div style={cardStyle}>
          <div style={cardHeaderStyle}>
            <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 700, fontSize: "14px", color: "#111827" }}>
              <Icon name="camera" />
              <span>معاينة الكاميرا الفورية (Vision Feed)</span>
            </div>
          </div>
          <div style={cardBodyStyle}>
            <div style={{ height: "160px", background: "#111827", borderRadius: "8px", overflow: "hidden", display: "flex", alignItems: "center", justifyContent: "center", marginBottom: "12px" }}>
              {frameUrl ? (
                <img src={frameUrl} alt="Camera Preview" style={{ width: "100%", height: "100%", objectFit: "contain" }} />
              ) : (
                <div style={{ color: "#9CA3AF", textAlign: "center", fontSize: "13px" }}>
                  <Icon name="camera" style={{ fontSize: "28px", display: "block", margin: "0 auto 6px" }} />
                  اضغط على المعاينة لعرض صورة الكاميرا
                </div>
              )}
            </div>
            <div style={{ display: "flex", gap: "8px" }}>
              <ActionBtn variant="secondary" size="sm" style={{ flex: 1 }} onClick={() => handleCapture(false)} disabled={isCapturing}>
                {isCapturing ? "جاري الجلب..." : "معاينة سريعة"}
              </ActionBtn>
              <ActionBtn variant="primary" size="sm" style={{ flex: 1 }} onClick={() => handleCapture(true)} disabled={isCapturing}>
                التقاط وحفظ
              </ActionBtn>
            </div>
          </div>
        </div>

      </div>

      {/* ── Servo Doors Direct Control ── */}
      <div style={{ ...cardStyle, marginBottom: "24px" }}>
        <div style={cardHeaderStyle}>
          <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 700, fontSize: "15px", color: "#111827" }}>
            <Icon name="box" />
            <span>التحكم المباشر في مواتير الأبواب (Servo Actuators)</span>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
            {servoStatus && <span style={{ fontSize: "12px", fontWeight: 800, color: "#1E3A8A" }}>{servoStatus}</span>}
            {!testModeActive && (
              <span style={{ fontSize: "11px", fontWeight: 700, color: "#92400E", background: "#FEF3C7", padding: "4px 8px", borderRadius: "6px" }}>
                ⚠️ يتطلب وضع الاختبار
              </span>
            )}
          </div>
        </div>
        <div style={cardBodyStyle}>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: "16px" }}>
            {[
              { id: "can",    name: "باب العلب المعدنية (CAN)", color: "#0D47A1" },
              { id: "glass",  name: "باب الزجاج (GLASS)", color: "#00E5FF" },
              { id: "bottle", name: "باب البلاستيك (BOTTLE)", color: "#00E676" },
            ].map(({ id, name, color }) => (
              <div key={id} style={{ padding: "14px", border: "1px solid #E5E7EB", borderRadius: "8px", background: "#F9FAFB" }}>
                <div style={{ fontWeight: 800, fontSize: "13px", color, marginBottom: "12px" }}>{name}</div>
                <div style={{ display: "flex", gap: "8px" }}>
                  <ActionBtn
                    variant="secondary"
                    size="sm"
                    style={{ flex: 1 }}
                    onClick={() => handleServo(id as any, "open")}
                    disabled={!testModeActive}
                  >
                    فتح الباب ↑
                  </ActionBtn>
                  <ActionBtn
                    variant="secondary"
                    size="sm"
                    style={{ flex: 1 }}
                    onClick={() => handleServo(id as any, "close")}
                    disabled={!testModeActive}
                  >
                    إغلاق الباب ↓
                  </ActionBtn>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* ── Actuators: LCD Screen & MP3 Player ── */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(340px, 1fr))", gap: "20px", marginBottom: "24px" }}>
        
        {/* LCD Control */}
        <div style={cardStyle}>
          <div style={cardHeaderStyle}>
            <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 700, fontSize: "14px", color: "#111827" }}>
              <Icon name="sun" />
              <span>فحص شاشة العرض (LCD Display 16x2)</span>
            </div>
          </div>
          <div style={cardBodyStyle}>
            <div style={{ display: "flex", gap: "6px", marginBottom: "12px", flexWrap: "wrap" }}>
              {["PROCESS", "READY", "FULL", "CLEAR"].map((p) => (
                <ActionBtn
                  key={p}
                  variant={lcdText === p ? "primary" : "secondary"}
                  size="sm"
                  style={{ flex: 1, minWidth: "60px" }}
                  onClick={() => setLcdText(p)}
                >
                  {p}
                </ActionBtn>
              ))}
            </div>
            <input
              type="text"
              value={lcdText}
              onChange={(e) => setLcdText(e.target.value)}
              placeholder="اكتب نصاً مخصصاً للشاشة..."
              style={{ width: "100%", padding: "8px 12px", borderRadius: "6px", border: "1px solid #D1D5DB", marginBottom: "10px", fontSize: "13px", boxSizing: "border-box" }}
            />
            <ActionBtn
              variant="secondary"
              size="md"
              style={{ width: "100%" }}
              onClick={() => handleRunSingleTest("lcd")}
            >
              إرسال للشاشة الآن ("{lcdText}")
            </ActionBtn>
          </div>
        </div>

        {/* MP3 Control */}
        <div style={cardStyle}>
          <div style={cardHeaderStyle}>
            <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 700, fontSize: "14px", color: "#111827" }}>
              <Icon name="sound" />
              <span>مشغل الصوتيات (DFPlayer Mini MP3)</span>
            </div>
          </div>
          <div style={cardBodyStyle}>
            <div style={{ marginBottom: "12px" }}>
              <label style={{ fontSize: "12px", fontWeight: 700, color: "#374151", display: "block", marginBottom: "4px" }}>المسار الصوتي (Track):</label>
              <select
                value={mp3Track}
                onChange={(e) => setMp3Track(Number(e.target.value))}
                style={{ width: "100%", padding: "8px 10px", borderRadius: "6px", border: "1px solid #D1D5DB", fontSize: "13px" }}
              >
                <option value={1}>المسار 1 — صوت المسح (Scan)</option>
                <option value={2}>المسار 2 — صوت النجاح والقبول (Success)</option>
                <option value={3}>المسار 3 — صوت الامتلاء (Full)</option>
                <option value={4}>المسار 4 — صوت الرفض (Reject)</option>
              </select>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: "10px", marginBottom: "12px" }}>
              <label style={{ fontSize: "12px", fontWeight: 700, color: "#374151", flexShrink: 0 }}>مستوى الصوت:</label>
              <input
                type="range"
                min={5}
                max={25}
                value={mp3Vol}
                onChange={(e) => setMp3Vol(Number(e.target.value))}
                style={{ flex: 1 }}
              />
              <span style={{ fontSize: "13px", fontWeight: 800, color: "#111827", minWidth: "24px" }}>{mp3Vol}</span>
            </div>
            <ActionBtn
              variant="secondary"
              size="md"
              style={{ width: "100%" }}
              onClick={() => handleRunSingleTest("mp3")}
            >
              ▶ تشغيل المقطع الصوتي التجريبي
            </ActionBtn>
          </div>
        </div>

      </div>

      {/* ── Console Log ── */}
      <div style={cardStyle}>
        <div style={cardHeaderStyle}>
          <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 700, fontSize: "14px", color: "#111827" }}>
            <Icon name="terminal" />
            <span>سجل رسائل وأوامر الفحص المباشر (Diagnostic Console)</span>
          </div>
          <ActionBtn variant="secondary" size="sm" onClick={() => setLogText([])}>مسح السجل</ActionBtn>
        </div>
        <div style={cardBodyStyle}>
          <div
            style={{
              maxHeight: "220px",
              overflowY: "auto",
              fontFamily: "monospace",
              fontSize: "12px",
              background: "#111827",
              color: "#F3F4F6",
              padding: "12px",
              borderRadius: "8px",
              lineHeight: "1.7",
            }}
          >
            {logText.length > 0 ? (
              logText.map((l, i) => (
                <div
                  key={i}
                  style={{
                    color: l.includes("❌") || l.includes("خطأ") ? "#F87171" : l.includes("✅") ? "#4ADE80" : l.includes("⚠️") ? "#FBBF24" : "#F3F4F6",
                  }}
                >
                  {l}
                </div>
              ))
            ) : (
              <div style={{ color: "#9CA3AF" }}>جاهز لاستقبال الأوامر وفحوصات العتاد...</div>
            )}
          </div>
        </div>
      </div>

    </div>
  );
};
