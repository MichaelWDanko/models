import {$, count} from "./report.js";
import {usage} from "./usage.js";
import "./landscape.js";

$("#turns").textContent = count(usage.reduce((sum, row) => sum + row.turns, 0));

// Keep bookmarks from the single-page report working under either hosting path.
function followBookmark() {
  const hash = location.hash;
  if (/^#phase-[1-7]$/.test(hash)) location.replace("./research/" + hash);
  else if (/^#(tokens|prefill|workday|study-tools|task-timing|phase-usage|model-usage)$/.test(hash)) {
    location.replace("./methodology/" + hash);
  } else if (/^#model-[a-z0-9-]+$/.test(hash)) {
    location.replace("./comparison/" + hash);
  } else {
    const path = new Map([
      ["#models", "comparison/"], ["#phases", "research/"],
      ["#hardware", "hardware/"], ["#methodology", "methodology/"]
    ]).get(hash);
    if (path) location.replace("./" + path);
  }
}
followBookmark();
window.addEventListener("hashchange", followBookmark);
