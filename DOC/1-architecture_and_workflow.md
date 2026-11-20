# التقرير الهندسي الشامل: المعمارية المحدثة لنظام Smart Cart (ESP32-CAM كبوابة شبكية وحيدة)

---

## 1. الملخص التنفيذي (Executive Summary)

في هذه المعمارية المحدثة، تم إعادة هيكلة النظام لعزل المهام الشبكية تماماً عن مهام التحكم الميكانيكي في الوقت الحقيقي (Real-Time Mechanical Control):
1. **وحدة الكاميرا (`ESP32-CAM`):** أصبحت **الجهاز الوحيد المتصل بشبكة الواي فاي والخادم المركزي (`ServerV3`)**. تتولى استشعار الأجسام، التقاط الصور، رفعها للـ API، واستقبال قرارات الذكاء الاصطناعي، وتمرير البيانات.
2. **وحدة التحكم الرئيسية (`ESP32-MAIN`):** أصبحت **وحدة تحكم صناعية داخلية معزولة تماماً (Air-Gapped Embedded Controller)**. تم إلغاء راديو الواي فاي، وحجب الـ Web Server الداخلي، ومزامنة HTTP منها بالكامل.
3. **وسيلة الربط:** قناة اتصال تسلسلي سريعة ومحمية (`UART Link`) عبر سلكين فقط (`TX/RX`) ببروتوكول رقمي خفيف جداً بدون أي تشويش أو نصوص زائدة.

---

## 2. دوافع التغيير ومزايا المعمارية الجديدة

| وجه المقارنة | النظام السابق (جهازان متصلان بالواي فاي) | النظام الجديد (الكاميرا هي المتصل الوحيد) |
| :--- | :--- | :--- |
| **استقرار المواتير والتحكم** | ⚠️ قد يحدث تذبذب أو تأخير في حركة السيرفو أو الشاشة عند انقطاع الواي فاي أو أثناء محاولة المزامنة (`HTTP Sync`). | ✅ **استقرار لحظي قطعي (Deterministic):** المعالج متفرغ 100% لإشارات الـ PWM وحساسات الأبواب والشاشة والصوت. |
| **استهلاك الطاقة والحرارة** | ⚠️ كارتين يشغلان راديو الواي فاي باستمرار مما يزيد استهلاك الطاقة والحرارة. | ✅ **توفير كبير في الطاقة:** الماين يستهلك أقل من 40mA، مما يحمي النظام من هبوط الجهد. |
| **الأمان وعناوين الشبكة** | ⚠️ حجز عنوانين IP مختلفين في الراوتر مما يعقد الفحص والـ Firewalls. | ✅ **عنوان IP واحد فقط للسلة بالكامل**، وهو عنوان الكاميرا. |
| **نظافة قناة الـ UART** | ⚠️ تداخل نصوص الـ Debug والطباعة مع نصوص الأوامر. | ✅ **تخصيص كامل لقناة الـ UART** لرسائل بروتوكول مشفرة ونظيفة. |

---

## 3. مخطط الـ Workflow الجديد الموحد

### أ. مخطط تسلسلي تفاعلي (Sequence Diagram)

```mermaid
sequenceDiagram
    autonumber
    actor U as 👤 المستخدم
    participant HC as 📡 مستشعر HC-SR04
    participant CAM as 📷 ESP32-CAM (البوابة والشبكة)
    participant SRV as 🖥️ السيرفر (ServerV3)
    participant MAIN as ⚙️ ESP32-MAIN (التحكم الداخلي المعزول)
    participant ACT as 🚪 الأبواب والشاشة والصوت

    Note over CAM,SRV: الكاميرا هي المتصل الوحيد بشبكة الواي فاي والسيرفر
    Note over MAIN: الماين داخلي معزول تماماً (بدون راديو واي فاي)

    U->>HC: الاقتراب من السلة (< 50cm لمدة 1.0 ثانية)
    HC->>CAM: إشارة استقرار الجسم
    
    rect rgb(240, 248, 255)
        Note over CAM,MAIN: 1. إشعار بدء العملية وتجهيز المستخدم
        CAM->>MAIN: أمر UART: "SCAN"
        MAIN->>ACT: شاشة LCD: "Scanning..." + صوت المسح
    end

    rect rgb(255, 250, 240)
        Note over CAM,SRV: 2. التصوير واستدعاء الذكاء الاصطناعي
        CAM->>CAM: التقاط فريم OV2640 بدقة VGA/JPEG
        CAM->>MAIN: أمر UART: "PROCESS"
        MAIN->>ACT: شاشة LCD: "Analyzing AI..."
        CAM->>SRV: HTTP POST /scan (إرسال بايتات الصورة JPEG)
        SRV-->>CAM: استجابة JSON: {"class_id": 2, "class": "bottle", "confidence": 0.94}
    end

    rect rgb(240, 255, 240)
        Note over CAM,MAIN: 3. إرسال القرار الرقمي السريع
        alt class_id == 0 (CAN)
            CAM->>MAIN: أمر UART: "RESULT:CAN"
            MAIN->>ACT: فتح باب الكانز + صوت ترحيبي
        else class_id == 1 (GLASS)
            CAM->>MAIN: أمر UART: "RESULT:GLASS"
            MAIN->>ACT: فتح باب الزجاج + صوت ترحيبي
        else class_id == 2 (BOTTLE)
            CAM->>MAIN: أمر UART: "RESULT:BOTTLE"
            MAIN->>ACT: فتح باب الزجاجات/البلاستيك + صوت ترحيبي
        else class_id == -1 (REJECT)
            CAM->>MAIN: أمر UART: "RESULT:REJECT"
            MAIN->>ACT: شاشة "REJECTED" + صوت تنبيه
        end
    end

    rect rgb(255, 245, 245)
        Note over MAIN,ACT: 4. الدورة الميكانيكية وتأكيد الإغلاق
        MAIN->>MAIN: مراقبة حساس المشوار (Limit Switch) حتى الإغلاق التام
        MAIN->>ACT: شاشة LCD: "Thank You!"
        Note over MAIN: فترة تهدئة (Cooldown 2.0s)
        MAIN->>CAM: أمر UART: "READY"
        CAM->>CAM: تفعيل مستشعر HC-SR04 للاستعداد للجسم التالي
    end
```

---

### ب. مخطط تدفق العمليات واتخاذ القرارات (Flowchart)

```mermaid
flowchart TD
    Start(["البداية: تشغيل النظام"]) --> InitMain["ESP32-MAIN:<br/>تهيئة المواتير والشاشة والمفاتيح (Homing)"]
    Start --> InitCam["ESP32-CAM:<br/>الاتصال بالواي فاي وتهيئة الكاميرا"]
    
    InitMain --> WaitReady["MAIN يرسل READY إلى الكاميرا عبر UART"]
    InitCam --> WaitBody["الكاميرا تستقبل READY وتفعل مستشعر HC-SR04"]
    WaitReady -.-> WaitBody
    
    WaitBody --> CheckDist{"هل اقترب جسم<br/>(< 50cm لمدة 1.0s)؟"}
    CheckDist -- "لا" --> WaitBody
    CheckDist -- "نعم" --> SendScan["الكاميرا ترسل SCAN للماين عبر UART"]
    
    SendScan --> LCDScan["الماين: شاشة LCD: 'Scanning...' + صوت المسح"]
    SendScan --> Capture["الكاميرا: التقاط صورة OV2640 (JPEG)"]
    
    Capture --> SendProcess["الكاميرا ترسل PROCESS للماين عبر UART"]
    SendProcess --> LCDProc["الماين: شاشة LCD: 'Analyzing AI...'"]
    
    Capture --> Upload["الكاميرا ترسل POST /scan إلى ServerV3"]
    Upload --> Inference["ServerV3:<br/>تشغيل الموديل best.pt واستخراج class_id"]
    
    Inference --> ResJSON["السيرفر يرجع JSON:<br/>class_id (0, 1, 2, -1) و confidence"]
    ResJSON --> CheckConf{"هل الثقة >= 70%؟"}
    
    CheckConf -- "لا أو class_id = -1" --> ActReject["الكاميرا ترسل: RESULT:REJECT"]
    CheckConf -- "نعم" --> MatchClass{"قيمة class_id؟"}
    
    MatchClass -- "0 : CAN" --> ActCan["الكاميرا ترسل: RESULT:CAN"]
    MatchClass -- "1 : GLASS" --> ActGlass["الكاميرا ترسل: RESULT:GLASS"]
    MatchClass -- "2 : BOTTLE" --> ActBottle["الكاميرا ترسل: RESULT:BOTTLE"]
    
    ActCan --> ExecDoor["الماين: تشغيل الموتور المناسب للفتح"]
    ActGlass --> ExecDoor
    ActBottle --> ExecDoor
    ActReject --> ExecReject["الماين: شاشة REJECT + صوت تنبيه"]
    
    ExecDoor --> WaitOpen["انتظار لمس سويتش الفتح (Open Limit Switch)"]
    WaitOpen --> StayOpen["الباب يظل مفتوحاً 2 ثانية للمستخدم"]
    StayOpen --> CloseDoor["تشغيل الموتور في اتجاه الإغلاق"]
    CloseDoor --> WaitClose["انتظار لمس سويتش الغلق (Close Limit Switch)"]
    
    WaitClose --> Thanks["شاشة LCD: 'Thank You!' + صوت النجاح"]
    ExecReject --> Cooldown["فترة تهدئة Cooldown (2.0s)"]
    Thanks --> Cooldown
    
    Cooldown --> SendReadyBack["الماين يرسل READY للكاميرا عبر UART"]
    SendReadyBack --> WaitBody
```

---

## 4. تدفق البيانات والبروتوكول بين البوردتين (Inter-Board Protocol)

### أ. رسائل من الكاميرا إلى الماين (`CAM -> MAIN`):
| الرسالة | المعنى الوظيفي | الإجراء في الماين |
| :--- | :--- | :--- |
| `SCAN` | تم رصد جسم أمام السلة وجارٍ تجهيز اللقطة | إظهار حالة المسح وتشغيل صوت التوجيه |
| `PROCESS` | تم التقاط الصورة وجارٍ الرفع للخادم | إظهار شاشة جاري التحليل |
| `RESULT:CAN` | الموديل صنف العنصر كـ **علبة كانز** (`class_id: 0`) | تشغيل سيرفو باب الكانز حتى سويتش الفتح ثم الغلق |
| `RESULT:GLASS` | الموديل صنف العنصر كـ **زجاج** (`class_id: 1`) | تشغيل سيرفو باب الزجاج |
| `RESULT:BOTTLE` | الموديل صنف العنصر كـ **زجاجة/بلاستيك** (`class_id: 2`) | تشغيل سيرفو باب الزجاجات |
| `RESULT:REJECT` | العنصر غير مقبول أو غير مصنف (`class_id: -1`) | إظهار شاشة الرفض وإصدار نغمة الخطأ |
| `ERROR:<CODE>` | حدث خطأ (مثال: `ERROR:SERVER_TIMEOUT`) | إظهار كود الخطأ على الشاشة |

### ب. رسائل من الماين إلى الكاميرا (`MAIN -> CAM`):
| الرسالة | المعنى الوظيفي | الإجراء في الكاميرا |
| :--- | :--- | :--- |
| `READY` | انتهت الدورة الميكانيكية وأغلقت الأبواب تماماً | تفعيل مستشعر الموجات فوق الصوتية وانتظار جسم جديد |
| `BUSY` | الماين في حالة حركة ميكانيكية أو اختبار | تجاهل أي رصد حتى وصول `READY` |

---

## 5. التشخيص والتعديلات المطلوبة في الكود (Implementation Scope)

### 1. في كود الكاميرا (`firmware_cam`):
* **كتم جميع نصوص الـ Debug:** منع طباعة أي نصوص إنجليزية عبر `Serial.printf` حتى لا تختلط بأوامر البروتوكول.
* **إرسال `RESULT:BOTTLE`:** ليتوافق مع الموديل الجديد `best.pt` والـ `class_id: 2`.
* **مزامنة بيانات السلة (Fleet Proxy):** نظراً لأن الكاميرا هي المتصل الوحيد بالسيرفر، فإن مجرد قيام الكاميرا بعمل `POST /scan` يجعل السيرفر يسجل الحدث ويحدث إحصائيات السلة والداشبورد تلقائياً بدون أي تعقيد.

### 2. في كود المايكروكنترولر الرئيسي (`firmware_main`):
* **تعطيل راديو الواي فاي:** إلغاء استدعاء `WiFiManager::init()` وسيرفر الويب التشخيصي من ملف `main.cpp`.
* **عزل مهام الأسطول الشبكية:** إيقاف تشغيل مهمة `FleetSyncTask` المعتمدة على الـ HTTP، والاحتفاظ فقط بالعدادات المحلية وحفظها في ذاكرة الـ Flash NVS.
* **استقبال `RESULT:BOTTLE`:** تحديث دالة تحليل الأوامر لفتح باب البلاستيك/الزجاجات عند استلام هذا الأمر الجديد.

---

## 6. جدول التوصيل الكهربائي النهائي (Wiring Diagram)

```text
[ESP32-CAM]                                    [ESP32-MAIN]
  GND ─────────────────────────────────────────── GND (أرضي مشترك إلزامي)
  GPIO1 (TX) ──────────────────────────────────── GPIO16 (RX2)
  GPIO3 (RX) ──────────────────────────────────── GPIO17 (TX2)

[مستشعر HC-SR04]                              [مكونات التحكم في MAIN]
  TRIG ──► GPIO13 (CAM)                          Servos ──► GPIO 25, 26, 27
  ECHO ──► GPIO14 (CAM) عبر Level Divider         Switches ──► GPIO 4, 13, 14, 18, 19, 23
                                                 LCD (I2C) ──► GPIO 21 (SDA), 22 (SCL)
                                                 DFPlayer  ──► GPIO 32 (TX), 33 (RX)
```
