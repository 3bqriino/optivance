<div dir="rtl">

<p align="center">
  <a href="https://optivance.3bqriino.com/ar">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="assets/github/logo-wordmark-dark.svg" />
      <source media="(prefers-color-scheme: light)" srcset="assets/github/logo-wordmark.svg" />
      <img src="assets/github/logo-wordmark.svg" alt="OPTIVANCE — نظام مفتوح المصدر لذكاء الـ SEO والـ GEO والـ AEO والنمو العضوي" width="460" />
    </picture>
  </a>
</p>

<p align="center">
  <strong>نظام مفتوح المصدر لذكاء الـ SEO والـ GEO والـ AEO والنمو العضوي للـ AI Agents.</strong>
</p>

<p align="center">
  <a href="https://optivance.3bqriino.com/ar"><img src="https://img.shields.io/badge/Website-optivance.3bqriino.com-409A5D?style=for-the-badge&labelColor=111110" alt="الموقع الرسمي" /></a>
  <a href="https://github.com/3bqriino/optivance/releases"><img src="https://img.shields.io/badge/Version-v1.5.0--beta.1-FBC43A?style=for-the-badge&labelColor=111110" alt="الإصدار v1.5.0-beta.1 (بيتا)" /></a>
  <a href="https://github.com/3bqriino/optivance/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/3bqriino/optivance/ci.yml?branch=main&style=for-the-badge&label=CI&labelColor=111110&color=409A5D" alt="حالة الاختبارات الآلية" /></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11%2B-111110?style=flat-square&logo=python&logoColor=FBC43A" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/Mandatory_Dependencies-0-409A5D?style=flat-square" alt="بدون مكتبات إجبارية" />
  <img src="https://img.shields.io/badge/Tests-161_Passing-409A5D?style=flat-square" alt="161 اختبار ناجح" />
  <img src="https://img.shields.io/badge/Benchmarks-16%2F16_F01--F16-D8C9EF?style=flat-square&labelColor=111110" alt="16/16 اختبار معياري" />
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-F5EFDF?style=flat-square&labelColor=111110" alt="رخصة MIT" /></a>
</p>

<p align="center">
  <a href="README.md">English</a> &nbsp;•&nbsp;
  <strong>العربية</strong> &nbsp;•&nbsp;
  <a href="https://optivance.3bqriino.com/ar">الموقع والتوثيق العربي</a> &nbsp;•&nbsp;
  <a href="https://optivance.3bqriino.com">الموقع الإنجليزي</a> &nbsp;•&nbsp;
  <a href="#التثبيت-والتشغيل-السريع">التشغيل السريع</a> &nbsp;•&nbsp;
  <a href="#المعمارية-ذات-المحركات-الخمسة">المعمارية</a> &nbsp;•&nbsp;
  <a href="#منهجية-الاختبارات-المعيارية-benchmarks">الاختبارات المعيارية</a> &nbsp;•&nbsp;
  <a href="#نموذج-الأمان-وأوضاع-التشغيل-الأربعة">الأمان</a>
</p>

---

## نظرة سريعة (`v1.5.0-beta.1` — بيتا)

| البُعد | الحالة الموثّقة |
|---|---|
| **الموقع الرسمي والتوثيق** | [optivance.3bqriino.com/ar](https://optivance.3bqriino.com/ar) (ثنائي اللغة عربي / إنجليزي) |
| **بيئة التشغيل والاعتماديات** | مكتبة Python 3.11+ القياسية فقط — **`0` مكتبات خارجية إجبارية** (`dependencies = []`) |
| **المعمارية** | **5 محركات** • **26 وحدة** • **3 مستويات تشغيل** • **5 عقود Draft 2020-12** • **4 أوضاع أمان** |
| **حزم الاختبار والأمان** | **`253/253`** اختبار صارم (`-W error`) • **`154`** اختبار بدون `pip` • **`59/59`** اختبار أمان |
| **الاختبارات المعيارية المحلية** | **`16/16`** بيئة مصطنعة (`F01`–`F16`) • دقة واسترجاع **`100%`** • **`41/41`** تحقق عبر `AuditGate` |
| **دقة التوجيه وحجم المهارة** | **`97.78%`** (`44/45`) دقة توجيه محجوبة • `SKILL.md` بحجم **`890` توكن** (`< 3,500`) |

---

> [!NOTE]
> **أوبتيفانس لا يزال في مرحلة البيتا (`v1.5.0-beta.1`).** كل الميزات التالية مُنفّذة ومُختبرة محلياً، لكن الأوامر وصيغ التقارير قد تتغير قبل الإصدار المستقر. لو لاحظت أي مشكلة [افتح Issue](https://github.com/3bqriino/optivance/issues).

## الجديد في `v1.5.0-beta.1` (بيتا): شغل الوكالات، والتغييرات والنقل

دفعتين في إصدار واحد (v1.4 وv1.5). وكل حاجة بتتحفظ في ملفات على جهازك.

**شغل الوكالات (v1.4)**

| الميزة | الأمر | بتعمل إيه |
|---|---|---|
| **اقتراح الإصلاحات** | `fixes suggest` / `apply` / `revert` | السبب، وقبل وبعد، وكود جاهز للعناوين والأوصاف والـ canonical والروابط اللي بتعدي على تحويل والـ Schema وغيرها. الأداة مش بتعدّل موقعك أبداً. `apply` بيعدّل فولدر ملفات HTML على جهازك بس، والاقتراحات اللي إنت تسميها بس، بسجل ونسخة احتياطية ورجوع. |
| **المهام** | `tasks sync` / `list` / `update` / `export` | كل مشكلة بتبقى مهمة بأولوية ومسؤول وميعاد وحالة وملاحظات، وتصدير CSV. ولو المشكلة رجعت، المهمة بتتفتح تاني. |
| **مقارنة المشاريع** | `projects compare` | كل العملاء جنب بعض وتطور كل واحد على مدار الشهور، من التقارير اللي عندك. |
| **قاعدة المعرفة** | `kb add` / `list` / `search` | القرارات والتوصيات والتقارير والمهام والتجارب اللي خلصت لكل عميل، وبتدور فيها بالعربي والإنجليزي. |
| **تقارير باسمك** | `clients run` | ألوانك وبيانات التواصل وشعارك، ومن غير أي ذكر لـ Optivance إلا لو إنت فعّلته، ومعاها خطة عمل اختيارية. |

**التغييرات والنقل (v1.5)**

| الميزة | الأمر | بتعمل إيه |
|---|---|---|
| **مساعد نقل المواقع** | `migrate snapshot` / `map` / `check` / `rules` / `compare` | بيحفظ الموقع القديم، ويقترح خريطة تحويل، ويلاقي الحلقات والسلاسل والصفحات الناقصة، ويكتب القواعد لـ Cloudflare أو Netlify أو Nginx أو Apache، ويجرب كل رابط قديم بعد النقل، ويقارن الصفحات القديمة بالجديدة. |
| **تغييرات المنافسين** | `competitors watch` | الصفحات الجديدة والمحذوفة، والعناوين والأقسام والنصوص اللي اتغيرت من آخر زيارة. صفحات عامة بس. |
| **أثر التغييرات** | `changes timeline` / `log` | خط زمني لكل تغيير في موقعك وأنهي يستاهل تبص عليه. 🔑 **عشان تعرف الزيارات حصل فيها إيه، لازم تدخل حسابك إنت في Search Console** وتدّي ملف التصدير بـ `--gsc-csv`. |
| **تجارب السيو** | `experiments add` / `finish` | الفرضية والصفحات والتغيير والمدة، وبعدها مقارنة قبل وبعد جنب باقي الموقع. دي ملاحظة مش إثبات. 🔑 محتاجة ملف Search Console بتاعك. |
| **صفحات الجافاسكريبت** | `js scan` / `compare` | بتلاقي الصفحات اللي بتبان فاضية من غير جافاسكريبت، وبتقارن الـ HTML الخام بالنسخة اللي تحفظها من متصفحك. |

## الجديد في `v1.3.0-beta.1` (بيتا): الهيكل والروابط

أمر واحد بيشغّل الست فحوصات: `optivance structure audit https://your-site.com`. وهي كمان جزء من `audit` وتقارير العملاء والواجهة بشكلها الجديد.

| الميزة | بتعمل إيه |
|---|---|
| **اقتراح روابط داخلية** | صفحات بتتكلم في نفس الموضوع ومفيش بينها رابط، ونص رابط مقترح من عنوان الصفحة، والصفحات اللي بيوصلها رابط واحد أو مفيش، والروابط اللي نصها عام زي «اقرأ المزيد». كلام القوائم والشريط الجانبي مش بيتحسب، والاقتراح بيكون بين صفحات نفس اللغة بس. |
| **مولّد الـ Schema** | النوع المناسب لكل صفحة (Organization وWebSite وBlogPosting وProduct وBreadcrumbList وFAQPage وصفحات من نحن/تواصل)، وJSON-LD جاهز للنسخ من بيانات الصفحة نفسها، ومتراجع على الخصائص المطلوبة. أي حاجة ناقصة بتظهر `FILL_IN` واضحة، ومفيش حاجة متألفة. و`--schema-dir` بيكتب ملف لكل جزء. |
| **السلطة الموضوعية** | خريطة الموضوعات اللي صفحاتك بتغطيها، وصفحة المحور لكل موضوع، والصفحات مربوطة ببعض قد إيه، والصفحات اللي برا، والمواضيع الفرعية اللي ملهاش صفحة. |
| **ميزانية الزحف** | نسبة الروابط اللي هي تحويلات أو أخطاء أو noindex أو فلاتر أو نسخ متطابقة، والروابط الداخلية اللي بتروح لتحويل، واستيراد سجل السيرفر اختياري (`--log`) بعدد زيارات كل بوت (حسب الـ user-agent). |
| **دليل الثقة E-E-A-T** | صفحات من نحن والتواصل والخصوصية وسياسة التحرير، واسم الكاتب وصفحته، والتواريخ، والمصادر الخارجية. دليل بس: مفيش درجة للخبرة ومش بنراجع صحة المعلومات. |
| **جودة المحتوى** | صفحات شبه متطابقة (من غير كلام القوائم)، وعناوين على شكل سؤال من غير إجابة مباشرة، والعناوين اللي بتنط مستوى، والمقالات القصيرة اللي مفيهاش أي حاجة تانية. |
| **شكل جديد للواجهة** | تصميم داكن بهوية Optivance، ودايرة لمؤشر الصحة، وشريط للخطورة، وبحث في المشاكل، وتبويبات للمتاجر والمحتوى والهيكل والروابط والذكاء الاصطناعي، فيها اقتراحات الروابط وخريطة الموضوعات والـ Schema الجاهزة للنسخ. |

## الجديد في `v1.2.0-beta.1` (بيتا): المتاجر والمحتوى

أمر واحد بيشغّل الست فحوصات: `optivance store audit https://your-site.com`. وهي كمان جزء من `audit` والواجهة وتقارير العملاء.

| الميزة | بتفحص إيه |
|---|---|
| **سيو المتاجر الإلكترونية** | صفحات المنتجات والتصنيفات، وبيانات Product (السعر، والعملة، والتوفر، والتقييم)، ونفس المنتج على أكتر من رابط، والمنتجات اللي خلصت أو اتوقفت، وcanonical المنتجات، والأوصاف الناقصة أو المنسوخة. المواقع اللي مفيهاش منتجات مش بيتطلع لها حاجة. |
| **فلاتر المتاجر** | روابط فيها أكتر من فلتر ومفتوحة للفهرسة، وصفحات الترتيب والفلاتر اللي بتكرر التصنيف، ونفس الفلاتر بترتيب مختلف، وأرقام الجلسات وبارامترات التتبع في الروابط الداخلية، وفخاخ الزحف. |
| **تقسيم الصفحات** | صفحات 2 وبعدها اللي الـ canonical بتاعها بيروح لصفحة 1، وصفحات مفيهاش رابط `<a href>` للصفحة اللي بعدها، وصفحات مفيش رابط بيوصلها، وروابط `#page=2`. |
| **الصفحات المتنافسة على نفس الكلمة** | بتجمّع الصفحات اللي بتستهدف نفس الموضوع، وتختار الصفحة اللي تفضل، وتقترح تحويل أو دمج أو تغيير الكلمة المستهدفة. 🔑 **عشان التأكيد، لازم تدخل حسابك إنت في Search Console** وتدّي ملف التصدير بـ `--gsc-csv`؛ من غيره المجموعة بتفضل «مرشحة» بس. |
| **حداثة المحتوى** | عمر المقالة من التواريخ اللي الموقع نفسه كاتبها (من غير تخمين)، والسنين القديمة في العناوين، والجمل اللي فيها سنين أو أرقام محتاجة مراجعة، وقائمة تحديث بأولوية واضحة الحساب. |
| **سيو الصور** | نص بديل عبارة عن اسم ملف أو كلمة عامة، وصور أكبر من 300 كيلوبايت (عينة محدودة)، وصيغ BMP/TIFF، وأول صورة عليها تحميل كسول، وصفحات كتير الصور من غير تحميل كسول. |

## الجديد في `v1.1.0-beta.1` (بيتا)

| الميزة | الأمر | ماذا تفعل |
|---|---|---|
| **تحليل SEO العربي** | `keywords arabic` | توحيد الهمزات والتاء المربوطة والألف المقصورة، الربط بين الكتابة العربية والإنجليزية (سيو = SEO)، تمييز المصري والخليجي والشامي والفصحى، تصنيف نية الباحث (معلومة / منتج / خدمة)، وتجميع العبارات المختلفة ذات المعنى الواحد ("شركة تصميم موقع" = "حد يعمل موقع إلكتروني"). |
| **تحليل المنافسين بعمق** | `competitors deep` | الموضوعات وأنواع الصفحات (الأسعار، الأسئلة الشائعة، الخدمات، المقارنات…) وبنية المحتوى وأقوى صفحات الروابط الداخلية الموجودة عند المنافس وغير موجودة عندك، مع فرص محتوى مدعومة بروابط الدليل. فجوات الترتيب تظهر **فقط** من ملف `--rankings` يذكر مصدر كل صف. |
| **جاهزية محركات الإجابة بالذكاء الاصطناعي** | `geo discoverability` | هل يستطيع ChatGPT وGemini وClaude وPerplexity وCopilot الوصول للصفحة والاستشهاد بها؟ قواعد robots لكل محرك، حظر المقتطفات، المحتوى في HTML الخام، الإجابات المباشرة تحت عناوين بصيغة سؤال، المصادر، التواريخ، الكاتب، البيانات المنظمة، صفحات الأسئلة الشائعة، و`llms.txt`. |
| **AI Tracker** | `geo tracker` و`geo visibility` | يسجّل اختبارات موثّقة (لقطة شاشة أو رابط مشاركة أو استجابة API محفوظة) لمعرفة هل إجابات الذكاء الاصطناعي تستشهد بموقعك فعلاً، ويحسب نسب الاستشهاد لكل منصة وسؤال مقارنة بالفترة السابقة. الجاهزية والظهور الفعلي يُعرضان دائماً بشكل منفصل. |
| **متابعة التغييرات** | `monitor watch` | فحص دوري ينبّهك لو صفحة مهمة اختفت أو أصبحت noindex، أو تغيّر عنوان SEO أو H1 أو canonical، أو ظهرت روابط مكسورة جديدة، أو قلّ عدد الصفحات القابلة للفهرسة. |
| **تقارير العملاء لعدة مواقع** | `clients run` | يفحص 10–20 موقع عميل أو أكثر واحداً تلو الآخر، ويقارن كل موقع بالشهر السابق، ويصدر تقارير HTML وPDF باسم وشعار وكالتك، مع نظرة عامة على كل العملاء. |
| **واجهة رسومية محلية** | `gui` | ضع رابط الموقع، ابدأ الفحص، رتّب المشاكل حسب الأولوية، اضغط على أي مشكلة لتعرف سببها وطريقة إصلاحها، ونزّل التقرير HTML أو PDF أو JSON. |

---

## الجاي (خارطة الطريق)

كل اللي جاي **مجاني**. الخطة كاملة: [docs/roadmap/ROADMAP.ar.md](docs/roadmap/ROADMAP.ar.md) · [English](docs/roadmap/ROADMAP.md).

| الدفعة | التركيز | أهم الميزات |
|---|---|---|
| `v1.2` ✅ | المتاجر والمحتوى (**اتعملت في `v1.2.0-beta.1`**) | سيو المتاجر الإلكترونية، والفلاتر، وتقسيم الصفحات، والصفحات المتنافسة على نفس الكلمة، وحداثة المحتوى، وسيو الصور |
| `v1.3` ✅ | الهيكل والروابط (**اتعملت في `v1.3.0-beta.1`**) | اقتراح الروابط الداخلية، ومولّد الـ Schema، والسلطة الموضوعية، وميزانية الزحف، والخبرة والثقة E-E-A-T، وجودة المحتوى |
| `v1.4` ✅ | شغل الوكالات (**اتعملت في `v1.5.0-beta.1`**) | مدير المهام، ومقارنة المشاريع، وتقارير كاملة باسمك، واقتراح الإصلاحات، وقاعدة معرفة لكل عميل |
| `v1.5` ✅ | التغييرات والنقل (**اتعملت في `v1.5.0-beta.1`**) | مساعد نقل المواقع، ومراقبة تغييرات المنافسين، وأثر التغييرات، وتتبع تجارب السيو |
| `v1.6` | الحسابات المتوصلة 🔑 | تراجع أداء المحتوى، والتوقعات، والروابط الخلفية لموقعك، والسيو المحلي، والمستشار الذكي، واختبار Gemini أوتوماتيك |

> 🔑 **عشان تستفيد من الميزات دي، لازم تدخل حسابك إنت** (Google Search Console أو Bing Webmaster Tools أو Google Business Profile أو مفتاح Gemini مجاني، حسب الميزة). الحسابات مجانية، والأداة بتاخد صلاحية قراءة بس، ولحد ما تدخل حسابك الجزء ده من التقرير هيفضل «غير متاح» ومش هنحط مكانه رقم تقديري.

---

## ما هو OPTIVANCE؟

**OPTIVANCE** (`v1.5.0-beta.1`، بيتا) هو **Agent Skill** مفتوح المصدر وأداة سطر أوامر (**Python CLI**) معيارية تركز على الأمان والانضباط المعرفي، ومصممة لـ **Technical SEO** واستراتيجية البحث والمحتوى وتحسين الظهور في محركات الإجابة بالذكاء الاصطناعي (**GEO / AEO**) و**النمو العضوي** والقياس والمراقبة. مبني على معيار [Agent Skills Specification](https://agentskills.io/specification) ليعمل بدون اشتراكات APIs مدفوعة وبدون مكتبات خارجية إجبارية.

---

## المعمارية ذات المحركات الخمسة

<p align="center">
  <img src="assets/github/architecture-overview.svg" alt="معمارية OPTIVANCE ذات المحركات الخمسة (v1.0.0-rc.2)" width="100%" />
</p>

| المحرك | القدرات الأساسية | المسارات الرئيسية |
|---|---|---|
| **01. نواة الأمان والتنفيذ** | حماية SSRF و DNS Pinning، الميزانيات، التخزين المؤقت، إخفاء الأسرار، عزل Prompt Injection، بوابة `AuditGate` بأربعة أوضاع | `scripts/core/` |
| **02. الاستكشاف والـ Technical SEO** | محلل RFC 9309 `robots.txt`، خرائط XML/gzip محمية من XXE مع اكتشاف احتياطي، زاحف BFS محدود، شبكة الروابط، الفهرسة والـ Canonical، On-Page، البيانات المنظمة، Hreflang + كشف المواقع متعددة اللغات، وأدلة الأداء (`decoded_html_bytes`) | `scripts/discovery/`, `scripts/crawler/`, `scripts/audits/`, `scripts/performance/` |
| **03. البحث والمحتوى والـ GEO/AEO** | الكلمات المفتاحية بالعربية والإنجليزية ونية البحث، SERP والمنافسين، عنقدة المواضيع، عدّ كلمات الصفحة الكاملة وتدقيق المحتوى، الضوابط متعددة اللغات، جاهزية GEO/AEO (بمقام ديناميكي `v1.1.0`) وسياسات زواحف الذكاء الاصطناعي | `scripts/search/`, `scripts/content/`, `scripts/ai_visibility/` |
| **04. ذكاء النمو العضوي** | تأهيل فرص الروابط الأخلاقية والـ Digital PR، إعادة توظيف المحتوى لـ 8 صيغ مع الحفاظ على اللهجة العربية، SXO/CRO، تجارب النمو بـ 9 حالات ومستودع `LearningRepository` | `scripts/growth/` |
| **05. القياس والتكامل والتقييم** | طبقة `ProviderAdapter` + `FallbackLadder` + `QuotaTracker`، محولات اختيارية لـ Google/Bing و IndexNow، مستورد CSV بدون `pandas`، لقطات مراقبة ببصمة SHA-256، تقارير HTML/MD/JSON آمنة، محولات الوكلاء، واختبارات `F01`–`F16` | `integrations/`, `scripts/monitoring/`, `scripts/reporting/`, `adapters/`, `evals/` |

راجع [docs/architecture.md](docs/architecture.md) أو صفحة المعمارية على [optivance.3bqriino.com/ar/docs/architecture](https://optivance.3bqriino.com/ar/docs/architecture).

---

## التثبيت والتشغيل السريع

</div>

```bash
# 1. التأكد من وجود Python 3.11 أو أحدث
python --version

# 2. استنساخ المستودع والتشغيل المباشر بدون أي مكتبات خارجية (Tier 1)
git clone https://github.com/3bqriino/optivance.git optivance
cd optivance
python -m optivance --version
python -m optivance audit https://example.com --dry-run

# 3. تشغيل حزمة الاختبارات الكاملة (تعمل بالمكتبة القياسية فقط)
python -W error -m unittest discover -s tests -p "test_*.py"

# 4. اختياري (Tier 2): تثبيت إضافات التحقق الكامل من JSON Schema Draft 2020-12
pip install -e ".[dev]"
```

<div dir="rtl">

---

## استخدام سطر الأوامر (CLI)

كل الأوامر تعمل في وضع **Discovery (للقراءة فقط)** بشكل افتراضي:

</div>

```bash
# التحقق من الإصدار وفحص Technical SEO (تجريبي، زحف عام محدود، أو فحص محلي آمن)
python -m optivance --version
python -m optivance audit https://example.com --dry-run
python -m optivance audit https://example.com --max-pages 50 --format markdown
python -m optivance audit http://127.0.0.1:8080/ --allow-local-targets --format json

# تدقيق المحتوى (إحصاء كلمات الصفحة الكاملة) وتحليل GEO/AEO وتقرير الفرص الموحد
python -m optivance content audit https://example.com --max-pages 20
python -m optivance content audit https://example.com --max-pages 500 --sitemap https://example.com/sitemap.xml --max-seconds 900
python -m optivance geo analyze https://example.com --max-pages 20
python -m optivance opportunities report https://example.com --max-pages 20

# المزودون، استيراد CSV، المراقبة، التقارير، الاختبارات المعيارية والتوافق
python -m optivance providers status
python -m optivance import csv export.csv --dataset search_performance
python -m optivance monitor snapshot --site https://example.com --id snap-1 --input audit.json --output snap1.json
python -m optivance monitor compare snap1.json snap2.json
python -m optivance report render audit.json --format html --output report.html
python -m optivance benchmark run
python -m optivance eval routing
python -m optivance compat validate

# الجديد في بيتا v1.1: تحليل عربي، منافسين، ظهور في الذكاء الاصطناعي، متابعة، عملاء، واجهة رسومية
python -m optivance keywords arabic --query "شركة تصميم موقع" --query "حد يعمل موقع إلكتروني" --format markdown
python -m optivance competitors deep --domain https://example.com --competitor https://rival.com --format markdown
python -m optivance geo discoverability https://example.com --max-pages 40
python -m optivance geo tracker init --site example.com --prompt "أفضل شركة تصميم مواقع في مصر" --output plan.json
python -m optivance geo tracker report --store tracker.jsonl --site example.com --format markdown
python -m optivance monitor watch https://example.com --store watch/ --fail-on critical
python -m optivance clients run --config clients.json --out client-reports/
python -m optivance gui
```

<div dir="rtl">

<details>
<summary><strong>عرض لقطة حقيقية لمخرجات سطر الأوامر (CLI)</strong></summary>
<br />
<p align="center">
  <img src="assets/github/cli-overview.png" alt="مخرجات سطر أوامر OPTIVANCE" width="100%" />
</p>
</details>

---

## التكاملات الاختيارية والاختبارات المعيارية (Benchmarks)

- جميع محولات المزودين الاختيارية (`GSC`, `PSI/CrUX`, `GA4`, `Bing`, `IndexNow`) **معطّلة افتراضياً** ولا تجري أي اتصالات صامتة، وتم اختبارها محلياً عبر Mocks حتمية.
- `evals/benchmark_runner.py` يشغّل 16 بيئة اختبار محلية **مصطنعة** (`F01`–`F16`): **`16/16`** ناجحة، دقة واسترجاع **`100%`**، **`0`** إنذارات كاذبة حرجة/عالية في `F01`، **`41/41`** تحقق عبر `AuditGate`، ودقة توجيه **`97.78%`**.

<details>
<summary><strong>عرض لقطات حالة المزودين ونتائج الاختبارات المعيارية ومثال التقرير</strong></summary>
<br />
<p align="center">
  <img src="assets/github/provider-status.png" alt="حالة المزودين الاختياريين — معطلة افتراضياً" width="100%" />
</p>
<p align="center">
  <img src="assets/github/benchmark-results.png" alt="نتائج الاختبارات المعيارية المصطنعة F01-F16" width="100%" />
</p>
<p align="center">
  <img src="assets/github/report-example.png" alt="مثال تقرير مولّد فعلياً من بيئة F10" width="100%" />
</p>
</details>

---

## نموذج الأمان وأوضاع التشغيل الأربعة

يفرض OPTIVANCE أربعة أوضاع تشغيل واضحة: `Discovery` (للقراءة فقط افتراضياً)، `Strategy`، `Controlled Execution` (بموافقة بشرية `approved_by`)، و `Continuous Monitoring` — مع حماية SSRF و DNS Pinning، وعزل Prompt Injection، وإخفاء الأسرار، وتقارير HTML محمية ضد XSS. راجع [SECURITY.md](SECURITY.md) و [docs/limitations.md](docs/limitations.md).

---

## المساهمة، الرخصة، والشكر والتقدير

- **المساهمة والرخصة:** [CONTRIBUTING.md](CONTRIBUTING.md) • [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) • [LICENSE](LICENSE) (MIT) • [CHANGELOG.md](CHANGELOG.md) • [خارطة الطريق](docs/roadmap/ROADMAP.ar.md).
- **الشكر والتقدير:** مشروع **OPTIVANCE** من فكرة وتصميم وإدارة [@3bqriino](https://github.com/3bqriino) ([optivance.3bqriino.com/ar](https://optivance.3bqriino.com/ar)). تم تطوير الكود ومراجعة الأمان والتوثيق والاختبارات بالتعاون مع مساعدَي الهندسة بالذكاء الاصطناعي **[Google Antigravity](https://github.com/google-antigravity)** و **Claude**.

</div>
