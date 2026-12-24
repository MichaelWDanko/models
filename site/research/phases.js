import {$, icon, count, table} from "../report.js";
import {chapters} from "../chapters.js";
import {usage} from "../usage.js";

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
  document.title = c.title + " · Research phases · Local Models";
  jump.value=String(n);
  [...chapterLinks.children].forEach((a,i)=>{
    if (i===n-1) a.setAttribute("aria-current","step");
    else a.removeAttribute("aria-current");
  });
  $("#chapter").innerHTML = `
    <div class="small">Phase ${n} of ${chapters.length}</div>
    <h2 tabindex="-1">${c.question}</h2>
    <p class="lead">${c.takeaway}</p>
    <h3>Why this approach?</h3><p>${c.rationale}</p>
    <h3>${n===6?"How we estimated task times":"How we tested it"}</h3><p>${c.method}</p>
    ${table(c.table)}
    ${c.findings.map(f=>`<h3>${f.label}</h3><p>${f.text}</p>`).join("")}
    ${n===5?extraCaps:""}
    <h3>Limits of the evidence</h3><p>${c.limit}</p>
    <div class="decision"><h3>${n===6?"How to verify the projections":"Decision"}</h3><p>${c.decision}</p></div>
    ${n===6?'<a class="inline" href="../hardware/">Compare the hardware projections '+icon("right")+'</a>':""}
    <p class="caption">${u.calls ? count(u.calls)+" local model requests · "+count(u.fresh+u.generated)+" fresh input and generated tokens." : "This phase reused the measured results and required no additional inference."} <a href="../methodology/#tokens">Token breakdown</a></p>
    <div class="pager">
      <a class="text-link" href="${n===1?'../comparison/':'#phase-'+(n-1)}"><span class="back">${icon('right')}</span>${n===1?'Models':'Previous phase'}</a>
      <a class="button" href="${n===7?'../hardware/':'#phase-'+(n+1)}">${n===7?'Compare hardware':'Next phase'}${icon('right')}</a>
    </div>`;
}

function showPhase(initial = false) {
  const match = location.hash.match(/^#phase-([1-7])$/);
  if (location.hash && !match && !initial) return;
  chapter(match ? Number(match[1]) : 1);
  if (!match) return;
  const align = () => {
    if (location.hash !== match[0]) return;
    const target = matchMedia("(max-width: 800px)").matches ? $(".reader") : $("#chapter");
    target.scrollIntoView({block:"start"});
  };
  if (initial) {
    // Wait for the final type metrics before positioning a bookmarked chapter.
    document.fonts.ready.then(align);
  } else {
    align();
    $("#chapter h2").focus({preventScroll:true});
  }
}
chapterLinks.addEventListener("click", e => {
  const link = e.target.closest("a");
  if (link && link.hash === location.hash && !e.metaKey && !e.ctrlKey && !e.shiftKey) {
    e.preventDefault();
    showPhase();
  }
});
window.addEventListener("hashchange", () => showPhase());
showPhase(true);
