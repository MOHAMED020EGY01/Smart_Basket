# خطة استبدال PLASTIC بـ BOTTLE وإعادة هيكلة الملفات وتوزيع أرجل الـ HC-SR04

---

## 1. حصر جميع الأجزاء التي تحتوي على PLASTIC لاستبدالها بـ BOTTLE

لتحقيق التناسق الكامل مع الموديل الجديد `best.pt`، يجب إزالة كلمة `PLASTIC` نهائياً من البروتوكول والعتاد والواجهات واستبدالها بـ `BOTTLE`. الأماكن المحصورة كالتالي:

### أ. في البروتوكول المشترك (`shared/`):
* **الملف:** `shared/uart_protocol.h`
* **المطلوب:**
  * حذف: `#define UART_MSG_RESULT_PLASTIC "RESULT:PLASTIC"`
  * تثبيت: `#define UART_MSG_RESULT_BOTTLE "RESULT:BOTTLE"`

### ب. في فيرموير الكاميرا (`firmware_cam/`):
* **`src/AI/ai_client.h`**:
  * تغيير عنصر الـ Enum: `DecisionClass::PLASTIC` $\rightarrow$ `DecisionClass::BOTTLE`.
* **`src/AI/ai_client.cpp`**:
  * إزالة `strcasecmp(className, "plastic")` وتثبيت `case 2: res.decision = DecisionClass::BOTTLE;`.
* **`src/WORKFLOW/workflow.cpp`**:
  * تغيير: `case DecisionClass::PLASTIC: UARTLink::sendResult("PLASTIC");`
  * إلى: `case DecisionClass::BOTTLE: UARTLink::sendResult("BOTTLE");`
* **`src/TEST/test_server_cam.cpp` و `src/main.cpp`**:
  * استبدال طباعة `PLASTIC` بـ `BOTTLE`.

### ج. في فيرموير المايكروكنترولر الرئيسي (`firmware_main/`):
* **`src/CONFIG/pins.h`**:
  * `SERVO_PLASTIC_PIN` $\rightarrow$ `SERVO_BOTTLE_PIN`
  * `SWITCH_PLASTIC_OPEN_PIN` $\rightarrow$ `SWITCH_BOTTLE_OPEN_PIN`
  * `SWITCH_PLASTIC_CLOSE_PIN` $\rightarrow$ `SWITCH_BOTTLE_CLOSE_PIN`
* **`src/CONFIG/switch_map.h`**:
  * `SwitchId::SERVO_PLASTIC_OPEN` $\rightarrow$ `SwitchId::SERVO_BOTTLE_OPEN`
  * `SwitchId::SERVO_PLASTIC_CLOSE` $\rightarrow$ `SwitchId::SERVO_BOTTLE_CLOSE`
* **`src/SERVO/servo.h` و `src/SERVO/servo.cpp`**:
  * `DoorId::PLASTIC` $\rightarrow$ `DoorId::BOTTLE`
  * `LEDC_CHANNEL_PLASTIC` $\rightarrow$ `LEDC_CHANNEL_BOTTLE`
* **`src/UART/uart_link.h` و `src/UART/uart_link.cpp`**:
  * `IncomingEvent::RESULT_PLASTIC` $\rightarrow$ `IncomingEvent::RESULT_BOTTLE`
  * فحص النص: `strcmp(line, UART_MSG_RESULT_BOTTLE) == 0`
* **`src/WORKFLOW/workflow.cpp`**:
  * `case DoorId::PLASTIC` $\rightarrow$ `case DoorId::BOTTLE`
  * استدعاء فتح باب الزجاجات: `setDoorSwitches(DoorId::BOTTLE); LCD::showAccepted("BOTTLE");`
* **`src/FLEET/fleet_data.h` و `fleet_data.cpp` و `fleet_config.h`**:
  * تغيير حقول العدادات: `count_plastic` $\rightarrow$ `count_bottle`، و `capacity_plastic` $\rightarrow$ `capacity_bottle`.

### د. في السيرفر (`ServerV3/`):
* **`ServerV3/app/core/config.py`**:
  * `TARGET_CLASSES = {"can", "glass", "bottle"}` (تم تطبيقها).
  * `CLASS_MAPPING = {"can": "can", "glass": "glass", "bottle": "bottle"}` (تم تطبيقها).
* **`ServerV3/app/fleet/db.py` و `schemas.py`**:
  * تغيير أعمدة قاعدة البيانات `capacity_plastic` و `count_plastic` إلى `capacity_bottle` و `count_bottle`.

---

## 2. تحديد البنات الجديدة لمستشعر HC-SR04 على ESP32-MAIN

نظراً لنقل مستشعر الموجات فوق الصوتية (HC-SR04) ليكون متصلاً مباشرة بـ **ESP32-MAIN**:
* **الوضع السابق:** كان متصلاً بأرجل الكاميرا (GPIO 13 و 14).
* **الوضع الجديد على ESP32-MAIN (WROOM-38Pin):**
  تم فحص أرجل الـ GPIO الحرة في الماين:
  * الأرجل المشغولة حالياً:
    * السيرفوهات: GPIO 25, 26, 27
    * السويتشات: GPIO 18, 19, 23, 4, 13, 14
    * الشاشة I2C: GPIO 21, 22
    * الصوت MP3: GPIO 32, 33
    * الـ UART مع الكاميرا: GPIO 16, 17
  * **الأرجل الحرة المناسبة للـ HC-SR04:**
    * **`TRIG` (خرج 3.3V إلى المستشعر):** **`GPIO 5`**
    * **`ECHO` (دخل مع مجزئ جهد 5V $\rightarrow$ 3.3V):** **`GPIO 15`** (أو **`GPIO 34`**)

### إعداد الأرجل في `firmware_main/src/CONFIG/pins.h`:
```cpp
// ── HC-SR04 Ultrasonic Sensor (Direct to WROOM) ──────────────────────────
constexpr uint8_t HC_TRIG_PIN = 5;  // GPIO5 (Output)
constexpr uint8_t HC_ECHO_PIN = 15; // GPIO15 (Input via 1k/2k Resistor Divider)
```

---

## 3. معيار حجم الملفات (قاعدة الـ 120 سطر كحد أقصى)

لضمان نظافة الكود (Clean Code Architecture)، سهولة قراءته وصيانته، سيتم تقسيم أي ملف يتجاوز **120 سطر** إلى وحدات أصغر متخصصة:

```mermaid
graph TD
    subgraph Rule ["معيار التقسيم النظيف (Clean Modular Rule)"]
        A["ملف كود يتجاوز 120 سطر"] --> B{"تحليل المسؤوليات"}
        B --> C["فصل هياكل البيانات والثوابت إلى config/types"]
        B --> D["فصل دوال المعالجة إلى helper/service"]
        B --> E["إبقاء الدورة الرئيسية < 120 سطر"]
    end
```

### خطة تقسيم الملفات الكبيرة المتأثرة بالتعديل:

1. **`firmware_main/src/WORKFLOW/workflow.cpp` (حالياً 363 سطر):**
   * تقسيمه إلى:
     * `workflow_state.h / .cpp`: محرك الحالات (State Machine) ومؤقتات التنقل (< 100 سطر).
     * `workflow_doors.cpp`: تسلسل فتح وإغلاق الأبواب وفحص السويتشات (< 110 سطر).
     * `workflow_homing.cpp`: دورة الـ Homing عند بدء التشغيل (< 80 سطر).

2. **`firmware_main/src/UART/uart_link.cpp` (حالياً 153 سطر):**
   * تقسيمه إلى:
     * `uart_rx.cpp`: قراءة وتجميع البايتات وفك الرسائل (< 90 سطر).
     * `uart_tx.cpp`: دوال الإرسال (`sendReady`, `sendBusy`, `sendPing`) (< 60 سطر).

3. **`firmware_cam/src/CAMERA/camera.cpp` (حالياً 242 سطر):**
   * تقسيمه إلى:
     * `camera_init.cpp`: تهيئة الـ SCCB والـ PSRAM والـ Fallback (< 115 سطر).
     * `camera_capture.cpp`: التقاط الفريم وتحرير الذاكرة (< 80 سطر).

4. **`ServerV3/app/core/routes.py` و `model.py`:**
   * تم الحفاظ عليهما أصلاً أقل من 100 سطر لكل ملف، وتظل كل وحدة بايثون محصورة داخل حد الـ 120 سطر.

---

## 4. الفهرس الرقمي لملفات التوثيق في `DOC/NewDoc/`

تم ترقيم وتنظيم الملفات في المجلد الجديد كالتالي:

1. **`1-architecture_and_workflow.md`**: المعمارية الشاملة، الـ Sequence Diagram، والـ Flowchart التفاعلي.
2. **`2-code_modifications.md`**: جدول الملفات المعدلة، والتغييرات البرمجية الدقيقة (Before / After).
3. **`3-production_workflow.md`**: مسار الإنتاج الواقعي، ومراحل الإقلاع والاستشعار والحماية الميكانيكية.
4. **`4-testing_and_validation.md`**: دليل الاختبارات الثلاثية (Bench, Test Mode, E2E Checklist).
5. **`5-plastic_to_bottle_and_refactor_plan.md`**: هذا الملف (حصر استبدال Plastic، وتعيين أرجل الـ HC، ومخطط الـ 120 سطر).
