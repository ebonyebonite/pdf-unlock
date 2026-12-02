"""部品の検証用の正解データを JSON で出す (dev/unit.js が読む)"""
import hashlib, json, os, random, zlib, sys
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.decrepit.ciphers.algorithms import ARC4

random.seed(1)
V = []
lens = [0, 1, 3, 55, 56, 63, 64, 65, 111, 112, 119, 127, 128, 129, 200, 1000, 15296]
for n in lens:
    d = os.urandom(n)
    for k in ("md5", "sha256", "sha384", "sha512"):
        V.append({"kind": k, "in": d.hex(), "out": hashlib.new(k, d).hexdigest()})
for kl in (5, 16):
    for n in (0, 1, 32, 1000):
        key, d = os.urandom(kl), os.urandom(n)
        e = Cipher(ARC4(key), None).encryptor()
        V.append({"kind": "rc4", "key": key.hex(), "in": d.hex(), "out": (e.update(d) + e.finalize()).hex()})
for kl in (16, 32):
    for n in (16, 48, 4096):
        key, iv, d = os.urandom(kl), os.urandom(16), os.urandom(n)
        enc = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
        c = enc.update(d) + enc.finalize()
        V.append({"kind": "aesenc", "key": key.hex(), "iv": iv.hex(), "in": d.hex(), "out": c.hex()})
        V.append({"kind": "aesdec", "key": key.hex(), "iv": iv.hex(), "in": c.hex(), "out": d.hex()})
texts = [b"", b"a", b"hello " * 1000, bytes(range(256)) * 50, os.urandom(5000),
         (b"BT /F1 12 Tf 72 712 Td (Hello) Tj ET\n" * 300)]
for t in texts:
    for lvl in (0, 1, 6, 9):
        V.append({"kind": "inflate", "in": zlib.compress(t, lvl).hex(), "out": t.hex()})
    co = zlib.compressobj(9, zlib.DEFLATED, -15)
    V.append({"kind": "inflate", "in": (co.compress(t) + co.flush()).hex(), "out": t.hex()})
json.dump(V, sys.stdout)
