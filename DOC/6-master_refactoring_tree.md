# الخطة الهندسية الكاملة لإعادة الهيكلة والتنظيم (Master Refactoring & Tree Architecture)

هذا المستند يقدم **الخطة الهندسية التنفيذية الكاملة** لتطبيق كافة التعديلات، وحذف `PLASTIC` نهائياً وتثبيت `BOTTLE`، وربط مستشعر `HC-SR04` بـ `ESP32-MAIN`، مع الالتزام الصارم بـ **قاعدة الـ 120 سطر كحد أقصى لكل ملف كود**.

---

## 1. شجرة الملفات المستهدفة بعد إعادة الهيكلة (Target Architecture Tree)

جميع ملفات الأكواد (`.cpp`, `.h`, `.py`) ستكون **تحت 120 سطر** من خلال تجزئة المسؤوليات:

```text
CameraWebServer/
├── shared/
│   └── uart_protocol.h                 # [~35 سطر] البروتوكول الموحد المشفر ونصوص الأوامر (BOTTLE)
│
├── firmware_cam/                       # [وحدة الكاميرا: تصوير ورفع واي فاي فقط]
│   ├── platformio.ini                  # [~35 سطر] إعدادات البناء وكتم طباعة الـ Debug في الإنتاج
│   ├── partitions.csv                  # [6 سطور] تقسيم الفلاش
│   └── src/
│       ├── main.cpp                    # [~40 سطر] نقطة البداية وتشغيل الـ Loop
│       ├── AI/
│       │   ├── ai_types.h              # [~25 سطر] تعريف Enums: DecisionClass (CAN, GLASS, BOTTLE, REJECT)
│       │   ├── ai_client.h             # [~25 سطر] واجهة عميل الـ HTTP
│       │   ├── ai_client.cpp           # [~75 سطر] رفع بايتات الصورة عبر HTTP POST
│       │   └── ai_parser.cpp           # [~65 سطر] فك الـ JSON و Switch-Case على class_id (0, 1, 2, -1)
│       ├── CAMERA/
│       │   ├── camera_pins.h           # [~26 سطر] خريطة أرجل مستشعر OV2640 (AI-Thinker)
│       │   ├── camera_config.h         # [~25 سطر] دقة الـ JPEG ومعدل الضغط الذهبي (Quality 12)
│       │   ├── camera.h                # [~30 سطر] واجهة الكاميرا
│       │   ├── camera_init.cpp         # [~95 سطر] تهيئة الـ SCCB والـ PSRAM والتردد الاحتياطي
│       │   └── camera_capture.cpp      # [~65 سطر] التقاط الفريم وإدارته في الرام
│       ├── UART/
│       │   ├── uart_link.h             # [~30 سطر] واجهة السيريال المشفرة مع الماين
│       │   ├── uart_rx.cpp             # [~60 سطر] استقبال إشارات الماين (READY, BUSY)
│       │   └── uart_tx.cpp             # [~55 سطر] إرسال أوامر الكاميرا (PROCESS, RESULT:BOTTLE)
│       ├── WIFI/
│       │   ├── wifi.h                  # [~20 سطر] واجهة الواي فاي
│       │   └── wifi.cpp                # [~70 سطر] الاتصال التلقائي الصامت وإعادة الاتصال
│       └── WORKFLOW/
│           ├── workflow.h              # [~30 سطر] آلة الحالات (IDLE, CAPTURE, UPLOAD, REPORT)
│           └── workflow.cpp            # [~95 سطر] تسلسل دورة حياة الكاميرا بدون طباعة تشويش
│
├── firmware_main/                      # [وحدة التحكم المركزية: معزولة تماماً بدون واي فاي]
│   ├── platformio.ini                  # [~22 سطر] إعدادات الماين والمكتبات الميكانيكية
│   └── src/
│       ├── main.cpp                    # [~30 سطر] الانطلاق واستدعاء تهيئة الهاردوير الداخلي
│       ├── CONFIG/
│       │   ├── pins.h                  # [~38 سطر] تعيين GPIO (بنات HC-SR04 الجديدة: TRIG=5, ECHO=15)
│       │   ├── switch_map.h            # [~40 سطر] ربط مفاتيح نهاية المشوار (BOTTLE)
│       │   └── timing_config.h         # [~35 سطر] أزمنة المواتير والـ Cooldown
│       ├── HC-SR04/                    # [انتقل إلى الماين بدلاً من الكاميرا]
│       │   ├── hc_config.h             # [~20 سطر] مسافة الرصد (< 50cm) وثوابت الحساب
│       │   ├── hc.h                    # [~25 سطر] واجهة مستشعر الموجات فوق الصوتية
│       │   └── hc.cpp                  # [~80 سطر] نبضات التريجر وفلتر الثبات (1.0s Stability Filter)
│       ├── SERVO/
│       │   ├── servo.h                 # [~30 سطر] واجهة مواتير الأبواب (CAN, GLASS, BOTTLE)
│       │   └── servo.cpp               # [~75 سطر] إشارات الـ PWM وحركة المحركات
│       ├── SWITCHES/
│       │   ├── switches.h              # [~25 سطر] واجهة قراءة المفاتيح
│       │   └── switches.cpp            # [~70 سطر] قراءة الـ Limit Switches وفحص التعارض
│       ├── LCD/
│       │   ├── lcd.h                   # [~25 سطر] واجهة شاشة I2C 16x2
│       │   └── lcd.cpp                 # [~85 سطر] شاشات Ready, Scanning, Accepted BOTTLE
│       ├── MP3/
│       │   ├── mp3.h                   # [~30 سطر] واجهة مشغل الصوت DFPlayer
│       │   └── mp3.cpp                 # [~70 سطر] تشغيل النغمات الإرشادية لكل حالة
│       ├── UART/
│       │   ├── uart_link.h             # [~35 سطر] واجهة استقبال أوامر الكاميرا
│       │   ├── uart_rx.cpp             # [~80 سطر] فك وتفسير SCAN, PROCESS, RESULT:BOTTLE
│       │   └── uart_tx.cpp             # [~45 سطر] إرسال إشارات READY و BUSY للكاميرا
│       └── WORKFLOW/                   # [تم تقسيمه ليطابق قاعدة الـ 120 سطر]
│           ├── workflow.h              # [~35 سطر] واجهة المحرك العام
│           ├── workflow_state.cpp      # [~95 سطر] محرك الحالات والانتقال بين المراحل
│           ├── workflow_doors.cpp      # [~90 سطر] دورة فتح الأبواب وحساسات المشوار
│           └── workflow_homing.cpp     # [~70 سطر] دورة ضبط الصفر (Homing) عند الإقلاع
│
└── ServerV3/                           # [خادم الذكاء الاصطناعي وإدارة الأسطول]
    ├── main.py                         # [~90 سطر] تجميع التطبيق والـ Routers
    ├── requirements.txt                # [11 سطر] حزم بايثون
    ├── Ai/
    │   └── Model/
    │       └── best.pt                 # نموذج الذكاء الاصطناعي (can, glass, bottle)
    ├── app/
    │   ├── core/
    │   │   ├── config.py               # [~45 سطر] الإعدادات وحصر الكلاسات (can, glass, bottle)
    │   │   ├── schemas.py              # [~25 سطر] ScanResponse مع class_id الرقمي
    │   │   ├── model.py                # [~85 سطر] استدعاء الموديل واستخراج النتيجة
    │   │   └── routes.py               # [~80 سطر] مسار POST /scan السريع
    │   └── fleet/
    │       ├── config.py               # [~45 سطر] إعدادات قاعدة البيانات والأمان
    │       ├── schemas.py              # [~70 سطر] نماذج التحقق (bottle بدلاً من plastic)
    │       ├── router.py               # [~115 سطر] مسارات لوحة التحكم
    │       └── db/                     # [تقسيم db.py الضخم إلى وحدات < 120 سطر]
    │           ├── db_connection.py    # [~45 سطر] فتح وإدارة اتصال SQLite
    │           ├── db_baskets.py       # [~95 سطر] عمليات السلات ونسب الامتلاء (bottle)
    │           └── db_events.py        # [~85 سطر] تسجيل أحداث الفرز والتاريخ
```

---

## 2. جدول مقارنة عدد السطور وتطبيق قاعدة الـ 120 سطر

| الملف الأصلي | عدد السطور قبل | كيف تم تقسيمه | عدد السطور بعد (لكل ملف) |
| :--- | :---: | :--- | :---: |
| `firmware_main/.../workflow.cpp` | **363 سطر** | تجزئة إلى: `state.cpp` + `doors.cpp` + `homing.cpp` | **~90 سطر لكل ملف** ✅ |
| `firmware_cam/.../camera.cpp` | **242 سطر** | تجزئة إلى: `camera_init.cpp` + `camera_capture.cpp` | **~90 سطر و ~65 سطر** ✅ |
| `firmware_main/.../uart_link.cpp` | **153 سطر** | تجزئة إلى: `uart_rx.cpp` + `uart_tx.cpp` | **~80 سطر و ~45 سطر** ✅ |
| `firmware_cam/.../ai_client.cpp` | **134 سطر** | فصل الـ Parser عن الـ HTTP Uploader | **~75 سطر و ~65 سطر** ✅ |
| `ServerV3/.../fleet/db.py` | **810 سطر** | فصل إلى: `connection.py` + `baskets.py` + `events.py` | **أقل من 115 سطر** ✅ |

---

## 3. خطة تنفيذ التعديلات خطوة بخطوة (Execution Roadmap)

```mermaid
flowchart TD
    Step1["1. البروتوكول المشترك (shared/uart_protocol.h):<br/>حذف PLASTIC وتثبيت BOTTLE كأمر رسمي"] --> Step2
    Step2["2. تعديل ServerV3:<br/>تثبيت class_id (0,1,2,-1) وتحديث حقول قاعدة البيانات إلى bottle"] --> Step3
    Step3["3. إعادة هيكلة firmware_main:<br/>نقل HC-SR04 (بنات 5 و 15) وإلغاء كود الواي فاي وتقسيم الملفات إلى < 120 سطر"] --> Step4
    Step4["4. إعادة هيكلة firmware_cam:<br/>كتم السيريال بالكامل، وتحديث Parser لقراءة class_id، وتقسيم الكاميرا إلى < 120 سطر"] --> Step5
    Step5["5. فحص التكامل الشامل (E2E Test):<br/>تجربة استشعار الـ HC على الماين، تصوير الكاميرا، واستجابة السيرفر وباب BOTTLE"]
```

---

## 4. الملفات المحدثة في مجلد `DOC/NewDoc/`

تم ترقيم وتجهيز ملفات التوثيق بالكامل:
1. **`1-architecture_and_workflow.md`**: المخطط الهيكلي وSequence Diagram والـ Flowchart التفاعلي.
2. **`2-code_modifications.md`**: أكواد Before / After لكل التعديلات.
3. **`3-production_workflow.md`**: دورة الإنتاج الواقعية، فلتر الثبات والحماية الميكانيكية.
4. **`4-testing_and_validation.md`**: دليل الفحص الثلاثي وقائمة التحقق الشاملة.
5. **`5-plastic_to_bottle_and_refactor_plan.md`**: جدول حصر استبدال PLASTIC وبنات الـ HC.
6. **`6-master_refactoring_tree.md`**: هذا المستند الشامل لشجرة الملفات وقاعدة الـ 120 سطر.
