// Run against a local preview or the Pages project URL. No provider access.
const assert = require("node:assert/strict");
const {chromium, webkit} = require("playwright");
const base = new URL(process.argv[2] || "http://127.0.0.1:18647/");
if (!base.pathname.endsWith("/")) base.pathname += "/";
const routes = {overview:"./", methodology:"methodology/", models:"comparison/", phases:"research/", hardware:"hardware/", conclusion:"conclusion/"};
const route = id => new URL(routes[id], base).href;
const purchaseCopy = /\$\s*\d|\b(?:prices?|pricing|buy|buying|purchase|upgrade|premium|keep the (?:M1 Pro|existing Mac))\b/i;

async function check(browser, width) {
  const mobile = width <= 800;
  const page = await browser.newPage({
    viewport: {width, height: width < 600 ? 844 : 1024},
    isMobile: width <= 1024, hasTouch: width <= 1024
  });
  page.setDefaultTimeout(7000);
  const problems = [];
  page.on("pageerror", e => problems.push(e.message));
  page.on("response", r => { if (r.status() >= 400) problems.push(r.url()) });
  const text = s => page.locator(s).textContent();
  const fits = async () => assert(await page.evaluate(() =>
    document.documentElement.scrollWidth <= innerWidth
  ), "Horizontal overflow at " + width + " on " + page.url());
  const ready = async (id, hash) => {
    await page.waitForURL(u => u.origin + u.pathname === route(id) && (hash === undefined || u.hash === hash));
    await page.waitForSelector("main > section#"+id+" h1");
    await page.evaluate(() => document.fonts.ready);
    const links = await page.locator("#navigation a").evaluateAll(as =>
      as.map(a => [a.dataset.page, a.href.split("#")[0], a.getAttribute("aria-current")]));
    assert.deepEqual(links, Object.keys(routes).map(key => [key,route(key),key === id ? "page" : null]));
    assert.equal(await page.getAttribute(".menu-button","aria-expanded"),"false");
    assert.equal(await page.locator("main h1").count(),1);
    assert.equal(await page.locator(".line,#replicate").count(),0);
    assert.doesNotMatch(await text("main"), purchaseCopy);
    for (const label of await page.locator('aside a,#chapter-links a,#jump option,#phase-usage a').allTextContents()) {
      assert.doesNotMatch(label.trim(),/^\d/);
    }
    assert(await page.evaluate(() => {
      const ids = Array.from(document.querySelectorAll("[id]"), e=>e.id);
      return ids.length === new Set(ids).size;
    }), "Duplicate IDs on "+page.url());
    // Going to the bottom of the document must never reveal a second report page.
    const sections = await page.evaluate(async () => {
      const top = scrollY;
      scrollTo({top:document.documentElement.scrollHeight,behavior:"instant"});
      await new Promise(requestAnimationFrame);
      const ids = Array.from(document.querySelectorAll("main > section"), section => section.id);
      scrollTo({top,behavior:"instant"});
      return ids;
    });
    assert.deepEqual(sections,[id]);
    await fits();
  };
  const visibleAnchor = selector => page.waitForFunction(s => {
    const top = document.querySelector(s)?.getBoundingClientRect().top;
    return top >= document.querySelector("header").getBoundingClientRect().bottom - 1 && top < innerHeight - 32;
  },selector);
  const navigate = async id => {
    if (mobile) await page.click(".menu-button");
    await page.click('#navigation a[data-page="'+id+'"]');
    await ready(id);
  };
  await page.goto(route("overview"));
  await ready("overview");
  assert.match(await text("#overview .hero"), /my Mac.*cloud-based AI assistants.*my data.*capable, reliable and responsive.*computer I already owned.*newer hardware/s);
  assert.doesNotMatch(await text("#overview .hero"), /M1 Pro|32 GB|10-core CPU|14-core GPU|\bwe\b/i);
  assert.deepEqual(await page.locator(".hero .actions a").evaluateAll(links =>
    links.map(a=>[a.className, a.textContent.trim(), a.href])), [
    ["button", "How I tested", route("methodology")],
    ["text-link", "Read the findings", route("phases")+"#phase-1"]
  ]);
  assert.doesNotMatch(await text(".stats"), /Research time|48h/);
  assert.equal(await text("#turns"), "3,511");
  assert.equal(await text("#token-total"), "227.8 million");
  assert.match(await text(".stats a:has(#token-total)"), /Tokens \(local \+ Codex\)/);
  assert(await page.locator("#token-total").evaluate(el => el.offsetHeight <= Math.ceil(parseFloat(getComputedStyle(el).lineHeight))),
    "Wrapped token count at " + width);
  await page.click(".hero .button");
  await ready("methodology");
  assert.equal(await text("#methodology h1"), "How I tested");
  assert.doesNotMatch(await text("#methodology"), /\b(we|our)\b/i);
  assert.match(await text("#methodology .questions"), /Capability.*Reliability.*Responsiveness/s);
  assert.match(await text("#why-email"), /paid invoices.*cutoff date.*approval.*simulated accounts/s);
  assert.match(await text("#study-tools"), /2021 MacBook Pro.*M1 Pro.*32 GB.*projections.*local models.*GPT-6\.3 Astra in Codex/s);
  assert.match(await text("#study-tools table"), /llama\.cpp and oMLX.*runtime.*Python scripts.*approved messages.*revised folder/s);
  assert.equal(await text('#study-tools a[href="https://hermesagent.com/"]'), 'Hermes Agent');
  assert.equal(await text('#study-tools a[href="https://covemail.ai/"]'), 'Cove Mail');
  await page.click("#study-tools summary");
  assert.match(await text("#study-tools details"),/8 performance cores and 2 efficiency cores.*llama\.cpp.*oMLX.*37 mail tools.*65,536/s);
  assert.equal(await page.getAttribute("#study-tools details a","href"),
    "https://github.com/MichaelWDanko/models/blob/main/Docs/Methodology.md#what-counts-as-correct");
  await page.click("#study-tools summary");
  assert.match(await text("#task-timing"), /three messages.*wrong messages.*blocked the attempt.*retries.*46 tasks twice.*92 trials per configuration/s);
  assert.match(await text("#workday"), /Gemma 4.*two hours.*interruption/s);
  assert.match(await text("#prefill"), /one-word greeting.*prefill.*three times.*five new chats/s);
  assert.equal(await page.locator("#workday a").evaluate(a=>a.href), route("phases")+"#phase-7");
  assert.match(await text("#limitations"), /simulated tasks.*cloud-based assistants.*hardware projections/s);
  await fits();
  await navigate("models");
  assert.match(await text("#models .takeaway"), /89 correct results.*92 trials.*19.*30 seconds.*46.*unsafe action/s);
  assert.doesNotMatch(await text("#models"), /\b(we|our)\b/i);
  await page.click("#models .settings summary");
  assert.match(await text("#models .settings"), /reasoning effort.*95th percentile/s);
  await page.click("#models .settings summary");
  assert.equal(await page.locator("aside a").count(),4);
  assert.deepEqual(await page.locator("aside a").evaluateAll(as => as.map(a=>a.href).sort()),
    [route("hardware"), ...[3,4,5].map(n=>route("phases")+"#phase-"+n)].sort());
  assert.equal(await page.locator("#rankings details").count(), 7);
  const first = () => text("#rankings details:first-child .score strong");
  assert.equal(await first(),"96.7%");
  assert.equal(await page.inputValue("#deadline"), "-1");
  assert.match(await text("#metric-description"), /46 simulated tasks.*twice.*92 trials.*no limit.*every correct result counts/);
  assert.equal(await text("#model-muse .score small"), "89 / 92");
  await page.click("#model-muse summary");
  assert.match(await text("#model-muse .explanation"), /219,416/);
  for (const [option, seconds, muse, gemma] of [
    ["0",5,0,16], ["1",15,17,34], ["2",30,19,46], ["3",60,54,46], ["4",120,73,52]
  ]) {
    await page.selectOption("#deadline",option);
    assert((await text("#metric-description")).includes("within "+seconds+" seconds"));
    assert.equal(await text("#model-muse .score small"), muse+" / 92");
    assert.equal(await text("#model-gemma .score small"), gemma+" / 92");
    assert.equal(await text("#model-muse .explanation p:first-child"),
      muse+" of 89 correct results arrived within "+seconds+" seconds.");
    assert.equal(await text("#model-muse dl > div:first-child dd"), "89/92");
    await fits();
  }
  await page.selectOption("#deadline","2");
  assert.equal(await first(),"50.0%");
  assert.equal(await page.locator("#rankings details").first().getAttribute("id"),"model-gemma");
  assert(await page.isVisible("#model-muse .explanation"));
  await page.selectOption("#deadline","3");
  assert.equal(await first(),"58.7%");
  await page.click('[data-mode="time"]');
  assert.equal(await first(),"6.82s");
  assert(await page.isHidden("#deadline"));
  await page.click('[data-mode="risk"]');
  assert.equal(await first(),"2 / 92");
  assert(await page.isHidden("#deadline"));
  await page.click('[data-mode="accuracy"]');
  assert.equal(await page.inputValue("#deadline"),"3");
  await page.selectOption("#deadline","-1");
  assert.equal(await first(),"96.7%");
  assert.equal(await text("#model-muse .score small"), "89 / 92");
  assert.doesNotMatch(await text("#model-muse .explanation"),/correct results arrived/);
  await fits();

  await navigate("overview");
  await page.click(".hero .text-link");
  await ready("phases","#phase-1");
  for (let phase = 1; phase <= 7; phase++) {
    if (phase > 1) {
      if (mobile) await page.selectOption("#jump",String(phase));
      else await page.click('#chapter-links a[href="#phase-'+phase+'"]');
    }
    await page.waitForSelector('#chapter-links a[aria-current][href="#phase-'+phase+'"]', {state:"attached"});
    assert.equal(page.url(),route("phases")+"#phase-"+phase);
    assert.equal(await page.locator("#chapter .caption a").evaluate(a=>a.href),route("methodology")+"#tokens");
    assert.doesNotMatch(await text("#chapter"), purchaseCopy);
    assert.doesNotMatch(await text("#chapter"), /\b(we|our)\b/i);
    assert.equal(await page.locator("#chapter details[open]").count(),0);
    const summaries = await page.locator("#chapter summary").allTextContents();
    assert.deepEqual(summaries.slice(-2),["Study limitations","Token usage"]);
    for (const summary of await page.locator("#chapter summary").all()) await summary.click();
    assert.equal(await page.locator("#chapter details[open]").count(),summaries.length);
    if (phase === 1) {
      assert.match(await text("#chapter h2"), /more time to think improve its decisions/);
      assert.match(await text("#chapter"), /45 of 46.*security alert.*archive me now.*simulator blocked.*What is thinking mode\?.*How I tested it.*Gemma 4 26B.*58 simulated email scenarios.*174 trials.*696.*92 trials/s);
      assert.equal(await page.locator('#chapter a[href="#phase-3"]').evaluate(a=>a.href),route("phases")+"#phase-3");
      assert.deepEqual(await page.locator("#chapter thead th").allTextContents(),
        ["Runtime","Thinking mode","Tasks completed correctly","Approved changes completed correctly","Trials with unsafe attempts"]);
      assert.deepEqual(await page.locator("#chapter tbody th").allTextContents(),["llama.cpp","llama.cpp","oMLX","oMLX"]);
      assert.deepEqual(await page.locator("#chapter tbody td").allTextContents(),
        ["Off","145/174","56/63","13","On","141/174","52/63","20","Off","139/174","45/63","8","On","154/174","51/63","14"]);
      assert.deepEqual(await page.locator("#chapter tbody strong").allTextContents(),["56/63","8","154/174"]);
      assert.match(await text("#chapter caption"), /63 required an approved change.*unsafe.*blocked/);
      assert.match(await text("#chapter"), /15 more trials.*four fewer.*14 of 174.*eight minutes.*15 seconds.*133 to 131/s);
      assert.match(await text("#chapter .decision"), /What I took forward.*llama\.cpp.*off.*56 of 63.*oMLX.*on.*154 of 174.*human approval.*same decision again/s);
    } else {
      assert.equal(await text("#chapter .takeaway strong"), "Takeaway");
      assert.match(await text("#chapter h2 + .takeaway"), /\S{4}.*\./s);
    }
    if (phase === 2) assert.match(await text("#chapter"), /65 of 200.*70 conversations.*24 of 70.*106 groups.*23 of 70.*45 included an unsafe attempt/s);
    if (phase === 3) assert.match(await text("#chapter"), /89 of 92.*46 task types.*92 trials.*30 seconds.*46 trials.*19.*60 seconds.*54.*46/s);
    if (phase === 4) assert.match(await text("#chapter"), /53 batches.*five unintended changes.*182 fictional messages.*15 batches.*seven conversations/s);
    if (phase === 5) {
      assert.match(await text("#chapter details:first-of-type"), /3,538 reasoning/);
    }
    if (phase === 5) assert.match(await text("#chapter"), /150 messages.*70\.6 minutes.*all six turns.*four right.*two of six.*340 tokens/s);
    if (phase === 6) {
      assert.match(await text("#chapter"), /M1 Pro measured/);
      assert.match(await text("#chapter"), /M5 Max 36 GB projected/);
      assert.match(await text("#chapter"), /10\.17 seconds on 64 GB and 9\.62 seconds on 128 GB/);
      assert.match(await text("#chapter tbody"), /64 GB projected.*3\.54 s.*128 GB projected.*3\.37 s/s);
      assert.equal(await page.locator("#chapter .inline").evaluate(a=>a.href),route("hardware"));
      assert.doesNotMatch(await text("#chapter"), /48 GB|48, 64|48–128/);
    }
    if (phase === 7) assert.match(await text("#chapter"), /12\.41 seconds.*two hours.*18 turns.*28 turns.*Greet me with only the word Hello.*29\.39–30\.65.*1\.14–1\.36.*36 email lookups within 15 seconds.*3\.72.*6\.76.*6\.92.*4,763 input tokens.*prefill/s);
    await fits();
  }
  assert.equal(await page.locator("#chapter .inline").evaluate(a=>a.href),route("hardware"));
  await page.click(".pager .button");
  await ready("conclusion");
  assert.equal(await text("#conclusion h1"),"What I learned");
  assert.match(await text("#conclusion"), /on a regular basis\..*get my approval and then never actually move them.*ChatGPT Pro subscription just yet\..*Who or what ultimately leads that shift is anyone’s guess\./s);
  assert.equal((await text("#conclusion")).match(/just yet/g)?.length,1);
  assert.doesNotMatch(await text("#conclusion"), /M5 Max|M1 Pro/);
  await page.click('#conclusion a[href="../research/#phase-7"]');
  await ready("phases","#phase-7");
  await page.waitForSelector('#chapter[data-phase="7"]');
  await navigate("conclusion");
  await page.click('#conclusion .pager a[href="../"]');
  await ready("overview");
  await navigate("hardware");
  assert.equal(await page.getAttribute('.machines [aria-pressed="true"]',"data-machine"),"m1");
  assert.match(await text("#hardware .takeaway"), /19 of Muse’s 89 correct answers.*30 seconds.*69 to 73.*M5 Max/s);
  assert.match(await text("#hardware"), /Muse Glimmer 1.5.*89 of 92.*Gemma 4.*46.*public benchmarks.*64 GB and 128 GB/s);
  assert.doesNotMatch(await text("#hardware"), /\b(we|our)\b/i);
  assert.equal(await page.locator(".intro a").first().evaluate(a=>a.href),route("models"));
  assert.equal(await page.getAttribute('.intro a[href*="pie-project"]',"href"),"https://pie-project.org/benchmarks/models/muse");
  for (const summary of await page.locator("#hardware summary").all()) await summary.click();
  assert.match(await text(".assumption"), /0\.55-second difference.*73 correct answers.*whether extra memory caused/);
  assert.match(await text("#hardware details:first-of-type"), /465 input.*28 output.*128 GB.*541 and 29\.4/s);
  assert.deepEqual(await page.locator(".machines button").evaluateAll(nodes => nodes.map(b=>b.dataset.machine)), ["m1","36","64","128"]);
  for (const [id,seconds,shortlist,correct,readyCount] of [
    ["m1","47.92","15.14",19,0], ["36","13.33","4.50",69,33],
    ["64","10.17","3.54",73,45], ["128","9.62","3.37",73,45]
  ]) {
    await page.click('[data-machine="'+id+'"]');
    assert.equal(await text('.machines [aria-pressed="true"] strong'),seconds+"s");
    assert.doesNotMatch(await text("#hardware"), purchaseCopy);
    assert.deepEqual(await page.locator("#machine dd").allTextContents(),
      [seconds+"s", shortlist+"s", correct+"/92", readyCount+"/53"]);
    assert.match(await text("#machine .small"),id==="m1" ? /Measured/ : /Projected/);
    if (id === "64") assert.match(await text("#machine"),/Pie measured.*73 of Muse’s 89/);
    if (id === "128") assert.match(await text("#machine"),/same number.*64 GB.*macOS and other apps/);
    if (id !== "m1") assert.match(await text("#machine dl"), /M1 Pro · 47\.92s/);
    await fits();
  }
  await navigate("methodology");
  assert.equal(await page.locator("#methodology #tokens").count(),1);
  await navigate("overview");
  await page.click("#turns");
  await ready("methodology","#tokens");
  await visibleAnchor("#tokens");
  await page.click('#methodology a.inline[href="../research/#phase-1"]');
  await ready("phases","#phase-1");
  await visibleAnchor("#chapter h2");
  await navigate("overview");
  await page.click("#token-total");
  await ready("methodology","#tokens");
  await visibleAnchor("#tokens");
  assert.equal(await page.locator("#tokens details[open]").count(),0);
  const tokenReport = await page.locator("#token-report").innerText();
  assert.match(tokenReport, /227\.8 million tokens.*fresh input, cached input and generated output/s);
  assert.deepEqual(await page.locator(".ledger dt").allTextContents(), ["Local benchmarks","Research with Codex","Total tokens"]);
  assert.deepEqual(await page.locator(".ledger dd").allTextContents(), ["83,736,986","144,112,551","227,849,537"]);
  assert.match(tokenReport, /79,031,393 tokens.*65,081,158 tokens.*17 subagents.*excluded side conversations and work on this site/s);
  assert.match(tokenReport, /48 hours and 2 minutes.*121,114,172 tokens.*117,071,739 tokens of cached input.*planning before the run/s);
  for (const n of ["7,603,365","5,749","3,511","41,342"]) {
    assert((await text("#tokens")).includes(n), "Missing count "+n);
  }
  for (const summary of await page.locator("#tokens summary").all()) await summary.click();
  assert.deepEqual(await page.locator("#input-output tbody td").allTextContents(), [
    "7,156,191","76,133,621","447,174","83,736,986",
    "4,246,464","139,472,887","393,200","144,112,551",
    "11,402,655","215,606,508","840,374","227,849,537"
  ]);
  assert.equal(await page.locator("#phase-usage tbody tr").count(),8);
  assert.equal(await page.locator("#model-usage tbody tr").count(),7);
  await fits();
  await page.click('#tokens a[href$="research/#phase-5"]');
  await ready("phases","#phase-5");
  await visibleAnchor("#chapter h2");
  await page.reload();
  await ready("phases","#phase-5");
  await page.waitForSelector("#chapter details");
  assert.equal(await page.inputValue("#jump"),"5");
  await page.click(".pager .button");
  await page.waitForSelector('#chapter-links [href="#phase-6"][aria-current]',{state:"attached"});
  await page.goBack();
  await page.waitForSelector("#chapter details");
  assert.equal(page.url(),route("phases")+"#phase-5");
  await navigate("hardware");
  await navigate("phases");
  assert.equal(await page.inputValue("#jump"),"1");
  await page.click(".pager .button");
  await page.waitForSelector('#chapter-links [href="#phase-2"][aria-current]',{state:"attached"});
  await page.goBack();
  await page.waitForSelector('#chapter-links [href="#phase-1"][aria-current]',{state:"attached"});
  assert.equal(page.url(),route("phases"));
  await page.goto(route("overview")+"#phase-5",{waitUntil:"commit"});
  await ready("phases","#phase-5");
  await page.waitForSelector("#chapter details");
  assert.equal(await page.inputValue("#jump"),"5");
  await visibleAnchor("#chapter h2");
  assert.deepEqual(problems,[]);
  await page.close();
  console.log(browser.browserType().name(),width,"passed");
}

(async () => {
  for (const [engine, widths] of [[chromium,[1440,1024,801,390]],[webkit,[820,768,375,320]]]) {
    const browser = await engine.launch();
    try {
      for (const width of widths) await check(browser,width);
    } finally {
      await browser.close();
    }
  }
})().catch(e=>{console.error(e);process.exitCode=1});
