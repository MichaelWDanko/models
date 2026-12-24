import {$, count, table} from "../report.js";
import {chapters} from "../chapters.js";
import {models} from "../metrics.js";
import {usage} from "../usage.js";

const total=k=>usage.reduce((n,r)=>n+r[k],0);
const fresh=total("fresh"), cached=total("cached"), generated=total("generated");
$("#token-report").innerHTML=`
 <div class="ledger">${[["Fresh input",fresh],["Generated",generated],["Reused input",cached],["Local requests",total("calls")]].map(([k,v])=>`<div><strong>${count(v)}</strong>${k}</div>`).join("")}</div>
 <details id="phase-usage"><summary>Token counts by research phase</summary>
 <p class="swipe">Scroll across for all counts →</p>
 ${table({caption:"Includes unsuccessful answers, repeats and diagnostics from completed runs. We counted the shared Gemma trials once under Agent reliability. Hardware projections reused existing results.",
 columns:["Phase","Turns","Requests","Fresh input","Cached input","Generated"],
 rows:[...usage.map((u,i)=>[`<a href="../research/#phase-${i+1}">${chapters[i].title}</a>`,...[u.turns,u.calls,u.fresh,u.cached,u.generated].map(count)]),["Total",...["turns","calls","fresh","cached","generated"].map(k=>count(total(k)))]]})}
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
