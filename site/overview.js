import {$, count} from "./report.js";
import {total, localTokens} from "./usage-totals.js";
import "./landscape.js";

$("#turns").textContent = count(total("turns"));
$("#token-total").textContent = count(localTokens);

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
