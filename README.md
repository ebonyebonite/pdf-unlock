# PDF パスワード解除

パスワードがわかっている PDF から暗号化を外し、パスワードなしで開ける PDF として保存するツールです。
処理はすべてブラウザの中で行い、ファイルもパスワードも外部へ送りません。外部のライブラリや CDN も使っていないので、ネットにつながっていない端末でも動きます。

## 使い方

- `index.html` をブラウザで開く (ダウンロードしてダブルクリックでよい)
- Web サーバーや GitHub Pages に置いた場合は、一度開けばサービスワーカー (`sw.js`) が保存し、以後はオフラインでも起動する

PDF を選び (複数可)、パスワードを入れて「解除する」を押すと、`元の名前_unlocked.pdf` として保存できます。
開くときのパスワード (ユーザーパスワード) と権限のパスワード (オーナーパスワード) のどちらでも解除できます。
パスワードなしで開けて印刷やコピーだけが制限されている PDF は、空欄のまま解除できます。

## 対応範囲

| 暗号 | リビジョン |
| --- | --- |
| RC4 40 ビット | R2 |
| RC4 128 ビット | R3、R4 |
| AES 128 ビット | R4 |
| AES 256 ビット | R5 (旧仕様)、R6 (PDF 2.0) |

- 相互参照ストリーム、オブジェクトストリーム、線形化、増分更新のある PDF に対応
- 相互参照表が壊れている PDF は、ファイル全体を走査して組み立て直す (画面にその旨を出す)
- 対応しないもの: 証明書 (公開鍵) で暗号化された PDF、パスワードがわからない PDF
- 電子署名付きの PDF は、解除するとファイルの中身が変わるため署名は無効になる

## しくみ

`index.html` 1 枚に、MD5・RC4・AES・SHA-256/384/512・Deflate 展開と、PDF の読み込み・書き出しを実装しています。
解除した PDF は、すべてのオブジェクトを復号して、通常の相互参照表つきの PDF として書き直したものです (オブジェクトストリームは展開して書くため、元より少し大きくなることがあります)。
ページの内容ストリームや画像は、復号したあと圧縮されたまま書き出すので、画質は変わりません。

ページには Content-Security-Policy で `default-src 'none'` を設定しており、ブラウザの機能として外部への通信ができない状態で動きます。

## 開発用の確認

```sh
pip install pikepdf pypdf reportlab pypdfium2 cryptography pillow   # pdftotext (poppler-utils) も使う
python3 dev/unit_vectors.py > /tmp/v.json && node dev/unit.js /tmp/v.json   # 暗号・ハッシュ・展開の部品を Python の結果と照合
python3 dev/make_samples.py /tmp/s          # いろいろな方式で暗号化した検体を作る
node dev/e2e.js /tmp/s /tmp/o               # 画面を操作して解除 (Playwright)
python3 -B dev/verify.py /tmp/s /tmp/o      # 出力を元と照合 (構造検査・全ページ・文書情報・抽出文字列)
python3 -B dev/render_compare.py /tmp/s /tmp/o   # 描画の画素を比較
python3 -m http.server 8790 & node dev/offline.js /tmp/s   # 通信を断っても起動・解除できるか
```

`sw.js` を使う形で公開している場合、`index.html` などを変えたら `sw.js` の `VERSION` を上げてください。
