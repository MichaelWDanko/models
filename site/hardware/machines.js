import {$, decimal, pressed} from "../report.js";
import {hardware} from "../metrics.js";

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
      <h2>${m.label} · ${m.memory} GB</h2>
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
