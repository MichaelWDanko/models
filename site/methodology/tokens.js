import {$, count, table} from "../report.js";
import {chapters} from "../chapters.js";
import {models} from "../metrics.js";
import {usage} from "../usage.js";
import {total, fresh, cached, generated, localTokens, codex, codexTokens, studyTokens, studyMillions} from "../usage-totals.js";

$("#token-report").innerHTML=`
 <p>I calculated the study’s <strong>${studyMillions} tokens</strong> by adding the usage recorded by the local model servers and Codex.</p>
 <dl class="ledger">
   <div><dt>Local benchmarks</dt><dd>${count(localTokens)}</dd></div>
   <div><dt>Research with Codex</dt><dd>${count(codexTokens)}</dd></div>
   <div><dt>Total tokens</dt><dd>${count(studyTokens)}</dd></div>
 </dl>
 <p>Models read and write text in small pieces called <strong>tokens</strong>. A token can be a word, part of a word or punctuation. Both totals include fresh input, cached input and generated output. If a model reused the same instructions from its cache ten times, I counted those tokens on all ten requests.</p>
 <details id="input-output"><summary>Token counts by type</summary>
 <p class="swipe">Scroll across for all counts →</p>
 ${table({caption:"Fresh input is text the model processed from scratch. Cached input is text the model could reuse from an earlier request.",
 columns:["Source","Fresh input","Cached input","Generated","Total tokens"],
 rows:[["Local models",...[fresh,cached,generated,localTokens].map(count)],
       ["Codex",...[codex.fresh,codex.cached,codex.generated,codexTokens].map(count)],
       ["Total",...[fresh+codex.fresh,cached+codex.cached,generated+codex.generated,studyTokens].map(count)]]})}
 </details>
 <h3>Local benchmarks</h3>
 <p>I recorded <strong>${count(total("turns"))} turns</strong> and <strong>${count(total("calls"))} requests</strong> to the local models. I counted each test prompt and response as one turn, whether I sent the prompt directly or through the agent. A turn can take several requests, for example when the agent searches for an email and then asks the model to interpret the results.</p>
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
 <details><summary>How I counted local tokens</summary>
 <p>I used the runtime records from 301 completed groups of tests and the two-hour workday test, including requests after tool calls. I excluded setup, interrupted runs, runs I replaced and the earlier runtime audit.</p>
 <p>The local models used ${count(fresh+generated)} tokens of fresh input and generated output, plus ${count(cached)} tokens of cached input.</p>
 <p>The runtimes count tokens differently. The generated total includes ${count(total("knownReasoning"))} reported reasoning tokens. Some models indicated that they used reasoning without reporting a count, so the full number is unknown.</p></details>
 <h3>Research with Codex</h3>
 <p>GPT-6.3 Astra in Codex helped me design the study, write and run the tests, and analyze the results. I added <strong>${count(codex.main)} tokens</strong> from the main conversation and <strong>${count(codex.subagents)} tokens</strong> from 17 subagents. I excluded side conversations and work on this site.</p>
 <p>The research run lasted 48 hours and 2 minutes. During that time, Codex used ${count(codex.run)} tokens, including ${count(codex.runCached)} tokens of cached input. The full Codex total also includes planning before the run and the final response afterward.</p>`;
