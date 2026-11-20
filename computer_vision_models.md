# Computer Vision Models — Comparison & Experiment Guide

## الهدف

هذا الملف يجمع النماذج التي تم اختيارها للتجربة والمقارنة في مشروع Computer Vision الخاص بـ Smart Basket.

الهدف النهائي:
- اكتشاف `can`
- اكتشاف `glass`
- قياس الدقة والسرعة والـfalse positives والـfalse negatives
- اختيار النموذج الأنسب للـproduction

## 1. YOLO26 / YOLO11

### النوع
One-stage real-time object detector.

### الاستخدام
- Object Detection
- Instance Segmentation
- Classification
- مهام رؤية أخرى حسب الإصدار

### لماذا نجربه؟
- مناسب للـreal-time.
- سهل التدريب على Custom Dataset.
- مناسب جدًا لـ `can / glass`.
- YOLO26 أحدث من YOLO11، بينما YOLO11 خيار ناضج ومستقر.

### نماذج مهمة

```text
YOLO26n
YOLO26s
YOLO26m
YOLO26l
YOLO26x

YOLO26n-seg
YOLO26s-seg
YOLO26m-seg
YOLO26l-seg
YOLO26x-seg
```

### مناسب للمشروع
⭐⭐⭐⭐⭐

### ابحث عن

```text
Ultralytics YOLO26 custom dataset
YOLO26 segmentation
YOLO11 custom object detection
YOLO11 segmentation
```

Official:
https://docs.ultralytics.com/models/yolo26
https://docs.ultralytics.com/models/yolo11

---

## 2. RT-DETR

### الاسم
Real-Time Detection Transformer.

### النوع
Transformer-based object detector.

### الفكرة

```text
Image
  ↓
Backbone
  ↓
Transformer Encoder/Decoder
  ↓
Object Queries
  ↓
Objects
```

### لماذا نجربه؟
- Architecture مختلفة فعليًا عن YOLO.
- مناسب للمقارنة البحثية.
- Real-time oriented.
- مفيد لمعرفة هل Transformer يعطي نتيجة أفضل على Dataset الخاصة بالمشروع.

### مناسب للمشروع
⭐⭐⭐⭐⭐

### ابحث عن

```text
RT-DETR
RT-DETRv2
RT-DETRv4
RT-DETR custom dataset
RT-DETR PyTorch
```

Official:
https://github.com/lyuwenyu/RT-DETR

---

## 3. Grounding DINO

### النوع
Open-Vocabulary / Open-Set Object Detection.

### الفكرة

بدل أن تكون classes ثابتة فقط:

```text
0 = can
1 = glass
```

يمكن إعطاء model text prompts مثل:

```text
can
glass
cup
bubble tea
glass bottle
```

### Pipeline

```text
Image
  +
Text Prompt
  ↓
Grounding DINO
  ↓
Bounding Boxes
```

### لماذا نجربه؟
مهم جدًا لمشكلة الالتباس بين:

```text
cup
bubble tea
```

لأنه يسمح بتجربة prompts مختلفة دون إعادة تدريب detector لكل prompt.

### مناسب للمشروع
⭐⭐⭐⭐

### ابحث عن

```text
Grounding DINO
Grounding DINO 1.5
Grounding DINO custom dataset
Grounding DINO open vocabulary
Grounded SAM
```

Official:
https://github.com/IDEA-Research/GroundingDINO

---

## 4. Faster R-CNN

### الاسم
Faster Region-based Convolutional Neural Network.

### النوع
Two-stage object detector.

### Pipeline

```text
Image
  ↓
Backbone
  ↓
Feature Maps
  ↓
RPN
  ↓
Region Proposals
  ↓
ROI Head
  ↓
Class + Bounding Box
```

### لماذا نجربه؟
- قوي جدًا كـcustom detector.
- مناسب كـbenchmark مقابل YOLO وRT-DETR.
- يمكن تدريبه مباشرة على:

```text
can
glass
```

### نسخة مقترحة للتجربة

```text
Faster R-CNN + ResNet50-FPN
```

### مناسب للمشروع
⭐⭐⭐⭐

### ابحث عن

```text
Faster R-CNN
Faster R-CNN ResNet50 FPN
Faster R-CNN PyTorch
Faster R-CNN custom dataset
```

Official PyTorch/Torchvision:
https://docs.pytorch.org/vision/

---

# مقارنة سريعة

| Model | Architecture | Open Vocabulary | Custom Can/Glass | Real-time | Segmentation |
|---|---|---:|---:|---:|---:|
| YOLO26 | One-stage | لا* | ممتاز | ممتاز | نعم |
| YOLO11 | One-stage | لا* | ممتاز | ممتاز | نعم |
| RT-DETR | Transformer | لا | ممتاز | ممتاز | حسب implementation |
| Grounding DINO | Open-vocabulary | نعم | جيد جدًا | متوسط | لا |
| Faster R-CNN | Two-stage | لا | ممتاز | أبطأ | لا |
| Mask R-CNN | Two-stage | لا | ممتاز | أبطأ | نعم |

\* YOLOE-26 هو Open-Vocabulary variant من YOLO26.

# Benchmark المقترح

استخدم نفس:

```text
Dataset
Train split
Validation split
Test split
Classes
Image resolution
Hardware
Test images
```

وقارن:

```text
mAP50
mAP50-95
Precision
Recall
F1
Inference time
FPS
VRAM
False Positives
False Negatives
Model size
```

## الترتيب المقترح للتجربة

```text
1. YOLO26 / YOLO11
2. RT-DETR
3. Faster R-CNN
4. Grounding DINO
```

## قرار الإنتاج

لا تختار النموذج بناءً على mAP فقط.

في Smart Basket، القرار النهائي يجب أن يوازن:

```text
Accuracy
+
Latency
+
VRAM/RAM
+
False Positives
+
False Negatives
+
Deployment Complexity
```

