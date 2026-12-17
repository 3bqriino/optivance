"""Single-file HTML/JS interface for the Optivance local GUI (no external assets)."""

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
:root{--ink:#0b0b0b;--paper:#fff;--mute:#6b6b6b;--line:#e6e6e6;--soft:#f5f5f5;--crit:#b00020;--high:#c25400;--med:#9a7b00;--ok:#0a7d32}
*{box-sizing:border-box}
body{margin:0;font-family:"Segoe UI",Tahoma,"Noto Sans Arabic",system-ui,sans-serif;color:var(--ink);background:var(--paper)}
header{display:flex;align-items:center;justify-content:space-between;padding:18px 28px;border-bottom:1px solid var(--line)}
.brand{font-weight:800;font-size:20px;letter-spacing:.5px}
.badge{display:inline-block;margin-inline-start:8px;border:1px solid var(--ink);border-radius:20px;padding:1px 9px;font-size:11px;font-weight:700;vertical-align:middle}
.ver{color:var(--mute);font-size:12px;margin-inline-start:6px}
button,.btn{font:inherit;cursor:pointer;border:1px solid var(--ink);background:var(--ink);color:#fff;border-radius:8px;padding:10px 18px;font-weight:600;text-decoration:none;display:inline-block}
button.ghost,.btn.ghost{background:#fff;color:var(--ink)}
button:disabled{opacity:.4;cursor:default}
main{max-width:1180px;margin:0 auto;padding:28px}
.hero h1{font-size:30px;margin:6px 0 4px}.hero p{color:var(--mute);margin:0 0 18px}
form{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
input[type=text]{flex:1 1 380px;font:inherit;padding:11px 14px;border:1px solid var(--ink);border-radius:8px;direction:ltr}
select{font:inherit;padding:10px;border:1px solid var(--line);border-radius:8px;background:#fff}
label.chk{font-size:14px;color:var(--mute);display:flex;gap:6px;align-items:center}
.progress{margin:22px 0;display:none}.bar{height:6px;background:var(--soft);border-radius:4px;overflow:hidden}
.bar i{display:block;height:100%;width:0;background:var(--ink);transition:width .4s}
.ptext{font-size:13px;color:var(--mute);margin-top:6px}
.err{color:var(--crit);margin-top:14px;display:none}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin:26px 0}
.card{border:1px solid var(--line);border-radius:12px;padding:14px}
.card .v{font-size:28px;font-weight:800}.card .l{font-size:12px;color:var(--mute)}
.card.crit .v{color:var(--crit)}.card.high .v{color:var(--high)}
.toolbar{display:flex;gap:8px;flex-wrap:wrap;align-items:center;justify-content:space-between;margin:10px 0 14px}
.chips{display:flex;gap:6px;flex-wrap:wrap}
.chip{border:1px solid var(--line);background:#fff;color:var(--ink);border-radius:20px;padding:6px 12px;font-size:13px;font-weight:600}
.chip.on{background:var(--ink);color:#fff;border-color:var(--ink)}
.layout{display:grid;grid-template-columns:1fr 1fr;gap:18px}
@media(max-width:900px){.layout{grid-template-columns:1fr}}
.list{border:1px solid var(--line);border-radius:12px;overflow:hidden;max-height:70vh;overflow-y:auto}
.row{display:flex;gap:10px;align-items:flex-start;padding:12px 14px;border-bottom:1px solid var(--line);cursor:pointer}
.row:hover{background:var(--soft)}.row.sel{background:var(--soft);box-shadow:inset 3px 0 0 var(--ink)}
.p{min-width:34px;text-align:center;font-weight:800;font-size:12px;border-radius:6px;padding:3px 0;border:1px solid var(--ink)}
.p.P1{background:var(--ink);color:#fff}
.row .t{font-weight:600;font-size:14px}.row .m{font-size:12px;color:var(--mute)}
.detail{border:1px solid var(--line);border-radius:12px;padding:18px;min-height:240px;position:sticky;top:12px;max-height:80vh;overflow-y:auto}
.detail h2{font-size:18px;margin:4px 0 10px}.detail h3{font-size:13px;text-transform:uppercase;color:var(--mute);margin:16px 0 4px;letter-spacing:.4px}
.detail p{margin:0;line-height:1.6}.detail code{font-size:12px;word-break:break-all;direction:ltr;unicode-bidi:isolate;display:inline-block}
.detail ul{padding-inline-start:18px;margin:4px 0}
.sev{font-size:12px;font-weight:700}.sev.Critical{color:var(--crit)}.sev.High{color:var(--high)}.sev.Medium{color:var(--med)}
.ai{border:1px solid var(--line);border-radius:12px;padding:16px;margin:22px 0}
.ai h2{margin:0 0 6px;font-size:18px}.ai .note{font-size:12px;color:var(--mute)}
.eng{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0}.eng span{border:1px solid var(--line);border-radius:8px;padding:5px 10px;font-size:13px}
.eng span.open{border-color:var(--ok);color:var(--ok)}.eng span.blocked,.eng span.partially_blocked{border-color:var(--crit);color:var(--crit)}
#results{display:none}
footer{color:var(--mute);font-size:12px;text-align:center;padding:30px}
</style>
</head>
<body>
<header>
  <div><span class="brand">OPTIVANCE</span><span class="badge">BETA</span><span class="ver">v__VERSION__</span></div>
  <button class="ghost" id="lang">English</button>
</header>
<main>
  <section class="hero">
    <h1 data-i="title"></h1>
    <p data-i="sub"></p>
    <form id="f">
      <input type="text" id="url" placeholder="https://example.com" autocomplete="url" required>
      <select id="pages">
        <option value="25">25</option><option value="50" selected>50</option><option value="100">100</option>
        <option value="250">250</option><option value="500">500</option>
      </select>
      <label class="chk"><input type="checkbox" id="ai" checked><span data-i="aiopt"></span></label>
      <label class="chk"><input type="checkbox" id="local"><span data-i="local"></span></label>
      <button id="go" type="submit" data-i="start"></button>
    </form>
    <div class="progress" id="prog"><div class="bar"><i id="barfill"></i></div><div class="ptext" id="ptext"></div></div>
    <div class="err" id="err"></div>
  </section>

  <section id="results">
    <div class="cards" id="cards"></div>
    <div class="toolbar">
      <div class="chips" id="chips"></div>
      <div>
        <a class="btn ghost" id="dl-html" data-i="dlhtml"></a>
        <a class="btn ghost" id="dl-pdf" data-i="dlpdf"></a>
        <a class="btn ghost" id="dl-json">JSON</a>
      </div>
    </div>
    <div class="layout">
      <div class="list" id="list"></div>
      <div class="detail" id="detail"><p class="m" data-i="pick"></p></div>
    </div>
    <div class="ai" id="ai-box" style="display:none"></div>
  </section>
</main>
<footer data-i="foot"></footer>
<script>
const TOKEN = __TOKEN__;
const T = {
 ar:{dir:"rtl",other:"English",title:"افحص موقعك في دقايق",sub:"حط رابط الموقع، ابدأ الفحص، وشوف المشاكل مترتبة حسب الأولوية وطريقة إصلاح كل واحدة.",
  start:"ابدأ الفحص",aiopt:"جاهزية الذكاء الاصطناعي",local:"موقع محلي (localhost)",crawling:"بيفحص الصفحات…",analyzing:"بيحلل النتايج…",
  req:"طلب",sec:"ثانية",health:"مؤشر الصحة",pages:"صفحات",indexable:"قابلة للفهرسة",crit:"حرجة",high:"عالية",med:"متوسطة",low:"منخفضة/معلومة",
  all:"الكل",dlhtml:"تقرير HTML",dlpdf:"تقرير PDF",pick:"اختار مشكلة من القايمة عشان تشوف سببها وإزاي تصلحها.",
  why:"ليه مهمة",fix:"إزاي تصلحها",verify:"إزاي تتأكد إنها اتحلت",urls:"صفحات متأثرة",source:"المرجع",prio:"الأولوية",
  none:"مفيش مشاكل في الفلتر ده 🎉",ai:"محركات الإجابة بالذكاء الاصطناعي",ready:"جاهزية الموقع",aiNote:"ده بيقيس هل ChatGPT وGemini وغيرهم يقدروا يوصلوا للموقع ويقروه. الظهور الفعلي في الإجابات بيتقاس بس من اختبارات AI Tracker المسجلة.",
  pdfFail:"مفيش متصفح Edge/Chrome للـ PDF؛ هيتفتح التقرير HTML واطبعه كـ PDF.",busy:"فيه فحص شغال دلوقتي.",
  foot:"Optivance نسخة تجريبية (Beta). النتائج ملاحظات من فحص محدود ومش بيانات ترتيب أو زيارات.",affected:"متأثرة"},
 en:{dir:"ltr",other:"عربي",title:"Audit your site in minutes",sub:"Paste a URL, start the audit, and get issues ordered by priority with how to fix each one.",
  start:"Start audit",aiopt:"AI readiness",local:"Local site (localhost)",crawling:"Crawling pages…",analyzing:"Analyzing results…",
  req:"requests",sec:"s",health:"Health index",pages:"Pages",indexable:"Indexable",crit:"Critical",high:"High",med:"Medium",low:"Low/Info",
  all:"All",dlhtml:"HTML report",dlpdf:"PDF report",pick:"Pick an issue to see why it matters and how to fix it.",
  why:"Why it matters",fix:"How to fix",verify:"How to verify",urls:"Affected pages",source:"Reference",prio:"Priority",
  none:"No issues in this filter 🎉",ai:"AI answer engines",ready:"Site readiness",aiNote:"This measures whether ChatGPT, Gemini and others can reach and read the site. Actual appearance in answers is measured only by recorded AI Tracker tests.",
  pdfFail:"No Edge/Chrome found for PDF; opening the HTML report, print it as PDF.",busy:"An audit is already running.",
  foot:"Optivance is in beta. Results are observations from a bounded crawl, not ranking or traffic data.",affected:"affected"}
};
let lang = (navigator.language||"ar").startsWith("ar") ? "ar" : "en";
let job = null, data = null, filter = "all", sel = null;
const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
function applyLang(){
  const L = T[lang]; document.documentElement.lang = lang; document.documentElement.dir = L.dir;
  document.querySelectorAll("[data-i]").forEach(el => { const k = el.dataset.i; if (L[k]) el.textContent = L[k]; });
  $("lang").textContent = L.other; if (data) render();
}
$("lang").onclick = () => { lang = lang === "ar" ? "en" : "ar"; applyLang(); };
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
    $("ptext").textContent = (L[j.stage]||j.stage) + " " + p.requests + " " + L.req + " · " + Math.round(p.elapsed_seconds) + " " + L.sec; }
  if (j.status === "running") return setTimeout(poll, 900);
  if (j.status === "failed") return fail(j.error);
  $("barfill").style.width = "100%"; setTimeout(() => $("prog").style.display = "none", 500); $("go").disabled = false;
  data = j; render();
}
function render(){
  const L = T[lang], s = data.summary, c = s.severity_counts;
  $("results").style.display = "block";
  $("cards").innerHTML = [
    [L.health, s.health_index, ""], [L.pages, s.pages_crawled, ""], [L.indexable, s.indexable_pages, ""],
    [L.crit, c.Critical||0, "crit"], [L.high, c.High||0, "high"], [L.med, c.Medium||0, ""], [L.low, (c.Low||0)+(c.Informational||0), ""]
  ].map(([l,v,k]) => `<div class="card ${k}"><div class="v">${esc(v)}</div><div class="l">${esc(l)}</div></div>`).join("");
  const counts = {all:data.findings.length}; data.findings.forEach(f => counts[f.priority] = (counts[f.priority]||0)+1);
  $("chips").innerHTML = ["all","P1","P2","P3","P4"].map(k => `<button class="chip ${filter===k?"on":""}" data-k="${k}">${k==="all"?L.all:k} (${counts[k]||0})</button>`).join("");
  $("chips").querySelectorAll("button").forEach(b => b.onclick = () => { filter = b.dataset.k; render(); });
  const rows = data.findings.filter(f => filter === "all" || f.priority === filter);
  $("list").innerHTML = rows.length ? rows.map((f,i) => `<div class="row ${sel===f.finding_id?"sel":""}" data-id="${esc(f.finding_id)}">
     <span class="p ${esc(f.priority)}">${esc(f.priority)}</span><div><div class="t" dir="auto">${esc(f.finding_title)}</div>
     <div class="m"><span class="sev ${esc(f.severity)}">${esc(f.severity)}</span> · ${esc(f.category)} · ${esc(f.affected_url_count||1)} ${L.affected}</div></div></div>`).join("")
     : `<div class="row">${L.none}</div>`;
  $("list").querySelectorAll(".row[data-id]").forEach(r => r.onclick = () => { sel = r.dataset.id; render(); });
  const f = data.findings.find(x => x.finding_id === sel);
  if (f){
    const mv = (f.evidence||{}).measured_values||{}; const urls = (mv.sample_urls || (f.affected_url && f.affected_url!=="sitewide" ? [f.affected_url] : [])).slice(0,12);
    const pc = f.priority_components||{};
    $("detail").innerHTML = `<div><span class="p ${esc(f.priority)}">${esc(f.priority)}</span> <span class="sev ${esc(f.severity)}">${esc(f.severity)}</span></div>
     <h2 dir="auto">${esc(f.finding_title)}</h2>
     <h3>${L.why}</h3><p dir="auto">${esc(f.description)}</p>
     <h3>${L.fix}</h3><p dir="auto">${esc(f.recommendation)}</p>
     <h3>${L.verify}</h3><p dir="auto">${esc(f.verification_method)}</p>
     ${urls.length?`<h3>${L.urls} (${esc(f.affected_url_count||urls.length)})</h3><ul>${urls.map(u=>`<li><code>${esc(u)}</code></li>`).join("")}</ul>`:""}
     <h3>${L.prio}</h3><p class="m">score ${esc(f.priority_score)} = ${esc(pc.severity_x_confidence)} + ${esc(pc.impact_bonus)} + ${esc(pc.reach_bonus)} ${esc(pc.effort_penalty)}</p>
     ${f.source_reference_url?`<h3>${L.source}</h3><p><code>${esc(f.source_reference_url)}</code></p>`:""}`;
  } else { $("detail").innerHTML = `<p class="m">${L.pick}</p>`; }
  const q = "?t=" + encodeURIComponent(TOKEN) + "&lang=" + lang;
  $("dl-html").href = `/api/jobs/${job}/report.html${q}`; $("dl-json").href = `/api/jobs/${job}/audit.json${q}`;
  $("dl-pdf").href = "#"; $("dl-pdf").onclick = async e => { e.preventDefault();
    const r = await fetch(`/api/jobs/${job}/report.pdf${q}`);
    if (r.ok){ const b = await r.blob(); const a = document.createElement("a"); a.href = URL.createObjectURL(b); a.download = "optivance-report.pdf"; a.click(); }
    else { alert(L.pdfFail); window.open(`/api/jobs/${job}/report.html${q}`, "_blank"); } };
  if (data.ai){
    const a = data.ai;
    $("ai-box").style.display = "block";
    $("ai-box").innerHTML = `<h2>${L.ai} — ${L.ready}: ${esc(a.readiness_score)}/100</h2><p class="note">${L.aiNote}</p>
      <div class="eng">${Object.entries(a.engines||{}).map(([k,v]) => `<span class="${esc(v.status)}">${esc(k)}: ${esc(v.status)}</span>`).join("")}</div>
      <ul>${(a.priorities||[]).slice(0,8).map(p => `<li>${esc(p.fix)}</li>`).join("")}</ul>`;
  } else { $("ai-box").style.display = "none"; }
}
applyLang();
</script>
</body>
</html>
"""


def render_ui(*, token: str, version: str) -> str:
    return _PAGE.replace("__TOKEN__", json.dumps(token)).replace("__VERSION__", html.escape(version))
