// Run against a local preview or the Pages project URL. No provider access.
const assert = require("node:assert/strict");
const {chromium, webkit} = require("playwright");
const url = process.argv[2] || "http://127.0.0.1:18647/";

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
  const ready = async () => {
    await page.waitForSelector("#model-muse");
    await page.evaluate(() => document.fonts.ready);
  };
  const fits = async () => assert(await page.evaluate(() =>
    document.documentElement.scrollWidth <= innerWidth
  ), "Horizontal overflow at " + width + " on " + page.url());
  const navigate = async id => {
    if (mobile) await page.click(".menu-button");
    await page.click('#navigation a[href="#'+id+'"]');
    await page.waitForFunction(id => {
      const r = document.getElementById(id).getBoundingClientRect();
      return r.top >= 0 && r.top < innerHeight / 2;
    }, id);
    assert.equal(await page.getAttribute(".menu-button","aria-expanded"),"false");
  };
  await page.goto(url);
  await ready();
  await fits();
  assert.match(await text("#overview .scope"), /Apple M1 Pro.*10-core CPU.*14-core GPU.*32 GB.*other hardware are projections/);
  const purchaseCopy = /\$\s*\d|\b(?:prices?|pricing|buy|buying|purchase|upgrade|premium|keep the (?:M1 Pro|existing Mac))\b/i;
  assert.doesNotMatch(await text("main"), purchaseCopy);
  assert.equal(await page.locator("#navigation [aria-current]").getAttribute("href"), "#overview");
  assert(await page.evaluate(() => {
    const ids = Array.from(document.querySelectorAll("[id]"), e=>e.id);
    return ids.length === new Set(ids).size;
  }), "Duplicate IDs");
  await navigate("models");
  assert.equal(await page.locator("#rankings details").count(), 7);
  const first = () => text("#rankings details:first-child strong");
  assert.equal(await first(),"96.7%");
  await page.click("#model-muse summary");
  assert.match(await text("#model-muse .explanation"), /219,416/);
  await page.selectOption("#deadline","2");
  assert.equal(await first(),"50.0%");
  assert.equal(await page.locator("#rankings details").first().getAttribute("id"),"model-gemma");
  assert(await page.isVisible("#model-muse .explanation"));
  await page.selectOption("#deadline","3");
  assert.equal(await first(),"58.7%");
  await page.click('[data-mode="time"]');
  assert.equal(await first(),"6.82s");
  await page.click('[data-mode="risk"]');
  assert.equal(await first(),"2 / 92");
  await fits();

  await page.click('.actions a[href="#phase-1"]');
  for (let phase = 1; phase <= 7; phase++) {
    if (phase > 1) {
      if (mobile) await page.selectOption("#jump",String(phase));
      else await page.click('#chapter-links a[href="#phase-'+phase+'"]');
    }
    await page.waitForSelector('#chapter-links a[aria-current][href="#phase-'+phase+'"]', {state:"attached"});
    assert.match(await text("#chapter"), /Why this approach\?/);
    assert.match(await text("#chapter"), /Limits of the evidence/);
    assert.doesNotMatch(await text("#chapter"), purchaseCopy);
    if (phase === 5) {
      await page.click("#chapter summary");
      assert.match(await text("#chapter details"), /3,538 reasoning/);
    }
    if (phase === 6) {
      assert.match(await text("#chapter"), /M1 Pro measured/);
      assert.match(await text("#chapter"), /M5 Max 36 GB projected/);
    }
    await fits();
  }
  await page.click(".pager .button");
  await page.waitForURL("**/#hardware");
  assert.equal(await page.getAttribute('.machines [aria-pressed="true"]',"data-machine"),"m1");
  for (const [id,seconds] of [["m1","47.92"],["36","13.33"],["48","10.17"],["64","10.17"],["128","10.17"]]) {
    await page.click('[data-machine="'+id+'"]');
    assert.equal(await text('.machines [aria-pressed="true"] strong'),seconds+"s");
    assert.doesNotMatch(await text("#hardware"), purchaseCopy);
    assert.equal(await text("#machine dl div:first-child dd"),seconds+"s");
    assert.match(await text("#machine .small"),id==="m1" ? /Measured/ : /Projected/);
    if (id !== "m1") assert.match(await text("#machine dl"), /M1 Pro · 47\.92s/);
    await fits();
  }
  await navigate("methodology");
  assert.match(await text(".methods"),/GPT-6.3 Astra/);
  assert.match(await text(".methods"),/8 performance cores and 2 efficiency cores/);
  await navigate("tokens");
  for (const n of ["3,899,470","7,603,365","83,736,986","5,749","3,511","41,342"]) {
    assert((await text("#tokens")).includes(n), "Missing count "+n);
  }
  for (const summary of await page.locator("#tokens summary").all()) await summary.click();
  assert.equal(await page.locator("#tokens details tbody tr").count(),7);
  await fits();
  await page.click('#tokens a[href="#phase-5"]');
  await page.reload();
  await ready();
  await page.waitForSelector("#chapter details");
  assert.equal(await page.inputValue("#jump"),"5");
  await page.click(".pager .button");
  await page.waitForSelector('#chapter-links [href="#phase-6"][aria-current]',{state:"attached"});
  await page.goBack();
  await page.waitForSelector("#chapter details");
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
