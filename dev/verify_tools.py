"""dev/tools_e2e.js の出力を確かめる。使い方: python3 -B dev/verify_tools.py 検体フォルダ 出力フォルダ
- すべての PDF を qpdf の構造検査 (pikepdf) にかけ、pdftotext と pdfium で開けること
- 道具ごとに、ページ数・ページの文字・回転・画像・暗号化・描画の画素などを期待値と比べる"""
import io, json, os, subprocess, sys, zipfile
import pikepdf, pypdfium2
from PIL import Image

src, dst = sys.argv[1:3]
results = {r["id"]: r for r in json.load(open(os.path.join(dst, "results.json")))}
bad = 0


def check(name, cond, msg):
    global bad
    if not cond:
        bad += 1
        print(f"NG {name}: {msg}")
    return cond


def texts(data, pw=""):
    """ページごとの文字 (pdftotext)"""
    p = os.path.join(dst, "_tmp.pdf")
    open(p, "wb").write(data)
    r = subprocess.run(["pdftotext", "-q", "-enc", "UTF-8", "-upw", pw, p, "-"], capture_output=True)
    return r.stdout.decode().split("\f")[:-1]


def sound(name, data, pw=""):
    """構造検査と、pdfium で全ページを描画できること"""
    pdf = pikepdf.open(io.BytesIO(data), password=pw)
    probs = list(pdf.check_pdf_syntax()) + list(pdf.get_warnings())
    check(name, not probs, f"構造の問題 {probs[:3]}")
    doc = pypdfium2.PdfDocument(data, password=pw or None)
    for i in range(len(doc)):
        doc[i].render(scale=0.3)
    return pdf


def render(data, i=0, scale=1.0, pw=None):
    doc = pypdfium2.PdfDocument(data, password=pw)
    return doc[i].render(scale=scale).to_pil().convert("RGB")


def saved(cid, k=0):
    r = results.get(cid)
    if not r or r["state"] != "done" or len(r["saved"]) <= k:
        check(cid, False, f"結果がない ({r and r['state']})")
        return None
    return open(r["saved"][k], "rb").read()


def pdfs_in_zip(data):
    z = zipfile.ZipFile(io.BytesIO(data))
    return [(n, z.read(n)) for n in z.namelist()]


for cid in ("merge_nopw", "split_bad", "protect_mismatch"):
    check(cid, results.get(cid, {}).get("state") == "fail", "失敗するはずが成功した")

if (d := saved("merge")):
    pdf = sound("merge", d)
    t = texts(d)
    check("merge", len(pdf.pages) == 16, f"ページ数 {len(pdf.pages)}")
    check("merge", "PAGE-01" in t[0] and "PAGE-10" in t[9] and "Page 1 body" in t[10] and "Page 3 body" in t[15], "ページの順番")
    check("merge", not pdf.is_encrypted, "暗号化が残っている")
    check("merge", int(pdf.pages[6].obj.get("/Rotate", 0)) == 90 and "/MediaBox" in pdf.pages[6].obj, "継承した回転・用紙が失われた")
    check("merge", "/Outlines" in pdf.Root, "しおりがない")

if (d := saved("split_each")):
    parts = pdfs_in_zip(d)
    check("split_each", len(parts) == 10, f"ファイル数 {len(parts)}")
    for k, (n, b) in enumerate(sorted(parts, key=lambda x: int(x[0].split("_")[-1].split(".")[0]))):
        p = sound("split_each/" + n, b)
        check("split_each", len(p.pages) == 1 and f"PAGE-{k + 1:02d}" in texts(b)[0], n)

if (d := saved("split_ranges")):
    parts = dict(pdfs_in_zip(d))
    check("split_ranges", sorted(parts) == ["many_1-3.pdf", "many_4-10.pdf"], f"名前 {sorted(parts)}")
    for n, cnt in (("many_1-3.pdf", 3), ("many_4-10.pdf", 7)):
        if n in parts:
            p = sound("split_ranges/" + n, parts[n])
            check("split_ranges", len(p.pages) == cnt, f"{n} のページ数")
            # 選ばれていないページを連れてきていないこと
            nobj = len([o for o in p.objects if isinstance(o, pikepdf.Dictionary) and o.get("/Type") == "/Page"])
            check("split_ranges", nobj == cnt, f"{n} にページが {nobj} 個入っている")

if (d := saved("organize")):
    sound("organize", d)
    t = texts(d)
    want = ["PAGE-03", "PAGE-01", "PAGE-02", "PAGE-10", "PAGE-09"]
    check("organize", len(t) == 5 and all(w in x for w, x in zip(want, t)), f"順番 {[x.strip()[:8] for x in t]}")

if (d := saved("delete")):
    sound("delete", d)
    t = texts(d)
    want = ["PAGE-01", "PAGE-03", "PAGE-04", "PAGE-08", "PAGE-09", "PAGE-10"]
    check("delete", len(t) == 6 and all(w in x for w, x in zip(want, t)), f"残り {[x.strip()[:8] for x in t]}")

if (d := saved("rotate")):
    pdf = sound("rotate", d)
    rot = [int(p.obj.get("/Rotate", 0)) if "/Rotate" in p.obj else None for p in pdf.pages]
    check("rotate", rot[0] == 90 and rot[5] == 180 and rot[1] == 0 and rot[6] == 90, f"回転 {rot}")

for cid, maxside in (("compress_mid", 2000), ("compress_high", 1400)):
    if (d := saved(cid)):
        pdf = sound(cid, d)
        orig = open(os.path.join(src, "photo.pdf"), "rb").read()
        check(cid, len(d) < len(orig) * 0.7, f"小さくなっていない {len(orig)} -> {len(d)}")
        im = pdf.pages[0].Resources.XObject.Im0
        check(cid, max(int(im.Width), int(im.Height)) <= maxside and im.Filter == "/DCTDecode", "画像の縮小")
        a, b = render(orig, scale=0.5), render(d, scale=0.5)
        diff = sum(abs(x - y) for x, y in zip(a.tobytes(), b.tobytes())) / len(a.tobytes())
        check(cid, diff < 6, f"見た目の差が大きい (平均 {diff:.2f})")

if (d := saved("img2pdf")):
    pdf = sound("img2pdf", d)
    w, h = float(pdf.pages[0].MediaBox[2]), float(pdf.pages[0].MediaBox[3])
    check("img2pdf", h > w and abs(w - 595.276) < 0.01, f"1 ページ目は A4 縦のはず ({w} x {h})")
    w2, h2 = float(pdf.pages[1].MediaBox[2]), float(pdf.pages[1].MediaBox[3])
    check("img2pdf", w2 > h2, "2 ページ目 (横長の PNG) は A4 横のはず")
    check("img2pdf", "/SMask" in pdf.pages[1].Resources.XObject.Im0, "PNG の透明が SMask になっていない")
    im = render(d, 0, scale=1)
    # 画像は 400x600 の比で中央に置かれる。表示の左上 (赤) と右下 (灰) を見る
    sc = min((w - 40) / 400, (h - 40) / 600)
    x0, y0 = (w - 400 * sc) / 2, (h - 600 * sc) / 2
    tl = im.getpixel((int(x0 + 20 * sc), int(y0 + 20 * sc)))
    br = im.getpixel((int(x0 + 380 * sc), int(y0 + 580 * sc)))
    check("img2pdf", tl[0] > 180 and tl[1] < 60 and br[0] > 180 and br[1] > 180, f"Exif の向きが反映されていない (左上 {tl}, 右下 {br})")

if (d := saved("img2pdf_fit")):
    pdf = sound("img2pdf_fit", d)
    mb = [float(x) for x in pdf.pages[0].MediaBox]
    check("img2pdf_fit", abs(mb[2] - 300) < 0.01 and abs(mb[3] - 450) < 0.01, f"用紙 {mb}")

if (d := saved("images")):
    files = pdfs_in_zip(d)
    names = sorted(n for n, _ in files)
    check("images", names == ["photo_p1_1.jpg", "photo_p1_2.png"], f"名前 {names}")
    for n, b in files:
        im = Image.open(io.BytesIO(b))
        check("images", im.size in ((3000, 2000), (600, 400)), f"{n} の大きさ {im.size}")

if (d := saved("numbers")):
    sound("numbers", d)
    t = [x.replace(" ", "") for x in texts(d)]
    check("numbers", "1/9" in t[1] and "9/9" in t[9] and "/9" not in t[0], f"番号 {[x.strip()[-6:] for x in t]}")
    # 回転したページ (6 ページ目以降) でも、表示したときの下中央にあること
    for pi in (1, 7):
        im = render(d, pi, scale=1)
        W, H = im.size
        dark = [(x, y) for y in range(H - 50, H - 20) for x in range(W // 2 - 30, W // 2 + 30) if sum(im.getpixel((x, y))) < 450]
        check("numbers", len(dark) > 10, f"{pi + 1} ページ目の下中央に番号が見えない")

if (d := saved("watermark")):
    for k, pw in ((0, ""), (1, "")):
        d = saved("watermark", k)
        pdf = sound(f"watermark[{k}]", d, pw)
        for pi in (0, len(pdf.pages) - 1):
            im = render(d, pi, scale=0.5)
            W, H = im.size
            c = im.getpixel((W // 2, H // 2))
            reds = sum(1 for y in range(0, H, 4) for x in range(0, W, 4) if (p := im.getpixel((x, y)))[0] > 150 and p[1] < 100)
            check("watermark", reds > 200, f"[{k}] {pi + 1} ページ目に赤い透かしが少ない ({reds})")
        check("watermark", not pdf.is_encrypted, "暗号化が残っている")
    t = texts(saved("watermark", 0))
    check("watermark", "PAGE-01" in t[0], "元の文字が消えた")

if (d := saved("watermark_img")):
    sound("watermark_img", d)
    im = render(d, 0, scale=0.5)
    W, H = im.size
    p = im.getpixel((W // 2, H // 2))
    check("watermark_img", p[2] > p[0] + 40, f"中央が青くない {p}")

if (d := saved("protect")):
    pw = "ひみつ-pass-123"
    try:
        pikepdf.open(io.BytesIO(d))
        check("protect", False, "パスワードなしで開けてしまう")
    except pikepdf.PasswordError:
        pass
    pdf = sound("protect", d, pw)
    check("protect", pdf.is_encrypted and pdf.encryption.R == 6, "R6 でない")
    check("protect", not pdf.allow.print_highres and not pdf.allow.print_lowres and pdf.allow.extract, f"権限 {pdf.allow}")
    check("protect", "Page 1 body" in texts(d, pw)[0], "文字が読めない")
    check("protect", pdf.docinfo.get("/Title") == "検証用 Tools", f"文書情報 {pdf.docinfo.get('/Title')}")

if (d := saved("repair")):
    pdf = sound("repair", d)
    check("repair", len(pdf.pages) == 3 and "Page 3 body" in texts(d)[2], "中身")

for cid in ("compress_low",):
    check(cid, results.get(cid, {}).get("state") == "done", "失敗した")

print("NG", bad, "件")
sys.exit(1 if bad else 0)
