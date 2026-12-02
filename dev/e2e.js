// 画面を実際に操作して解除し、保存されたファイルを出力フォルダに置く
// 使い方: node dev/e2e.js 検体フォルダ 出力フォルダ  (検体は dev/make_samples.py で作る)
const { chromium } = require("playwright");
const path = require("path"), fs = require("fs");
(async () => {
  const [src, dst] = process.argv.slice(2);
  fs.mkdirSync(dst, { recursive: true });
  const cases = JSON.parse(fs.readFileSync(path.join(src, "cases.json"), "utf8"));
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ acceptDownloads: true });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  page.on("request", (r) => { if (!/^(file|data|blob):/.test(r.url())) errors.push("通信が発生: " + r.url()); });
  const results = [];
  for (const c of cases) {
    await page.goto("about:blank");
    await page.goto("file://" + path.resolve(__dirname, "..", "index.html") + "#unlock");
    await page.setInputFiles("#file", path.join(src, c.file));
    await page.fill("#pw", c.pw);
    const t0 = Date.now();
    await page.click("#go");
    await page.waitForFunction(() => /done|fail|info/.test(document.querySelector(".item").className), null, { timeout: 120000 });
    const ms = Date.now() - t0;
    const state = (await page.getAttribute(".item", "class")).replace("item ", "");
    const text = await page.textContent(".item-status");
    const detail = await page.$$eval(".item-detail li", (ls) => ls.map((l) => l.textContent));
    let saved = null;
    if (state === "done") {
      const [dl] = await Promise.all([page.waitForEvent("download"), page.click(".dl")]);
      saved = path.join(dst, c.file);
      await dl.saveAs(saved);
    }
    results.push({ ...c, state, text, detail, ms, saved });
    console.log(`${c.file.padEnd(28)} ${state.padEnd(5)} ${String(ms).padStart(5)} ms  ${text}  ${detail.join(" / ")}`);
  }
  fs.writeFileSync(path.join(dst, "results.json"), JSON.stringify(results, null, 1));
  if (errors.length) console.log("ページのエラー:", errors);
  await browser.close();
})();
