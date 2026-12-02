"""解除以外の道具の検証用の検体を作る。使い方: python3 dev/make_tool_samples.py 出力フォルダ
- many.pdf: 10 ページ。ページツリーが 2 段で、回転や CropBox を親から継承するページ、しおり、リンクを含む
- photo.pdf: 大きな JPEG の写真と、Flate で圧縮した画像を含む (圧縮・画像の取り出し用)
- plain.pdf / r6_aes256.pdf (パスワード u6): 3 ページ
- broken_xref.pdf (パスワード u4): 相互参照表が壊れている
- exif6.jpg: 保存は横長、Exif の向き 6 (表示は縦長)。表示したときの左上が赤
- alpha.png: 半透明を含む PNG"""
import io, os, sys, zlib
import pikepdf
from PIL import Image, ImageDraw
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

out = sys.argv[1]
os.makedirs(out, exist_ok=True)


def text_pdf(pages, label):
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle("検証用 Tools")
    for i in range(pages):
        c.setFont("Helvetica", 18)
        c.drawString(72, 760, label(i))
        c.bookmarkPage(f"p{i}")
        c.addOutlineEntry(label(i), f"p{i}", level=0)
        c.linkAbsolute("next", f"p{(i + 1) % pages}", (72, 700, 200, 720))
        c.showPage()
    c.save()
    return buf.getvalue()


# many.pdf: 10 ページを 2 つの中間ノードに分け、片方に Rotate 90 と CropBox を持たせる
pdf = pikepdf.open(io.BytesIO(text_pdf(10, lambda i: f"PAGE-{i + 1:02d}")))
pages = list(pdf.Root.Pages.Kids)
root = pdf.Root.Pages
a = pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.Pages, Parent=root, Kids=pikepdf.Array(pages[:5]), Count=5))
b = pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.Pages, Parent=root, Kids=pikepdf.Array(pages[5:]), Count=5,
                                         Rotate=90, CropBox=pikepdf.Array([20, 20, 575, 822])))
for p in pages[:5]:
    p.Parent = a
for p in pages[5:]:
    p.Parent = b
    for k in ("/Rotate", "/CropBox", "/MediaBox"):
        if k in p:
            del p[k]
b.MediaBox = pikepdf.Array([0, 0, 595.2756, 841.8898])
root.Kids = pikepdf.Array([a, b])
pdf.save(os.path.join(out, "many.pdf"), object_stream_mode=pikepdf.ObjectStreamMode.generate)

plain = text_pdf(3, lambda i: f"Page {i + 1} body")
open(os.path.join(out, "plain.pdf"), "wb").write(plain)
with pikepdf.open(io.BytesIO(plain)) as p:
    p.save(os.path.join(out, "r6_aes256.pdf"), encryption=pikepdf.Encryption(user="u6", owner="o6", R=6))
with pikepdf.open(io.BytesIO(plain)) as p:
    p.save(os.path.join(out, "r4.pdf"), encryption=pikepdf.Encryption(user="u4", owner="o4", R=4, aes=True))
data = bytearray(open(os.path.join(out, "r4.pdf"), "rb").read())
i = data.rfind(b"startxref")
data[i + 10:i + 20] = b"999999999\n"
open(os.path.join(out, "broken_xref.pdf"), "wb").write(bytes(data))
os.remove(os.path.join(out, "r4.pdf"))

# 写真らしい画像 (なめらかな色の変化 + 細かい模様)
W, H = 3000, 2000
photo = Image.new("RGB", (W, H))
px = [((x * 255) // W, (y * 255) // H, ((x ^ y) & 255)) for y in range(0, H, 8) for x in range(0, W, 8)]
small = Image.new("RGB", (W // 8, H // 8))
small.putdata(px)
photo = small.resize((W, H), Image.BICUBIC)
jb = io.BytesIO()
photo.save(jb, "JPEG", quality=95)
pdf = pikepdf.new()
img = pikepdf.Stream(pdf, jb.getvalue())
img.Type, img.Subtype, img.Width, img.Height = pikepdf.Name.XObject, pikepdf.Name.Image, W, H
img.ColorSpace, img.BitsPerComponent, img.Filter = pikepdf.Name.DeviceRGB, 8, pikepdf.Name.DCTDecode
raw = small.resize((600, 400)).tobytes()
img2 = pikepdf.Stream(pdf, zlib.compress(raw, 9))
img2.Type, img2.Subtype, img2.Width, img2.Height = pikepdf.Name.XObject, pikepdf.Name.Image, 600, 400
img2.ColorSpace, img2.BitsPerComponent, img2.Filter = pikepdf.Name.DeviceRGB, 8, pikepdf.Name.FlateDecode
pg = pdf.add_blank_page(page_size=(595, 842))
pg.Resources = pikepdf.Dictionary(XObject=pikepdf.Dictionary(Im0=img, Im1=img2))
pg.Contents = pdf.make_stream(b"q 595 0 0 397 0 445 cm /Im0 Do Q q 595 0 0 397 0 20 cm /Im1 Do Q")
pdf.save(os.path.join(out, "photo.pdf"))

# exif6.jpg: 表示の向きで左上を赤くした縦長の絵を、反時計回りに 90 度回して保存し、向き 6 を付ける
disp = Image.new("RGB", (400, 600), (230, 230, 230))
ImageDraw.Draw(disp).rectangle([0, 0, 150, 150], fill=(220, 0, 0))
stored = disp.transpose(Image.Transpose.ROTATE_90)
exif = Image.Exif()
exif[0x0112] = 6
stored.save(os.path.join(out, "exif6.jpg"), "JPEG", quality=92, exif=exif)

alpha = Image.new("RGBA", (300, 200), (0, 0, 255, 0))
ImageDraw.Draw(alpha).ellipse([20, 20, 280, 180], fill=(0, 0, 255, 160))
alpha.save(os.path.join(out, "alpha.png"))
print("作成しました:", sorted(os.listdir(out)))
