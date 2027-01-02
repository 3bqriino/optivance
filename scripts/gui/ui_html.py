"""Single-file HTML/JS interface for the Optivance local GUI (no external assets, CSP-safe)."""

from __future__ import annotations

import html
import json

_PAGE = r"""<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Optivance</title>
<style>
:root{
  --bg:#0d0d0c;--panel:#151513;--panel2:#1b1b18;--line:rgba(245,238,221,.09);--line2:rgba(245,238,221,.16);
  --cream:#F5EEDD;--mute:#a39d8f;--dim:#6f6a5f;--yellow:#FFC734;--green:#3E9B5C;--green2:#58c07b;
  --crit:#ff5a4e;--high:#ff9b3d;--med:#ffd166;--low:#8fb3ff;--r:18px;
  --sans:"Segoe UI Variable Text","Segoe UI","IBM Plex Sans Arabic","Noto Sans Arabic","Noto Kufi Arabic",Tahoma,system-ui,sans-serif;
  --mono:"Cascadia Code","JetBrains Mono",Consolas,"SFMono-Regular",monospace;
}
*{box-sizing:border-box}
html,body{background:var(--bg)}
body{margin:0;font-family:var(--sans);color:var(--cream);min-height:100vh;overflow-x:hidden;
  background:
   radial-gradient(900px 500px at 85% -10%,rgba(255,199,52,.10),transparent 60%),
   radial-gradient(800px 600px at -10% 10%,rgba(62,155,92,.12),transparent 60%),var(--bg)}
a{color:inherit}
.wrap{max-width:1240px;margin:0 auto;padding:0 28px}
header{position:sticky;top:0;z-index:5;backdrop-filter:blur(14px);background:rgba(13,13,12,.72);border-bottom:1px solid var(--line)}
header .wrap{display:flex;align-items:center;justify-content:space-between;height:66px}
.brand{display:flex;align-items:center;gap:12px;font-weight:800;letter-spacing:2.5px;font-size:15px}
.brand svg{width:34px;height:34px}
.pill{display:inline-flex;align-items:center;gap:6px;border-radius:999px;padding:4px 11px;font-size:11px;font-weight:800;letter-spacing:.8px}
.pill.beta{background:var(--yellow);color:#121212}
.pill.ver{border:1px solid var(--line2);color:var(--mute);font-family:var(--mono);font-weight:500;letter-spacing:0}
.hbtns{display:flex;gap:8px}
.btn{font:inherit;cursor:pointer;border:0;border-radius:999px;padding:12px 22px;font-weight:700;font-size:14px;text-decoration:none;
  display:inline-flex;align-items:center;gap:8px;transition:transform .15s,background .2s,box-shadow .2s,opacity .2s}
.btn:active{transform:scale(.97)}
.arr{display:inline-block}[dir=rtl] .arr{transform:scaleX(-1)}
.btn.main{background:var(--yellow);color:#121212;box-shadow:0 10px 30px -10px rgba(255,199,52,.55)}
.btn.main:hover{box-shadow:0 14px 36px -10px rgba(255,199,52,.8)}
.btn.ghost{background:transparent;color:var(--cream);border:1px solid var(--line2)}
.btn.ghost:hover{background:rgba(245,238,221,.06)}
.btn.sm{padding:8px 14px;font-size:12.5px}
.btn:disabled{opacity:.45;cursor:default;box-shadow:none}
.hero{padding:64px 0 28px}
.kicker{display:inline-flex;align-items:center;gap:8px;color:var(--green2);font-size:13px;font-weight:700;letter-spacing:.4px}
.kicker i{width:8px;height:8px;border-radius:50%;background:var(--green2);box-shadow:0 0 12px var(--green2)}
.hero h1{font-size:clamp(34px,5vw,58px);line-height:1.08;margin:14px 0 12px;font-weight:800;letter-spacing:-.5px}
.hero h1 em{font-style:normal;background:linear-gradient(90deg,var(--yellow),#ffe7a3);-webkit-background-clip:text;background-clip:text;color:transparent}
.hero p.sub{color:var(--mute);font-size:17px;max-width:640px;margin:0 0 30px;line-height:1.7}
.bar-form{display:flex;flex-wrap:wrap;gap:10px;align-items:center;background:linear-gradient(180deg,var(--panel2),var(--panel));
  border:1px solid var(--line2);border-radius:999px;padding:8px;box-shadow:0 30px 80px -40px rgba(0,0,0,.9)}
.bar-form input[type=text]{flex:1 1 320px;min-width:0;font:inherit;font-size:16px;padding:12px 18px;background:transparent;border:0;color:var(--cream);direction:ltr;outline:none}
.bar-form input::placeholder{color:var(--dim)}
.bar-form select{font:inherit;font-size:13px;padding:10px 12px;border-radius:999px;border:1px solid var(--line2);background:var(--bg);color:var(--cream)}
.opts{display:flex;gap:18px;margin:14px 6px 0;flex-wrap:wrap}
.opts label{display:flex;gap:8px;align-items:center;color:var(--mute);font-size:13.5px;cursor:pointer}
.opts input{accent-color:var(--yellow);width:16px;height:16px}
.progress{margin:26px 0 0;display:none;background:var(--panel);border:1px solid var(--line);border-radius:var(--r);padding:18px 20px}
.ptop{display:flex;justify-content:space-between;font-size:13.5px;color:var(--mute);margin-bottom:12px}
.ptop b{color:var(--cream)}
.track{height:8px;background:rgba(245,238,221,.06);border-radius:99px;overflow:hidden}
.track i{display:block;height:100%;width:0;border-radius:99px;transition:width .5s;
  background:linear-gradient(90deg,var(--green),var(--yellow));background-size:200% 100%;animation:sh 2s linear infinite}
@keyframes sh{to{background-position:-200% 0}}
.err{display:none;margin-top:16px;padding:14px 18px;border-radius:14px;background:rgba(255,90,78,.1);border:1px solid rgba(255,90,78,.35);color:#ffb3ad}
#results{display:none;padding-bottom:40px}
.overview{display:grid;grid-template-columns:300px 1fr;gap:16px;margin-top:34px}
@media(max-width:900px){.overview{grid-template-columns:1fr}}
.card{background:linear-gradient(180deg,var(--panel2),var(--panel));border:1px solid var(--line);border-radius:var(--r);padding:20px}
.health{display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center}
.ring{position:relative;width:170px;height:170px}
.ring svg{transform:rotate(-90deg)}
.ring .num{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center}
.ring .num b{font-size:46px;font-weight:800;line-height:1}.ring .num span{font-size:12px;color:var(--mute);margin-top:6px}
.health .cap{color:var(--mute);font-size:13px;margin-top:12px}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}
.tile{background:rgba(245,238,221,.03);border:1px solid var(--line);border-radius:14px;padding:16px}
.tile .v{font-size:30px;font-weight:800;line-height:1.1;font-variant-numeric:tabular-nums}
.tile .l{font-size:12.5px;color:var(--mute);margin-top:6px}
.tile .v.txt{font-size:19px;padding-top:6px}
@media(max-width:560px){.pill.ver{display:none}.wrap{padding:0 16px}.bar-form{border-radius:22px}.bar-form .btn{flex:1 1 100%;justify-content:center}}
.tile.crit .v{color:var(--crit)}.tile.high .v{color:var(--high)}.tile.med .v{color:var(--med)}.tile.ok .v{color:var(--green2)}
.sevbar{display:flex;height:10px;border-radius:99px;overflow:hidden;margin-top:16px;background:rgba(245,238,221,.05)}
.sevbar i{display:block;height:100%}
.legend{display:flex;gap:14px;flex-wrap:wrap;margin-top:10px;font-size:12px;color:var(--mute)}
.legend span::before{content:"";display:inline-block;width:8px;height:8px;border-radius:50%;margin-inline-end:6px;background:var(--c)}
.tabs{display:flex;gap:6px;margin:28px 0 16px;border-bottom:1px solid var(--line);overflow-x:auto}
.tab{font:inherit;cursor:pointer;background:none;border:0;color:var(--mute);padding:12px 16px;font-weight:700;font-size:14px;border-bottom:2px solid transparent;white-space:nowrap}
.tab.on{color:var(--cream);border-color:var(--yellow)}
.tab .n{display:inline-block;margin-inline-start:6px;font-size:11px;background:rgba(245,238,221,.08);border-radius:99px;padding:1px 7px;color:var(--mute)}
.pane{display:none}.pane.on{display:block;animation:fade .25s}
@keyframes fade{from{opacity:0;transform:translateY(4px)}to{opacity:1}}
.toolbar{display:flex;gap:10px;flex-wrap:wrap;align-items:center;justify-content:space-between;margin-bottom:14px}
.chips{display:flex;gap:6px;flex-wrap:wrap}
.chip{font:inherit;cursor:pointer;border:1px solid var(--line2);background:transparent;color:var(--mute);border-radius:99px;padding:7px 13px;font-size:12.5px;font-weight:700}
.chip.on{background:var(--cream);color:#121212;border-color:var(--cream)}
.search{font:inherit;font-size:13.5px;background:var(--panel);border:1px solid var(--line2);border-radius:99px;padding:9px 16px;color:var(--cream);min-width:240px;outline:none}
.dls{display:flex;gap:8px;flex-wrap:wrap}
.layout{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:16px}
@media(max-width:960px){.layout{grid-template-columns:1fr}}
.list{border:1px solid var(--line);border-radius:var(--r);overflow:hidden;max-height:72vh;overflow-y:auto;background:var(--panel)}
.row{display:flex;gap:12px;align-items:flex-start;padding:14px 16px;border-bottom:1px solid var(--line);cursor:pointer;transition:background .15s}
.row:hover{background:rgba(245,238,221,.04)}
.row.sel{background:rgba(255,199,52,.07);box-shadow:inset 3px 0 0 var(--yellow)}
[dir=rtl] .row.sel{box-shadow:inset -3px 0 0 var(--yellow)}
.pr{display:inline-block;min-width:38px;text-align:center;font-weight:800;font-size:11.5px;border-radius:8px;padding:4px 0;font-family:var(--mono)}
.pr.P1{background:var(--crit);color:#121212}.pr.P2{background:var(--high);color:#121212}
.pr.P3{background:rgba(255,209,102,.16);color:var(--med)}.pr.P4{background:rgba(143,179,255,.12);color:var(--low)}
.row .t{font-weight:650;font-size:14.5px;line-height:1.5}.row .m{font-size:12px;color:var(--dim);margin-top:3px}
.detail{border:1px solid var(--line);border-radius:var(--r);padding:24px;position:sticky;top:84px;max-height:78vh;overflow-y:auto;background:var(--panel)}
.detail h2{font-size:20px;margin:12px 0 6px;line-height:1.4}
.detail h3{font-size:11.5px;letter-spacing:1.2px;text-transform:uppercase;color:var(--yellow);margin:20px 0 6px}
.detail p{margin:0;line-height:1.75;color:#ddd6c6}
.detail code,.mono{font-family:var(--mono);font-size:12px;word-break:break-all;direction:ltr;unicode-bidi:isolate}
.detail ul{padding-inline-start:18px;margin:4px 0;color:#ddd6c6}
.empty{color:var(--dim);text-align:center;padding:40px 10px}
.sev{font-size:12px;font-weight:800}.sev.Critical{color:var(--crit)}.sev.High{color:var(--high)}.sev.Medium{color:var(--med)}.sev.Low,.sev.Informational{color:var(--low)}
.grid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:16px;margin-top:16px}
.card h3{margin:0 0 4px;font-size:16px}.card .hint{color:var(--dim);font-size:12.5px;margin:0 0 14px;line-height:1.6}
table{width:100%;border-collapse:collapse;font-size:13px}
th{color:var(--dim);font-weight:700;font-size:11.5px;text-align:start;padding:8px 6px;border-bottom:1px solid var(--line)}
td{padding:9px 6px;border-bottom:1px solid var(--line);vertical-align:top}
td .mono{font-size:11.5px;color:var(--mute)}
.key{display:flex;gap:14px;align-items:flex-start;margin-top:16px;padding:16px 18px;border-radius:16px;border:1px solid rgba(255,199,52,.35);background:rgba(255,199,52,.06)}
.key b{color:var(--yellow)}
.check{display:flex;gap:10px;align-items:center;padding:7px 0;font-size:14px}
.check i{width:20px;height:20px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;font-style:normal;font-size:12px;font-weight:800}
.check i.y{background:rgba(88,192,123,.16);color:var(--green2)}.check i.n{background:rgba(255,90,78,.14);color:var(--crit)}
.schema{border:1px solid var(--line);border-radius:14px;margin-top:10px;overflow:hidden}
.schema .h{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:10px 14px;background:rgba(245,238,221,.03)}
.schema pre{margin:0;padding:14px;max-height:220px;overflow:auto;font-family:var(--mono);font-size:11.5px;color:#cfc8b6;direction:ltr;text-align:left;white-space:pre}
.tag{display:inline-block;font-size:11px;border-radius:99px;padding:2px 9px;background:rgba(62,155,92,.18);color:var(--green2);font-weight:700}
.tag.warn{background:rgba(255,199,52,.15);color:var(--yellow)}
.fx{border:1px solid var(--line);border-radius:16px;margin-top:12px;overflow:hidden;background:var(--panel)}
.fx .h{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:14px 16px;flex-wrap:wrap}
.fx .h b{font-size:14.5px}.fx .ba{display:grid;grid-template-columns:1fr 1fr;border-top:1px solid var(--line)}
.fx .ba>div{padding:12px 16px;min-width:0}.fx .ba>div+div{border-inline-start:1px solid var(--line)}
.fx .ba span{font-size:11.5px;font-weight:800;color:var(--crit)}.fx .ba>div+div span{color:var(--green2)}
.fx pre{margin:6px 0 0;font-family:var(--mono);font-size:11.5px;white-space:pre-wrap;word-break:break-word;direction:ltr;text-align:left;max-height:200px;overflow:auto;color:#cfc8b6}
@media(max-width:700px){.fx .ba{grid-template-columns:1fr}.fx .ba>div+div{border-inline-start:0;border-top:1px solid var(--line)}}
.tk{display:grid;grid-template-columns:46px minmax(0,1fr) 140px 130px 150px;gap:10px;align-items:center;padding:12px 16px;border-bottom:1px solid var(--line)}
.tk.closed .t{text-decoration:line-through;color:var(--dim)}
.tk select,.tk input{font:inherit;font-size:12.5px;width:100%;background:var(--bg);color:var(--cream);border:1px solid var(--line2);border-radius:10px;padding:8px 10px;color-scheme:dark}
.tk .late{color:var(--crit);font-weight:700}
@media(max-width:900px){.tk{grid-template-columns:46px minmax(0,1fr) minmax(0,1fr)}.tk .tt{grid-column:2/4}.tk select{grid-column:1/3}}
.eng{display:flex;gap:8px;flex-wrap:wrap;margin:14px 0}
.eng span{border:1px solid var(--line2);border-radius:99px;padding:6px 12px;font-size:12.5px}
.eng span.open{border-color:rgba(88,192,123,.5);color:var(--green2)}
.eng span.blocked,.eng span.partially_blocked{border-color:rgba(255,90,78,.5);color:var(--crit)}
footer{color:var(--dim);font-size:12px;text-align:center;padding:30px 0 40px;border-top:1px solid var(--line);margin-top:30px}
.toast{position:fixed;bottom:24px;inset-inline-start:50%;transform:translateX(-50%);background:var(--cream);color:#121212;padding:10px 18px;border-radius:99px;font-weight:700;font-size:13px;opacity:0;transition:opacity .25s;pointer-events:none}
[dir=rtl] .toast{transform:translateX(50%)}
.toast.on{opacity:1}
::-webkit-scrollbar{width:10px;height:10px}::-webkit-scrollbar-thumb{background:rgba(245,238,221,.12);border-radius:99px}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style>
</head>
<body>
<header><div class="wrap">
  <div class="brand">
    <svg viewBox="0 0 40 40" aria-hidden="true"><rect x="1.5" y="1.5" width="37" height="37" rx="9" fill="#F5EEDD"/>
      <path d="M38.5 26v3.5a9 9 0 0 1-9 9H26z" fill="#3E9B5C"/>
      <path d="M11 14l6 6-6 6" stroke="#121212" stroke-width="3" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
      <path d="M20 27h9" stroke="#121212" stroke-width="3" stroke-linecap="round"/></svg>
    <span>OPTIVANCE</span><span class="pill beta">BETA</span><span class="pill ver">v__VERSION__</span>
  </div>
  <div class="hbtns"><button class="btn ghost sm" id="lang">English</button></div>
</div></header>

<main class="wrap">
  <section class="hero">
    <div class="kicker"><i></i><span data-i="kick"></span></div>
    <h1 id="h1"></h1>
    <p class="sub" data-i="sub"></p>
    <form id="f" class="bar-form">
      <input type="text" id="url" placeholder="https://example.com" autocomplete="url" required aria-label="URL">
      <select id="pages" aria-label="pages">
        <option value="25">25</option><option value="50" selected>50</option><option value="100">100</option>
        <option value="250">250</option><option value="500">500</option>
      </select>
      <button id="go" class="btn main" type="submit"><span data-i="start"></span> <span class="arr">&rarr;</span></button>
    </form>
    <div class="opts">
      <label><input type="checkbox" id="ai" checked><span data-i="aiopt"></span></label>
      <label><input type="checkbox" id="local"><span data-i="local"></span></label>
    </div>
    <div class="progress" id="prog">
      <div class="ptop"><b id="pstage"></b><span id="ptext"></span></div>
      <div class="track"><i id="barfill"></i></div>
    </div>
    <div class="err" id="err"></div>
  </section>

  <section id="results">
    <div class="overview">
      <div class="card health">
        <div class="ring"><svg width="170" height="170" viewBox="0 0 170 170">
          <circle cx="85" cy="85" r="72" stroke="rgba(245,238,221,.07)" stroke-width="14" fill="none"/>
          <circle id="arc" cx="85" cy="85" r="72" stroke="url(#g)" stroke-width="14" fill="none" stroke-linecap="round"
                  stroke-dasharray="452.4" stroke-dashoffset="452.4" style="transition:stroke-dashoffset 1.2s cubic-bezier(.2,.8,.2,1)"/>
          <defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#3E9B5C"/><stop offset="1" stop-color="#FFC734"/></linearGradient></defs>
        </svg><div class="num"><b id="hval">0</b><span data-i="health"></span></div></div>
        <div class="cap" id="hcap"></div>
      </div>
      <div class="card">
        <div class="tiles" id="tiles"></div>
        <div class="sevbar" id="sevbar"></div>
        <div class="legend" id="legend"></div>
      </div>
    </div>

    <div class="tabs" id="tabs"></div>

    <div class="pane" id="pane-issues">
      <div class="toolbar">
        <div class="chips" id="chips"></div>
        <input class="search" id="q" type="search">
      </div>
      <div class="layout">
        <div class="list" id="list"></div>
        <div class="detail" id="detail"></div>
      </div>
      <div class="toolbar" style="margin-top:16px;justify-content:flex-end">
        <div class="dls">
          <a class="btn ghost sm" id="dl-html" data-i="dlhtml"></a>
          <a class="btn ghost sm" id="dl-pdf" data-i="dlpdf"></a>
          <a class="btn ghost sm" id="dl-json">JSON</a>
        </div>
      </div>
    </div>
    <div class="pane" id="pane-fixes"></div>
    <div class="pane" id="pane-tasks"></div>
    <div class="pane" id="pane-store"></div>
    <div class="pane" id="pane-structure"></div>
    <div class="pane" id="pane-ai"></div>
  </section>
</main>
<footer><div class="wrap" data-i="foot"></div></footer>
<div class="toast" id="toast"></div>
<script>
const TOKEN = __TOKEN__;
const T = {
 ar:{dir:"rtl",other:"English",kick:"أداة سيو مفتوحة المصدر · بتشتغل على جهازك",h1a:"افحص موقعك،",h1b:"واعرف تصلّح إيه الأول",
  sub:"حط رابط الموقع وابدأ. هتلاقي المشاكل مترتبة حسب الأولوية، وكل واحدة معاها سببها وطريقة حلها، ومن غير أي أرقام متألفة.",
  start:"ابدأ الفحص",aiopt:"جاهزية الذكاء الاصطناعي",local:"موقع محلي (localhost)",crawling:"بيزحف على الصفحات",analyzing:"بيحلل النتايج",
  req:"طلب",sec:"ثانية",health:"مؤشر الصحة",pages:"صفحة اتفحصت",indexable:"قابلة للفهرسة",crit:"حرجة",high:"عالية",med:"متوسطة",low:"منخفضة",info:"معلومة",
  all:"الكل",dlhtml:"تقرير HTML",dlpdf:"تقرير PDF",pick:"اختار مشكلة من القايمة عشان تشوف سببها وإزاي تصلحها.",
  why:"ليه مهمة",fix:"إزاي تصلحها",verify:"إزاي تتأكد",urls:"صفحات متأثرة",source:"المرجع",prio:"حساب الأولوية",
  none:"مفيش مشاكل هنا 🎉",nothing:"مفيش اقتراحات في الفحص ده.",search:"دوّر في المشاكل…",affected:"متأثرة",
  tIssues:"المشاكل",tFixes:"الإصلاحات",tTasks:"المهام",before:"قبل",after:"بعد",
  fixHint:"اقتراحات بس. الأداة مش بتعدّل أي حاجة في موقعك: انسخ الكود وحطه بنفسك.",
  fkind:{title:"عنوان الصفحة",meta_description:"وصف الصفحة",canonical:"وسم canonical",lang:"لغة الصفحة",viewport:"عرض الموبايل",open_graph:"شكل المشاركة",lazy_first_image:"أول صورة",redirect_link:"رابط بيعدي على تحويل",broken_link:"رابط مكسور",schema:"بيانات منظمة"},
  taskHint:"المشاكل اللي محتاجة شغل بقت مهام. المهام محفوظة على جهازك وبتتحدث مع كل فحص جديد.",owner:"المسؤول",due:"الميعاد",late:"متأخرة",notSeen:"مظهرتش في آخر فحص",exportCsv:"تصدير CSV",saved:"اتحفظ ✓",
  st:{open:"مفتوحة",in_progress:"شغالين عليها",done:"خلصت",wont_fix:"مش هتتعمل"},tStore:"المتاجر والمحتوى",tStruct:"الهيكل والروابط",tAi:"الذكاء الاصطناعي",
  hGood:"موقعك في حالة كويسة",hMid:"فيه شغل محتاج يتعمل",hBad:"فيه مشاكل مهمة محتاجة تتصلح",
  store:"المتجر",storeYes:"متجر",storeNo:"مش متجر",products:"منتجات",oos:"خلصت من المخزون",params:"روابط بفلاتر",series:"سلاسل صفحات",
  images:"صور",altBad:"نص بديل ضعيف",stale:"مقالات قديمة",cannib:"صفحات متنافسة",queue:"قائمة التحديث",queueHint:"المقالات اللي محتاجة تتراجع الأول، من التواريخ اللي موقعك كاتبها بس.",
  groups:"صفحات بتتنافس على نفس الكلمة",groupsHint:"الصفحة اللي تفضل، والمقترح للباقي.",keep:"تفضل",
  keyMsg:"عشان نأكد التنافس، لازم تدخل حسابك في Google Search Console. الحساب مجاني، والأداة بتقرأ بس. لحد ما تدخل، المجموعة بتفضل «مرشحة».",
  links:"اقتراحات روابط داخلية",linksHint:"صفحات بتتكلم في نفس الموضوع ومفيش بينها رابط.",from:"من",to:"إلى",anchor:"نص الرابط",
  schema:"Schema جاهزة للنسخ",schemaHint:"اتعملت من بيانات الصفحة بس. الحقول اللي فيها FILL_IN كمّلها إنت.",copy:"انسخ",copied:"اتنسخ ✓",selectHint:"النص متحدد، اضغط Ctrl+C",ready:"جاهزة",needs:"محتاجة تكملة",
  topics:"خريطة الموضوعات",topicsHint:"الموضوعات اللي موقعك بيغطيها، وصفحة المحور لكل موضوع.",hub:"صفحة المحور",coverage:"بتربط",gaps:"فجوات",
  eeat:"دليل الثقة E-E-A-T",about:"صفحة «من نحن»",contact:"صفحة تواصل",privacy:"سياسة الخصوصية",editorial:"سياسة تحرير",authorPages:"صفحات كتّاب",withAuthor:"مقالات باسم كاتب",withSources:"مقالات فيها مصادر",
  budget:"ميزانية الزحف",waste:"روابط ضايعة",redirLinks:"روابط لتحويلات",quality:"جودة المحتوى",dups:"صفحات شبه متطابقة",unans:"أسئلة من غير إجابة",thin:"مقالات قصيرة",
  noData:"مفيش بيانات للقسم ده في الفحص ده.",
  ai:"محركات الإجابة بالذكاء الاصطناعي",readyScore:"جاهزية الموقع",aiNote:"ده بيقيس هل ChatGPT وGemini وغيرهم يقدروا يوصلوا للموقع ويقروه. الظهور الفعلي في الإجابات بيتقاس بس من اختبارات AI Tracker المسجلة.",aiOff:"فعّل «جاهزية الذكاء الاصطناعي» قبل الفحص عشان القسم ده يظهر.",
  pdfFail:"مفيش متصفح Edge/Chrome للـ PDF؛ هيتفتح التقرير HTML واطبعه PDF.",busy:"فيه فحص شغال دلوقتي.",notRead:"ماقدرناش نقرا أي صفحة من الموقع، فمفيش درجة ولا نتايج. اتأكد إن الرابط صح وإن الموقع شغال ومش مانع برامج الزحف، وجرّب تاني.",
  foot:"Optivance نسخة بيتا. النتائج ملاحظات من فحص محدود، مش بيانات ترتيب أو زيارات."},
 en:{dir:"ltr",other:"عربي",kick:"Open-source SEO · runs on your computer",h1a:"Audit your site,",h1b:"and know what to fix first",
  sub:"Paste a URL and start. Issues come sorted by priority, each with its cause and fix, and never with made-up numbers.",
  start:"Start audit",aiopt:"AI readiness",local:"Local site (localhost)",crawling:"Crawling pages",analyzing:"Analyzing results",
  req:"requests",sec:"s",health:"Health index",pages:"pages crawled",indexable:"indexable",crit:"Critical",high:"High",med:"Medium",low:"Low",info:"Info",
  all:"All",dlhtml:"HTML report",dlpdf:"PDF report",pick:"Pick an issue to see why it matters and how to fix it.",
  why:"Why it matters",fix:"How to fix",verify:"How to verify",urls:"Affected pages",source:"Reference",prio:"Priority math",
  none:"No issues here 🎉",nothing:"Nothing to suggest in this audit.",search:"Search issues…",affected:"affected",
  tIssues:"Issues",tFixes:"Fixes",tTasks:"Tasks",before:"Before",after:"After",
  fixHint:"Proposals only. Optivance never edits your site: copy the code and add it yourself.",
  fkind:{title:"Page title",meta_description:"Meta description",canonical:"Canonical tag",lang:"Page language",viewport:"Mobile viewport",open_graph:"Social sharing",lazy_first_image:"First image",redirect_link:"Link through a redirect",broken_link:"Broken link",schema:"Structured data"},
  taskHint:"Issues that need work become tasks. Tasks stay on your computer and refresh with each new audit.",owner:"Owner",due:"Due",late:"overdue",notSeen:"not seen in the latest audit",exportCsv:"Export CSV",saved:"Saved ✓",
  st:{open:"Open",in_progress:"In progress",done:"Done",wont_fix:"Won't fix"},tStore:"Stores & content",tStruct:"Structure & links",tAi:"AI answer engines",
  hGood:"Your site is in good shape",hMid:"Some work to do",hBad:"Important issues need fixing",
  store:"Store",storeYes:"Store",storeNo:"Not a store",products:"products",oos:"out of stock",params:"filter URLs",series:"page series",
  images:"images",altBad:"weak alt text",stale:"stale articles",cannib:"competing pages",queue:"Update queue",queueHint:"Articles to review first, from the dates your site declares.",
  groups:"Pages competing for one keyword",groupsHint:"The page to keep, and what to do with the rest.",keep:"keep",
  keyMsg:"To confirm, sign in to your Google Search Console account. It is free and read-only. Until then a group stays a candidate.",
  links:"Internal link suggestions",linksHint:"Pages on the same topic with no link between them.",from:"From",to:"To",anchor:"Anchor",
  schema:"Copy-ready schema",schemaHint:"Built from page data only. Complete any FILL_IN fields yourself.",copy:"Copy",copied:"Copied ✓",selectHint:"Text selected, press Ctrl+C",ready:"ready",needs:"needs input",
  topics:"Topic map",topicsHint:"The topics your site covers and the hub page of each.",hub:"Hub",coverage:"links",gaps:"Gaps",
  eeat:"E-E-A-T evidence",about:"About page",contact:"Contact page",privacy:"Privacy policy",editorial:"Editorial policy",authorPages:"author pages",withAuthor:"articles with author",withSources:"articles with sources",
  budget:"Crawl budget",waste:"wasted URLs",redirLinks:"links to redirects",quality:"Content quality",dups:"near-duplicate pairs",unans:"unanswered questions",thin:"thin articles",
  noData:"No data for this section in this audit.",
  ai:"AI answer engines",readyScore:"Site readiness",aiNote:"This measures whether ChatGPT, Gemini and others can reach and read the site. Actual appearance in answers is measured only by recorded AI Tracker tests.",aiOff:"Turn on \"AI readiness\" before the audit to see this section.",
  pdfFail:"No Edge/Chrome found for PDF; opening the HTML report, print it as PDF.",busy:"An audit is already running.",notRead:"We could not read any page of this site, so there is no score and no results. Check that the address is right, the site is online and it does not block crawlers, then try again.",
  foot:"Optivance is in beta. Results are observations from a bounded crawl, not ranking or traffic data."}
};
let lang = (navigator.language||"ar").startsWith("ar") ? "ar" : "en";
let job = null, data = null, filter = "all", sel = null, tab = "issues", q = "";
const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const short = u => String(u||"").replace(/^https?:\/\/[^/]+/, "") || "/";
const SEV = [["Critical","var(--crit)","crit"],["High","var(--high)","high"],["Medium","var(--med)","med"],["Low","var(--low)","low"],["Informational","var(--dim)","info"]];
function toast(m){ const t=$("toast"); t.textContent=m; t.classList.add("on"); setTimeout(()=>t.classList.remove("on"),1600); }
function applyLang(){
  const L = T[lang]; document.documentElement.lang = lang; document.documentElement.dir = L.dir;
  document.querySelectorAll("[data-i]").forEach(el => { const k = el.dataset.i; if (L[k]) el.textContent = L[k]; });
  $("h1").innerHTML = `${esc(L.h1a)}<br><em>${esc(L.h1b)}</em>`;
  $("lang").textContent = L.other; $("q").placeholder = L.search; if (data) render();
}
$("lang").onclick = () => { lang = lang === "ar" ? "en" : "ar"; applyLang(); };
$("q").oninput = e => { q = e.target.value.toLowerCase(); renderIssues(); };
async function api(path, opts={}){
  const r = await fetch(path, {...opts, headers:{"X-Optivance-Token":TOKEN, "Content-Type":"application/json"}});
  const j = await r.json().catch(() => ({})); if (!r.ok) throw Object.assign(new Error(j.error||r.status), {status:r.status, body:j}); return j;
}
$("f").onsubmit = async e => {
  e.preventDefault(); $("err").style.display = "none"; $("results").style.display = "none"; data = null; sel = null;
  $("go").disabled = true; $("prog").style.display = "block"; $("barfill").style.width = "3%";
  try {
    const r = await api("/api/audit", {method:"POST", body:JSON.stringify({url:$("url").value, max_pages:+$("pages").value,
      ai:$("ai").checked, allow_local:$("local").checked})});
    job = r.job_id; poll();
  } catch(err){ fail(err.status === 409 ? T[lang].busy : err.message); }
};
function fail(msg){ $("go").disabled = false; $("prog").style.display = "none"; $("err").textContent = msg; $("err").style.display = "block"; }
async function poll(){
  let j; try { j = await api("/api/jobs/" + job); } catch(err){ return fail(err.message); }
  const L = T[lang];
  if (j.progress){ const p = j.progress; $("barfill").style.width = Math.min(95, 3 + 92*p.requests/Math.max(1,p.max_requests)) + "%";
    $("pstage").textContent = (L[j.stage]||j.stage) + "…";
    $("ptext").textContent = p.requests + " " + L.req + " · " + Math.round(p.elapsed_seconds) + " " + L.sec; }
  if (j.status === "running") return setTimeout(poll, 900);
  if (j.status === "failed") return fail(j.error_code === "site_not_read" ? L.notRead : j.error);
  $("barfill").style.width = "100%"; setTimeout(() => $("prog").style.display = "none", 600); $("go").disabled = false;
  data = j; render(); $("results").scrollIntoView({behavior:"smooth", block:"start"});
}
function tile(v, l, k=""){ const txt = typeof v === "string" && !/^[\d.,%]+$/.test(v);
  return `<div class="tile ${k}"><div class="v ${txt?"txt":""}">${esc(v)}</div><div class="l">${esc(l)}</div></div>`; }
function render(){
  const L = T[lang], s = data.summary, c = s.severity_counts || {};
  $("results").style.display = "block";
  const h = Math.max(0, Math.min(100, +s.health_index || 0));
  $("hval").textContent = h; $("arc").style.strokeDashoffset = 452.4 * (1 - h/100);
  $("hcap").textContent = h >= 85 ? L.hGood : h >= 60 ? L.hMid : L.hBad;
  $("tiles").innerHTML = tile(s.pages_crawled, L.pages) + tile(s.indexable_pages, L.indexable, "ok") +
    tile(c.Critical||0, L.crit, "crit") + tile(c.High||0, L.high, "high") + tile(c.Medium||0, L.med, "med") +
    tile((c.Low||0)+(c.Informational||0), L.low + " / " + L.info);
  const tot = SEV.reduce((a,[k]) => a + (c[k]||0), 0) || 1;
  $("sevbar").innerHTML = SEV.map(([k,col]) => `<i style="width:${100*(c[k]||0)/tot}%;background:${col}"></i>`).join("");
  $("legend").innerHTML = SEV.map(([k,col,lk]) => `<span style="--c:${col}">${esc(L[lk])} ${c[k]||0}</span>`).join("");
  const st = data.store||{}, sr = data.structure||{};
  const tabs = [["issues",L.tIssues,data.findings.length],["fixes",L.tFixes,(data.fixes.summary||{}).fixes||0],["tasks",L.tTasks,data.tasks.summary.open+data.tasks.summary.in_progress],["store",L.tStore,null],["structure",L.tStruct,null],["ai",L.tAi,null]];
  $("tabs").innerHTML = tabs.map(([k,l,n]) => `<button class="tab ${tab===k?"on":""}" data-t="${k}">${esc(l)}${n!=null?`<span class="n">${n}</span>`:""}</button>`).join("");
  $("tabs").querySelectorAll(".tab").forEach(b => b.onclick = () => { tab = b.dataset.t; render(); });
  ["issues","fixes","tasks","store","structure","ai"].forEach(k => $("pane-"+k).classList.toggle("on", tab===k));
  renderIssues(); renderFixes(); renderTasks(); renderStore(st); renderStructure(sr); renderAi();
  const qs = "?t=" + encodeURIComponent(TOKEN) + "&lang=" + lang;
  $("dl-html").href = `/api/jobs/${job}/report.html${qs}`; $("dl-json").href = `/api/jobs/${job}/audit.json${qs}`;
  $("dl-pdf").href = "#"; $("dl-pdf").onclick = async e => { e.preventDefault();
    const r = await fetch(`/api/jobs/${job}/report.pdf${qs}`);
    if (r.ok){ const b = await r.blob(); const a = document.createElement("a"); a.href = URL.createObjectURL(b); a.download = "optivance-report.pdf"; a.click(); }
    else { alert(L.pdfFail); window.open(`/api/jobs/${job}/report.html${qs}`, "_blank"); } };
}
function renderIssues(){
  const L = T[lang];
  const counts = {all:data.findings.length}; data.findings.forEach(f => counts[f.priority] = (counts[f.priority]||0)+1);
  $("chips").innerHTML = ["all","P1","P2","P3","P4"].map(k => `<button class="chip ${filter===k?"on":""}" data-k="${k}">${k==="all"?L.all:k} · ${counts[k]||0}</button>`).join("");
  $("chips").querySelectorAll("button").forEach(b => b.onclick = () => { filter = b.dataset.k; renderIssues(); });
  const rows = data.findings.filter(f => (filter === "all" || f.priority === filter) &&
    (!q || (f.finding_title + " " + f.category + " " + f.affected_url).toLowerCase().includes(q)));
  $("list").innerHTML = rows.length ? rows.map(f => `<div class="row ${sel===f.finding_id?"sel":""}" data-id="${esc(f.finding_id)}">
     <span class="pr ${esc(f.priority)}">${esc(f.priority)}</span><div><div class="t" dir="auto">${esc(f.finding_title)}</div>
     <div class="m"><span class="sev ${esc(f.severity)}">${esc(f.severity)}</span> · ${esc(f.category)} · ${esc(f.affected_url_count||1)} ${L.affected}</div></div></div>`).join("")
     : `<div class="empty">${L.none}</div>`;
  $("list").querySelectorAll(".row[data-id]").forEach(r => r.onclick = () => { sel = r.dataset.id; renderIssues(); });
  const f = data.findings.find(x => x.finding_id === sel);
  if (!f){ $("detail").innerHTML = `<div class="empty">${L.pick}</div>`; return; }
  const mv = (f.evidence||{}).measured_values||{};
  const urls = (mv.sample_urls || mv.urls || (f.affected_url && f.affected_url!=="sitewide" ? [f.affected_url] : [])).filter(u => typeof u === "string").slice(0,12);
  const pc = f.priority_components||{};
  $("detail").innerHTML = `<div><span class="pr ${esc(f.priority)}">${esc(f.priority)}</span> &nbsp;<span class="sev ${esc(f.severity)}">${esc(f.severity)}</span> &nbsp;<span class="tag warn">${esc(f.confidence)}</span></div>
   <h2 dir="auto">${esc(f.finding_title)}</h2>
   <h3>${L.why}</h3><p dir="auto">${esc(f.description)}</p>
   <h3>${L.fix}</h3><p dir="auto">${esc(f.recommendation)}</p>
   <h3>${L.verify}</h3><p dir="auto">${esc(f.verification_method)}</p>
   ${urls.length?`<h3>${L.urls} (${esc(f.affected_url_count||urls.length)})</h3><ul>${urls.map(u=>`<li><code>${esc(u)}</code></li>`).join("")}</ul>`:""}
   <h3>${L.prio}</h3><p class="mono">score ${esc(f.priority_score)} = ${esc(pc.severity_x_confidence)} + ${esc(pc.impact_bonus)} + ${esc(pc.reach_bonus)} ${esc(pc.effort_penalty)}</p>
   ${f.source_reference_url?`<h3>${L.source}</h3><p><a class="mono" href="${esc(f.source_reference_url)}" target="_blank" rel="noopener noreferrer">${esc(f.source_reference_url)}</a></p>`:""}`;
}
async function copyText(txt, pre){
  const L = T[lang];
  try { await navigator.clipboard.writeText(txt); return toast(L.copied); } catch(e){}
  const ta = document.createElement("textarea"); ta.value = txt; ta.style.position = "fixed"; ta.style.opacity = "0";
  document.body.appendChild(ta); ta.select(); let ok = false; try { ok = document.execCommand("copy"); } catch(e){}
  ta.remove();
  if (ok) return toast(L.copied);
  const r = document.createRange(); r.selectNodeContents(pre); const s = getSelection(); s.removeAllRanges(); s.addRange(r); toast(L.selectHint);
}
function renderFixes(){
  const L = T[lang], fx = data.fixes.fixes;
  $("pane-fixes").innerHTML = `<p class="hint" style="color:var(--mute)">${esc(L.fixHint)}</p>` + (fx.length ? fx.map((f,i) => `<div class="fx"><div class="h">
    <div><b>${esc(L.fkind[f.type]||f.type)}</b> <span class="mono">${esc(short(f.url))}</span> <span class="tag ${f.needs_input?"warn":""}">${f.needs_input?L.needs:L.ready}</span>
    <div style="color:var(--mute);font-size:13px;margin-top:4px">${esc(lang==="ar"?f.cause_ar:f.cause)}</div></div>
    <button class="btn ghost sm" data-fx="${i}">${L.copy}</button></div>
    <div class="ba"><div><span>${L.before}</span><pre>${esc(f.before||"—")}</pre></div><div><span>${L.after}</span><pre>${esc(f.after)}</pre></div></div></div>`).join("")
    : `<div class="card empty">${L.nothing}</div>`);
  $("pane-fixes").querySelectorAll("[data-fx]").forEach(b => b.onclick = () => copyText(fx[+b.dataset.fx].after, b.closest(".fx").querySelectorAll("pre")[1]));
}
function renderTasks(){
  const L = T[lang], tk = data.tasks;
  $("pane-tasks").innerHTML = `<div class="toolbar"><p class="hint" style="color:var(--mute);margin:0">${esc(L.taskHint)}</p>
    <a class="btn ghost sm" href="/api/jobs/${job}/tasks.csv?t=${encodeURIComponent(TOKEN)}">${L.exportCsv}</a></div>` +
    (tk.tasks.length ? `<div class="list" style="max-height:none">` + tk.tasks.map(t => `<div class="tk ${t.status==="done"||t.status==="wont_fix"?"closed":""}" data-id="${esc(t.id)}">
      <span class="pr ${esc(t.priority)}">${esc(t.priority)}</span>
      <div class="tt"><div class="t" dir="auto">${esc(t.title)}</div><div class="mono" style="color:var(--dim)">${esc(t.id)}${t.overdue?` · <span class="late">${L.late}</span>`:""}${t.in_latest_audit===false?` · ${L.notSeen}`:""}</div></div>
      <select data-f="status" aria-label="status">${Object.entries(L.st).map(([k,v]) => `<option value="${k}" ${t.status===k?"selected":""}>${esc(v)}</option>`).join("")}</select>
      <input data-f="owner" value="${esc(t.owner||"")}" placeholder="${L.owner}" aria-label="${L.owner}">
      <input data-f="due" type="date" value="${esc(t.due||"")}" aria-label="${L.due}"></div>`).join("") + `</div>` : `<div class="card empty">${L.none}</div>`);
  $("pane-tasks").querySelectorAll("[data-f]").forEach(el => el.onchange = async () => {
    try { data.tasks = await api("/api/tasks", {method:"POST", body:JSON.stringify({job_id:job, id:el.closest(".tk").dataset.id, [el.dataset.f]:el.value})});
      toast(L.saved); render(); } catch(e){ toast(e.message); render(); } });
}
function renderStore(st){
  const L = T[lang], e = st.ecommerce, fc = st.faceted_navigation, pg = st.pagination, im = st.images, fr = st.freshness, cn = st.cannibalization;
  if (!e && !fr){ $("pane-store").innerHTML = `<div class="card empty">${L.noData}</div>`; return; }
  let h = `<div class="tiles">` +
    (e ? tile(e.store_detected ? L.storeYes : L.storeNo, L.store, e.store_detected ? "ok" : "") + tile(e.product_pages, L.products) + tile(e.out_of_stock, L.oos, e.out_of_stock ? "med" : "") : "") +
    (fc ? tile(fc.parameterized_urls_observed, L.params) : "") + (pg ? tile(pg.series_detected, L.series) : "") +
    (im ? tile(im.images_observed, L.images) + tile(im.alt_text_problems, L.altBad, im.alt_text_problems ? "med" : "") : "") +
    (fr ? tile(fr.stale_pages, L.stale, fr.stale_pages ? "med" : "") : "") + (cn ? tile(cn.candidate_groups, L.cannib, cn.candidate_groups ? "high" : "") : "") + `</div><div class="grid2">`;
  const qd = (fr && fr.update_queue) || [];
  h += `<div class="card"><h3>${L.queue}</h3><p class="hint">${L.queueHint}</p>` + (qd.length ? `<table><tr><th>URL</th><th>days</th><th>prio</th></tr>${qd.slice(0,10).map(r =>
    `<tr><td><span class="mono">${esc(short(r.url))}</span><div dir="auto">${esc(r.title)}</div></td><td class="mono">${esc(r.age_days)}</td><td><span class="tag ${r.priority==="high"?"warn":""}">${esc(r.priority)} ${esc(r.priority_score)}</span></td></tr>`).join("")}</table>` : `<div class="empty">${L.nothing}</div>`) + `</div>`;
  const gs = (cn && cn.groups) || [];
  h += `<div class="card"><h3>${L.groups}</h3><p class="hint">${L.groupsHint}</p>` + (gs.length ? gs.slice(0,6).map(g => `<div style="margin-bottom:12px">
     <div><span class="tag">${L.keep}</span> <span class="mono">${esc(short(g.keep))}</span></div>
     ${g.suggestions.map(s => `<div class="m" style="margin-top:4px;color:var(--mute);font-size:12.5px">↳ <b>${esc(s.action)}</b> <span class="mono">${esc(short(s.url))}</span></div>`).join("")}</div>`).join("") : `<div class="empty">${L.nothing}</div>`);
  if (cn && cn.account_message && gs.length) h += `<div class="key"><b>🔑</b><div>${esc(L.keyMsg)}</div></div>`;
  h += `</div></div>`;
  $("pane-store").innerHTML = h;
}
function renderStructure(sr){
  const L = T[lang], il = sr.internal_links, sc = sr.schema, ta = sr.topical_authority, cb = sr.crawl_budget, ea = sr.eeat, cq = sr.content_quality;
  if (!il && !sc){ $("pane-structure").innerHTML = `<div class="card empty">${L.noData}</div>`; return; }
  let h = `<div class="tiles">` + (il ? tile(il.suggestions, L.links) : "") + (sc ? tile(sc.summary.suggestions, "Schema") : "") +
    (ta ? tile(ta.topics, L.topics) : "") + (cb ? tile(Math.round(100*cb.wasted_share) + "%", L.waste, cb.wasted_share >= .3 ? "high" : "ok") : "") +
    (cq ? tile(cq.near_duplicate_pairs, L.dups, cq.near_duplicate_pairs ? "med" : "") + tile(cq.unanswered_question_headings, L.unans) : "") + `</div><div class="grid2">`;
  const list = (il && il.links) || [];
  h += `<div class="card"><h3>${L.links}</h3><p class="hint">${L.linksHint}</p>` + (list.length ? `<table><tr><th>${L.from}</th><th>${L.to}</th><th>${L.anchor}</th></tr>${list.slice(0,12).map(s =>
     `<tr><td class="mono">${esc(short(s.from))}</td><td class="mono">${esc(short(s.to))}</td><td dir="auto">${esc(s.anchor)}</td></tr>`).join("")}</table>` : `<div class="empty">${L.nothing}</div>`) + `</div>`;
  if (ea){
    const ck = (ok, l) => `<div class="check"><i class="${ok?"y":"n"}">${ok?"✓":"✕"}</i>${esc(l)}</div>`;
    h += `<div class="card"><h3>${L.eeat}</h3><p class="hint"></p>${ck(ea.about_page, L.about)}${ck(ea.contact_page, L.contact)}${ck(ea.privacy_page, L.privacy)}${ck(ea.editorial_policy_page, L.editorial)}
      ${ck(ea.author_pages > 0, L.authorPages + " (" + ea.author_pages + ")")}
      ${ea.articles_checked ? ck(ea.articles_with_author === ea.articles_checked, L.withAuthor + " " + ea.articles_with_author + "/" + ea.articles_checked) + ck(ea.articles_with_sources >= ea.articles_checked/2, L.withSources + " " + ea.articles_with_sources + "/" + ea.articles_checked) : ""}</div>`;
  }
  const tops = (ta && ta.map) || [];
  h += `<div class="card"><h3>${L.topics}</h3><p class="hint">${L.topicsHint}</p>` + (tops.length ? `<table><tr><th></th><th>${L.hub}</th><th>${L.coverage}</th><th>${L.gaps}</th></tr>${tops.slice(0,10).map(t =>
     `<tr><td><b dir="auto">${esc(t.topic)}</b><div class="mono">${esc(t.pages)} pages</div></td><td class="mono">${esc(short(t.hub))}</td><td>${Math.round(100*t.hub_coverage)}%</td><td dir="auto">${esc((t.gap_candidates||[]).join("، ")||"—")}</td></tr>`).join("")}</table>` : `<div class="empty">${L.nothing}</div>`) + `</div>`;
  const ss = (sc && sc.suggestions) || [];
  h += `<div class="card"><h3>${L.schema}</h3><p class="hint">${L.schemaHint}</p>` + (ss.length ? ss.slice(0,8).map((s,i) => `<div class="schema"><div class="h">
     <div><b>${esc(s.type)}</b> <span class="mono">${esc(short(s.url))}</span> <span class="tag ${s.fill_in.length?"warn":""}">${s.fill_in.length?L.needs:L.ready}</span></div>
     <button class="btn ghost sm" data-copy="${i}">${L.copy}</button></div><pre>${esc(s.jsonld_text)}</pre></div>`).join("") : `<div class="empty">${L.nothing}</div>`) + `</div>`;
  h += `</div>`;
  $("pane-structure").innerHTML = h;
  $("pane-structure").querySelectorAll("[data-copy]").forEach(b => b.onclick = async () => {
    const s = ss[+b.dataset.copy]; const txt = `<script type="application/ld+json">\n${s.jsonld_text}\n<\/script>`;
    copyText(txt, b.closest(".schema").querySelector("pre")); });
}
function renderAi(){
  const L = T[lang];
  if (!data.ai){ $("pane-ai").innerHTML = `<div class="card empty">${L.aiOff}</div>`; return; }
  const a = data.ai;
  $("pane-ai").innerHTML = `<div class="card"><h3>${L.ai} — ${L.readyScore}: <span style="color:var(--yellow)">${esc(a.readiness_score)}/100</span></h3>
    <p class="hint">${L.aiNote}</p>
    <div class="eng">${Object.entries(a.engines||{}).map(([k,v]) => `<span class="${esc(v.status)}">${esc(k)} · ${esc(v.status)}</span>`).join("")}</div>
    <ul>${(a.priorities||[]).slice(0,8).map(p => `<li style="margin:6px 0;color:#ddd6c6">${esc(p.fix)}</li>`).join("")}</ul></div>`;
}
applyLang();
</script>
</body>
</html>
"""


def render_ui(*, token: str, version: str) -> str:
    return _PAGE.replace("__TOKEN__", json.dumps(token)).replace("__VERSION__", html.escape(version))
