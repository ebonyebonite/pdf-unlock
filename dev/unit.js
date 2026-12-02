// 部品の検証: Python (hashlib / cryptography / zlib) で作った正解と突き合わせる
// 使い方: python3 dev/unit_vectors.py > /tmp/v.json && node dev/unit.js /tmp/v.json
const { chromium } = require("playwright");
const path = require("path"), fs = require("fs");
(async () => {
  const vec = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
  const browser = await chromium.launch();
  const page = await browser.newPage();
  await page.goto("file://" + path.resolve(__dirname, "..", "index.html"));
  const res = await page.evaluate((vec) => {
    const h = (u) => Array.from(u, (b) => b.toString(16).padStart(2, "0")).join("");
    const b = (s) => hexToBytes(s);
    const out = [];
    for (const v of vec) {
      let got;
      if (v.kind === "md5") got = h(md5(b(v.in)));
      else if (v.kind === "sha256") got = h(sha256(b(v.in)));
      else if (v.kind === "sha384") got = h(sha384(b(v.in)));
      else if (v.kind === "sha512") got = h(sha512(b(v.in)));
      else if (v.kind === "rc4") got = h(rc4(b(v.key), b(v.in)));
      else if (v.kind === "aesenc") got = h(AES.cbcEncrypt(b(v.key), b(v.iv), b(v.in)));
      else if (v.kind === "aesdec") got = h(AES.cbcDecrypt(b(v.key), b(v.iv), b(v.in)));
      else if (v.kind === "inflate") got = h(inflate(b(v.in)));
      out.push({ kind: v.kind, len: v.in.length / 2, ok: got === v.out });
    }
    return out;
  }, vec);
  const bad = res.filter((r) => !r.ok);
  const byKind = {};
  for (const r of res) byKind[r.kind] = (byKind[r.kind] || 0) + 1;
  console.log("件数", byKind, "不一致", bad.length);
  for (const r of bad.slice(0, 10)) console.log("NG", r);
  await browser.close();
  process.exit(bad.length ? 1 : 0);
})();
