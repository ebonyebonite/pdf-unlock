"""検証用の暗号化 PDF を作る。使い方: python3 dev/make_samples.py 出力フォルダ
出力フォルダに PDF と cases.json (ファイル名・入れるパスワード・期待する結果) を書く"""
import io, json, os, sys
import pikepdf
from pypdf import PdfReader, PdfWriter
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen import canvas
from reportlab.lib import pdfencrypt
from PIL import Image

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
pdfmetrics.registerFont(UnicodeCIDFont("HeiseiKakuGo-W5"))


def base_pdf(encrypt=None, pages=3, image=True):
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, encrypt=encrypt)
    c.setTitle("検証用の文書 Test Document")
    c.setAuthor("テスト")
    for i in range(pages):
        c.setFont("HeiseiKakuGo-W5", 14)
        c.drawString(72, 760, f"第{i + 1}頁 日本語の本文です。Page {i + 1} body text.")
        c.setFont("Helvetica", 11)
        for k in range(30):
            c.drawString(72, 730 - 20 * k, f"line {k} of page {i + 1}: The quick brown fox (jumps) \\ over")
        if image and i == 0:
            img = Image.new("RGB", (64, 64))
            img.putdata([(x * 4, y * 4, 128) for y in range(64) for x in range(64)])
            p = os.path.join(out, "_img.png")
            img.save(p)
            c.drawImage(p, 400, 600, 64, 64)
        c.linkURL("https://example.com/", (72, 100, 200, 120))
        c.showPage()
    c.save()
    return buf.getvalue()


plain = base_pdf()
open(os.path.join(out, "plain.pdf"), "wb").write(plain)
cases = [{"file": "plain.pdf", "pw": "", "expect": "notEncrypted"}]


def pk(name, enc, pw_try, expect="ok", **save):
    if enc.R < 4:
        enc = pikepdf.Encryption(user=enc.user, owner=enc.owner, R=enc.R, allow=enc.allow, aes=False, metadata=False)
    with pikepdf.open(io.BytesIO(plain)) as pdf:
        # フォームの文字列も暗号化の対象にする
        pdf.Root.AcroForm = pdf.make_indirect(pikepdf.Dictionary(Fields=pikepdf.Array(), DA=pikepdf.String("/Helv 0 Tf 0 g")))
        pdf.docinfo["/Subject"] = "件名 (括弧) と \\ 記号"
        pdf.save(os.path.join(out, name), encryption=enc, **save)
    cases.append({"file": name, "pw": pw_try, "expect": expect})


A = pikepdf.Permissions
restrict = A(print_lowres=False, print_highres=False, extract=False, modify_other=False)
pk("r2_rc4_40_user.pdf", pikepdf.Encryption(user="user", owner="owner", R=2, allow=restrict), "user")
pk("r2_rc4_40_owner.pdf", pikepdf.Encryption(user="user", owner="owner", R=2), "owner")
pk("r3_rc4_128.pdf", pikepdf.Encryption(user="u3", owner="o3", R=3), "u3")
pk("r3_rc4_128_owner.pdf", pikepdf.Encryption(user="u3", owner="o3", R=3), "o3")
pk("r4_rc4.pdf", pikepdf.Encryption(user="u4", owner="o4", R=4, aes=False, metadata=False), "u4")
pk("r4_aes128.pdf", pikepdf.Encryption(user="u4", owner="o4", R=4, aes=True), "u4")
pk("r4_aes128_meta_plain.pdf", pikepdf.Encryption(user="u4", owner="o4", R=4, aes=True, metadata=False), "o4")
pk("r4_aes128_objstm.pdf", pikepdf.Encryption(user="u4", owner="o4", R=4, aes=True), "u4", object_stream_mode=pikepdf.ObjectStreamMode.generate)
pk("r6_aes256.pdf", pikepdf.Encryption(user="u6", owner="o6", R=6), "u6")
pk("r6_aes256_owner.pdf", pikepdf.Encryption(user="u6", owner="o6", R=6), "o6")
pk("r6_aes256_objstm.pdf", pikepdf.Encryption(user="u6", owner="o6", R=6), "u6", object_stream_mode=pikepdf.ObjectStreamMode.generate)
pk("r6_aes256_linear.pdf", pikepdf.Encryption(user="u6", owner="o6", R=6), "u6", linearize=True)
pk("r6_unicode.pdf", pikepdf.Encryption(user="パスワード😀", owner="オーナー", R=6), "パスワード😀")
pk("r6_owner_only.pdf", pikepdf.Encryption(user="", owner="secret", R=6, allow=restrict), "")
pk("r6_owner_only_pw.pdf", pikepdf.Encryption(user="", owner="secret", R=6, allow=restrict), "secret")
pk("r6_wrong.pdf", pikepdf.Encryption(user="u6", owner="o6", R=6), "nope", expect="wrong")
pk("r4_wrong.pdf", pikepdf.Encryption(user="u4", owner="o4", R=4, aes=True), "nope", expect="wrong")
pk("r6_empty_given.pdf", pikepdf.Encryption(user="u6", owner="o6", R=6), "", expect="wrong")

# pypdf による R5 (AES-256、旧仕様) と AES-128
for alg, name in (("AES-256-R5", "pypdf_r5.pdf"), ("AES-128", "pypdf_aes128.pdf"), ("RC4-128", "pypdf_rc4.pdf")):
    w = PdfWriter(clone_from=PdfReader(io.BytesIO(plain)))
    w.encrypt("pu", "po", algorithm=alg)
    w.write(os.path.join(out, name))
    cases.append({"file": name, "pw": "pu", "expect": "ok"})

# reportlab 自身の暗号化 (リテラル文字列に生のバイトが入る)
for strength, name in ((40, "rl_rc4_40.pdf"), (128, "rl_rc4_128.pdf")):
    enc = pdfencrypt.StandardEncryption("ru", ownerPassword="ro", canPrint=0, strength=strength)
    open(os.path.join(out, name), "wb").write(base_pdf(encrypt=enc))
    cases.append({"file": name, "pw": "ru", "expect": "ok"})

# 大きめのファイル (画像 20 枚、AES-256)
big = pikepdf.new()
import zlib
for i in range(20):
    raw = os.urandom(600 * 600 * 3)
    img = pikepdf.Stream(big, zlib.compress(raw, 1))
    img.Type, img.Subtype, img.Width, img.Height = pikepdf.Name.XObject, pikepdf.Name.Image, 600, 600
    img.ColorSpace, img.BitsPerComponent, img.Filter = pikepdf.Name.DeviceRGB, 8, pikepdf.Name.FlateDecode
    pg = big.add_blank_page(page_size=(600, 600))
    pg.Resources = pikepdf.Dictionary(XObject=pikepdf.Dictionary(Im0=img))
    pg.Contents = big.make_stream(b"q 600 0 0 600 0 0 cm /Im0 Do Q")
big.save(os.path.join(out, "big_aes256.pdf"), encryption=pikepdf.Encryption(user="big", owner="big", R=6))
cases.append({"file": "big_aes256.pdf", "pw": "big", "expect": "ok"})

# 相互参照表を壊したもの (組み立て直しの確認)
data = bytearray(open(os.path.join(out, "r4_aes128.pdf"), "rb").read())
i = data.rfind(b"startxref")
data[i + 10:i + 20] = b"999999999\n"
open(os.path.join(out, "broken_xref.pdf"), "wb").write(bytes(data))
cases.append({"file": "broken_xref.pdf", "pw": "u4", "expect": "ok"})

os.remove(os.path.join(out, "_img.png"))
json.dump(cases, open(os.path.join(out, "cases.json"), "w"), ensure_ascii=False, indent=1)
print(len(cases), "件")
