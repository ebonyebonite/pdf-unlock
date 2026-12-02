"""dev/e2e.js の出力を元の PDF と突き合わせる。使い方: python3 dev/verify.py 検体フォルダ 出力フォルダ
- 出力がパスワードなしで開け、暗号化されていないこと
- qpdf の構造検査 (check) で問題がないこと
- 全ページの内容ストリーム、画像、文書情報、注釈、pdftotext の文字列が元と一致すること"""
import json, os, subprocess, sys
import pikepdf

src, dst = sys.argv[1:3]
results = json.load(open(os.path.join(dst, "results.json")))
bad = 0


def text(path, pw=None):
    for opt in (["-upw", pw], ["-opw", pw]) if pw is not None else ([],):
        res = subprocess.run(["pdftotext", "-q", "-enc", "UTF-8"] + opt + [path, "-"], capture_output=True)
        if res.returncode == 0:
            return res.stdout
    return None


def resolved(o, depth=0):
    """比較用に、間接参照をたどった値を作る (Parent などの循環は打ち切る)"""
    if depth > 6:
        return "..."
    if isinstance(o, pikepdf.Stream):
        return ("stream", o.read_bytes())
    if isinstance(o, pikepdf.Dictionary):
        return {k: resolved(v, depth + 1) for k, v in o.items() if k not in ("/Parent", "/P", "/Length")}
    if isinstance(o, pikepdf.Array):
        return [resolved(v, depth + 1) for v in o]
    if isinstance(o, pikepdf.String):
        return bytes(o)
    return str(o)


for r in results:
    exp, f = r["expect"], r["file"]
    if exp == "notEncrypted":
        ok = r["state"] == "info"
    elif exp == "wrong":
        ok = r["state"] == "fail"
    else:
        ok = r["state"] == "done"
        msgs = []
        if ok:
            out = pikepdf.open(r["saved"])
            if out.is_encrypted:
                msgs.append("暗号化が残っている")
            problems = list(out.check_pdf_syntax()) + list(out.get_warnings())
            if problems:
                msgs.append(f"check: {problems[:3]}")
            orig = pikepdf.open(os.path.join(src, f), password=r["pw"])
            if len(orig.pages) != len(out.pages):
                msgs.append("ページ数が違う")
            for i, (a, b) in enumerate(zip(orig.pages, out.pages)):
                if resolved(a.obj) != resolved(b.obj):
                    msgs.append(f"{i + 1} ページ目が違う")
            if resolved(orig.docinfo) != resolved(out.docinfo):
                msgs.append("文書情報が違う")
            if "/AcroForm" in orig.Root and resolved(orig.Root.AcroForm) != resolved(out.Root.AcroForm):
                msgs.append("AcroForm が違う")
            t0 = text(os.path.join(src, f), r["pw"])
            if not t0 or t0 != text(r["saved"]):
                msgs.append("pdftotext の結果が違う")
            ok = not msgs
        if msgs:
            print("  ", f, msgs)
    bad += not ok
    print(("OK " if ok else "NG ") + f)
print("NG", bad, "件 /", len(results), "件")
sys.exit(1 if bad else 0)
