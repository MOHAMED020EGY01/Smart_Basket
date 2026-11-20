# فهرس التوثيق الشامل لنظام Smart Cart AI

هذا المجلد يحتوي على كامل وثائق المشروع المعتمدة والمحدثة بعد إعادة الهيكلة الشاملة (YOLO26, BOTTLE, Single Gateway Architecture, Air-Gapped Main Controller):

---

## 1. المعمارية وسير العمل (Architecture & Workflow)
* **[`1-architecture_and_workflow.md`](1-architecture_and_workflow.md)**: المعمارية الشاملة، ومخطط التسلسل (Sequence Diagram)، والمخطط الانسيابي التفاعلي (Flowchart).
* **[`3-production_workflow.md`](3-production_workflow.md)**: دليل ومسار تشغيل الإنتاج الواقعي (مراحل الإقلاع والاستشعار والحماية الميكانيكية).

## 2. تفاصيل وتخطيط الأكواد (Code Specifications & Plans)
* **[`2-code_modifications.md`](2-code_modifications.md)**: جدول مقارنة الأكواد والتعديلات البرمجية قبل وبعد.
* **[`5-plastic_to_bottle_and_refactor_plan.md`](5-plastic_to_bottle_and_refactor_plan.md)**: حصر استبدال Plastic بـ BOTTLE وبنات مستشعر HC-SR04 على الماين.
* **[`6-master_refactoring_tree.md`](6-master_refactoring_tree.md)**: الشجرة المجمعة وخطة تطبيق قاعدة الـ 120 سطر لكل ملف كود.
* **[`7-server_plan_and_tree.md`](7-server_plan_and_tree.md)**: خطة وهيكلة كود السيرفر (ServerV3) المستقلة.
* **[`8-cam_plan_and_tree.md`](8-cam_plan_and_tree.md)**: خطة وهيكلة كود الكاميرا (firmware_cam) المستقلة.
* **[`9-main_plan_and_tree.md`](9-main_plan_and_tree.md)**: خطة وهيكلة كود الماين (firmware_main) المستقلة.
* **[`10-web_dashboard_updates.md`](10-web_dashboard_updates.md)**: تفاصيل تحديث واجهات الويب وتطبيق React JS.

## 3. الاختبارات والتحقق (Testing & Verification)
* **[`4-testing_and_validation.md`](4-testing_and_validation.md)**: دليل الاختبارات وقوائم التحقق الشاملة (Checklist).
* **[`11-mandatory_tests_and_verification.md`](11-mandatory_tests_and_verification.md)**: منظومة الاختبارات الإلزامية في بيئة الإنتاج وفحص الاتصال.

## 4. الخطة الهندسية والأوامر السريعة
* **[`12-master_refactoring_plan_en.md`](12-master_refactoring_plan_en.md)**: الخطة التنفيذية الكاملة والمخططات باللغة الإنجليزية.
* **[`13-quick_commands_guide.md`](13-quick_commands_guide.md)**: الدليل الشامل لأوامر الرفع (Flashing) على المتحكمات وتشغيل السيرفر والمحاكاة.
