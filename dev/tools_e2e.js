// 解除以外の道具を画面から操作し、保存されたファイルを出力フォルダに置く
// 使い方: node dev/tools_e2e.js 検体フォルダ 出力フォルダ  (検体は dev/make_tool_samples.py で作る)
// 続けて python3 -B dev/verify_tools.py 検体フォルダ 出力フォルダ で中身を確かめる
const { chromium } = require("playwright");
const path = require("path"), fs = require("fs");

const CASES = [
  { id: "merge", tool: "merge", files: ["many.pdf", "plain.pdf", "r6_aes256.pdf"], pw: "u6" },
  { id: "merge_nopw", tool: "merge", files: ["plain.pdf", "r6_aes256.pdf"], expect: "fail" },
  { id: "split_each", tool: "split", files: ["many.pdf"] },
  { id: "split_ranges", tool: "split", files: ["many.pdf"], set: { "o-split": "ranges", "o-ranges": "1-3, 4-" } },
  { id: "split_bad", tool: "split", files: ["many.pdf"], set: { "o-split": "ranges", "o-ranges": "3-12" }, expect: "fail" },
  { id: "organize", tool: "organize", files: ["many.pdf"], set: { "o-order": "3, 1-2, 10-9" } },
  { id: "delete", tool: "delete", files: ["many.pdf"], set: { "o-del": "2、5〜7" } },
  { id: "rotate", tool: "rotate", files: ["many.pdf"], set: { "o-angle": "90", "o-rpages": "1, 6" } },
  { id: "compress_mid", tool: "compress", files: ["photo.pdf"] },
  { id: "compress_high", tool: "compress", files: ["photo.pdf"], set: { "o-level": "high" } },
  { id: "compress_low", tool: "compress", files: ["many.pdf"], set: { "o-level": "low" } },
  { id: "img2pdf", tool: "img2pdf", files: ["exif6.jpg", "alpha.png"] },
  { id: "img2pdf_fit", tool: "img2pdf", files: ["exif6.jpg"], set: { "o-psize": "fit", "o-margin": "0" } },
  { id: "images", tool: "images", files: ["photo.pdf"] },
  { id: "numbers", tool: "numbers", files: ["many.pdf"], set: { "o-fmt": "nN", "o-npages": "2-" } },
  { id: "watermark", tool: "watermark", files: ["many.pdf", "r6_aes256.pdf"], pw: "u6", set: { "o-wtext": "社外秘 DRAFT", "o-wop": "1" } },
  { id: "watermark_img", tool: "watermark", files: ["plain.pdf"], set: { "o-wkind": "image", "o-wimg": "alpha.png", "o-wlayout": "flat" } },
  { id: "protect", tool: "protect", files: ["plain.pdf"], set: { "o-npw": "ひみつ-pass-123", "o-npw2": "ひみつ-pass-123", "o-print": false } },
  { id: "protect_mismatch", tool: "protect", files: ["plain.pdf"], set: { "o-npw": "a", "o-npw2": "b" }, expect: "fail" },
  { id: "repair", tool: "repair", files: ["broken_xref.pdf"], pw: "u4" },
];

(async () => {
  const [src, dst] = process.argv.slice(2);
  fs.mkdirSync(dst, { recursive: true });
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ acceptDownloads: true });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  page.on("request", (r) => { if (!/^(file|data|blob|about):/.test(r.url())) errors.push("通信が発生: " + r.url()); });
  const only = process.argv[4];
  const results = [];
  for (const c of CASES) {
    if (only && c.id !== only) continue;
    await page.goto("about:blank");
    await page.goto("file://" + path.resolve(__dirname, "..", "index.html") + "#" + c.tool);
    await page.setInputFiles("#file", c.files.map((f) => path.join(src, f)));
    for (const [id, v] of Object.entries(c.set || {})) {
      const tag = await page.$eval("#" + id, (e) => e.tagName + ":" + e.type);
      if (tag.startsWith("SELECT")) await page.selectOption("#" + id, v);
      else if (tag.endsWith(":file")) await page.setInputFiles("#" + id, path.join(src, v));
      else if (tag.endsWith(":checkbox")) await page.setChecked("#" + id, v);
      else await page.fill("#" + id, v);
    }
    if (c.pw) await page.fill("#pw", c.pw);
    const t0 = Date.now();
    await page.click("#go");
    await page.waitForFunction(() => {
      const r = document.querySelector("#result");
      if (/done|fail/.test(r.className)) return true;
      const its = [...document.querySelectorAll(".item")];
      return its.length && its.every((e) => /done|fail|info/.test(e.className));
    }, null, { timeout: 120000 });
    const ms = Date.now() - t0;
    const states = await page.$$eval(".item, #result", (es) => es.map((e) => e.className.replace(/^(item|result) ?/, "")).filter((s) => s));
    const texts = await page.$$eval(".item-status", (es) => es.map((e) => e.textContent));
    const detail = await page.$$eval(".item-detail li", (ls) => ls.map((l) => l.textContent));
    const saved = [];
    for (const a of await page.$$(".dl")) {
      const [dl] = await Promise.all([page.waitForEvent("download"), a.click()]);
      const p = path.join(dst, c.id + "__" + dl.suggestedFilename());
      await dl.saveAs(p);
      saved.push(p);
    }
    const state = states.includes("fail") ? "fail" : "done";
    results.push({ ...c, state, texts, detail, ms, saved });
    console.log(`${c.id.padEnd(18)} ${state.padEnd(5)} ${String(ms).padStart(5)} ms  ${texts.join(" / ")}  ${detail.join(" / ")}`);
  }
  fs.writeFileSync(path.join(dst, "results.json"), JSON.stringify(results, null, 1));
  if (errors.length) console.log("ページのエラー:", errors);
  await browser.close();
})();
