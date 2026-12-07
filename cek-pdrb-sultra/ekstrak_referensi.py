"""Ekstrak 16 tabel referensi PDRB triwulanan per kabupaten/kota dari file rilis.

Hasil: referensi.json berisi, untuk setiap kode wilayah (7401..7472),
16 tabel dengan kode T01..T16, judul asli, dan baris angka (Tw I-IV, Tahunan).

Pemakaian:  python3 ekstrak_referensi.py
"""
import json
import re
from pathlib import Path

import openpyxl

HERE = Path(__file__).resolve().parent
FILES = {"LU": HERE / "rilis" / "rilis_LU.xlsx", "PENG": HERE / "rilis" / "rilis_PENG.xlsx"}

# 8 jenis tabel; LU = T01..T08, PENG = T09..T16
JENIS = [
    ("ADHB", "PDRB ADHB"),
    ("ADHK", "PDRB ADHK"),
    ("DIST", "Distribusi ADHB"),
    ("QTQ", "Laju pertumbuhan q-to-q"),
    ("YOY", "Laju pertumbuhan y-on-y"),
    ("CTC", "Laju pertumbuhan c-to-c"),
    ("SOG_YOY", "Sumber pertumbuhan y-on-y"),
    ("SOG_CTC", "Sumber pertumbuhan c-to-c"),
]


def klasifikasi(judul: str):
    """Kembalikan kode jenis tabel dari judul (Indonesia), atau None."""
    t = judul.lower()
    if "produk domestik regional bruto" not in t:
        return None
    periode = None
    if re.search(r"q-to-q", t):
        periode = "QTQ"
    elif re.search(r"y-on-y", t):
        periode = "YOY"
    elif re.search(r"c-to-c", t):
        periode = "CTC"
    if t.startswith("sumber pertumbuhan"):
        return "SOG_" + periode if periode else None
    if t.startswith("laju pertumbuhan"):
        return periode
    if t.startswith("distribusi"):
        return "DIST"
    if t.startswith("produk domestik"):
        if "harga berlaku" in t:
            return "ADHB"
        if "harga konstan" in t:
            return "ADHK"
    return None


def angka(v):
    if isinstance(v, (int, float)):
        return float(v)
    return None  # '-', kosong, dll.


def ekstrak_sheet(ws):
    tabel = {}
    rows = list(ws.iter_rows(values_only=True))
    i = 0
    while i < len(rows):
        a = rows[i][0]
        kode = klasifikasi(a.strip()) if isinstance(a, str) else None
        if kode and kode not in tabel:
            judul = " ".join(a.split())
            baris = []
            j = i + 1
            while j < len(rows):
                r = rows[j]
                c0 = r[0]
                if isinstance(c0, str) and c0.strip().lower().startswith("catatan"):
                    break
                vals = [angka(x) for x in r[2:7]]
                header = isinstance(c0, str) and c0.strip().lower().startswith(
                    ("lapangan usaha", "komponen pengeluaran")
                )
                if not header and any(v is not None for v in vals):
                    label = " ".join(
                        str(x).strip() for x in r[:2] if x is not None and str(x).strip()
                    )
                    label = label.split("/")[0].strip()  # buang terjemahan Inggris
                    baris.append({"label": label, "nilai": vals})
                j += 1
            tabel[kode] = {"judul": judul, "baris": baris}
            i = j
        i += 1
    return tabel


def main():
    hasil = {}
    for grup, path in FILES.items():
        wb = openpyxl.load_workbook(path, data_only=True)
        offset = 0 if grup == "LU" else 8
        for name in wb.sheetnames:
            if not re.fullmatch(r"74\d\d", name) or name == "7400":
                continue
            tabel = ekstrak_sheet(wb[name])
            wil = hasil.setdefault(name, {})
            for k, (kode, nama) in enumerate(JENIS):
                tid = f"T{offset + k + 1:02d}"
                t = tabel.get(kode)
                wil[tid] = {
                    "grup": grup,
                    "jenis": kode,
                    "nama": f"{nama} ({'Lapangan Usaha' if grup == 'LU' else 'Pengeluaran'})",
                    "judul_rilis": t["judul"] if t else None,
                    "baris": t["baris"] if t else [],
                }
    out = HERE / "referensi.json"
    out.write_text(json.dumps(hasil, ensure_ascii=False, indent=1))
    # ringkasan
    for kode, tabs in sorted(hasil.items()):
        kosong = [t for t, v in tabs.items() if not v["baris"]]
        print(kode, f"{16 - len(kosong)}/16 tabel terbaca", "KOSONG: " + ",".join(kosong) if kosong else "")
    print("Tersimpan:", out)


if __name__ == "__main__":
    main()
