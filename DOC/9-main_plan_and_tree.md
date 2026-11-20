# خطة وهيكلة فيرموير وحدة التحكم المركزية (firmware_main Architecture & Refactoring Plan)

هذا المستند يحدد بالتفصيل كل ما يخص **وحدة التحكم المركزية (`firmware_main` - ESP32-WROOM)**: عزلها التام عن الواي فاي، ربط مستشعر الموجات فوق الصوتية HC-SR04 عليها، التحكم في مواتير السيرفو وشاشة LCD وحساسات نهاية المشوار (BOTTLE)، وتفكيك الملفات لتطابق **حد أقصى 120 سطر كود لكل ملف**.

---

## 1. التعديلات الجوهرية المطلوبة في الماين

1. **عزل راديو الواي فاي والشبكة بالكامل:**
   * حذف استدعاءات `WiFiManager` و `TestServer` و `FleetSync` من ملف `main.cpp`.
   * الماين يصبح وحدة تحكم صناعية داخلية في الوقت الحقيقي (Real-Time Deterministic Controller).
2. **ربط وتشغيل مستشعر HC-SR04 مباشرة على الماين:**
   * تم اختيار البنات الحرة: **`TRIG = GPIO 5`** و **`ECHO = GPIO 15`** (مع مجزئ الجهد 3.3V).
   * تطبيق فلتر استقرار الجسم (1.0 ثانية ثبات) محلياً داخل الماين قبل إرسال أمر التصوير.
3. **تثبيت تسميات BOTTLE بالكامل:**
   * استبدال `PLASTIC` بـ `BOTTLE` في المواتير والسويتشات والعدادات والأبواب.
4. **تفكيك الملفات الكبيرة (قاعدة الـ 120 سطر):**
   * تفكيك `workflow.cpp` (363 سطر) إلى: `workflow_state.cpp`، `workflow_doors.cpp`، و `workflow_homing.cpp`.
   * تفكيك `uart_link.cpp` (153 سطر) إلى: `uart_rx.cpp` و `uart_tx.cpp`.

---

## 2. شجرة ملفات الماين المستهدفة (Tree) وعدد الأسطر

```text
firmware_main/
├── platformio.ini                      # [~22 سطر] إعدادات البيئة والمكتبات (LCD, DFPlayer)
└── src/
    ├── main.cpp                        # [~30 سطر] نقطة البداية، تهيئة المكونات وتشغيل الـ Loop
    ├── CONFIG/
    │   ├── pins.h                      # [~40 سطر] خريطة البنات (بنات HC: TRIG=5, ECHO=15، وسيرفو BOTTLE)
    │   ├── switch_map.h                # [~40 سطر] ربط مفاتيح نهاية المشوار (BOTTLE)
    │   └── timing_config.h             # [~35 سطر] أزمنة المواتير والـ Cooldown
    ├── HC-SR04/                        # [موديول الاستشعار - متصل بالماين مباشرة]
    │   ├── hc_config.h                 # [~20 سطر] مسافة الرصد (< 50cm) وثوابت النبضة
    │   ├── hc.h                        # [~25 سطر] واجهة المستشعر
    │   └── hc.cpp                      # [~80 سطر] قياس المسافة وفلتر الثبات (1.0s Filter)
    ├── SERVO/
    │   ├── servo.h                     # [~30 سطر] واجهة الأبواب: CAN, GLASS, BOTTLE
    │   └── servo.cpp                   # [~75 سطر] توليد إشارات PWM وحركة المحركات
    ├── SWITCHES/
    │   ├── switches.h                  # [~25 سطر] واجهة قراءة المفاتيح
    │   └── switches.cpp                # [~70 سطر] قراءة سويتشات الفتح والغلق وفحص التعارض
    ├── LCD/
    │   ├── lcd.h                       # [~25 سطر] واجهة شاشة I2C 16x2
    │   └── lcd.cpp                     # [~85 سطر] نصوص Ready, Scanning, Accepted BOTTLE
    ├── MP3/
    │   ├── mp3.h                       # [~30 سطر] واجهة مشغل الصوت DFPlayer Mini
    │   └── mp3.cpp                     # [~70 سطر] تشغيل النغمات والمؤثرات الصوتية
    ├── UART/
    │   ├── uart_link.h                 # [~35 سطر] واجهة الاتصال مع الكاميرا (RX2=16, TX2=17)
    │   ├── uart_rx.cpp                 # [~80 سطر] استقبال وتفسير: SCAN, PROCESS, RESULT:BOTTLE
    │   └── uart_tx.cpp                 # [~45 سطر] إرسال إشارات READY و BUSY للكاميرا
    └── WORKFLOW/                       # [مفكك ليطابق قاعدة الـ 120 سطر]
        ├── workflow.h                  # [~35 سطر] واجهة محرك الحالات
        ├── workflow_state.cpp          # [~95 سطر] آلة الحالات العامة والتنقل بين الحالات
        ├── workflow_doors.cpp          # [~90 سطر] تسلسل فتح وغلق الأبواب وانتظار السويتشات
        └── workflow_homing.cpp         # [~70 سطر] دورة ضبط الصفر التلقائي عند بدء التشغيل
```

---

## 3. تفاصيل الكود والبنات (Wiring & Code Snippets)

### أ. خريطة البنات الجديدة في `pins.h`:
```cpp
// ── HC-SR04 (Direct to WROOM) ──────────────────────────────────────────
constexpr uint8_t HC_TRIG_PIN            = 5;   // GPIO5 (Output)
constexpr uint8_t HC_ECHO_PIN            = 15;  // GPIO15 (Input via Divider)

// ── Servos ─────────────────────────────────────────────────────────────
constexpr uint8_t SERVO_CAN_PIN          = 25;  // Servo 1 (CAN)
constexpr uint8_t SERVO_GLASS_PIN        = 26;  // Servo 2 (GLASS)
constexpr uint8_t SERVO_BOTTLE_PIN       = 27;  // Servo 3 (BOTTLE)

// ── Limit Switches ─────────────────────────────────────────────────────
constexpr uint8_t SWITCH_CAN_OPEN_PIN    = 18;
constexpr uint8_t SWITCH_CAN_CLOSE_PIN   = 19;
constexpr uint8_t SWITCH_GLASS_OPEN_PIN  = 23;
constexpr uint8_t SWITCH_GLASS_CLOSE_PIN = 4;
constexpr uint8_t SWITCH_BOTTLE_OPEN_PIN = 13;
constexpr uint8_t SWITCH_BOTTLE_CLOSE_PIN= 14;
```

### ب. استقبال نتيجة `RESULT:BOTTLE` في `uart_rx.cpp`:
```cpp
if (strcmp(line, UART_MSG_RESULT_BOTTLE) == 0)
{
    return IncomingEvent::RESULT_BOTTLE;
}
```

### ج. دورة فتح باب الزجاجات في `workflow_doors.cpp`:
```cpp
case IncomingEvent::RESULT_BOTTLE:
    setDoorSwitches(DoorId::BOTTLE);
    LCD::showAccepted("BOTTLE");
    MP3Module::playBottle();
    ServoModule::open(DoorId::BOTTLE);
    transitionTo(State::DOOR_OPENING);
    break;
```
