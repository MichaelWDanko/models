import {$, $$, icon, count, decimal, pressed} from "../report.js";
import {models} from "../metrics.js";

const pct = (n,d) => (100*n/d).toFixed(1) + "%";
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
