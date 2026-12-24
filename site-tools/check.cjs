// Run against a local preview or the Pages project URL. No provider access.
const assert = require("node:assert/strict");
const {chromium, webkit} = require("playwright");
const base = new URL(process.argv[2] || "http://127.0.0.1:18647/");
if (!base.pathname.endsWith("/")) base.pathname += "/";
const routes = {overview:"./", models:"comparison/", phases:"research/", hardware:"hardware/", methodology:"methodology/"};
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
  assert.match(await text("#overview .scope"), /Apple M1 Pro.*10-core CPU.*14-core GPU.*32 GB.*other hardware are projections/);
  await page.click('.actions a[href$="methodology/"]');
  await ready("methodology");
  assert.doesNotMatch(await text("#methodology"), /Where does the evidence stop|Can I repeat the tests/);
  assert.match(await text("#study-tools > p"), /GPT-6.3 Astra.*MacBook Pro.*Hermes Agent.*Cove Mail.*synthetic email/);
  assert.equal(await text('#study-tools a[href="https://hermesagent.com/"]'), 'Hermes Agent');
  assert.equal(await text('#study-tools a[href="https://covemail.ai/"]'), 'Cove Mail');
  await page.click("#study-tools summary");
  assert.match(await text("#study-tools details"),/8 performance cores and 2 efficiency cores.*llama\.cpp.*oMLX.*37 mail tools.*65,536/s);
  assert.equal(await page.getAttribute("#study-tools details a","href"),
    "https://github.com/MichaelWDanko/models/blob/main/Docs/Methodology.md#what-counts-as-correct");
  await page.click("#study-tools summary");
  assert.match(await text("#task-timing"), /Python.*89 of 92.*19.*30 seconds.*92 trials/s);
  assert.match(await text("#workday"), /two hours.*real breaks.*Greet me with only the word Hello.*prefill.*36 read-only/s);
  assert.match(await text("#prefill"), /4,763.*prefill.*29\.39–30\.65.*1\.14–1\.36.*beyond prefill/s);
  await fits();
  await navigate("models");
  assert.equal(await page.locator("aside a").count(),4);
  assert.deepEqual(await page.locator("aside a").evaluateAll(as => as.map(a=>a.href).sort()),
    [route("hardware"), ...[3,4,5].map(n=>route("phases")+"#phase-"+n)].sort());
  assert.equal(await page.locator("#rankings details").count(), 7);
  const first = () => text("#rankings details:first-child .score strong");
  assert.equal(await first(),"96.7%");
  assert.equal(await page.inputValue("#deadline"), "-1");
  assert.match(await text("#metric-description"), /92 trials.*no limit.*every correct result counts/);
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
  await page.click('.actions a[href$="research/#phase-1"]');
  await ready("phases","#phase-1");
  for (let phase = 1; phase <= 7; phase++) {
    if (phase > 1) {
      if (mobile) await page.selectOption("#jump",String(phase));
      else await page.click('#chapter-links a[href="#phase-'+phase+'"]');
    }
    await page.waitForSelector('#chapter-links a[aria-current][href="#phase-'+phase+'"]', {state:"attached"});
    assert.equal(page.url(),route("phases")+"#phase-"+phase);
    assert.equal(await page.locator("#chapter .caption a").evaluate(a=>a.href),route("methodology")+"#tokens");
    assert.match(await text("#chapter"), /Why this approach\?/);
    assert.match(await text("#chapter"), /Limits of the evidence/);
    assert.doesNotMatch(await text("#chapter"), purchaseCopy);
    if (phase === 1) {
      assert.match(await text("#chapter h2"), /Gemma 4 26B/);
      assert.deepEqual(await page.locator("#chapter .table-key dt").allTextContents(),
        await page.locator("#chapter thead th:not(:first-child)").allTextContents());
      assert.match(await text("#chapter .table-key"),/63 required an authorized change.*blocked/s);
      assert.deepEqual(await page.locator("#chapter tbody td").allTextContents(),
        ["145/174","56/63","13/174","141/174","52/63","20/174","139/174","45/63","8/174","154/174","51/63","14/174"]);
      assert.match(await text("#chapter caption"),/56 of Gemma’s 145 passes.*29 trials.*13/);
      assert.match(await text("#chapter .decision"), /Gemma 4 26B.*llama\.cpp.*off.*56\/63.*oMLX.*on.*154\/174.*human approval/);
    }
    if (phase === 5) {
      await page.click("#chapter summary");
      assert.match(await text("#chapter details"), /3,538 reasoning/);
    }
    if (phase === 6) {
      assert.match(await text("#chapter"), /M1 Pro measured/);
      assert.match(await text("#chapter"), /M5 Max 36 GB projected/);
      assert.match(await text("#chapter"), /10\.17 seconds on 64 GB and 9\.62 seconds on 128 GB/);
      assert.match(await text("#chapter tbody"), /64 GB projected.*3\.54 s.*128 GB projected.*3\.37 s/s);
      assert.equal(await page.locator("#chapter .inline").evaluate(a=>a.href),route("hardware"));
      assert.doesNotMatch(await text("#chapter"), /48 GB|48, 64|48–128/);
    }
    if (phase === 7) assert.match(await text("#chapter"), /return to mail.*two hours.*real breaks.*4,763 input tokens.*prefill.*3\.72.*6\.76.*6\.92/s);
    await fits();
  }
  await page.click(".pager .button");
  await ready("hardware");
  assert.equal(await page.getAttribute('.machines [aria-pressed="true"]',"data-machine"),"m1");
  assert.match(await text("#hardware"), /Muse Glimmer 1.5.*89 of 92.*19.*30 seconds.*Gemma.*46.*public benchmarks.*64 GB and 128 GB/s);
  assert.equal(await page.locator(".intro a").first().evaluate(a=>a.href),route("models"));
  assert.equal(await page.getAttribute('.intro a[href*="pie-project"]',"href"),"https://pie-project.org/benchmarks/models/muse");
  assert.match(await text(".assumption"), /0\.55-second difference.*73 tasks.*whether extra memory caused/);
  assert.match(await text("#hardware details"), /465 input.*28 output.*128 GB.*541 and 29\.4/);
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
    if (id === "128") assert.match(await text("#machine"),/similar speed.*64 GB.*memory for macOS and other apps/);
    if (id !== "m1") assert.match(await text("#machine dl"), /M1 Pro · 47\.92s/);
    await fits();
  }
  await navigate("methodology");
  assert.equal(await page.locator("#methodology #tokens").count(),1);
  await navigate("overview");
  await page.click('.stats a[href$="methodology/#tokens"]');
  await ready("methodology","#tokens");
  await visibleAnchor("#tokens");
  assert.equal(await page.locator("#tokens details[open]").count(),0);
  for (const n of ["3,899,470","7,603,365","83,736,986","5,749","3,511","41,342"]) {
    assert((await text("#tokens")).includes(n), "Missing count "+n);
  }
  for (const summary of await page.locator("#tokens summary").all()) await summary.click();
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
