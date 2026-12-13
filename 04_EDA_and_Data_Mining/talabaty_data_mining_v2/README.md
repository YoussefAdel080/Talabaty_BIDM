# Stage 5 — Data Mining (Person 6)

## المحتويات
- `talabaty_data_mining_v2.ipynb`: النوتبوك الكامل (متشغّل وفيه النتايج).
- `mining_outputs/`: جداول CSV ورسومات PNG للنتايج (الشرائح، مقارنة الموديلات، Lift، أهم العوامل، Ablation، ملخص البزنس).

## التشغيل
1. حطي النوتبوك في نفس الفولدر اللي فيه `orders_eda_features.csv` و`warehouse.db` (فولدر `eda_deliverables` بتاع Person 5).
2. شغّلي كل الخلايا (حوالي 4 دقايق). المكتبات: pandas, numpy, scikit-learn, matplotlib.
3. هيتكتب `mining_outputs/` جنب النوتبوك.

## التقنيات
- **Clustering:** RFM + K-Means (K=4)، تقييم بـ Silhouette وDavies-Bouldin وElbow واختبار ثبات ARI.
- **Classification:** توقع التأخير (>45 دقيقة) والإلغاء، تقسيم زمني (Train/Validation/Test)، تقييم بـ Precision وRecall وF1 وROC-AUC وPR-AUC مع فترات ثقة وLift وAblation.

## تعريفات الـ Brief المستخدمة
GMV = Subtotal للمسلّم فقط | متأخر = أكتر من 45 دقيقة | Peak = خميس/جمعة من 19:00.
