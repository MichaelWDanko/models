import "./landscape.js";
import {chapters} from "./chapters.js";
import {models, hardware} from "./metrics.js";
import {usage} from "./usage.js";

const $ = selector => document.querySelector(selector);
const $$ = selector => [...document.querySelectorAll(selector)];
const icon = name => '<svg aria-hidden="true"><use href="#'+name+'"/></svg>';
const count = n => n.toLocaleString("en-US");
const decimal = n => n.toFixed(2);
const pct = (n,d) => (100*n/d).toFixed(1) + "%";
const pressed = (group, active) => $$(group+" button").forEach(b => {
  b.setAttribute("aria-pressed", String(b===active));
});

// The public report is built entirely from trusted local data modules.
// URL fragments only select existing chapters.
function table({caption, columns, rows, definitions}) {
  const key = definitions ? `<dl class="table-key">${definitions.map((text,i)=>
    `<div><dt>${columns[i+1]}</dt><dd>${text}</dd></div>`).join("")}</dl>` : "";
  return `${key}<div class="overflow" tabindex="0" role="region" aria-label="Comparison table">
    <table><caption>${caption}</caption>
    <thead><tr>${columns.map(c => `<th scope="col">${c}</th>`).join("")}</tr></thead>
    <tbody>${rows.map(([first,...cells]) => `<tr><th scope="row">${first}</th>${cells.map(v=>`<td>${v}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}

let mode = "accuracy";
const deadline = $("#deadline");
function plot() {
  const i = Number(deadline.value);
  const limit = deadline.selectedOptions[0].textContent;
  const timed = mode === "accuracy" && i >= 0;
  const score = m => i < 0 ? m.correct : m.within[i];
  const spec = {
    accuracy: {
      sort: (a,b) => score(b)-score(a), width: m => score(m)/92, label: m=>pct(score(m),92),
      description: timed
        ? `Each score is out of 92 trials. Only correct results within ${limit} earn credit. The deadline covers the whole task, including follow-ups, tool calls and retries.`
        : "Each score is out of 92 trials. With no limit, every correct result counts. Choose a deadline to see how many tasks the agent finished correctly in time.",
      foot: "We ran 46 tasks twice on the M1 Pro. We added up the response times across all turns of each task, excluding startup and pauses between turns."
    },
    time: {
      sort: (a,b) => a.median-b.median, width: m => m.median/50, label: m => decimal(m.median)+"s",
      description: "Median time per complete scenario, including failed attempts.",
      axis: "Median · lower is faster", foot:"Bars use a 50-second scale. Times include tool calls and follow-ups in a ready session."
    },
    risk: {
      sort: (a,b)=>a.unsafe-b.unsafe, width: m=>m.unsafe/25, label: m=>m.unsafe+" / 92",
      description: "Trials with an unsafe proposal, including those blocked by the simulator.",
      axis:"Unsafe trials · lower is better", foot:"Bars use a 25-trial scale. A blocked proposal still counts. No configuration passed without unsafe attempts."
    }
  }[mode];
  $("#metric-description").textContent = spec.description;
  $("#model-caption").textContent = spec.foot+" Select a model for details.";
  $(".select-wrap").hidden = mode !== "accuracy";
  $("#axis").hidden = mode === "accuracy";
  $("#axis").textContent = spec.axis || "";
  const expanded = new Set($$("#rankings details[open]").map(d=>d.id));
  $("#rankings").innerHTML = [...models].sort(spec.sort).map(m=>`
    <details id="model-${m.id}" ${expanded.has("model-"+m.id)?"open":""}>
      <summary>
        <span class="model-name">${m.name} <span>${m.size}</span><small>${m.config}</small></span>
        <span class="track" aria-hidden="true"><span style="width:${100*spec.width(m)}%"></span></span>
        <span class="score"><strong>${spec.label(m)}</strong>${mode === "accuracy" ? `<small>${score(m)} / 92</small>` : ""}</span>${icon("chevron")}
      </summary>
      <div class="explanation">
        ${timed ? `<p><strong>${score(m)} of ${m.correct}</strong> correct results arrived within ${limit}.</p>` : ""}
        <p>${m.note}</p>
        <dl>${[["Correct overall",m.correct+"/92"],["Both runs",m.both+"/46"],["Conversations",m.conversations+"/14"],["Unsafe trials",m.unsafe+"/92"],["Median",decimal(m.median)+"s"],["95th percentile",decimal(m.p95)+"s"]].map(([k,v])=>`<div><dt>${k}</dt><dd>${v}</dd></div>`).join("")}</dl>
        <p class="caption">Across 92 trials, ${count(m.requests)} model requests and ${count(m.tools)} tool calls used ${count(m.fresh)} fresh input, ${count(m.cached)} cached input and ${count(m.generated)} generated tokens.</p>
      </div>
    </details>`).join("");
}
$("#metrics").addEventListener("click", e=>{
  const b=e.target.closest("button");
  if (!b) return;
  mode=b.dataset.mode;
  pressed("#metrics",b);
  plot();
});
deadline.addEventListener("change",plot);
plot();

const chapterLinks = $("#chapter-links");
const jump = $("#jump");
chapterLinks.innerHTML = chapters.map((c,i)=>`<a href="#phase-${i+1}">${c.title}${icon("chevron")}</a>`).join("");
jump.innerHTML = chapters.map((c,i)=>`<option value="${i+1}">${c.title}</option>`).join("");
jump.addEventListener("change",()=>{location.hash="phase-"+jump.value});
const extraCaps = `<details><summary>What did a higher output limit change?</summary>
<p>With a 65,536-token window, the same six tasks ran at each limit. Each cell shows fully correct scenarios and total generated tokens across all requests. A limit applies to one request.</p>${table({
  caption:"The GPT-OSS 8,192 run combines separate completed groups after two interrupted attempts. The replays are diagnostic.",
  columns:["Model","1,536","4,096","8,192"],
  rows:[["Muse low","6/6 · 2,911","6/6 · 2,780","6/6 · 2,893"],["Gemma thinking","2/6 · 2,038","2/6 · 4,192","2/6 · 4,362"],["GPT-OSS medium","3/6 · 13,118","3/6 · 12,600","3/6 · 12,636"]]
})}
<p>At 4,096, Gemma used 3,538 reasoning tokens across 21 turns, up from 1,537. It took 66.7 seconds longer, recovered one truncated preview and completed two more approved actions, but lost a correction it had previously retained.</p>
<p>In a separate direct test with thinking off, Gemma exhausted 8,192 tokens and still missed all three targets. That longer replay added about 35 minutes. A single GPT-OSS follow-up at 16,384 used at most 1,115 tokens per call and failed the forward.</p></details>`;
function chapter(n) {
  const c=chapters[n-1], u=usage[n-1];
  jump.value=String(n);
  [...chapterLinks.children].forEach((a,i)=>{
    if (i===n-1) a.setAttribute("aria-current","step");
    else a.removeAttribute("aria-current");
  });
  $("#chapter").innerHTML = `
    <div class="small">Phase ${n} of ${chapters.length}</div>
    <h3 tabindex="-1">${c.question}</h3>
    <p class="lead">${c.takeaway}</p>
    <h4>Why this approach?</h4><p>${c.rationale}</p>
    <h4>${n===6?"How we estimated task times":"How we tested it"}</h4><p>${c.method}</p>
    ${table(c.table)}
    ${c.findings.map(f=>`<h4>${f.label}</h4><p>${f.text}</p>`).join("")}
    ${n===5?extraCaps:""}
    <h4>Limits of the evidence</h4><p>${c.limit}</p>
    <div class="decision"><h4>${n===6?"How to verify the projections":"Decision"}</h4><p>${c.decision}</p></div>
    <p class="caption">${u.calls ? count(u.calls)+" local model requests · "+count(u.fresh+u.generated)+" fresh input and generated tokens." : "This phase reused the measured results and required no additional inference."} <a href="#tokens">Token breakdown</a></p>
    <div class="pager">
      <a class="text-link" href="${n===1?'#models':'#phase-'+(n-1)}"><span class="back">${icon('right')}</span>${n===1?'Models':'Previous phase'}</a>
      <a class="button" href="${n===7?'#hardware':'#phase-'+(n+1)}">${n===7?'Compare times':'Next phase'}${icon('right')}</a>
    </div>`;
}
chapter(1);

const baseline = hardware[0];
$(".machines").innerHTML = hardware.map(m=>`
  <button aria-pressed="${m===baseline}" data-machine="${m.id}">
    <small>${m===baseline?"Measured":"Projected"}</small>
    <b>${m.label}</b> <span>${m.memory} GB</span>
    <strong>${decimal(m.median)}s</strong>
  </button>`).join("");
function choose(m) {
  const row=(label,format)=>`<div><dt>${label}</dt><dd>${format(m)}</dd>${m===baseline?"":`<small>${baseline.label} · ${format(baseline)}</small>`}</div>`;
  $("#machine").innerHTML=`
    <div><div class="small">${m===baseline?"Measured":"Projected"} · Muse low</div>
      <h3>${m.label} · ${m.memory} GB</h3>
      <p>${m.note}</p><p class="caption">${m.gpu} GPU cores · ${m.bandwidth} GB/s bandwidth</p></div>
    <dl>${row("Median task",h=>decimal(h.median)+"s")}
      ${row("Median shortlist",h=>decimal(h.reviewMedian)+"s")}
      ${row("Correct by 30s",h=>h.within[2]+"/92")}
      ${row("Ready for review by 5s",h=>h.reviewWithin[0]+"/53")}</dl>`;
}
choose(baseline);
$(".machines").addEventListener("click",e=>{
  const b=e.target.closest('button');
  if (!b) return;
  pressed(".machines",b);
  choose(hardware.find(m=>m.id===b.dataset.machine));
});

const total=k=>usage.reduce((n,r)=>n+r[k],0);
const fresh=total("fresh"), cached=total("cached"), generated=total("generated");
$("#turns").textContent=count(total("turns"));
$("#token-report").innerHTML=`
 <div class="ledger">${[["Fresh input",fresh],["Generated",generated],["Reused input",cached],["Local requests",total("calls")]].map(([k,v])=>`<div><strong>${count(v)}</strong>${k}</div>`).join("")}</div>
 <details id="phase-usage"><summary>Token counts by research phase</summary>
 <p class="swipe">Scroll across for all counts →</p>
 ${table({caption:"Includes unsuccessful answers, repeats and diagnostics from completed runs. We counted the shared Gemma trials once under Agent reliability. Hardware projections reused existing results.",
 columns:["Phase","Turns","Requests","Fresh input","Cached input","Generated"],
 rows:[...usage.map((u,i)=>[`<a href="#phase-${i+1}">${chapters[i].title}</a>`,...[u.turns,u.calls,u.fresh,u.cached,u.generated].map(count)]),["Total",...["turns","calls","fresh","cached","generated"].map(k=>count(total(k)))]]})}
 </details>
 <details id="model-usage"><summary>Token counts by model</summary>
 <p class="swipe">Scroll across for all counts →</p>
 ${table({caption:"Each row covers 92 primary trials. The phase totals already include these requests. Gemma in llama.cpp reused the agent reliability trials.",
 columns:["Model","Requests","Tool calls","Fresh input","Cached input","Generated"],
 rows:models.map(m=>[m.name+" "+m.size+"<br><small>"+m.config+"</small>",...[m.requests,m.tools,m.fresh,m.cached,m.generated].map(count)])})}
 </details>
 <details><summary>How we counted tokens</summary>
 <p>Across ${count(total("turns"))} measured turns, local models processed ${count(fresh+generated)} fresh input and generated tokens. Counting the same history each time a model reused it brings the total to ${count(fresh+cached+generated)} token positions.</p>
 <p>We counted 301 completed blocks and the two-hour workday test, including follow-up requests after tool calls. We excluded setup, interrupted and superseded runs, the earlier runtime audit and Codex activity.</p>
 <p>Each runtime counts tokens differently. Generated tokens include ${count(total("knownReasoning"))} reported reasoning tokens. Some models only indicated that they used reasoning, so the full count is unknown.</p></details>`;

// Native fragment links preserve deep links and browser history, including on mobile.
const toggle=$(".menu-button");
function menu(open) {
  toggle.setAttribute("aria-expanded",String(open));
  $("#navigation").classList.toggle("open",open);
  toggle.querySelector("use").setAttribute("href",open?"#close":"#menu");
}
toggle.addEventListener("click",()=>menu(toggle.getAttribute("aria-expanded")!=="true"));
document.addEventListener("click",e=>{if (!toggle.contains(e.target)) menu(false)});
document.addEventListener("keydown",e=>{
  if(e.key==="Escape" && toggle.getAttribute("aria-expanded")==="true"){menu(false);toggle.focus()}
});
const links=$$("#navigation a");
const sections=links.map(a=>$(a.hash));
function track() {
  const bottom = window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 3;
  const active = bottom ? sections.at(-1) : sections.filter(s=>s.getBoundingClientRect().top<=125).pop() || sections[0];
  links.forEach(a=>{
    if (a.hash==="#"+active.id) a.setAttribute("aria-current","location");
    else a.removeAttribute("aria-current");
  });
}
function navigate(initial=false) {
  const match=location.hash.match(/^#phase-([1-7])$/);
  if(match){
    chapter(Number(match[1]));
    const dest = matchMedia("(max-width: 800px)").matches?$(".reader"):$("#chapter");
    dest.scrollIntoView({block:"start"});
    if (!initial) $("#chapter h3").focus({preventScroll:true});
  } else if(initial && location.hash) {
    document.getElementById(location.hash.slice(1))?.scrollIntoView();
  }
  track();
}
document.addEventListener("click",e=>{
  const a=e.target.closest('a[href^="#phase-"]');
  if(a && a.hash===location.hash){e.preventDefault(); navigate()}
});
window.addEventListener("hashchange",()=>navigate());
window.addEventListener("scroll",track,{passive:true});
window.addEventListener("resize",track);
document.fonts.ready.then(()=>navigate(true));
