"""Logika bersama: daftar wilayah, klasifikasi judul tabel, pencocokan baris dan angka."""
import re

WILAYAH = {
    "7401": ("Kabupaten Buton", "butonkab"),
    "7402": ("Kabupaten Muna", "munakab"),
    "7403": ("Kabupaten Konawe", "konawekab"),
    "7404": ("Kabupaten Kolaka", "kolakakab"),
    "7405": ("Kabupaten Konawe Selatan", "konselkab"),
    "7406": ("Kabupaten Bombana", "bombanakab"),
    "7407": ("Kabupaten Wakatobi", "wakatobikab"),
    "7408": ("Kabupaten Kolaka Utara", "kolutkab"),
    "7409": ("Kabupaten Buton Utara", "buturkab"),
    "7410": ("Kabupaten Konawe Utara", "konutkab"),
    "7411": ("Kabupaten Kolaka Timur", "koltimkab"),
    "7412": ("Kabupaten Konawe Kepulauan", "konkepkab"),
    "7413": ("Kabupaten Muna Barat", "munbarkab"),
    "7414": ("Kabupaten Buton Tengah", "butengkab"),
    "7415": ("Kabupaten Buton Selatan", "buselkab"),
    "7471": ("Kota Kendari", "kendarikota"),
    "7472": ("Kota Baubau", "baubaukota"),
}

JENIS = ["ADHB", "ADHK", "DIST", "QTQ", "YOY", "CTC", "SOG_YOY", "SOG_CTC"]
NAMA_JENIS = {
    "ADHB": "PDRB ADHB", "ADHK": "PDRB ADHK", "DIST": "Distribusi ADHB",
    "QTQ": "Laju q-to-q", "YOY": "Laju y-on-y", "CTC": "Laju c-to-c",
    "SOG_YOY": "SoG y-on-y", "SOG_CTC": "SoG c-to-c",
}


def kode_tabel(grup, jenis):
    """('LU','CTC') -> 'T06'; ('PENG','CTC') -> 'T14'."""
    return f"T{JENIS.index(jenis) + 1 + (0 if grup == 'LU' else 8):02d}"


def nama_tabel(tid):
    n = int(tid[1:]) - 1
    grup = "LU" if n < 8 else "Peng"
    return f"{grup} {NAMA_JENIS[JENIS[n % 8]]}"


def klasifikasi_web(judul):
    """Judul tabel di website/API -> (grup, jenis) atau None.

    Hanya tabel PDRB *triwulanan*; tabel tahunan diabaikan.
    """
    t = " ".join(str(judul).lower().split())
    if "produk domestik regional bruto" not in t and "pdrb" not in t:
        return None
    if "triwulan" not in t:
        return None
    if "lapangan usaha" in t:
        grup = "LU"
    elif "pengeluaran" in t:
        grup = "PENG"
    else:
        return None
    periode = None
    if re.search(r"q[\s-]*to[\s-]*q", t):
        periode = "QTQ"
    elif re.search(r"y[\s-]*on[\s-]*y", t):
        periode = "YOY"
    elif re.search(r"c[\s-]*to[\s-]*c", t):
        periode = "CTC"
    if t.startswith("sumber pertumbuhan"):
        return (grup, "SOG_" + periode) if periode else None
    if t.startswith("laju pertumbuhan"):
        return (grup, periode) if periode else None
    if t.startswith("distribusi"):
        return grup, "DIST"
    if t.startswith("produk domestik") or t.startswith("pdrb"):
        if "harga berlaku" in t:
            return grup, "ADHB"
        if "harga konstan" in t:
            return grup, "ADHK"
    return None


_PENG_KATA = [
    ("1", ["rumah tangga"]),
    ("2", ["lnprt", "lembaga non profit", "lembaga nonprofit"]),
    ("3", ["pemerintah"]),
    ("4", ["pembentukan modal", "pmtb"]),
    ("5", ["lainnya", "inventori", "ekspor", "net"]),
]


def kunci_baris(label, grup):
    """Label baris -> kunci pembanding: 'A', 'M,N', 'R,S,T,U', '1'..'5', 'PDRB', atau None."""
    s = " ".join(str(label).split())
    low = s.lower()
    if low.startswith("produk domestik regional bruto") or low.startswith("pdrb"):
        return "PDRB"
    if grup == "LU":
        m = re.match(r"^([A-U](?:\s*,\s*[A-U])*)[\s.]", s + " ")
        return m.group(1).replace(" ", "") if m else None
    m = re.match(r"^([1-7])[\s.]", s + " ")
    if m and m.group(1) in "12345":
        return m.group(1)
    for k, kata in _PENG_KATA:
        if any(w in low for w in kata):
            return k
    return None


def bandingkan(ref_baris, web_baris, grup, tol=0.011):
    """Bandingkan Tw I-III dan Tahunan (jika ada) antara referensi dan website.

    ref_baris, web_baris: list {'label':..., 'nilai':[tw1,tw2,tw3,tw4,tahunan]}
    Kembalikan dict: tw3_ada, dicek, beda (list), tak_cocok_label (list).
    """
    web = {}
    for b in web_baris:
        k = kunci_baris(b["label"], grup)
        if k:
            web[k] = b["nilai"]
    hasil = {"tw3_ada": False, "dicek": 0, "beda": [], "tak_ditemukan": []}
    pdrb = web.get("PDRB")
    if pdrb and len(pdrb) > 2 and pdrb[2] is not None:
        hasil["tw3_ada"] = True
    elif any(len(v) > 2 and v[2] is not None for v in web.values()):
        hasil["tw3_ada"] = True
    for b in ref_baris:
        k = kunci_baris(b["label"], grup)
        if k is None:
            continue
        if k not in web:
            hasil["tak_ditemukan"].append(k)
            continue
        for i, kol in enumerate(["Tw I", "Tw II", "Tw III", "Tw IV", "Tahunan"]):
            r = b["nilai"][i] if i < len(b["nilai"]) else None
            w = web[k][i] if i < len(web[k]) else None
            if r is None:
                continue  # referensi kosong (mis. Tw IV) -> tidak dicek
            hasil["dicek"] += 1
            if w is None and round(r, 2) == 0:
                continue  # nol di rilis sering tampil '-' di website
            if w is None or abs(round(r, 2) - round(w, 2)) > tol:
                hasil["beda"].append({"baris": k, "kolom": kol, "rilis": round(r, 2),
                                      "web": None if w is None else round(w, 2)})
    return hasil


def status(hasil):
    """Ringkas hasil bandingkan -> (simbol, catatan)."""
    if not hasil["tw3_ada"]:
        return "⚠️", "Tw III kosong"
    if hasil["beda"]:
        contoh = "; ".join(f"{d['baris']} {d['kolom']}: rilis {d['rilis']} vs web {d['web']}"
                           for d in hasil["beda"][:3])
        return "⚠️", f"{len(hasil['beda'])} angka beda ({contoh})"
    if hasil["tak_ditemukan"]:
        return "⚠️", "baris tak ditemukan: " + ",".join(hasil["tak_ditemukan"])
    return "✅", f"{hasil['dicek']} angka cocok"
