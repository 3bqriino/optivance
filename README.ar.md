<div dir="rtl">

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/github/logo-wordmark-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="assets/github/logo-wordmark.svg" />
    <img src="assets/github/logo-wordmark.svg" alt="OPTIVANCE — نظام مفتوح المصدر لذكاء الـ SEO والـ GEO والـ AEO والنمو العضوي" width="460" />
  </picture>
</p>

<p align="center">
  <strong>نظام مفتوح المصدر لذكاء الـ SEO والـ GEO والـ AEO والنمو العضوي للـ AI Agents.</strong>
</p>

<p align="center">
  <a href="README.md">English</a> | <strong>العربية</strong>
</p>

> **حالة الإصدار:** **`v1.0.0-rc.2` (مرشح الإصدار الثاني)**  
> **الرخصة:** MIT (تطوير Clean-Room أصلي بالكامل) | **بيئة التشغيل:** Python 3.11+ | **المكتبات الخارجية الإجبارية:** `0` (`dependencies = []`)

---

## ما هو OPTIVANCE؟

**OPTIVANCE** هو **Agent Skill** مفتوح المصدر وأداة سطر أوامر (**Python CLI**) معيارية تركز على الأمان والدقة العلمية، ومصممة لـ **Technical SEO** واستراتيجية البحث والمحتوى وتحسين الظهور في محركات الإجابة بالذكاء الاصطناعي (**GEO / AEO**) و**النمو العضوي (Organic Growth)** والقياس والمراقبة.

المشروع مبني على معيار [Agent Skills Specification](https://agentskills.io/specification) المفتوح لتمكين المطورين والـ AI Agents من تشغيل تحليلات موثوقة وقائمة على الأدلة بدون اشتراكات APIs مدفوعة وبدون مكتبات خارجية إجبارية في المستوى الأساسي (Tier 1).

---

## المشكلة التي يعالجها المشروع

معظم أدوات أتمتة الـ SEO الحالية تعاني من واحدة أو أكثر من هذه المشاكل:
- **الاعتماد على APIs مدفوعة:** أبسط عمليات الفحص التقني تتوقف بدون اشتراكات تجارية مكلفة.
- **تأليف الأرقام (Hallucinated Metrics):** كثير من الأدوات المدعومة بالذكاء الاصطناعي تخترع أرقام Search Volume أو Traffic أو Rankings أو AI Citations عند غياب مصدر بيانات حقيقي.
- **مخاطر أمنية في الاتصال بالشبكة:** جلب روابط خارجية بدون حماية يعرض النظام لهجمات SSRF و DNS Rebinding وتحميل ردود غير محدودة الحجم وهجمات Prompt Injection.
- **الاحتكار لمنصة واحدة:** تعليمات وأدوات مرتبطة بمزود ذكاء اصطناعي واحد فقط.

يعالج **OPTIVANCE** هذه التحديات عبر **انضباط معرفي صارم (Epistemic Discipline)** يفصل بين الحقائق المرصودة وبيانات المزودين والتقديرات والاستنتاجات، وبنية أمنية متكاملة بـ **Socket-level DNS Pinning** وبوابة تدقيق **`AuditGate`**، مع تشغيل كامل على مكتبة Python القياسية فقط.

---

## القدرات الأساسية

- **التحليل التقني والاستكشاف (Technical SEO & Discovery):** محلل `robots.txt` متوافق مع معيار **RFC 9309**، محلل خرائط مواقع XML و Gzip محمي ضد هجمات XXE، زاحف BFS محدود ومضبوط، متتبع تحويلات (Redirect Tracer)، تحليل شبكة الروابط الداخلية (Link Graph)، فحص الـ Indexability والـ Canonical والـ On-Page والـ Structured Data (JSON-LD / Microdata) والـ Hreflang وأدلة الأداء المحلية.
- **البحث والمحتوى والظهور في الذكاء الاصطناعي (Search, Content & GEO/AEO):** توحيد وتحليل الكلمات المفتاحية بالعربية والإنجليزية وتصنيف نية البحث (Search Intent)، استيراد بيانات SERP المصرح بها، تحليل فجوات المنافسين للمحتوى العام فقط، عنقدة المواضيع (Topic Clustering)، تدقيق المحتوى وإنشاء ملخصات تحريرية (Content Briefs)، ضوابط المحتوى البرمجي ومتعدد اللغات (مع الحفاظ على اللهجات العربية مثل المصرية بدون تحويل قسري)، وجاهزية الـ GEO/AEO وسياسات زواحف الذكاء الاصطناعي (`GPTBot`, `ClaudeBot`, `PerplexityBot`, `OAI-SearchBot`).
- **ذكاء النمو العضوي (Organic Growth Intelligence):** تأهيل فرص الروابط الأخلاقية (ورفض الروابط المدفوعة وشبكات PBN ومزارع الروابط والـ Spam)، زوايا Digital PR مدعومة بأدلة، إعادة توظيف المحتوى إلى 8 صيغ مختلفة مع الحفاظ على اللهجة والسياق، تقييم تجربة البحث والتحويل (**SXO / CRO**)، وإدارة تجارب النمو بـ 9 حالات مع مستودع تعلّم محمول بصيغة JSON (`LearningRepository`).
- **القياس والمراقبة والتقارير (Measurement, Monitoring & Reporting):** طبقة موحدة للمزودين (`ProviderAdapter` + `FallbackLadder` من 5 مستويات + `QuotaTracker`)، محولات اختيارية لـ Google Search Console و PSI/CrUX و GA4 و Bing Webmaster و IndexNow (محمي ببوابة موافقة)، مستورد CSV بدون `pandas` لـ 6 أنواع بيانات مع حماية ضد حقن معادلات الجداول، لقطات مراقبة محمية ببصمة **SHA-256** لكشف التغييرات والتراجعات (**Drift Detection**)، وتقارير Markdown و JSON و HTML مستقلة محمية ضد XSS.
- **الاختبارات المعيارية والتوافق عبر الوكلاء (Benchmarks & Cross-Agent):** 16 بيئة اختبار محلية مصطنعة (`F01`–`F16`) بمطابقة صارمة 1-إلى-1 وتحقق فعلي عبر `AuditGate`، وتقييم دقة توجيه الأوامر على 45 حالة محجوبة (Held-Out)، ومحولات خفيفة (`universal`, `claude`, `codex`, `antigravity`).

---

## المعمارية ذات المحركات الخمسة

![OPTIVANCE Five-Engine Architecture](assets/github/architecture-overview.svg)

| المحرك | النطاق | المسارات الرئيسية |
|---|---|---|
| **01. نواة الأمان والتنفيذ** | التحقق من الروابط، حماية SSRF و DNS Pinning، الميزانيات، التخزين المؤقت، إخفاء الأسرار، عزل Prompt Injection، بوابة `AuditGate` | `scripts/core/` |
| **02. الاستكشاف والـ Technical SEO** | محلل RFC 9309 `robots.txt`، خرائط المواقع الآمنة، الزاحف المحدود، شبكة الروابط، الفهرسة، On-Page، البيانات المنظمة، Hreflang، CWV | `scripts/discovery/`, `scripts/crawler/`, `scripts/audits/`, `scripts/performance/` |
| **03. البحث والمحتوى والـ GEO/AEO** | الكلمات المفتاحية ونية البحث، SERP والمنافسين، عنقدة المواضيع، تدقيق المحتوى والـ Briefs، الضوابط متعددة اللغات، جاهزية الذكاء الاصطناعي | `scripts/search/`, `scripts/content/`, `scripts/ai_visibility/` |
| **04. ذكاء النمو العضوي** | فرص الروابط الأخلاقية والـ Digital PR، إعادة توظيف وتوزيع المحتوى، SXO/CRO، تجارب النمو ومستودع التعلّم | `scripts/growth/` |
| **05. القياس والتكامل والتقييم** | محولات المزودين الاختيارية، مستورد CSV، لقطات المراقبة وكشف الـ Drift، التقارير الآمنة، محولات الوكلاء، اختبارات `F01`–`F16` | `integrations/`, `scripts/monitoring/`, `scripts/reporting/`, `adapters/`, `evals/` |

راجع [docs/architecture.md](docs/architecture.md) للتفاصيل الكاملة ومخططات تدفق البيانات وعقود الـ JSON Schema الخمسة.

---

## التثبيت والتشغيل السريع

</div>

```bash
# 1. التأكد من وجود Python 3.11 أو أحدث
python --version

# 2. استنساخ المستودع والتشغيل المباشر بدون أي مكتبات خارجية (Tier 1)
git clone https://github.com/3bqriino/optivance.git optivance
cd optivance
python -m optivance audit https://example.com --dry-run

# 3. تشغيل حزمة الاختبارات الكاملة (تعمل بالمكتبة القياسية فقط)
python -W error -m unittest discover -s tests -p "test_*.py"

# 4. اختياري (Tier 2): تثبيت إضافات التحقق الكامل من JSON Schema Draft 2020-12
pip install -e ".[dev]"
```

<div dir="rtl">

راجع [docs/installation.md](docs/installation.md) و [docs/quickstart.md](docs/quickstart.md) لتفاصيل التشغيل على Windows و macOS و Linux.

---

## استخدام سطر الأوامر (CLI)

![OPTIVANCE Tier 1 CLI Overview](assets/github/cli-overview.png)

كل الأوامر تعمل في وضع **Discovery (للقراءة فقط)** بشكل افتراضي:

</div>

```bash
# التحقق من الإصدار وفحص Technical SEO (تشغيل تجريبي أو زحف محدود)
python -m optivance --version
python -m optivance audit https://example.com --dry-run
python -m optivance audit https://example.com --max-pages 50 --format markdown

# الفحص المحلي الآمن (يسمح فقط بالعنوان والمنفذ المحددين للبذرة الأولى بدون فتح الشبكة الداخلية)
python -m optivance audit http://127.0.0.1:8080/ --allow-local-targets --format json

# تدقيق المحتوى (إحصاء كلمات الصفحة الكاملة) وتحليل GEO/AEO وتقرير الفرص الموحد
python -m optivance content audit https://example.com --max-pages 20
python -m optivance geo analyze https://example.com --max-pages 20
python -m optivance opportunities report https://example.com --max-pages 20

# تحليل وعنقدة الكلمات المفتاحية من CSV أو JSON
python -m optivance keywords analyze keywords.csv --format markdown
python -m optivance topics cluster --input keywords.csv

# إنشاء Content Brief وفحص جاهزية GEO/AEO
python -m optivance content brief --topic "technical seo architecture"
python -m optivance geo analyze https://example.com --max-pages 20

# النمو العضوي (Digital PR وتجارب النمو)
python -m optivance growth pr --topic "core web vitals study" --brand "Acme"
python -m optivance growth experiment --objective "تحسين وضوح زر الدعوة للإجراء" --hypothesis "توضيح النص يرفع التسجيل" --kpi "signup_rate"

# المزودون، استيراد CSV، المراقبة، التقارير، الاختبارات المعيارية والتوافق
python -m optivance providers status
python -m optivance import csv export.csv --dataset search_performance
python -m optivance monitor snapshot --site https://example.com --id snap-1 --input audit.json --output snap1.json
python -m optivance monitor compare snap1.json snap2.json
python -m optivance report render audit.json --format html --output report.html
python -m optivance benchmark run
python -m optivance eval routing
python -m optivance compat validate
```

<div dir="rtl">

---

## التكاملات الاختيارية مع المزودين

![Optional Provider Status — Offline & Disabled by Default](assets/github/provider-status.png)

جميع محولات المزودين الاختيارية (`integrations/`) **معطّلة افتراضياً** (`enabled=False`) ولا تجري أي اتصالات صامتة بالشبكة، وتم اختبارها محلياً عبر محاكاة حتمية (Deterministic Mocks)، وتتطلب بيانات اعتمادك الخاصة عند التشغيل الحي:
- **Google Search Console** (Search Analytics + URL Inspection بصلاحيات قراءة فقط `webmasters.readonly`).
- **PageSpeed Insights & CrUX** (فصل صارم بين بيانات الميدان `field` وبيانات المعمل `lab`).
- **Google Analytics 4** (قراءة فقط `analytics.readonly` مع اشتراط تعريف أحداث التحويل صراحةً).
- **Bing Webmaster Tools & IndexNow** (إرسال IndexNow مقفول بوضع `Controlled Execution` وموافقة بشرية `approved_by`).
- **مستورد CSV القياسي** (6 أنواع بيانات، رفض الأعمدة المجهولة، وحماية ضد حقن معادلات الجداول).

---

## منهجية الاختبارات المعيارية (Benchmarks)

![Synthetic Local Ground-Truth Benchmarks F01-F16](assets/github/benchmark-results.png)

*ملاحظة: النتائج المعروضة مأخوذة من تشغيل حقيقي على 16 بيئة اختبار محلية **مصطنعة** (`F01`–`F16`) بدون الاتصال بأي مواقع خارجية.*

### مثال تقرير مولّد فعلياً (بيئة الاختبار المحلية F10)

![Generated Audit Report Example — Synthetic Fixture F10](assets/github/report-example.png)

- **البيئات الناجحة:** `16/16` (`34` TP + `2` نتائج مساعدة موثقة + `0` FP + `0` FN ← دقة **100%** واسترجاع **100%**).
- **إنذارات كاذبة حرجة/عالية في بيئة الأساس F01:** `0`.
- **اكتمال الأدلة:** `100%` (`36/36`) | **التحقق عبر `AuditGate`:** `100%` (`31/31`؛ و3 بيئات `not_applicable`).
- **دقة توجيه الأوامر (Held-Out):** `97.78%` (`44/45`) | **الاختبارات الآلية (CI):** نجحت بالكامل على **Python 3.11 و 3.12 و 3.13** + **Draft 2020-12**.

---

## نموذج الأمان وأوضاع التشغيل الأربعة

يفرض OPTIVANCE أربعة أوضاع تشغيل واضحة: `Discovery` (للقراءة فقط افتراضياً)، `Strategy` (للتخطيط والملخصات بدون تعديلات خارجية)، `Controlled Execution` (لأي إجراء كتابي بموافقة بشرية صريحة `approved_by`)، و `Continuous Monitoring` (للمراقبة وكشف الـ Drift).

- **حماية SSRF و DNS Pinning على مستوى الـ Socket** لمنع الوصول للشبكات الداخلية وبيانات السحابة (Cloud Metadata) وعزل متغيرات الـ Proxy.
- **عزل Prompt Injection** باعتبار أي محتوى خارجي بيانات غير موثوقة وليست تعليمات.
- **إخفاء الأسرار وحماية التقارير:** إزالة التوكنز ورؤوس `Authorization` من السجلات والتقارير، وتقارير HTML مستقلة بسياسة `Content-Security-Policy: default-src 'none'` بدون أي ملفات خارجية.

راجع [SECURITY.md](SECURITY.md) و [docs/security.md](docs/security.md).

---

## القيود الموثقة بشفافية

نوثّق جميع قيود الإصدار الحالي بوضوح في [docs/limitations.md](docs/limitations.md):
- محولات Google و Bing الاختيارية تم اختبارها محلياً عبر Mocks وتتطلب بيانات اعتمادك للتشغيل الحي.
- محولات الوكلاء (`universal`, `claude`, `codex`, `antigravity`) اجتازت التحقق المحلي للعقود (`local_contract_verification`) ولم تُختبر بعد داخل البيئات التجارية الحية لكل وكيل.
- استدعاء `socket.getaddrinfo()` في مكتبة Python القياسية هو استدعاء نظام متزامن لا يمكن قطعه في منتصف التنفيذ.
- تشغيل المتصفح الخارجي عبر Playwright معطّل افتراضياً بقرار أمني حتى يتوفر عزل كامل للـ DNS داخل Chromium.

---

## المساهمة والرخصة

- **المساهمة:** راجع [CONTRIBUTING.md](CONTRIBUTING.md) و [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
- **الرخصة:** رخصة **MIT** ([LICENSE](LICENSE)، [SOURCES.md](SOURCES.md)، [THIRD_PARTY_NOTICES](THIRD_PARTY_NOTICES)).

---

## الشكر والتقدير (Acknowledgments & Credits)

مشروع **OPTIVANCE** من فكرة وتصميم وإدارة [@3bqriino](https://github.com/3bqriino).  
تم تطوير الكود ومراجعة الأمان والتوثيق والاختبارات بالتعاون مع مساعدَي الهندسة بالذكاء الاصطناعي **[Google Antigravity](https://github.com/google-antigravity)** و **Claude**.

</div>
