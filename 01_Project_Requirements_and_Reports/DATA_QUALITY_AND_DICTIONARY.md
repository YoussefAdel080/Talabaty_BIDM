# تقرير جودة البيانات وقاموس البيانات (Data Quality Report & Data Dictionary) — مشروع Talabaty

## 1. تقرير جودة البيانات (Data Quality Report)

### ملخص الفحص قبل التنظيف (Data Profiling Summary)
- **إجمالي الملفات الخام:** 42 ملفاً (36 ملف طلبات شهرية من يناير 2023 إلى ديسمبر 2025 + ملفات `Master Data` و`Complaints` و`GMV Targets` و`Managers` و`KPI_Names` و`Stakeholders`).
- **الطلبات (`ORDERS_2023-01` إلى `ORDERS_2025-12`):** 144,787 صفاً بإجمالي 13 عموداً في كل ملف، بدون صفوف مكررة بالكامل، وبدون مفاتيح يتيمة (`Orphan IDs`) أو قيم سالبة في المبالغ.
- **الشكاوى (`Complaints (CRM Export).xlsx`):** 8,874 صفاً و6 أعمدة، وتحتوي على 40 صفاً فارغاً بالكامل، و43 صفاً مكرراً بالكامل، و5 صفوف فيها قيمة `"Category"` كقيمة نصية داخل عمود الفئة، بالإضافة لاختلاف تنسيقات التواريخ والمبالغ وتكرار تذاكر لنفس الطلب.
- **البيانات الأساسية (`Master Data.xlsx`):** 6 جداول (`Zones` بـ 12 صفاً، `Restaurants` بـ 120 صفاً، `Customers` بـ 24,425 صفاً، `Riders` بـ 180 صفاً، `Promos` بصفين، `Costs` بصف واحد)؛ يحتوي جدول `Customers` على 12,171 قيمة فارغة في `AcquisitionPromo`.
- **ملفات مرجعية إضافية:** `KPI_Names-v7.csv` كان يضع أول مؤشر (`Late Delivery %`) في عنوان العمود، بينما `GMV Targets 2024-2025.xlsx` و`Managers (for RLS).xlsx` و`Talabaty_Stakeholders.csv` خالية من القيم الفارغة والتكرارات.

### المشاكل المكتشفة وقرارات المعالجة
- **تباين أسماء الأعمدة بين سنوات الطلبات:** في ملفات 2023–2024 كانت الأعمدة `DeliveryFee` و`Discount`، بينما في ملفات 2025 أصبحت `Fee` و`PromoDiscount`؛ تم توحيدها إلى `DeliveryFee` و`Discount` مع إضافة عمود `SourceFile` لتتبع المصدر، وإضافة الأعمدة المحسوبة `OrderDate` و`Hour` و`IsPeak` و`IsDelivered` و`IsLate45` و`GMV`.
- **القيم الفارغة المنطقية في الطلبات:** `PromoCode` فارغ في 132,533 صفاً (91.54%) وتم تعويضه بـ `"No Promo"`؛ `CancelReason` فارغ في 140,002 صفاً (96.70%) وتم تعويضه بـ `"Not Applicable"`؛ أما `RiderID` و`DeliveryMinutes` فكلاهما فارغ في 4,785 صفاً (3.30%) المطابقة للطلبات الملغاة (`Cancelled`) وتم إبقاؤهما فارغين لأن الطلب الملغى لا يُسلّم بواسطة طيار.
- **تنظيف جدول الشكاوى:** تم حذف الصفوف الفارغة بالكامل والصفوف المكررة بالكامل وصفوف العناوين الشاذة (`Category`) وحذف الصفوف التي تفتقد `TicketID`، ثم تم توحيد تواريخ `CreatedAt` و`ResolvedAt` بنظام اليوم أولاً (`dayfirst`) وحذف التذاكر المكررة لنفس الطلب (`OrderID`) ليصبح الإجمالي **8,330** سجلاً نظيفاً وفريداً، وتم تحويل `RefundEGP` إلى رقم عشري (`float`) ودمج `Delay` داخل `Late Delivery` لتصبح الفئات **6 فئات قياسية** (`Food Quality`، `Missing Item`، `Wrong Order`، `Cold Food`، `Late Delivery`، `Rider Behavior`)، مع إضافة `ZoneID` و`RestaurantID` و`CreatedDate` و`ResolvedDate`.
- **تنظيف Master Data والملفات المرجعية وإضافة جدول التقويم:** تم تعويض القيم الفارغة في `Customers.AcquisitionPromo` بـ `"No Promo"` وإضافة عمودي `FirstOrder` و`Reordered60d`، وإزالة المسافات الزائدة في النصوص، واسترجاع المؤشر الموجود في عنوان `KPI_Names-v7.csv` إلى صف ضمن عمود `KPI_Name`، وإنشاء جدول `calendar_clean.csv` لتغطية نطاق التواريخ الكامل.

### نتائج التحقق بعد التنظيف (Post-Cleaning Validation)
- **الطلبات النظيفة (`orders_clean.csv`):** 144,787 صفاً و144,787 قيمة فريدة لـ `OrderID`، مع 0 مفاتيح يتيمة (`Orphan IDs`) في `CustomerID` و`RestaurantID` و`ZoneID` و`RiderID`، و0 قيم سالبة في `Subtotal` و`DeliveryFee` و`Discount`.
- **الشكاوى النظيفة (`complaints_clean.csv`):** 8,330 صفاً فريداً و0 حالة تاريخ حل قبل تاريخ الإنشاء، موزعة على 6 فئات موحدة كما يظهر في الجدول التالي:

| الفئة الموحدة (`Category`) | عدد الشكاوى |
| :--- | :---: |
| Food Quality | 2,464 |
| Missing Item | 1,950 |
| Wrong Order | 1,372 |
| Cold Food | 1,135 |
| Late Delivery | 1,108 |
| Rider Behavior | 301 |

---

## 2. قاموس البيانات (Data Dictionary)

### جدول الطلبات (`orders_clean.csv`)
| العمود | النوع بعد التنظيف | يقبل Null؟ | الوصف |
| :--- | :---: | :---: | :--- |
| `OrderID` | string | لا | المعرّف الفريد للطلب (مثال: `TL0000001`) |
| `OrderDateTime` | datetime64 | لا | تاريخ ووقت إنشاء الطلب |
| `CustomerID` | string | لا | معرّف العميل المرتبط بجدول `Customers` |
| `RestaurantID` | string | لا | معرّف المطعم المرتبط بجدول `Restaurants` |
| `ZoneID` | string | لا | معرّف منطقة التوصيل المرتبط بجدول `Zones` |
| `Subtotal` | float64 | لا | قيمة الأصناف قبل الرسوم والخصومات (بالجنيه المصري) |
| `DeliveryFee` | float64 | لا | رسوم التوصيل الموحّدة (كانت باسم `Fee` في ملفات 2025) |
| `PromoCode` | string | لا | كود الخصم المستخدم أو `"No Promo"` عند عدم استخدام كود |
| `Discount` | float64 | لا | قيمة الخصم المطبق (كانت باسم `PromoDiscount` في ملفات 2025) |
| `DeliveryMinutes` | float64 | نعم (`Cancelled`) | مدة التوصيل بالدقائق، وتبقى فارغة للطلبات الملغاة |
| `Status` | string | لا | حالة الطلب (مثل `Delivered` أو `Cancelled`) |
| `CancelReason` | string | لا | سبب الإلغاء أو `"Not Applicable"` عند عدم الإلغاء |
| `RiderID` | string | نعم (`Cancelled`) | معرّف الطيار المرتبط بجدول `Riders`، ويبقى فارغاً للطلبات الملغاة |
| `OrderDate` | date | لا | تاريخ الطلب المستخرج من `OrderDateTime` |
| `Hour` | int64 | لا | ساعة تنفيذ الطلب (0–23) |
| `IsPeak` | bool | لا | مؤشر ساعات الذروة المسائية (17:00–22:59) |
| `IsDelivered` | bool | لا | مؤشر الطلبات المُسلّمة (`Status == "Delivered"`) |
| `IsLate45` | bool | لا | مؤشر التأخر عن 45 دقيقة للطلبات المُسلّمة |
| `GMV` | float64 | لا | إجمالي قيمة البضائع المباعة (`Subtotal + DeliveryFee - Discount`) |
| `SourceFile` | string | لا | اسم ملف CSV الشهري الأصلي لتتبع مصدر البيانات |

### جدول الشكاوى (`complaints_clean.csv` / `.xlsx`)
| العمود | النوع بعد التنظيف | يقبل Null؟ | الوصف |
| :--- | :---: | :---: | :--- |
| `TicketID` | string | لا | المعرّف الفريد لتذكرة الشكوى |
| `OrderID` | string | لا | المعرّف الفريد للطلب المرتبط بالشكوى (بعد إزالة التكرار لكل طلب) |
| `CreatedAt` | datetime64 | لا | تاريخ ووقت فتح الشكوى بعد توحيد الصيغة (اليوم أولاً) |
| `ResolvedAt` | datetime64 | نعم | تاريخ ووقت إغلاق/حل الشكوى بعد توحيد الصيغة (اليوم أولاً) |
| `Category` | string | لا | الفئة الموحدة للشكوى (6 فئات قياسية بعد دمج `Delay` في `Late Delivery`) |
| `RefundEGP` | float64 | لا | قيمة الاسترداد النقدي بالجنيه المصري بعد إزالة النصوص والعملات |
| `ZoneID` | string | لا | معرّف منطقة التوصيل المدمج من جدول الطلبات |
| `RestaurantID` | string | لا | معرّف المطعم المدمج من جدول الطلبات |
| `CreatedDate` | date | لا | تاريخ فتح الشكوى المستخرج من `CreatedAt` |
| `ResolvedDate` | date | نعم | تاريخ حل الشكوى المستخرج من `ResolvedAt` |

### جداول البيانات الأساسية والمرجعية والتقويم (`Master Data` وملفات الدعم والتقويم)
| الجدول / الملف | الأعمدة الأساسية | ملاحظات التسليم للـ Warehouse |
| :--- | :--- | :--- |
| `Zones` (`master_zones_clean.csv`) | `ZoneID`، `ZoneName`، `City` | 12 منطقة بدون تكرار أو قيم فارغة؛ مرشح ليكون Dimension للمناطق والمدن |
| `Restaurants` (`master_restaurants_clean.csv`) | `RestaurantID`، `RestaurantName`، `ZoneID`، `Type`، `Cuisine`، `CommissionPct`، `JoinDate` | 120 مطعماً مع نسبة العمولة وتاريخ الانضمام؛ يرتبط بـ `ZoneID` |
| `Customers` (`master_customers_clean.csv`) | `CustomerID`، `SignupDate`، `City`، `ZoneID`، `AcquisitionPromo`، `FirstOrder`، `Reordered60d` | 24,425 عميلاً؛ تم تعويض القيم الفارغة في `AcquisitionPromo` بـ `"No Promo"` وإضافة أول طلب ومؤشر إعادة الطلب خلال 60 يوماً |
| `Riders` (`master_riders_clean.csv`) | `RiderID`، `City`، `JoinDate` | 180 طياراً بدون تكرار أو قيم فارغة |
| `Promos` (`master_promos_clean.csv`) | `PromoCode`، `Offer`، `Period`، `Funded by` | عروض الترويج الأساسية (`WELCOME20` و `FREEDEL25`) |
| `Costs` (`master_costs_clean.csv`) | `Item`، `Value`، `Unit` | تكلفة الطيار لكل طلب مُسلّم (`30` EGP) |
| `Calendar` (`calendar_clean.csv`) | `Date`، `Year`، `Quarter`، `MonthNo`، `Month`، `YearMonth`، `DayName`، `DayOfWeekNo` | جدول تقويم يومي (1,096 يوماً) يغطي نطاق التواريخ الكامل |
| `GMV Targets` (`gmv_targets_clean`) | `Year`، `City`، `Jan`–`Dec` | مستهدفات GMV لعامي 2024 و2025 حسب المدينة والشهر |
| `Managers` (`managers_clean`) | `ManagerEmail`، `ManagerName`، `Scope`، `ScopeValue` | بيانات المديرين ونطاق صلاحيات العرض (RLS) |
| `KPI_Names` (`kpi_names_clean.csv`) | `KPI_Name` | قائمة مؤشرات الأداء المستهدفة بعد استرجاع المؤشر الموجود في العنوان |
| `Stakeholders` (`stakeholders_clean.csv`) | `Name`، `Role`، `Email`، `Data Scope` | أصحاب المصلحة وأدوارهم ونطاق بياناتهم |