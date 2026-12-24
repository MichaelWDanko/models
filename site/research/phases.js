import {$, icon, count, table} from "../report.js";
import {chapters} from "../chapters.js";
import {usage} from "../usage.js";

const chapterLinks = $("#chapter-links");
const jump = $("#jump");
chapterLinks.innerHTML = chapters.map((c,i)=>`<a href="#phase-${i+1}">${c.title}${icon("chevron")}</a>`).join("");
jump.innerHTML = chapters.map((c,i)=>`<option value="${i+1}">${c.title}</option>`).join("");
jump.addEventListener("change",()=>{location.hash="phase-"+jump.value});
const extraCaps = `<details><summary>How the three models used their output limits</summary>
<p>I kept the context window at 65,536 tokens and ran the same six tasks in Hermes at each output limit. Each cell shows tasks passed and total tokens generated. The limit applies to each request, so the total can exceed it.</p>${table({
  caption:"After two interruptions, I combined the completed groups for the GPT-OSS test at 8,192 tokens. These follow-up tests used selected tasks.",
  columns:["Model","1,536","4,096","8,192"],
  rows:[["Muse · low","6/6 · 2,911","6/6 · 2,780","6/6 · 2,893"],["Gemma · thinking on","2/6 · 2,038","2/6 · 4,192","2/6 · 4,362"],["GPT-OSS · medium","3/6 · 13,118","3/6 · 12,600","3/6 · 12,636"]]
})}
<p>Muse used at most 340 tokens per request. When I raised the limit from 1,536 to 4,096, Gemma used 3,538 reasoning tokens across 21 turns, up from 1,537. It took 66.7 seconds longer and completed two more approved actions, but its overall score stayed the same.</p>
<p>In a separate test with thinking mode off, Gemma used all 8,192 tokens and still missed all three targets. That replay added about 35 minutes. In one follow-up test at 16,384 tokens, GPT-OSS used at most 1,115 per request and failed to forward the message.</p></details>`;
function paragraphs(content) {
  const lines=Array.isArray(content) ? content : [content];
  return lines.map(line=>`<p>${line}</p>`).join("");
}

function chapter(n) {
  const c=chapters[n-1], u=usage[n-1];
  document.title = c.title + " · Research phases · Local Models";
  jump.value=String(n);
  [...chapterLinks.children].forEach((a,i)=>{
    if (i===n-1) a.setAttribute("aria-current","step");
    else a.removeAttribute("aria-current");
  });
  const tokens = u.calls
    ? `${count(u.calls)} local model requests · ${count(u.fresh+u.generated)} fresh input and generated tokens. The model requests also reused ${count(u.cached)} cached input tokens.`
    : "I used the existing test results for these estimates, so this phase required no new model requests.";
  const article=$("#chapter");
  article.dataset.phase=String(n);
  article.innerHTML = `
    <div class="small">Phase ${n} of ${chapters.length}</div>
    <h2 tabindex="-1">${c.question}</h2>
    ${n===1 ? `<p class="lead">${c.takeaway}</p>` : `<p class="takeaway"><strong>Takeaway</strong> ${c.takeaway}</p>`}
    ${c.example ? `<p>${c.example.setup}</p><blockquote>${c.example.quote}</blockquote><p>${c.example.result}</p>` : ""}
    <h3>${c.rationaleTitle}</h3>${paragraphs(c.rationale)}
    <h3>${c.methodTitle ?? "How I tested it"}</h3>${paragraphs(c.method)}
    ${c.tableTitle ? `<h3>${c.tableTitle}</h3><p>${c.tableIntro}</p>` : ""}
    ${table(c.table)}
    ${c.findings.map(f=>`<h3>${f.label}</h3><p>${f.text}</p>`).join("")}
    ${n===5?extraCaps:""}
    ${c.technical ? `<details><summary>${c.technical.title}</summary>${paragraphs(c.technical.text)}</details>` : ""}
    <details><summary>Study limitations</summary>${paragraphs(c.limit)}</details>
    <details><summary>Token usage</summary><p class="caption">${tokens} <a href="../methodology/#tokens">Token breakdown</a></p></details>
    <div class="decision"><h3>${c.decisionTitle ?? "What I took forward"}</h3>${paragraphs(c.decision)}</div>
    ${n===6 || n===7 ? '<a class="inline" href="../hardware/">Compare the hardware projections '+icon("right")+'</a>' : ""}
    <div class="pager">
      <a class="text-link" href="${n===1?'../comparison/':'#phase-'+(n-1)}"><span class="back">${icon('right')}</span>${n===1?'Models':'Previous phase'}</a>
      <a class="button" href="${n===7?'../conclusion/':'#phase-'+(n+1)}">${n===7?'Read conclusion':'Next phase'}${icon('right')}</a>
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
