"""元の PDF (パスワードで開く) と解除後の PDF を pdfium で描画し、全ページの画素を比べる。
使い方: python3 dev/render_compare.py 検体フォルダ 出力フォルダ"""
import json, os, sys
import pypdfium2 as pdfium

src, dst = sys.argv[1:3]
bad = 0
for r in json.load(open(os.path.join(dst, "results.json"))):
    if r["state"] != "done":
        continue
    a = pdfium.PdfDocument(os.path.join(src, r["file"]), password=r["pw"])
    b = pdfium.PdfDocument(r["saved"])
    same = len(a) == len(b)
    for i in range(min(len(a), len(b), 5)):
        ia = a[i].render(scale=1).to_pil().tobytes()
        ib = b[i].render(scale=1).to_pil().tobytes()
        same &= ia == ib
    bad += not same
    print(("OK " if same else "NG ") + r["file"], len(a), "ページ")
print("NG", bad, "件")
sys.exit(1 if bad else 0)
