import React, { useState, useEffect, useCallback } from "react";
import { Icon } from "./SvgIcons";
import { SwitchState } from "../types";
import {
  Play,
  Stop,
  Gear,
  DownloadSimple,
  ArrowClockwise,
  CheckCircle,
  XCircle,
  Hourglass,
  ListBullets,
  Cpu,
  Camera,
  Terminal,
  Copy,
  Trash,
  MagnifyingGlass,
  X,
} from "@phosphor-icons/react";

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
  { id: "camera_flash",      name: "فحص فلاش الكاميرا وميض LED (Camera Flash LED)",      category: "cam",       status: "idle" },
];

const CATEGORY_MAP: Record<string, { label: string; bg: string; color: string; border: string }> = {
  wroom:     { label: "WROOM", bg: "#EFF6FF", color: "#1D4ED8", border: "#BFDBFE" },
  cam:       { label: "CAM", bg: "#F5F3FF", color: "#6D28D9", border: "#DDD6FE" },
  sensors:   { label: "مستشعر", bg: "#ECFDF5", color: "#047857", border: "#A7F3D0" },
  actuators: { label: "مشغل", bg: "#FFFBEB", color: "#B45309", border: "#FDE68A" },
  comms:     { label: "اتصال UART", bg: "#F0FDF4", color: "#15803D", border: "#BBF7D0" },
};

const CATEGORY_FILTERS = [
  { id: "all",       label: "كافة الفحوصات" },
  { id: "wroom",     label: "لوحة WROOM" },
  { id: "cam",       label: "بوابة CAM" },
  { id: "sensors",   label: "المستشعرات" },
  { id: "actuators", label: "المشغلات" },
  { id: "comms",     label: "اتصال UART" },
];

const DECISION_COLORS: Record<string, string> = {
  DOOR1:  "var(--color-door1)",
  DOOR2:  "var(--color-door2)",
  DOOR3:  "var(--color-door3)",
  REJECT: "var(--warning)",
};

const DECISION_AR: Record<string, string> = {
  DOOR1:  "الباب 1 (Door 1)",
  DOOR2:  "الباب 2 (Door 2)",
  DOOR3:  "الباب 3 (Door 3)",
  REJECT: "مرفوض (REJECT)",
  UNKNOWN:"غير معروف",
};

// ─────────────────────────────────────────────────────────────────────────────
// Styled Button Helper
// ─────────────────────────────────────────────────────────────────────────────
interface ActionBtnProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "danger" | "success" | "warning" | "ghost";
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
    borderRadius: "10px",
    fontWeight: 700,
    cursor: disabled ? "not-allowed" : "pointer",
    transition: "all 0.2s ease",
    border: "1px solid transparent",
    outline: "none",
    opacity: disabled ? 0.55 : 1,
    whiteSpace: "nowrap",
    userSelect: "none",
    fontSize: size === "sm" ? "13px" : size === "lg" ? "15px" : "14px",
    padding: size === "sm" ? "8px 14px" : size === "lg" ? "12px 24px" : "10px 18px",
    minHeight: size === "lg" ? "46px" : "40px",
    minWidth: "40px",
  };

  const variants: Record<string, React.CSSProperties> = {
    primary: {
      background: "var(--g8, #0F3F2C)",
      color: "#FFFFFF",
      borderColor: "var(--g7, #1B6B45)",
      boxShadow: "0 2px 4px rgba(15,63,44,0.2)",
    },
    secondary: {
      background: "var(--card, #FFFFFF)",
      color: "var(--ink, #17301F)",
      borderColor: "var(--line, #CFD9C8)",
      boxShadow: "0 1px 2px rgba(0,0,0,0.05)",
    },
    ghost: {
      background: "transparent",
      color: "#5B6B63",
      borderColor: "var(--line, #CFD9C8)",
    },
    success: {
      background: "var(--g7, #1B6B45)",
      color: "#FFFFFF",
      borderColor: "var(--leaf, #5BAA3C)",
      boxShadow: "0 2px 4px rgba(27,107,69,0.2)",
    },
    danger: {
      background: "var(--danger, #B3261E)",
      color: "#FFFFFF",
      borderColor: "#DC2626",
      boxShadow: "0 2px 4px rgba(179,38,30,0.2)",
    },
    warning: {
      background: "var(--warning, #B45309)",
      color: "#FFFFFF",
      borderColor: "#D97706",
      boxShadow: "0 2px 4px rgba(180,83,9,0.2)",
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
    // HH:MM:SS with Western digits — en-US locale avoids Arabic-Indic numerals
    const ts = new Date().toLocaleTimeString('en-US', { hour12: false });
    setLogText((prev) => [`[${ts}] ${msg}`, ...prev.slice(0, 100)]);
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

  const handleServo = async (door: "door1" | "door2" | "door3" | string, action: "open" | "close") => {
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

  const [flashStatus, setFlashStatus]     = useState<string>("");

  const handleFlashAction = async (action: "blink" | "on" | "off") => {
    try {
      appendLog(`إرسال أمر فلاش الكاميرا (${action})...`);
      const res = await fetch("/api/test/run/flash", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action }),
      });
      const data = await res.json();
      if (data.ok) {
        setFlashStatus(action === "blink" ? "وميض نشط ✨" : action === "on" ? "الفلاش يعمل 💡" : "الفلاش مطفأ");
        appendLog(`✅ فلاش الكاميرا: تم تنفيذ أمر ${action}`);
        setTimeout(() => setFlashStatus(""), 4000);
      } else {
        appendLog(`❌ فلاش الكاميرا: فشل (${data.message})`);
      }
    } catch (err: any) {
      appendLog(`❌ خطأ في فلاش الكاميرا: ${err.message}`);
    }
  };

  const handleRunSingleTest = async (testId: string) => {
    const readOnlyTests = ["wroom_status", "cam_status", "switches", "i2c", "distance", "uart_wroom_to_cam", "uart_cam_to_wroom", "camera_flash"];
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

  const [selectedCategory, setSelectedCategory] = useState<string>("all");
  const [testSearch, setTestSearch]             = useState<string>("");
  const [copiedLogs, setCopiedLogs]             = useState<boolean>(false);

  const handleResetTests = () => {
    setTests(INITIAL_TESTS);
    appendLog("تمت إعادة تعيين حالة كافة الفحوصات إلى الوضع الأولي.");
  };

  const handleCopyLogs = () => {
    if (navigator.clipboard) {
      navigator.clipboard.writeText(logText.join("\n"));
      setCopiedLogs(true);
      setTimeout(() => setCopiedLogs(false), 2000);
      appendLog("📋 تم نسخ سجل التشخيص بنجاح.");
    }
  };

  const switchKeys = [
    { key: "door1_open",  label: "الباب 1 مفتوح (Door 1 Open)",  pin: 18 },
    { key: "door1_close", label: "الباب 1 مغلق (Door 1 Close)", pin: 19 },
    { key: "door2_open",  label: "الباب 2 مفتوح (Door 2 Open)",  pin: 23 },
    { key: "door2_close", label: "الباب 2 مغلق (Door 2 Close)", pin: 4  },
    { key: "door3_open",  label: "الباب 3 مفتوح (Door 3 Open)",  pin: 13 },
    { key: "door3_close", label: "الباب 3 مغلق (Door 3 Close)", pin: 14 },
  ];

  const totalPassed    = tests.filter((t) => t.status === "pass").length;
  const totalFailed    = tests.filter((t) => t.status === "fail").length;
  const totalRunning   = tests.filter((t) => t.status === "running").length;
  const totalIdle      = tests.filter((t) => t.status === "idle").length;
  const totalCompleted = totalPassed + totalFailed;
  const progressPct    = Math.round((totalCompleted / tests.length) * 100);

  const filteredTests = tests.filter((t) => {
    const matchesCat = selectedCategory === "all" || t.category === selectedCategory;
    const q = testSearch.trim().toLowerCase();
    const matchesSearch = !q || t.name.toLowerCase().includes(q) || t.id.toLowerCase().includes(q);
    return matchesCat && matchesSearch;
  });

  // ─────────────────────────────────────────────────────────────────────────
  // Inline Card Style (Responsive & Visible)
  // ─────────────────────────────────────────────────────────────────────────
  const cardStyle: React.CSSProperties = {
    background: "var(--card, #FFFFFF)",
    borderRadius: "var(--radius-card, 18px)",
    border: "var(--border-card, 2px solid #0F3F2C)",
    boxShadow: "0 2px 6px rgba(10,54,38,0.06)",
    overflow: "hidden",
    display: "flex",
    flexDirection: "column",
  };

  const cardHeaderStyle: React.CSSProperties = {
    padding: "14px 18px",
    background: "var(--cream, #F6F8F1)",
    borderBottom: "1px solid var(--line, #CFD9C8)",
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
      <div className="section-header" style={{ marginBottom: "20px" }}>
        <div className="sec-num">04</div>
        <div className="sec-en">DIAGNOSTICS</div>
        <h2 className="sec-ar">مختبر فحص وتشخيص العتاد الكامل</h2>
        <div className="sec-rule"></div>
      </div>

      {/* ── Control Bar ── */}
      <div style={{ ...cardStyle, marginBottom: "24px", padding: "18px 22px" }}>
        <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: "16px" }}>
          
          {/* Main Action Group: Primary, Secondary, Ghost */}
          <div style={{ display: "flex", alignItems: "center", gap: "10px", flexWrap: "wrap" }}>
            <ActionBtn
              variant="primary"
              size="lg"
              onClick={handleRunAllTests}
              disabled={isRunningAll}
              style={{ minHeight: "46px", padding: "10px 22px", fontSize: "15.5px" }}
            >
              <Play size={18} weight="fill" />
              {isRunningAll ? "⏳ جاري فحص المنظومة..." : "تشغيل كافة الفحوصات (Run All)"}
            </ActionBtn>

            {!testModeActive ? (
              <ActionBtn
                variant="secondary"
                size="md"
                onClick={handleEnterTestMode}
                style={{ minHeight: "44px" }}
              >
                <Gear size={17} weight="bold" />
                وضع الاختبار (Test Mode)
              </ActionBtn>
            ) : (
              <ActionBtn
                variant="success"
                size="md"
                onClick={handleExitTestMode}
                style={{ minHeight: "44px" }}
              >
                <CheckCircle size={17} weight="bold" />
                خروج من وضع الاختبار (نشط)
              </ActionBtn>
            )}

            <a
              href="/api/test/report/download/markdown"
              download
              style={{ textDecoration: "none" }}
            >
              <ActionBtn variant="ghost" size="md" style={{ minHeight: "44px" }}>
                <DownloadSimple size={17} weight="bold" />
                تحميل التقرير (MD)
              </ActionBtn>
            </a>

            <ActionBtn
              variant="ghost"
              size="md"
              onClick={handleResetTests}
              style={{ minHeight: "44px" }}
              title="إعادة ضبط حالة كافة الفحوصات"
            >
              <ArrowClockwise size={17} weight="bold" />
              إعادة ضبط
            </ActionBtn>
          </div>

          {/* Emergency Stop: Separated with space */}
          <div style={{ marginInlineStart: "auto" }}>
            <ActionBtn
              variant="danger"
              size="md"
              onClick={handleEmergencyStop}
              style={{ minHeight: "46px", padding: "10px 22px", fontSize: "15px" }}
            >
              <Stop size={19} weight="fill" />
              🛑 إيقاف طوارئ (STOP)
            </ActionBtn>
          </div>

        </div>

        {/* Status Counter Bar */}
        <div
          style={{
            marginTop: "16px",
            paddingTop: "14px",
            borderTop: "1px solid var(--line, #CFD9C8)",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            flexWrap: "wrap",
            gap: "12px",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
            <span className="test-stat-chip" style={{ background: "#F1F5F9", color: "var(--dim)" }}>
              الوضع الحالي: <strong style={{ color: testModeActive ? "#B45309" : "var(--g8)" }}>{testModeActive ? "وضع الاختبار (Test Sandbox)" : "الوضع الطبيعي (Normal)"}</strong>
            </span>
            <span className="test-stat-chip" style={{ background: "#DCFCE7", color: "#15803D" }}>
              <CheckCircle size={15} weight="bold" />
              {totalPassed} ناجح
            </span>
            <span className="test-stat-chip" style={{ background: totalFailed > 0 ? "#FEE2E2" : "#F8FAFC", color: totalFailed > 0 ? "#B91C1C" : "var(--dim)" }}>
              <XCircle size={15} weight="bold" />
              {totalFailed} فشل
            </span>
            <span className="test-stat-chip" style={{ background: "#F1F5F9", color: "#475569" }}>
              {totalIdle} في الانتظار
            </span>
          </div>

          {totalCompleted > 0 && (
            <div style={{ fontSize: "13.5px", fontWeight: 700, color: "var(--ink)" }}>
              نسبة الإنجاز: <span className="mono-val" style={{ color: "var(--g7)" }}>{progressPct}%</span> ({totalCompleted}/{tests.length})
            </div>
          )}
        </div>
      </div>

      {/* ── Automated Tests Suite Vertical List ── */}
      <div className="test-suite-card">
        {/* Card Header */}
        <div style={cardHeaderStyle}>
          <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
            <ListBullets size={22} weight="bold" color="var(--g8)" />
            <span style={{ fontWeight: 800, fontSize: "17px", color: "var(--ink)" }}>
              قائمة الفحوصات الآلية الشاملة للعتاد والشبكة
            </span>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <span style={{ fontSize: "13px", fontWeight: 700, color: "var(--dim)" }}>
              {filteredTests.length} من أصل {INITIAL_TESTS.length} فحص
            </span>
          </div>
        </div>

        {/* Category Filters & Quick Search Bar */}
        <div className="test-filter-bar">
          <div style={{ display: "flex", alignItems: "center", gap: "6px", flexWrap: "wrap", flex: 1 }}>
            {CATEGORY_FILTERS.map((cat) => {
              const count = cat.id === "all" ? tests.length : tests.filter((t) => t.category === cat.id).length;
              const isActive = selectedCategory === cat.id;

              return (
                <button
                  key={cat.id}
                  type="button"
                  className={`test-filter-pill ${isActive ? "active" : ""}`}
                  onClick={() => setSelectedCategory(cat.id)}
                >
                  <span>{cat.label}</span>
                  <span className="test-filter-count">{count}</span>
                </button>
              );
            })}
          </div>

          {/* Quick Search inside tests */}
          <div style={{ position: "relative", minWidth: "200px" }}>
            <input
              type="text"
              value={testSearch}
              onChange={(e) => setTestSearch(e.target.value)}
              placeholder="ابحث باسم أو رمز الفحص..."
              style={{
                width: "100%",
                padding: "7px 32px 7px 12px",
                borderRadius: "8px",
                border: "1px solid var(--line, #CFD9C8)",
                fontSize: "13px",
                fontFamily: "var(--font-arabic)",
                outline: "none",
                background: "#FFFFFF",
                boxSizing: "border-box",
              }}
            />
            <MagnifyingGlass
              size={15}
              style={{
                position: "absolute",
                insetInlineEnd: "10px",
                top: "50%",
                transform: "translateY(-50%)",
                color: "var(--dim)",
                pointerEvents: "none",
              }}
            />
            {testSearch && (
              <button
                type="button"
                onClick={() => setTestSearch("")}
                style={{
                  position: "absolute",
                  insetInlineStart: "8px",
                  top: "50%",
                  transform: "translateY(-50%)",
                  background: "transparent",
                  border: "none",
                  cursor: "pointer",
                  color: "var(--dim)",
                  padding: "2px",
                  display: "flex",
                }}
              >
                <X size={14} />
              </button>
            )}
          </div>
        </div>

        {/* Optional Progress Bar during Run All or after tests */}
        {(isRunningAll || totalCompleted > 0) && (
          <div style={{ padding: "10px 18px 0", background: "#F8FAFC" }}>
            <div style={{ display: "flex", justifyContent: "space-between", fontSize: "12px", fontWeight: 700, color: "var(--dim)" }}>
              <span>تقدم الفحص الآلي ({totalCompleted} من {tests.length})</span>
              <span className="mono-val">{progressPct}%</span>
            </div>
            <div className="test-progress-bar-wrap">
              <div className="test-progress-bar-fill" style={{ width: `${progressPct}%` }} />
            </div>
          </div>
        )}

        {/* Tests List Body */}
        <div style={cardBodyStyle}>
          {filteredTests.length === 0 ? (
            <div style={{ textAlign: "center", padding: "40px 16px", color: "var(--dim)" }}>
              <MagnifyingGlass size={32} style={{ display: "block", margin: "0 auto 8px", opacity: 0.5 }} />
              <div style={{ fontWeight: 700, fontSize: "15px" }}>لا توجد فحوصات مطابقة لمعايير البحث</div>
              <button
                type="button"
                className="btn-secondary"
                style={{ marginTop: "12px", padding: "6px 14px", fontSize: "13px", borderRadius: "8px" }}
                onClick={() => { setSelectedCategory("all"); setTestSearch(""); }}
              >
                إظهار كافة الفحوصات
              </button>
            </div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
              {filteredTests.map((t) => {
                const match = t.name.match(/^(.*?)\s*(\(.*?\))$/);
                const arName = match ? match[1].trim() : t.name;
                const enName = match ? match[2].trim() : "";
                const catMeta = CATEGORY_MAP[t.category] || { label: t.category, bg: "#F1F5F9", color: "#475569", border: "#CBD5E1" };

                return (
                  <div
                    key={t.id}
                    className={`test-item-row status-${t.status}`}
                  >
                    {/* Right Side: Identity & Details */}
                    <div style={{ flex: 1, minWidth: "240px" }}>
                      <div style={{ display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap", marginBottom: "4px" }}>
                        <span
                          className="test-cat-badge"
                          style={{
                            background: catMeta.bg,
                            color: catMeta.color,
                            border: `1px solid ${catMeta.border}`,
                          }}
                        >
                          {catMeta.label}
                        </span>
                        <div style={{ fontWeight: 800, fontSize: "16px", color: "var(--ink)", lineHeight: 1.4 }}>
                          {arName}
                        </div>
                      </div>

                      <div style={{ display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
                        <code className="test-id-code mono-val">
                          {t.id}
                        </code>
                        {enName && (
                          <span style={{ fontSize: "13px", color: "var(--dim)" }}>
                            {enName}
                          </span>
                        )}
                        {t.duration_ms !== undefined && (
                          <span className="test-duration-chip mono-val">
                            ⏱️ {t.duration_ms}ms
                          </span>
                        )}
                        {t.message && (
                          <span
                            style={{
                              fontSize: "13px",
                              fontWeight: 700,
                              color: t.status === "fail" ? "#DC2626" : t.status === "pass" ? "#15803D" : "var(--dim)",
                            }}
                          >
                            • {t.message}
                          </span>
                        )}
                      </div>
                    </div>

                    {/* Left Side: Status & Action Button */}
                    <div style={{ display: "flex", alignItems: "center", gap: "10px", flexShrink: 0 }}>
                      <span className={`test-status-badge ${t.status}`}>
                        {t.status === "pass" && <CheckCircle size={15} weight="bold" />}
                        {t.status === "fail" && <XCircle size={15} weight="bold" />}
                        {t.status === "running" && <Hourglass size={15} weight="bold" />}
                        {t.status === "pass" ? "ناجح" : t.status === "fail" ? "فشل" : t.status === "running" ? "قيد الفحص..." : "في الانتظار"}
                      </span>

                      <ActionBtn
                        variant="secondary"
                        size="sm"
                        onClick={() => handleRunSingleTest(t.id)}
                        disabled={t.status === "running" || isRunningAll}
                        style={{ minHeight: "40px", minWidth: "76px", padding: "8px 14px" }}
                      >
                        <Play size={14} weight="fill" />
                        فحص
                      </ActionBtn>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {/* ── Devices Status Row ── */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 300px), 1fr))", gap: "20px", marginBottom: "24px" }}>
        
        {/* WROOM Card */}
        <div style={cardStyle}>
          <div style={cardHeaderStyle}>
            <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 700, fontSize: "15px", color: "var(--ink)" }}>
              <Icon name="chip" />
              <span>لوحة التحكم الرئيسية (ESP32-WROOM)</span>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
              <span className={`status-chip ${wroomInfo ? "online" : "offline"}`}>
                {wroomInfo ? "متصل" : "غير متصل"}
              </span>
              <ActionBtn variant="secondary" size="sm" onClick={fetchWroomStatus}>تحديث</ActionBtn>
            </div>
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
                    <div style={{ fontSize: "12px", color: "#5B6B63", marginBottom: "2px" }}>{label}</div>
                    <div style={{ fontWeight: 800, fontSize: "14px", color: "#111827" }}>{val}</div>
                  </div>
                ))}
              </div>
            ) : (
              <div style={{ textAlign: "center", padding: "32px 16px", display: "flex", flexDirection: "column", alignItems: "center", gap: "12px" }}>
                <div style={{ color: "#5B6B63", fontSize: "14px" }}>لا توجد بيانات متاحة حالياً عن لوحة WROOM</div>
                <ActionBtn variant="primary" size="md" onClick={fetchWroomStatus} style={{ minHeight: "42px", padding: "8px 20px" }}>
                  🔄 جلب وتحديث حالة WROOM
                </ActionBtn>
              </div>
            )}
          </div>
        </div>

        {/* CAM Card */}
        <div style={cardStyle}>
          <div style={cardHeaderStyle}>
            <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 700, fontSize: "15px", color: "var(--ink)" }}>
              <Icon name="camera" />
              <span>بوابة الكاميرا والشبكة (ESP32-CAM)</span>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
              <span className={`status-chip ${camInfo ? "online" : "offline"}`}>
                {camInfo ? "متصل" : "غير متصل"}
              </span>
              <ActionBtn variant="secondary" size="sm" onClick={fetchCamStatus}>تحديث</ActionBtn>
            </div>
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
                    <div style={{ fontSize: "12px", color: "#5B6B63", marginBottom: "2px" }}>{label}</div>
                    <div style={{ fontWeight: 800, fontSize: "14px", color: "#111827" }}>{val}</div>
                  </div>
                ))}
              </div>
            ) : (
              <div style={{ textAlign: "center", padding: "32px 16px", display: "flex", flexDirection: "column", alignItems: "center", gap: "12px" }}>
                <div style={{ color: "#5B6B63", fontSize: "14px" }}>لا توجد بيانات متاحة حالياً عن وحدة CAM</div>
                <ActionBtn variant="primary" size="md" onClick={fetchCamStatus} style={{ minHeight: "42px", padding: "8px 20px" }}>
                  🔄 جلب وتحديث حالة CAM
                </ActionBtn>
              </div>
            )}
          </div>
        </div>

      </div>

      {/* ── Distance Sensor (HC-SR04 with Interrupt) ── */}
      <div style={{ ...cardStyle, marginBottom: "24px" }}>
        <div style={cardHeaderStyle}>
          <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 700, fontSize: "15px", color: "var(--ink)" }}>
            <Icon name="sun" />
            <span>مستشعر المسافة فوق الصوتي HC-SR04 (بنظام Interrupt فوري)</span>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
            <span className={`status-chip ${distReading ? "online" : "offline"}`}>
              {distReading ? "جاهز" : "غير مقروء"}
            </span>
            <ActionBtn variant="secondary" size="sm" onClick={fetchDistanceOnce}>قراءة فورية</ActionBtn>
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
                    <div style={{ fontSize: "12px", color: "#5B6B63" }}>{label}</div>
                    <div style={{ fontWeight: 800, fontSize: "13px", color: "#111827", marginTop: "2px" }}>{val}</div>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div style={{ textAlign: "center", padding: "32px 16px", display: "flex", flexDirection: "column", alignItems: "center", gap: "12px" }}>
              <div style={{ color: "#5B6B63", fontSize: "14px" }}>لم يتم أخذ أي عينة مسافة من حساس HC-SR04 بعد</div>
              <ActionBtn variant="primary" size="md" onClick={fetchDistanceOnce} style={{ minHeight: "42px", padding: "8px 20px" }}>
                📏 قراءة مسافة الحساس الآن
              </ActionBtn>
            </div>
          )}
        </div>
      </div>

      {/* ── Comms Row (UART & I2C) ── */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 300px), 1fr))", gap: "20px", marginBottom: "24px" }}>
        
        {/* UART Ping */}
        <div style={cardStyle}>
          <div style={cardHeaderStyle}>
            <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 700, fontSize: "15px", color: "var(--ink)" }}>
              <Icon name="terminal" />
              <span>فحص الاتصال التسلسلي (UART CAM ↔ WROOM)</span>
            </div>
            {uartPingResult && (
              <span className={`status-chip ${uartPingResult.startsWith("✅") ? "online" : "danger"}`}>
                {uartPingResult.startsWith("✅") ? "متصل" : "فشل"}
              </span>
            )}
          </div>
          <div style={cardBodyStyle}>
            <div style={{ fontSize: "13px", color: "var(--dim)", marginBottom: "14px", lineHeight: "1.6" }}>
              اختبار مسار البيانات عبر UART2 (WROOM 16/17) و UART0 (CAM 1/3)
            </div>
            <ActionBtn
              variant="primary"
              size="md"
              style={{ width: "100%", marginBottom: "12px", minHeight: "42px" }}
              onClick={handleUartPing}
              disabled={isUartPinging}
            >
              {isUartPinging ? "جاري الإرسال..." : "📡 إرسال فحص UART Ping الآن"}
            </ActionBtn>
            {uartPingResult && (
              <div style={{ padding: "12px 14px", borderRadius: "10px", fontSize: "13px", fontWeight: 700, background: uartPingResult.startsWith("✅") ? "#F0FDF4" : "#FEF2F2", border: `1px solid ${uartPingResult.startsWith("✅") ? "#BBF7D0" : "#FECACA"}`, color: uartPingResult.startsWith("✅") ? "#15803D" : "#B91C1C" }}>
                {uartPingResult}
              </div>
            )}
          </div>
        </div>

        {/* I2C Scan */}
        <div style={cardStyle}>
          <div style={cardHeaderStyle}>
            <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 700, fontSize: "15px", color: "var(--ink)" }}>
              <Icon name="chip" />
              <span>فحص ناقل الشاشة (I2C Bus Scan)</span>
            </div>
            {i2cResult && (
              <span className={`status-chip ${i2cResult.startsWith("✅") ? "online" : "danger"}`}>
                {i2cResult.startsWith("✅") ? "تم الكشف" : "خطأ"}
              </span>
            )}
          </div>
          <div style={cardBodyStyle}>
            <div style={{ fontSize: "13px", color: "var(--dim)", marginBottom: "14px", lineHeight: "1.6" }}>
              البحث التلقائي عن شاشة LCD 0x27 على الـ pins 21(SDA) و 22(SCL)
            </div>
            <ActionBtn
              variant="primary"
              size="md"
              style={{ width: "100%", marginBottom: "12px", minHeight: "42px" }}
              onClick={handleI2cScan}
            >
              🔍 بدء مسح ناقل I2C
            </ActionBtn>
            {i2cResult && (
              <div style={{ padding: "12px 14px", borderRadius: "10px", fontSize: "13px", fontWeight: 700, background: i2cResult.startsWith("✅") ? "#F0FDF4" : "#FEF2F2", border: `1px solid ${i2cResult.startsWith("✅") ? "#BBF7D0" : "#FECACA"}`, color: i2cResult.startsWith("✅") ? "#15803D" : "#B91C1C" }}>
                {i2cResult}
              </div>
            )}
          </div>
        </div>

      </div>

      {/* ── AI Vision & Classification Test ── */}
      <div style={{ ...cardStyle, marginBottom: "24px" }}>
        <div style={cardHeaderStyle}>
          <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 700, fontSize: "15px", color: "var(--ink)" }}>
            <Icon name="box" />
            <span>اختبار منظومة الذكاء الاصطناعي والكاميرا (AI Pipeline Test)</span>
          </div>
          {!testModeActive && (
            <span style={{ fontSize: "12px", fontWeight: 700, color: "#92400E", background: "#FEF3C7", padding: "4px 10px", borderRadius: "8px" }}>
              ⚠️ يتطلب تفعيل وضع الاختبار
            </span>
          )}
        </div>
        <div style={cardBodyStyle}>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", gap: "20px", alignItems: "start" }}>
            
            {/* Control & Result */}
            <div>
              <div style={{ fontSize: "14px", color: "var(--dim)", marginBottom: "16px", lineHeight: "1.7" }}>
                يلتقط إطاراً من كاميرا الـ ESP32-CAM، ويرفعه لخادم الـ AI عبر الشبكة، ويعرض التصنيف الحقيقي لنموذج YOLO.
              </div>

              <ActionBtn
                variant="primary"
                size="lg"
                style={{ width: "100%", marginBottom: "16px", minHeight: "46px" }}
                onClick={handleAiTest}
                disabled={isAiRunning || !testModeActive}
              >
                {isAiRunning ? "⏳ جاري المعالجة بالذكاء الاصطناعي..." : "🤖 التقاط صورة وفحصها بالذكاء الاصطناعي"}
              </ActionBtn>

              {aiResult && (
                <div style={{ padding: "16px", borderRadius: "10px", border: `2px solid ${DECISION_COLORS[aiResult.decision] || "#D1D5DB"}`, background: "#F9FAFB", textAlign: "center" }}>
                  <div style={{ fontSize: "24px", fontWeight: 900, color: DECISION_COLORS[aiResult.decision] || "var(--ink)", marginBottom: "6px" }}>
                    {DECISION_AR[aiResult.decision] || aiResult.decision}
                  </div>
                  <div style={{ fontSize: "13px", color: "var(--dim)", marginBottom: "10px" }}>
                    نسبة الثقة: <strong className="mono-val" style={{ color: "var(--ink)" }}>{((aiResult.confidence || 0) * 100).toFixed(1)}%</strong>
                  </div>
                  <div style={{ height: "10px", background: "#E5E7EB", borderRadius: "5px", overflow: "hidden" }}>
                    <div style={{ height: "100%", width: `${(aiResult.confidence || 0) * 100}%`, background: DECISION_COLORS[aiResult.decision] || "#16A34A", borderRadius: "5px", transition: "width 0.4s ease" }} />
                  </div>
                </div>
              )}
            </div>

            {/* Visual Preview */}
            <div style={{ height: "220px", background: "#0F172A", borderRadius: "10px", overflow: "hidden", display: "flex", alignItems: "center", justifyContent: "center" }}>
              {aiFrame ? (
                <img src={aiFrame} alt="AI Frame" style={{ width: "100%", height: "100%", objectFit: "contain" }} />
              ) : (
                <div style={{ color: "#94A3B8", textAlign: "center", fontSize: "14px" }}>
                  <Icon name="camera" style={{ fontSize: "32px", display: "block", margin: "0 auto 8px" }} />
                  ستظهر صورة الفحص هنا فور التقاطها
                </div>
              )}
            </div>

          </div>
        </div>
      </div>

      {/* ── Actuators & Hardware Interactive Widgets ── */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 300px), 1fr))", gap: "20px", marginBottom: "24px" }}>
        
        {/* Limit Switches Live */}
        <div style={cardStyle}>
          <div style={cardHeaderStyle}>
            <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 700, fontSize: "15px", color: "var(--ink)" }}>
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
                      padding: "10px 12px",
                      borderRadius: "10px",
                      border: `1px solid ${isPressed ? "#86EFAC" : "#E2E8F0"}`,
                      background: isPressed ? "#F0FDF4" : "#F8FAFC",
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "space-between",
                    }}
                  >
                    <div>
                      <div style={{ fontWeight: 700, fontSize: "13px", color: "var(--ink)" }}>{sw.label}</div>
                      <div style={{ fontSize: "11px", color: "var(--dim)" }} className="mono-val">GPIO {sw.pin}</div>
                    </div>
                    <span
                      style={{
                        width: "12px",
                        height: "12px",
                        borderRadius: "50%",
                        background: isPressed ? "#16A34A" : "#CBD5E1",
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
            <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 700, fontSize: "15px", color: "var(--ink)" }}>
              <Icon name="camera" />
              <span>معاينة الكاميرا الفورية (Vision Feed)</span>
            </div>
          </div>
          <div style={cardBodyStyle}>
            <div style={{ height: "160px", background: "#0F172A", borderRadius: "10px", overflow: "hidden", display: "flex", alignItems: "center", justifyContent: "center", marginBottom: "12px" }}>
              {frameUrl ? (
                <img src={frameUrl} alt="Camera Preview" style={{ width: "100%", height: "100%", objectFit: "contain" }} />
              ) : (
                <div style={{ color: "#94A3B8", textAlign: "center", fontSize: "14px" }}>
                  <Icon name="camera" style={{ fontSize: "28px", display: "block", margin: "0 auto 6px" }} />
                  اضغط على المعاينة لعرض صورة الكاميرا
                </div>
              )}
            </div>
            <div style={{ display: "flex", gap: "10px" }}>
              <ActionBtn variant="secondary" size="sm" style={{ flex: 1, minHeight: "40px" }} onClick={() => handleCapture(false)} disabled={isCapturing}>
                {isCapturing ? "جاري الجلب..." : "معاينة سريعة"}
              </ActionBtn>
              <ActionBtn variant="primary" size="sm" style={{ flex: 1, minHeight: "40px" }} onClick={() => handleCapture(true)} disabled={isCapturing}>
                التقاط وحفظ
              </ActionBtn>
            </div>

            {/* Flash LED Controls */}
            <div style={{ marginTop: "14px", paddingTop: "12px", borderTop: "1px solid var(--line, #CFD9C8)" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "8px" }}>
                <span style={{ fontSize: "13.5px", fontWeight: 700, color: "var(--ink)" }}>فلاش الكاميرا (Flash LED - GPIO 4):</span>
                {flashStatus && <span style={{ fontSize: "12.5px", fontWeight: 800, color: "var(--gold)" }}>{flashStatus}</span>}
              </div>
              <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
                <ActionBtn
                  variant="warning"
                  size="sm"
                  style={{ flex: 1.5, minHeight: "38px" }}
                  onClick={() => handleFlashAction("blink")}
                >
                  ✨ وميض لتحديد السلة
                </ActionBtn>
                <ActionBtn
                  variant="secondary"
                  size="sm"
                  style={{ flex: 1, minHeight: "38px" }}
                  onClick={() => handleFlashAction("on")}
                >
                  تشغيل (ON)
                </ActionBtn>
                <ActionBtn
                  variant="ghost"
                  size="sm"
                  style={{ flex: 1, minHeight: "38px" }}
                  onClick={() => handleFlashAction("off")}
                >
                  إطفاء
                </ActionBtn>
              </div>
            </div>
          </div>
        </div>

      </div>

      {/* ── Servo Doors Direct Control ── */}
      <div style={{ ...cardStyle, marginBottom: "24px" }}>
        <div style={cardHeaderStyle}>
          <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 700, fontSize: "15px", color: "var(--ink)" }}>
            <Icon name="box" />
            <span>التحكم المباشر في مواتير الأبواب (Servo Actuators)</span>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
            {servoStatus && <span style={{ fontSize: "13px", fontWeight: 700, color: "var(--g7)" }}>{servoStatus}</span>}
            {!testModeActive && (
              <span style={{ fontSize: "12px", fontWeight: 700, color: "#92400E", background: "#FEF3C7", padding: "4px 10px", borderRadius: "8px" }}>
                ⚠️ يتطلب وضع الاختبار
              </span>
            )}
          </div>
        </div>
        <div style={cardBodyStyle}>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: "16px" }}>
            {[
              { id: "door1", name: "الباب الأول (Door 1)", color: "var(--color-door1)" },
              { id: "door2", name: "الباب الثاني (Door 2)", color: "var(--color-door2)" },
              { id: "door3", name: "الباب الثالث (Door 3)", color: "var(--color-door3)" },
            ].map(({ id, name, color }) => (
              <div key={id} style={{ padding: "16px", border: "1px solid var(--line)", borderRadius: "10px", background: "#F8FAFC" }}>
                <div style={{ fontWeight: 800, fontSize: "14px", color, marginBottom: "12px" }}>{name}</div>
                <div style={{ display: "flex", gap: "8px" }}>
                  <ActionBtn
                    variant="secondary"
                    size="sm"
                    style={{ flex: 1, minHeight: "40px" }}
                    onClick={() => handleServo(id as any, "open")}
                    disabled={!testModeActive}
                  >
                    فتح الباب ↑
                  </ActionBtn>
                  <ActionBtn
                    variant="secondary"
                    size="sm"
                    style={{ flex: 1, minHeight: "40px" }}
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
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 300px), 1fr))", gap: "20px", marginBottom: "24px" }}>
        
        {/* LCD Control */}
        <div style={cardStyle}>
          <div style={cardHeaderStyle}>
            <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 700, fontSize: "15px", color: "var(--ink)" }}>
              <Icon name="sun" />
              <span>فحص شاشة العرض (LCD Display 16x2)</span>
            </div>
          </div>
          <div style={cardBodyStyle}>
            <div style={{ display: "flex", gap: "8px", marginBottom: "12px", flexWrap: "wrap" }}>
              {["PROCESS", "READY", "FULL", "CLEAR"].map((p) => (
                <ActionBtn
                  key={p}
                  variant={lcdText === p ? "primary" : "secondary"}
                  size="sm"
                  style={{ flex: 1, minWidth: "64px", minHeight: "40px" }}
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
              className="form-input"
              style={{ width: "100%", marginBottom: "12px", fontSize: "14px", boxSizing: "border-box", minHeight: "40px" }}
            />
            <ActionBtn
              variant="secondary"
              size="md"
              style={{ width: "100%", minHeight: "40px" }}
              onClick={() => handleRunSingleTest("lcd")}
            >
              إرسال للشاشة الآن ("{lcdText}")
            </ActionBtn>
          </div>
        </div>

        {/* MP3 Control */}
        <div style={cardStyle}>
          <div style={cardHeaderStyle}>
            <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 700, fontSize: "15px", color: "var(--ink)" }}>
              <Icon name="sound" />
              <span>مشغل الصوتيات (DFPlayer Mini MP3)</span>
            </div>
          </div>
          <div style={cardBodyStyle}>
            <div style={{ marginBottom: "14px" }}>
              <label style={{ fontSize: "13px", fontWeight: 700, color: "var(--ink)", display: "block", marginBottom: "6px" }}>المسار الصوتي (Track):</label>
              <select
                value={mp3Track}
                onChange={(e) => setMp3Track(Number(e.target.value))}
                className="form-input"
                style={{ width: "100%", fontSize: "14px", minHeight: "40px" }}
              >
                <option value={1}>المسار 1 — صوت المسح (Scan)</option>
                <option value={2}>المسار 2 — صوت النجاح والقبول (Success)</option>
                <option value={3}>المسار 3 — صوت الامتلاء (Full)</option>
                <option value={4}>المسار 4 — صوت الرفض (Reject)</option>
              </select>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: "12px", marginBottom: "14px" }}>
              <label style={{ fontSize: "13px", fontWeight: 700, color: "var(--ink)", flexShrink: 0 }}>مستوى الصوت:</label>
              <input
                type="range"
                min={5}
                max={25}
                value={mp3Vol}
                onChange={(e) => setMp3Vol(Number(e.target.value))}
                style={{ flex: 1, accentColor: "var(--g7)" }}
              />
              <span className="mono-val" style={{ fontSize: "14px", fontWeight: 800, color: "var(--ink)", minWidth: "24px" }}>{mp3Vol}</span>
            </div>
            <ActionBtn
              variant="secondary"
              size="md"
              style={{ width: "100%", minHeight: "40px" }}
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
          <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 800, fontSize: "16px", color: "var(--ink)" }}>
            <Terminal size={20} weight="bold" color="var(--g8)" />
            <span>سجل رسائل وأوامر الفحص المباشر (Diagnostic Console)</span>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <ActionBtn
              variant="secondary"
              size="sm"
              onClick={handleCopyLogs}
              disabled={logText.length === 0}
              style={{ minHeight: "36px" }}
            >
              <Copy size={14} weight="bold" />
              {copiedLogs ? "تم النسخ ✓" : "نسخ السجل"}
            </ActionBtn>
            <ActionBtn
              variant="ghost"
              size="sm"
              onClick={() => setLogText([])}
              disabled={logText.length === 0}
              style={{ minHeight: "36px" }}
            >
              <Trash size={14} weight="bold" />
              مسح
            </ActionBtn>
          </div>
        </div>
        <div style={cardBodyStyle}>
          <div
            style={{
              maxHeight: "240px",
              overflowY: "auto",
              fontFamily: "var(--font-mono, monospace)",
              fontSize: "13.5px",
              background: "#0F172A",
              color: "#F8FAFC",
              padding: "14px 18px",
              borderRadius: "10px",
              lineHeight: "1.8",
            }}
          >
            {logText.length > 0 ? (
              logText.map((l, i) => (
                <div
                  key={i}
                  style={{
                    color: l.includes("❌") || l.includes("خطأ") ? "#F87171" : l.includes("✅") ? "#4ADE80" : l.includes("⚠️") ? "#FBBF24" : "#F1F5F9",
                  }}
                >
                  {l}
                </div>
              ))
            ) : (
              <div style={{ color: "#94A3B8" }}>جاهز لاستقبال الأوامر وفحوصات العتاد...</div>
            )}
          </div>
        </div>
      </div>

    </div>
  );
};
