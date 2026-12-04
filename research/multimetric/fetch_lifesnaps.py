import json
import struct
from pathlib import Path
from urllib.request import Request, urlopen

url = "https://zenodo.org/records/7229547/files/rais_anonymized.zip"
size = 615037493
with urlopen(Request(url, headers={"Range": f"bytes={size - 65536}-{size - 1}"}), timeout=30) as r:
    print(r.status, r.headers.get("Content-Range"))
    b = r.read(65536)
    if r.status != 206:
        raise RuntimeError("Range unsupported")
p = b.rfind(b"PK\x05\x06")
e = struct.unpack_from("<4s4H2LH", b, p)
length, offset = e[5:7]
with urlopen(Request(url, headers={"Range": f"bytes={offset}-{offset + length - 1}"}), timeout=30) as r:
    if r.status != 206:
        raise RuntimeError("Range unsupported")
    b = r.read(length)
p = 0
while p < len(b):
    h = struct.unpack_from("<4s6H3L5H2L", b, p)
    n, x, c = h[10:13]
    name = b[p + 46 : p + 46 + n].decode()
    if name.endswith("/daily_fitbit_sema_df_unprocessed.csv"):
        import csv
        import hashlib
        import json
        import zlib
        from pathlib import Path

        with urlopen(Request(url, headers={"Range": f"bytes={h[-1]}-{h[-1] + 29}"}), timeout=30) as r:
            if r.status != 206:
                raise RuntimeError("Range unsupported")
            local = r.read(30)
        header = struct.unpack("<4s5H3L2H", local)
        start = h[-1] + 30 + header[-2] + header[-1]
        with urlopen(Request(url, headers={"Range": f"bytes={start}-{start + h[8] - 1}"}), timeout=30) as r:
            assert r.status == 206
            payload = zlib.decompress(r.read(), -15)
        assert len(payload) == h[9] and zlib.crc32(payload) == h[7]
        pinned = json.loads(Path(__file__).with_name("lifesnaps-source.json").read_text())
        if hashlib.sha256(payload).hexdigest() != pinned["member_sha256"]:
            raise RuntimeError("LifeSnaps member does not match the pinned SHA-256")
        folder = Path(__file__).resolve().parents[2] / ".cache/lifesnaps"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "daily.csv").write_bytes(payload)
        metadata = {
            "dataset": "LifeSnaps",
            "version": "Zenodo 7229547",
            "url": url,
            "member": name,
            "license": "CC-BY-4.0",
            "zip_crc32": hex(h[7]),
            "member_sha256": hashlib.sha256(payload).hexdigest(),
            "source": "https://doi.org/10.5281/zenodo.7229547",
        }
        (folder / "provenance.json").write_text(json.dumps(metadata, indent=2) + "\n")
        rows = list(csv.DictReader(payload.decode().splitlines()))
        print("Rows:", len(rows))
        print("Columns:", list(rows[0]))
        break
    p += 46 + n + x + c

else:
    raise RuntimeError("Pinned daily CSV not found in archive")
