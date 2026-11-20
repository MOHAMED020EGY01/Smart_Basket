# منظومة الاختبارات الإلزامية في الإنتاج وفحص الاتصال (Mandatory Production Test Suite & Connection Verification)

هذا المستند يحدد **هيكلية مجلدات الفحص الإلزامية (`test/`)**، ومسارات التحقق المستمر من الاتصال، وفحص سلامة القطع والمكونات الهاردوير (Servos, Switches, Camera, Audio, HC-SR04) حتى أثناء تشغيل بيئة الإنتاج الفعلية (In-Production Self-Test).

---

## 1. فلسفة الاختبارات الإلزامية في الإنتاج (Production Self-Tests)

لا يمكن الاعتماد على الفحص اليدوي فقط؛ لذلك يحتوي النظام على **3 آليات فحص ذاتي تعمل باستمرار**:
1. **فحص الإقلاع الذاتي (Power-On Self-Test - POST):** يتحقق من استجابة المفاتيح وسلامة المواتير قبل قبول أي قمامة من المستخدم.
2. **نبضات التحقق من الاتصال عبر السيريال (Heartbeat & Ping-Pong):** ترسل الكاميرا نبضة `PING` خفيفة إلى الماين، ويرد بـ `PONG`؛ إذا انقطع الاتصال لأكثر من 5 ثوانٍ، تظهر الكاميرا تحذيراً فورياً.
3. **وضع الفحص التشخيصي المباشر عبر الويب (In-Production Test Mode):** يتيح لفريق الصيانة تشغيل اختبارات تشخيصية عن بعد حتى والسلة في موقعها الميداني.

---

## 2. شجرة مجلدات وملفات الاختبارات (`test/`) في السيرفر والماين والكاميرا

```text
CameraWebServer/
├── ServerV3/
│   └── test/                           # [مجلد اختبارات السيرفر والتحقق من الـ Workflow]
│       ├── test_inference.py           # [~65 سطر] اختبار مسار POST /scan بدقة والتأكد من class_id
│       ├── test_workflow_e2e.py        # [~90 سطر] محاكاة سيناريو الفرز الكامل (Scan -> Bottle -> Sync)
│       ├── test_fleet_api.py           # [~80 سطر] اختبار الـ API الخاص بتحديث العدادات
│       └── test_uart_proxy.py          # [~75 سطر] اختبار توجيه أوامر الصيانة عبر الكاميرا للماين
│
├── firmware_cam/
│   └── src/
│       └── TEST/                       # [مجلد فحص الكاميرا الإلزامي - مدمج في الإنتاج]
│           ├── test_cam_pins.h         # [~25 سطر] تعيين مسارات الفحص الذاتي
│           ├── test_cam_hardware.cpp   # [~85 سطر] فحص ذاكرة الـ PSRAM وسرعة الالتقاط
│           └── test_uart_echo.cpp      # [~60 سطر] اختبار إرسال واستقبال نبضات الـ PING للماين
│
└── firmware_main/
    └── src/
        └── TEST/                       # [مجلد فحص الهاردوير الداخلي الإلزامي]
            ├── test_switches.cpp       # [~75 سطر] فحص سلامة وعدم تعارض الـ Limit Switches الستة
            ├── test_servos.cpp         # [~80 سطر] فحص حركة السيرفوهات (Jog Test) وتيار الحمل
            ├── test_lcd_mp3.cpp        # [~65 سطر] فحص شاشة الـ I2C ونغمات الـ DFPlayer
            └── test_hc_sr04.cpp        # [~70 سطر] فحص نبضات مستشعر المسافة على GPIO 5/15
```

---

## 3. اختبارات التحقق من اتصال الـ Workflow (Connection & Protocol Verification)

```mermaid
sequenceDiagram
    autonumber
    participant SRV as 🖥️ السيرفر (ServerV3)
    participant CAM as 📷 الكاميرا (ESP32-CAM)
    participant MAIN as ⚙️ الماين (ESP32-MAIN)
    participant HW as 🚪 المكونات (HC / Servos / Switches)

    rect rgb(240, 248, 255)
        Note over CAM,MAIN: اختبار الاتصال الداخلي المستمر (Heartbeat)
        CAM->>MAIN: إرسال: "PING\n"
        MAIN-->>CAM: الرد: "PONG\n" (زمن الاستجابة < 10ms)
    end

    rect rgb(255, 250, 240)
        Note over SRV,CAM: اختبار اتصال الشبكة وسيرفر الذكاء الاصطناعي
        CAM->>SRV: GET /health
        SRV-->>CAM: HTTP 200 {"status": "ok"}
    end

    rect rgb(240, 255, 240)
        Note over MAIN,HW: فحص سلامة أجهزة الهاردوير (Hardware Health Check)
        MAIN->>HW: فحص تعارض سويتشات الفتح والغلق (Open & Close Switches)
        alt كشف تعارض كهربائي (Switch Conflict)
            MAIN->>MAIN: إيقاف السيرفو فوراً وإطلاق نغمة MP3 التحذيرية
            MAIN->>CAM: إرسال: "ERROR:SWITCH_FAULT\n"
        else الحالة سليمة 100%
            MAIN->>MAIN: استمرار العمل الطبيعي
        end
    end
```

---

## 4. قائمة الاختبارات التلقائية المدمجة (Automated Test Execution)

| اسم الاختبار | المكون المفحوص | الإجراء التلقائي | النتيجة المطلوبة للنجاح |
| :--- | :--- | :--- | :--- |
| **`test_uart_latency`** | سلك الـ UART بين البوردتين | إرسال `PING` وقياس زمن عودة `PONG` | استجابة في أقل من **15ms** وبدون أي فقد للبايتات. |
| **`test_hc_distance`** | مستشعر المسافة على GPIO 5/15 | قراءة 10 نبضات وحساب المتوسط | استقرار القراءة وانعدام الـ Timeouts. |
| **`test_door_switches`** | مفاتيح نهاية المشوار الستة | قراءة الحالة الرقمية لجميع المفاتيح | عدم وجود أي مفتاح مضغوط بشكل دائم بالخطأ. |
| **`test_servo_motion`** | مواتير CAN, GLASS, BOTTLE | نبضة حركة اختبارية (100ms Jog) | تحرك الذراع الميكانيكي دون انخفاض في جهد الـ 5V. |
| **`test_ai_contract`** | استجابة مسار `POST /scan` | إرسال فريم تجريبي صلب | إرجاع `class_id` سليم وزمن استجابة أقل من **800ms**. |
