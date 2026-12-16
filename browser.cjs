// Optional Playwright smoke test. Generate report.html from research.py first.
const assert = require("node:assert/strict");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright");
(async () => {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({
      viewport: { width: 1240, height: 940 },
    });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("request", (r) => {
      if (!r.url().startsWith("file:")) errors.push(r.url());
    });
    page.setDefaultTimeout(2500);
    await page.goto(pathToFileURL("report.html").href);
    for (const [second, n] of [
      [15, 2],
      [36, 4],
      [51, 5],
      [60, 6],
    ]) {
      await page.click(`[data-at=t${second}]`);
      const visible = page.locator("article:visible");
      assert.equal(await visible.count(), 1);
      assert.equal(await visible.locator("tbody tr").count(), n);
      assert.equal(
        await visible.locator(".SUPERSEDED").count(),
        Number(second >= 51),
      );
      assert.equal(
        await visible.locator(".retired").count(),
        Number(second >= 51),
      );
      assert.equal(
        await visible.locator("tr").filter({ hasText: "CEDAR" }).count(),
        Number(second >= 28),
      );
    }
    if (process.env.CAPTURE)
      await page.screenshot({ path: "docs/replay.png", fullPage: true });
    for (const width of [390, 820, 1024, 1240]) {
      await page.setViewportSize({ width, height: 820 });
      assert.ok(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
        "layout overflow " + width,
      );
    }
    assert.deepEqual(errors, []);
    console.log(
      "PASS 4 timeline cutoffs, 4 viewport widths and no external requests",
    );
  } finally {
    await browser.close();
  }
})();
