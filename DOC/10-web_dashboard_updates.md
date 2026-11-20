# خطة تعديلات واجهة الداشبورد وتحديثات الويب (Web Dashboard Updates - ServerV3)

هذا المستند يحدد بالتفصيل التعديلات الإلزامية في واجهات الويب (Frontend UI) الخاصة بـ **داشبورد الأسطول (`Fleet Dashboard`)** و **داشبورد الفحص والتشخيص (`Test System Dashboard`)** لتعكس هوية الموديل الجديد `BOTTLE` والتكامل مع الكاميرا كبوابة وحيدة.

---

## 1. التعديلات في داشبورد الأسطول (`ServerV3/app/fleet/static/`)

### أ. في واجهة العرض (`index.html`):
1. **استبدال مؤشر العدادات والمسميات:**
   * تغيير وسم وعداد: `????????? (PLASTIC)` $\rightarrow$ `الزجاجات (BOTTLE)`.
   * تحديث معرفات الدوائر والـ Gauges:
     * `gauge-plastic` $\rightarrow$ `gauge-bottle`
     * `gauge-val-plastic` $\rightarrow$ `gauge-val-bottle`
     * `gauge-count-plastic` $\rightarrow$ `gauge-count-bottle`
2. **شريط نسب الامتلاء (Fill Bars):**
   * تحديث كلاسات الألوان والعناوين من `title="Plastic: ..."` إلى `title="Bottle: ..."`.

### ب. في كود الجافاسكريبت للداشبورد (`fleet.js`):
1. **قراءة بيانات الـ API:**
   * استبدال `b.count_plastic` بـ `b.count_bottle`.
   * استبدال `b.fill_plastic` بـ `b.fill_bottle`.
   * استبدال `b.capacity_plastic` بـ `b.capacity_bottle`.
2. **قاموس الأسماء وسجل الأحداث الحي (Live Event Feed):**
   * تعديل قاموس الفئات:
     ```javascript
     const classNamesAr = {
       can: "علب الألمنيوم (CAN)",
       glass: "زجاج (GLASS)",
       bottle: "زجاجات (BOTTLE)",   // <── محدث بالكامل
       reject: "عنصر مرفوض (REJECT)",
       error: "خطأ تشغيلي (ERROR)"
     };
     ```
   * تحديث رسائل الفرز الحية: `فرز عبوة زجاجات (+1)`.

---

## 2. التعديلات في داشبورد نظام الفحص (`ServerV3/app/test_system/static/`)

### أ. في صفحة الاختبار التفاعلية (`index.html`):
1. **اختبار مواتير الأبواب (Door Servo Widget):**
   * كارت اختبار سيرفو الزجاجات:
     * العنوان: `سيرفو باب الزجاجات (BOTTLE Servo)`.
     * الأزرار: `runServoAction('bottle', 'open')` و `runServoAction('bottle', 'close')`.
2. **مراقبة مفاتيح نهاية المشوار الحية (Limit Switches Widget):**
   * تحديث الصناديق والمؤشرات الضوئية:
     * `sw-box-bottle_open`: `BOTTLE Open (فتح الزجاجات)`
     * `sw-box-bottle_close`: `BOTTLE Close (إغلاق الزجاجات)`
3. **أزرار المحاكاة السريعة:**
   * زر `محاكاة فرز BOTTLE +1`.

### ب. في كود الجافاسكريبت للفحص (`app.js`):
* تحديث مصفوفة مراقبة السويتشات:
  ```javascript
  const switchKeys = [
    "can_open", "can_close",
    "glass_open", "glass_close",
    "bottle_open", "bottle_close" // <── BOTTLE بدلاً من PLASTIC
  ];
  ```

---

## 3. معيار ملفات الواجهة (CSS & JS)
* الحفاظ على ملفات الـ JS منظمة عبر دوال وظيفية واضحة ومستقلة، مع عزل ثوابت الألوان مثل `--color-bottle` لدعم تناسق المظهر الرسومي للداشبورد.
