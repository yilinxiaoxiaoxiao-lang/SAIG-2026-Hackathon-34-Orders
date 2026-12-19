const assert = require("node:assert/strict");
const { chromium } = require("playwright");
(async () => {
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  try {
    const p = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    p.setDefaultTimeout(6500);
    const errors = [];
    p.on("pageerror", (e) => errors.push(e.message));
    p.on("console", (m) => {
      if (m.type() === "error") console.log(m.text());
    });
    const click = (id) => p.click("#" + id),
      nav = (n) => p.click('nav a[href="#' + n + '"]');
    async function snap(name) {
      await p.evaluate(() => document.fonts.ready);
      await p.screenshot({ path: "screenshots/" + name + ".png" });
    }
    await p.goto("http://127.0.0.1:8011/");
    await click("send");
    await p.waitForSelector("#yes");
    await snap("11-tuntun-hub");
    await p.click("#protocol summary");
    await p.waitForSelector("#protocol pre");
    await nav(15);
    await p.waitForSelector("#candidates section");
    assert.equal(await p.locator("#candidates section").count(), 3);
    await p.click("details summary");
    await p.locator("input[type=range]").first().press("ArrowRight");
    await nav(12);
    await p.getByText(/PHONE_TOKEN/).waitFor();
    await click("probe1");
    await click("probe2");
    await p.getByText("频控触发").waitFor();
    await nav(11);
    await click("yes");
    await click("release");
    await p.waitForSelector('#page a[href="#14"]');
    await nav(14);
    await p.waitForSelector("#proof .score");
    assert.equal(await p.locator("[data-id]").count(), 26);
    await click("risk");
    await click("all");
    await p.click('[data-id="STU_024"]');
    await p.getByText(/互刷环/).waitFor();
    await snap("14-fraud-graph");
    await nav(16);
    await click("make");
    await p.waitForFunction(
      () =>
        !document.querySelector("#make").disabled &&
        document.querySelector("#card").naturalWidth === 750,
    );
    await click("listen");
    await p.waitForFunction(
      () => document.querySelector("audio").currentTime > 0,
    );
    await p.evaluate(() => document.querySelector("audio").pause());
    await snap("16-diary-studio");
    const [dl] = await Promise.all([
      p.waitForEvent("download"),
      click("download"),
    ]);
    assert.equal(await dl.failure(), null);
    for (const [i, action] of [
      [1, "refund"],
      [2, "split"],
    ]) {
      await nav(11);
      await click("ex" + i);
      await click("send");
      await click("yes");
      await click(action);
      await p.getByText(/已仲裁/).waitFor();
    }
    const r = await (
      await p.request.get("http://127.0.0.1:8011/api/escrow/reconcile")
    ).json();
    assert.ok(r.balanced && r.pool_balance === 0);
    assert.deepEqual(errors, []);
    console.log("UI PASS", r);
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
