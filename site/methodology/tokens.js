import {$, count, table} from "../report.js";
import {chapters} from "../chapters.js";
import {models} from "../metrics.js";
import {usage} from "../usage.js";
import {total, fresh, cached, generated, localTokens} from "../usage-totals.js";

$("#token-report").innerHTML=`
 <p>Across ${count(total("turns"))} turns, the local models used <strong>${count(localTokens)} tokens</strong>, including ${count(cached)} tokens of cached input. I counted that input each time a model reused it.</p>
 <p>One turn covers a user message and the agent’s response. It can take several requests to the model, for example when the agent searches for an email and then asks the model to interpret the results.</p>
 <div class="ledger">${[["Fresh input",fresh],["Generated",generated],["Cached input",cached],["Local requests",total("calls")]].map(([k,v])=>`<div><strong>${count(v)}</strong>${k}</div>`).join("")}</div>
 <details id="phase-usage"><summary>Token counts by research phase</summary>
 <p class="swipe">Scroll across for all counts →</p>
 ${table({caption:"Includes unsuccessful answers, repeats and diagnostics from completed runs. I counted the shared Gemma trials once under Agent reliability. Hardware projections reused existing results.",
 columns:["Phase","Turns","Requests","Fresh input","Cached input","Generated"],
 rows:[...usage.map((u,i)=>[`<a href="../research/#phase-${i+1}">${chapters[i].title}</a>`,...[u.turns,u.calls,u.fresh,u.cached,u.generated].map(count)]),["Total",...["turns","calls","fresh","cached","generated"].map(k=>count(total(k)))]]})}
 </details>
 <details id="model-usage"><summary>Token counts by model</summary>
 <p class="swipe">Scroll across for all counts →</p>
 ${table({caption:"Each row covers 92 primary trials. The phase totals already include these requests. Gemma in llama.cpp reused the agent reliability trials.",
 columns:["Model","Requests","Tool calls","Fresh input","Cached input","Generated"],
 rows:models.map(m=>[m.name+" "+m.size+"<br><small>"+m.config+"</small>",...[m.requests,m.tools,m.fresh,m.cached,m.generated].map(count)])})}
 </details>
 <details><summary>How I counted tokens</summary>
 <p>Fresh input and generated output totaled ${count(fresh+generated)} tokens. That figure excludes cached input.</p>
 <p>I counted 301 completed groups of tests and the two-hour workday test, including requests after tool calls. I excluded setup, interrupted runs, runs I replaced, the earlier runtime audit and Codex activity.</p>
 <p>The runtimes count tokens differently. The generated total includes ${count(total("knownReasoning"))} reported reasoning tokens. Some models indicated that they used reasoning without reporting a count, so the full number is unknown.</p></details>`;
