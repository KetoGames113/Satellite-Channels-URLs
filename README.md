# Satellite-Channels-URLs

قائمة IPTV منظمة لروابط البث المجانية **المستضافة على نطاقات الناشرين الرسميين** (262 رابطاً في أول بناء؛ العدد الحالي في `STATS.json`).

## رابط القائمة الموحدة

```
https://raw.githubusercontent.com/KetoGames113/Satellite-Channels-URLs/main/ALL_CHANNELS.m3u
```

## التشغيل

- **VLC على Windows:** من القائمة Media ← Open Network Stream، الصق الرابط ثم Play.
- **VLC على Android:** More ← New stream، الصق الرابط.
- **أي تطبيق IPTV:** اختر إضافة قائمة M3U من رابط (Add playlist / M3U URL)، والصق الرابط.

قد تختلف أسماء القوائم قليلاً بين الإصدارات.

## حدود مهمة

- «رسمي» يعني أن نطاق الرابط يعود للناشر (وفق `config/official_domains.json`). **لم يتم التحقق من إذن كتابي بإعادة التوزيع لأي قناة.** المشروع يضع روابط فقط ولا يستضيف أي بث.
- بعض القنوات محجوبة جغرافياً أو تعمل في أوقات محددة.
- إن كنت صاحب حقوق وتريد إزالة رابط، افتح Issue.

## الملفات

| الملف | المحتوى |
|---|---|
| `ALL_CHANNELS.m3u` / `.txt` | القائمة الموحدة |
| `COUNTRIES.md`, `LANGUAGES.md`, `CATEGORIES.md` | التنظيم (التصنيف تقريبي من اسم القناة) |
| `SOURCES.md` | المصادر والتراخيص |
| `STATS.json` | الإحصائيات |
| `reports/` | حالة المصادر، القنوات المتعذر فحصها، الروابط المستبعدة |

## التحديث

يعمل GitHub Actions يومياً ويمكن تشغيله يدوياً من تبويب Actions. إذا تعطل مصدر، تبقى قنواته السابقة. ولا يُنشر ناتج فارغ أو أقل من 70% من السابق.

محلياً (Python 3.9+ دون مكتبات إضافية):

```
python -m unittest discover -s tests
python scripts/build.py --check
```

لإضافة ناشر رسمي، أضف نطاقه إلى `config/official_domains.json` بعد التأكد من ملكيته.

## إضافة رابط قائمة

افتح [Update playlists](https://github.com/KetoGames113/Satellite-Channels-URLs/actions/workflows/update-playlists.yml) ثم Run workflow، الصق الرابط واضغط الزر الأخضر. تُضاف فقط الروابط التابعة للنطاقات في `config/official_domains.json`.

## رفع ملفات TXT

ارفع الملف من [صفحة الرفع](https://github.com/KetoGames113/Satellite-Channels-URLs/upload/main/uploads) ثم Commit changes. كل سطر فيه رابط أو "اسم | رابط"، أو بصيغة M3U. تُضاف فقط روابط النطاقات المعتمدة. الملف المرفوع نفسه يبقى علنياً في المستودع.
