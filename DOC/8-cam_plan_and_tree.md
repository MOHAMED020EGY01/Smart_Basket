# خطة وهيكلة فيرموير الكاميرا (firmware_cam Architecture & Refactoring Plan)

هذا المستند يحدد بالتفصيل كل ما يخص **وحدة الكاميرا (`firmware_cam` - ESP32-CAM)**: دورها كبوابة شبكية وحيدة، تنظيف قناة السيريال، فك الـ JSON بالـ switch، شجرة الملفات الجديدة، والالتزام بـ **حد أقصى 120 سطر كود لكل ملف**.

---

## 1. التعديلات الجوهرية المطلوبة في الكاميرا

1. **كتم نصوص السيريال بنسبة 100% في وضع الإنتاج:**
   * عزل أي `Serial.print` أو `Serial.printf` داخل `camera.cpp` و `wifi.cpp` لتقتصر على وضع الـ Bench Test فقط.
   * تخصيص سلك السيريال مع الـ Main لرسائل البروتوكول الصافية حصراً (`SCAN`, `PROCESS`, `RESULT:BOTTLE`, `READY`, `BUSY`).
2. **الاعتماد على `class_id` بالـ `switch`:**
   * قراءة الرقم الصحيح `class_id` وإلغاء مقارنات النصوص لتسريع المعالجة وتقليل استهلاك الرام.
   * إرسال `RESULT:BOTTLE` فوراً عند استقبال `class_id == 2`.
3. **تفكيك الملفات الكبيرة (قاعدة الـ 120 سطر):**
   * تفكيك `camera.cpp` (242 سطر) إلى ملفين منفصلين: `camera_init.cpp` و `camera_capture.cpp`.
   * تفكيك `ai_client.cpp` (134 سطر) إلى: `ai_client.cpp` للرفع و `ai_parser.cpp` للتحليل بالـ switch.
   * تفكيك `uart_link.cpp` إلى: `uart_rx.cpp` و `uart_tx.cpp`.

---

## 2. شجرة ملفات الكاميرا المستهدفة (Tree) وعدد الأسطر

```text
firmware_cam/
├── platformio.ini                      # [~35 سطر] إعدادات البيئة وكتم الـ Debug Logs
├── partitions.csv                      # [6 سطور] جدول الفلاش (Huge App)
└── src/
    ├── main.cpp                        # [~40 سطر] نقطة البداية وتشغيل الـ Loop
    ├── AI/
    │   ├── ai_types.h                  # [~25 سطر] تعريف الـ Enums: DecisionClass (CAN, GLASS, BOTTLE, REJECT)
    │   ├── ai_client.h                 # [~25 سطر] واجهة عميل الـ HTTP
    │   ├── ai_client.cpp               # [~75 سطر] رفع بايتات الصورة JPEG عبر HTTP POST للسيرفر
    │   └── ai_parser.cpp               # [~65 سطر] فك الـ JSON و Switch على class_id (0, 1, 2, -1)
    ├── CAMERA/
    │   ├── board_config.h              # [4 سطور] تعريف الموديل AI_THINKER
    │   ├── camera_pins.h               # [~26 سطر] خريطة أرجل OV2640
    │   ├── camera_config.h             # [~25 سطر] الدقة VGA ومعدل الضغط الذهبي (Quality 12)
    │   ├── camera.h                    # [~30 سطر] واجهة موديول الكاميرا
    │   ├── camera_init.cpp             # [~95 سطر] تهيئة الـ SCCB والـ PSRAM والـ Fallback
    │   └── camera_capture.cpp          # [~65 سطر] التقاط الفريم وإدارته في الرام
    ├── UART/
    │   ├── uart_link.h                 # [~30 سطر] واجهة الاتصال مع ESP32-MAIN
    │   ├── uart_rx.cpp                 # [~60 سطر] قراءة وتفسير إشارات الماين (READY, BUSY)
    │   └── uart_tx.cpp                 # [~55 سطر] إرسال أوامر الكاميرا (PROCESS, RESULT:BOTTLE)
    ├── WIFI/
    │   ├── wifi.h                      # [~20 سطر] واجهة الواي فاي
    │   └── wifi.cpp                    # [~70 سطر] الاتصال التلقائي الصامت وإعادة الاتصال
    └── WORKFLOW/
        ├── workflow.h                  # [~30 سطر] تعريف آلة الحالات (IDLE, CAPTURE, UPLOAD, REPORT)
        └── workflow.cpp                # [~95 سطر] دورة حياة الكاميرا المتزامنة مع الماين
```

---

## 3. تفاصيل الكود الجديد (Snippets)

### أ. تحليل الرد عبر `ai_parser.cpp` (< 70 سطر):
```cpp
DecisionClass parseScanResponse(const char* jsonStr, float& outConf)
{
    cJSON* root = cJSON_Parse(jsonStr);
    if (!root) return DecisionClass::REJECT;

    cJSON* idItem   = cJSON_GetObjectItemCaseSensitive(root, "class_id");
    cJSON* confItem = cJSON_GetObjectItemCaseSensitive(root, "confidence");

    if (!cJSON_IsNumber(idItem) || !cJSON_IsNumber(confItem)) {
        cJSON_Delete(root);
        return DecisionClass::REJECT;
    }

    outConf = static_cast<float>(confItem->valuedouble);
    const int classId = idItem->valueint;
    cJSON_Delete(root);

    if (outConf < 0.70f) return DecisionClass::REJECT;

    switch (classId)
    {
        case 0: return DecisionClass::CAN;
        case 1: return DecisionClass::GLASS;
        case 2: return DecisionClass::BOTTLE;
        default: return DecisionClass::REJECT;
    }
}
```

### ب. إرسال نتيجة `BOTTLE` عبر الـ UART:
```cpp
case DecisionClass::BOTTLE:
    UARTLink::sendResult("BOTTLE"); // ترسل: "RESULT:BOTTLE\n"
    break;
```
