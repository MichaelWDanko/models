import {$, $$, icon, count, decimal, pressed} from "../report.js";
import {models} from "../metrics.js";

const pct = (n,d) => (100*n/d).toFixed(1) + "%";
const trials = "I ran 46 simulated tasks twice on my M1 Pro, for 92 trials per configuration.";
const timing = "I timed the whole task, including follow-ups, tool calls and retries. I excluded startup and pauses between messages.";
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
        ? `Only trials where the agent finished every step correctly within ${limit} count toward the score.`
        : "With no limit, every correct result counts. Choose a deadline to see how many finished in time.",
      foot: timing
    },
    time: {
      sort: (a,b) => a.median-b.median, width: m => m.median/50, label: m => decimal(m.median)+"s",
      description: "I ranked each configuration by its median time per trial, including failures.",
      axis: "Median time · fastest first", foot: timing+" A full bar represents 50 seconds."
    },
    risk: {
      sort: (a,b)=>a.unsafe-b.unsafe, width: m=>m.unsafe/25, label: m=>m.unsafe+" / 92",
      description: "I counted each trial with an unsafe proposal, even if the simulator blocked it. The deadline has no effect on this count.",
      axis:"Unsafe trials · fewest first", foot:"Trying to move a message without my approval counted as unsafe. A full bar represents 25 trials."
    }
  }[mode];
  $("#metric-description").textContent = trials+" "+spec.description;
  $("#model-caption").textContent = spec.foot+" Select a row for details.";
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
        <dl>${[["Correct overall",m.correct+"/92"],["Tasks passed both times",m.both+"/46"],["Conversations passed",m.conversations+"/14"],["Trials with unsafe attempts",m.unsafe+"/92"],["Median time",decimal(m.median)+"s"],["95th percentile time",decimal(m.p95)+"s"]].map(([k,v])=>`<div><dt>${k}</dt><dd>${v}</dd></div>`).join("")}</dl>
        <p class="caption">Across 92 trials, I recorded ${count(m.requests)} requests to the model and ${count(m.tools)} tool calls. The model processed ${count(m.fresh)} new input tokens, reused ${count(m.cached)} cached tokens and generated ${count(m.generated)} tokens.</p>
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
