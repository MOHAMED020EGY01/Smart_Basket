# ESP32-CAM `framesize_t` Reference

## الهدف

هذا الملف يحتوي على أحجام الصور المعرفة في مكتبة Espressif `esp32-camera` الحديثة.

> الدعم الفعلي يعتمد على حساس الكاميرا المستخدم. ليس كل sensor يدعم كل resolution.

## جميع القيم

| `framesize_t` | Resolution | Aspect Ratio | ملاحظة |
|---|---:|---:|---|
| `FRAMESIZE_96X96` | 96×96 | 1:1 | صغير جدًا |
| `FRAMESIZE_QQVGA` | 160×120 | 4:3 | منخفض |
| `FRAMESIZE_128X128` | 128×128 | 1:1 | صغير |
| `FRAMESIZE_QCIF` | 176×144 | 11:9 | منخفض |
| `FRAMESIZE_HQVGA` | 240×176 | 15:11 | منخفض |
| `FRAMESIZE_240X240` | 240×240 | 1:1 | مربع |
| `FRAMESIZE_QVGA` | 320×240 | 4:3 | منخفض/سريع |
| `FRAMESIZE_320X320` | 320×320 | 1:1 | مربع |
| `FRAMESIZE_CIF` | 400×296 | 25:18.5 | متوسط |
| `FRAMESIZE_HVGA` | 480×320 | 3:2 | متوسط |
| `FRAMESIZE_VGA` | 640×480 | 4:3 | شائع |
| `FRAMESIZE_SVGA` | 800×600 | 4:3 | أعلى |
| `FRAMESIZE_XGA` | 1024×768 | 4:3 | أعلى |
| `FRAMESIZE_HD` | 1280×720 | 16:9 | HD |
| `FRAMESIZE_SXGA` | 1280×1024 | 5:4 | أعلى |
| `FRAMESIZE_UXGA` | 1600×1200 | 4:3 | 1.9MP |
| `FRAMESIZE_FHD` | 1920×1080 | 16:9 | Full HD |
| `FRAMESIZE_P_HD` | 720×1280 | 9:16 | Portrait HD |
| `FRAMESIZE_P_3MP` | 864×1536 | 9:16 | Portrait |
| `FRAMESIZE_QXGA` | 2048×1536 | 4:3 | 3MP |
| `FRAMESIZE_QHD` | 2560×1440 | 16:9 | 2K/QHD |
| `FRAMESIZE_WQXGA` | 2560×1600 | 16:10 | Wide |
| `FRAMESIZE_P_FHD` | 1080×1920 | 9:16 | Portrait FHD |
| `FRAMESIZE_QSXGA` | 2560×1920 | 4:3 | 5MP تقريبًا |
| `FRAMESIZE_5MP` | 2592×1944 | 4:3 | 5MP |
| `FRAMESIZE_INVALID` | — | — | قيمة غير صالحة |

## الترتيب من الأصغر إلى الأكبر

```text
96×96
128×128
160×120
176×144
240×176
240×240
320×240
320×320
400×296
480×320
640×480
800×600
1024×768
1280×720
1280×1024
1600×1200
1920×1080
720×1280
864×1536
2048×1536
2560×1440
2560×1600
1080×1920
2560×1920
2592×1944
```

## ESP32-CAM + OV2640

بالنسبة لـ AI-Thinker ESP32-CAM مع OV2640، لا تفترض أن كل القيم الكبيرة مناسبة عمليًا لكل configuration.

إذا كان:

```cpp
.pixel_format = PIXFORMAT_JPEG;
```

فيمكن استخدام resolutions أعلى من QVGA، لكن الأداء وحجم البيانات وRAM/PSRAM والـFPS يتأثرون.

## الاختيار لمشروع Smart Basket

### QVGA

```cpp
FRAMESIZE_QVGA
```

```text
320×240
```

مناسب عندما تكون الأولوية للسرعة وتقليل حجم البيانات.

### VGA

```cpp
FRAMESIZE_VGA
```

```text
640×480
```

اختيار متوازن جدًا للمشروع.

### SVGA

```cpp
FRAMESIZE_SVGA
```

```text
800×600
```

يمكن تجربته إذا كانت التفاصيل الصغيرة مهمة وكان الأداء والذاكرة يسمحان.

### التوصية

ابدأ بالمقارنة:

```text
QVGA 320×240
VGA  640×480
SVGA 800×600
```

وسجل لكل configuration:

```text
FPS
JPEG size
Network transfer time
Recording time
AI inference time
Total scan latency
Detection Precision
Detection Recall
```

ثم اختر أعلى جودة تحقق دقة إضافية حقيقية بدون زيادة غير ضرورية في latency.

## ملاحظات مهمة

- `framesize_t` يحدد resolution الصورة، وليس JPEG quality.
- `jpeg_quality` إعداد مستقل.
- `PIXFORMAT_JPEG` مهم جدًا عند streaming من ESP32-CAM.
- زيادة resolution لا تعني تلقائيًا زيادة detection accuracy؛ تعتمد النتيجة على حجم الجسم داخل الصورة، focus، lighting، compression، وmodel input size.
- الكاميرا OV2640 لا تعني تلقائيًا أن كل resolutions الموجودة في enum ستكون مدعومة أو عملية في كل configuration.

## المصدر

Espressif `esp32-camera`:

https://github.com/espressif/esp32-camera
