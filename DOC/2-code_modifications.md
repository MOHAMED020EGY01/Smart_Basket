# خطة التعديلات البرمجية وتفاصيل الأكواد (Code Changes & File Specification)

هذا المستند يحدد بالتفصيل **جميع الملفات التي ستتغير**، ما سيتم حذفه أو تعديله أو إضافته في كود السيرفر (`ServerV3`) وفيرموير الكاميرا (`firmware_cam`) وفيرموير الماين (`firmware_main`)، لتحقيق معمارية الإنتاج الجديدة التي تجعل **ESP32-CAM هي البوابة الوحيدة المتصلة بالسيرفر**، بينما **ESP32-MAIN وحدة تحكم داخلية معزولة تماماً بدون واي فاي**.

---

## 1. جدول ملخص الملفات المطلوب تعديلها

| المكون | مسار الملف | نوع التعديل | الهدف الأساسي |
| :--- | :--- | :---: | :--- |
| **ServerV3** | `ServerV3/app/core/config.py` | تعديل | قصر الفئات على `can`, `glass`, `bottle` فقط. |
| **ServerV3** | `ServerV3/app/core/schemas.py` | تعديل | إضافة `class_id: int` للـ API (`0, 1, 2, -1`). |
| **ServerV3** | `ServerV3/app/core/model.py` | تعديل | إرجاع `class_id` الرقمي المباشر بدلاً من مجرد نصوص. |
| **ServerV3** | `ServerV3/app/core/routes.py` | تعديل | تحديث مسار `/scan` ليرجع الـ JSON الرقمي السريع. |
| **ServerV3** | `ServerV3/app/test_system/client.py` | تعديل | تمرير فحوصات الـ Main عبر الكاميرا (Proxy) بدلاً من طلب IP مباشر للماين. |
| **firmware_cam** | `firmware_cam/src/AI/ai_client.cpp` | تعديل | استخدام `switch-case` على `class_id` وحذف مقارنة النصوص. |
| **firmware_cam** | `firmware_cam/src/CAMERA/camera.cpp` | تعديل | كتم كافة طباعات `Serial.print` لمنع تشويش سلك الـ UART. |
| **firmware_cam** | `firmware_cam/src/WIFI/wifi.cpp` | تعديل | كتم رسائل الـ Serial عند بدء الـ MDNS والاتصال. |
| **firmware_cam** | `firmware_cam/src/WORKFLOW/workflow.cpp` | تعديل | إرسال `RESULT:BOTTLE` والتأكد من استقبال `READY` بدون انتظار Timeout. |
| **firmware_main** | `firmware_main/src/main.cpp` | تعديل | إزالة استدعاءات `WiFiManager` و `TestServer` و `FleetSync` نهائياً. |
| **firmware_main** | `firmware_main/src/UART/uart_link.cpp` | تعديل | دعم حدث `RESULT_BOTTLE` المباشر لتشغيل سيرفو البلاستيك/الزجاجات. |
| **firmware_main** | `firmware_main/src/WORKFLOW/workflow.cpp` | تعديل | استقبال `RESULT_BOTTLE` وفتح الباب المخصص، والرد فوراً بـ `READY`. |
| **shared** | `shared/uart_protocol.h` | تعديل | إضافة `#define UART_MSG_RESULT_BOTTLE "RESULT:BOTTLE"`. |

---

## 2. تفاصيل التعديلات البرمجية (Before / After)

### أ. ملف البروتوكول المشترك: [`shared/uart_protocol.h`](file:///d:/Project/AI/Hardware/Final_Project_V2/CameraWebServer/shared/uart_protocol.h)

#### ما سيتم تعديله:
إضافة رسالة نتيجة الزجاجات (`RESULT:BOTTLE`) بجانب الحفاظ على التوافق مع أي تسمية قديمة.

```cpp
// ── CAM → WROOM ──────────────────────────────────────────────────────────────
#define UART_MSG_SCAN            "SCAN"
#define UART_MSG_PROCESS         "PROCESS"
#define UART_MSG_RESULT_CAN      "RESULT:CAN"
#define UART_MSG_RESULT_GLASS    "RESULT:GLASS"
#define UART_MSG_RESULT_BOTTLE   "RESULT:BOTTLE"    // <── إضافة الكلاس الجديد المطابق للموديل
#define UART_MSG_RESULT_PLASTIC  "RESULT:PLASTIC"   // (للتوافق القديم)
#define UART_MSG_RESULT_REJECT   "RESULT:REJECT"
```

---

### ب. فيرموير الكاميرا: [`firmware_cam/src/AI/ai_client.cpp`](file:///d:/Project/AI/Hardware/Final_Project_V2/CameraWebServer/firmware_cam/src/AI/ai_client.cpp)

#### التعديل:
قراءة `class_id` كرقم صحيح (`int`) وتوجيهه لـ `switch-case` بدلاً من استدعاء دوال مقارنة النصوص `strcasecmp`:

```cpp
cJSON* classIdItem = cJSON_GetObjectItemCaseSensitive(root, "class_id");
cJSON* confItem    = cJSON_GetObjectItemCaseSensitive(root, "confidence");

if (!cJSON_IsNumber(classIdItem) || !cJSON_IsNumber(confItem))
{
    cJSON_Delete(root);
    return res;
}

const int classId = classIdItem->valueint;
const float confidence = static_cast<float>(confItem->valuedouble);
res.confidence = confidence;

if (confidence < SystemConfig::AI_CONFIDENCE_THRESHOLD)
{
    res.decision = DecisionClass::REJECT;
}
else
{
    switch (classId)
    {
        case 0: // CAN
            res.decision = DecisionClass::CAN;
            break;
        case 1: // GLASS
            res.decision = DecisionClass::GLASS;
            break;
        case 2: // BOTTLE
            res.decision = DecisionClass::BOTTLE;
            break;
        case -1: // OTHER / REJECT
        default:
            res.decision = DecisionClass::REJECT;
            break;
    }
}
```

---

### ج. فيرموير الكاميرا: كتم الـ Debug Logs في [`camera.cpp`](file:///d:/Project/AI/Hardware/Final_Project_V2/CameraWebServer/firmware_cam/src/CAMERA/camera.cpp) و [`wifi.cpp`](file:///d:/Project/AI/Hardware/Final_Project_V2/CameraWebServer/firmware_cam/src/WIFI/wifi.cpp)

#### التعديل:
إحاطة أي سطر يطبع على `Serial` بشرط فحص بيئة الـ Bench Test فقط، لضمان أن `Serial` في وضع التشغيل الفعلي مخصص 100% فقط لأوامر الـ UART:

```cpp
#ifdef BENCH_TEST
    Serial.printf("[CAM:capture] Success: %u bytes\n", frame.size);
#endif
```

---

### د. فيرموير وحدة التحكم المركزية: [`firmware_main/src/main.cpp`](file:///d:/Project/AI/Hardware/Final_Project_V2/CameraWebServer/firmware_main/src/main.cpp)

#### الكود القديم:
كان يقوم بتهيئة الواي فاي وسيرفر الويب ومهام المزامنة الثقيلة:
```cpp
void setup()
{
    Workflow::init();
    WiFiManager::init();    // <── يلغى
    TestServer::init();     // <── يلغى
#if FLEET_SYNC_ENABLED
    FleetData::init();
    FleetSync::init();      // <── يلغى
#endif
}
```

#### الكود الجديد بعد عزل الواي فاي:
```cpp
void setup()
{
    // تهيئة ميكانيكية وعتادية داخلية فقط بدون أي راديو لاسلكي
    Workflow::init();
    FleetData::init(); // حفظ العدادات محلياً في الـ Flash NVS فقط
}

void loop()
{
    // تشغيل محرك الحالات اللحظي بأعلى استقرار وبدون أي Block شبكي
    Workflow::update();
}
```

---

### هـ. فيرموير الماين: استقبال `RESULT:BOTTLE` في [`firmware_main/src/UART/uart_link.cpp`](file:///d:/Project/AI/Hardware/Final_Project_V2/CameraWebServer/firmware_main/src/UART/uart_link.cpp)

#### التعديل:
```cpp
if (strcmp(line, UART_MSG_RESULT_BOTTLE) == 0 || strcmp(line, UART_MSG_RESULT_PLASTIC) == 0)
{
    return IncomingEvent::RESULT_PLASTIC; // يفتح باب الزجاجات
}
```

---

### و. كود السيرفر: [`ServerV3/app/core/schemas.py`](file:///d:/Project/AI/Hardware/Final_Project_V2/CameraWebServer/ServerV3/app/core/schemas.py)

#### التعديل:
```python
HardwareClass = Literal["can", "glass", "bottle", "other"]

class ScanResponse(BaseModel):
    class_id: int = Field(..., description="0=can, 1=glass, 2=bottle, -1=other")
    class_name: HardwareClass = Field(..., serialization_alias="class")
    confidence: float = Field(..., ge=0.0, le=1.0)
```
