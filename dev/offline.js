// サービスワーカーの確認: 一度開いたあと通信を断っても起動し、解除できること
// 使い方: python3 -m http.server 8790 & ; node dev/offline.js 検体フォルダ
const { chromium } = require("playwright");
const path = require("path");
(async () => {
  const src = process.argv[2];
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ acceptDownloads: true });
  const page = await ctx.newPage();
  await page.goto("http://localhost:8790/#unlock");
  await page.evaluate(() => navigator.serviceWorker.ready);
  await page.reload();
  await ctx.setOffline(true);
  await page.reload();
  await page.setInputFiles("#file", path.join(src, "r6_aes256.pdf"));
  await page.fill("#pw", "u6");
  await page.click("#go");
  await page.waitForSelector(".item.done", { timeout: 30000 });
  const [dl] = await Promise.all([page.waitForEvent("download"), page.click(".dl")]);
  console.log("オフラインで解除:", await page.textContent(".item-status"), (await dl.path()) ? "保存できた" : "保存失敗");
  await browser.close();
})();
