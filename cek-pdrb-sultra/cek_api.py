"""Cek 16 tabel PDRB triwulanan di 17 kabupaten/kota lewat Web API BPS.

Pemakaian:
    BPS_API_KEY=... python3 cek_api.py            # semua wilayah
    BPS_API_KEY=... python3 cek_api.py 7472       # satu/lebih wilayah
Opsi: --tahun 2026 (default), --dump (simpan respons mentah ke folder raw/)

Hasil:
    hasil_api.json  : detail per wilayah per tabel (var_id, judul, URL website, status)
    rekap.xlsx      : matriks 17 x 16 + sheet detail
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

from pencocokan import WILAYAH, bandingkan, klasifikasi_web, kode_tabel, nama_tabel, status

HERE = Path(__file__).resolve().parent
BASE = "https://webapi.bps.go.id/v1/api"
SESSION = None
KEY = os.environ.get("BPS_API_KEY", "").strip().strip("[]<>\"' ")
DUMP = False


def api(path, **params):
    """GET {BASE}/{path}/key/{KEY}/ dengan retry sederhana."""
    global SESSION
    if SESSION is None:
        import requests
        SESSION = requests.Session()
    seg = "/".join(f"{k}/{v}" for k, v in params.items())
    url = f"{BASE}/{path}/{seg}/key/{KEY}/"
    for coba in range(8):
        try:
            r = SESSION.get(url, timeout=60)
            j = r.json()
            if j.get("code") == "RATE_LIMITED":
                tunggu = int(j.get("retry_after", 60) or 60) + 2
                print(f"   (batas permintaan API, menunggu {tunggu} detik)", flush=True)
                time.sleep(tunggu)
                continue
            if DUMP:
                d = HERE / "raw"
                d.mkdir(exist_ok=True)
                (d / (f"{path}_{seg}".replace("/", "_") + ".json")).write_text(
                    json.dumps(j, ensure_ascii=False, indent=1))
            time.sleep(1.0)
            return j
        except Exception as e:  # jaringan / JSON rusak
            if coba == 7:
                raise
            time.sleep(2 * (coba + 1))
    raise RuntimeError("API terus menolak (rate limit)")


def daftar_semua(model, domain):
    """Ambil semua halaman list/model/{model}/domain/{domain}."""
    items, page = [], 1
    while True:
        j = api("list", model=model, lang="ind", domain=domain, page=page)
        if j.get("status") != "OK":
            raise RuntimeError(f"API menolak permintaan: {j.get('message') or j}")
        if j.get("data-availability") != "available":
            break
        meta, data = j["data"][0], j["data"][1]
        items.extend(data)
        if page >= int(meta.get("pages", 1)):
            break
        page += 1
    return items


def ambil_data(domain, var_id, tahun):
    """Ambil tabel dinamis -> list baris {'label','nilai':[tw1..tw4,tahunan]} atau None."""
    j = api("list", model="data", lang="ind", domain=domain, var=var_id, th=tahun - 1900)
    if str(j.get("status", "")).upper() != "OK":
        raise RuntimeError(f"API menolak permintaan data var {var_id}: {j.get('message') or j}")
    if j.get("data-availability") != "available" or "datacontent" not in j:
        return None, j
    var = str(j["var"][0]["val"]) if j.get("var") else str(var_id)
    turvar = j.get("turvar") or [{"val": 0, "label": "Tidak ada"}]
    th = [t for t in j.get("tahun", []) if str(t["label"]) == str(tahun)]
    if not th:
        return None, j
    th = str(th[0]["val"])
    turth = j.get("turtahun", [])
    # urutkan turtahun: Triwulan I..IV lalu Tahunan
    urut = []
    for nama in ["triwulan i", "triwulan ii", "triwulan iii", "triwulan iv"]:
        hit = [t for t in turth if str(t["label"]).strip().lower() == nama]
        urut.append(str(hit[0]["val"]) if hit else None)
    tahunan = [t for t in turth if str(t["label"]).strip().lower() in ("tahunan", "jumlah", "total")]
    urut.append(str(tahunan[0]["val"]) if tahunan else None)

    dc = j["datacontent"]
    baris = []
    for vv in j.get("vervar", []):
        for tv in turvar[:1]:  # tabel PDRB umumnya tanpa turunan variabel
            nilai = []
            for tt in urut:
                if tt is None:
                    nilai.append(None)
                    continue
                v = dc.get(f"{vv['val']}{var}{tv['val']}{th}{tt}")
                try:
                    nilai.append(float(v) if v not in (None, "", "-") else None)
                except (TypeError, ValueError):
                    nilai.append(None)
            baris.append({"label": vv["label"], "nilai": nilai})
    return baris, j


def url_web(sub, var_id):
    import base64
    kode = base64.b64encode(f"{var_id}#2".encode()).decode()
    return f"https://{sub}.bps.go.id/id/statistics-table/2/{kode}/tabel.html"


def cek_wilayah(domain, ref, tahun):
    nama, sub = WILAYAH[domain]
    hasil = {tid: {"status": "❌", "catatan": "tidak ditemukan"} for tid in ref}

    # 1) tabel dinamis
    kandidat = {}
    for v in daftar_semua("var", domain):
        k = klasifikasi_web(v.get("title", ""))
        if k:
            kandidat.setdefault(kode_tabel(*k), []).append(v)
    # 2) tabel statis (hanya untuk ditandai; angkanya dicek manual)
    statis = {}
    perlu_statis = any(tid not in kandidat for tid in ref)
    for s in (daftar_semua("statictable", domain) if perlu_statis else []):
        k = klasifikasi_web(s.get("title", ""))
        if k:
            statis.setdefault(kode_tabel(*k), []).append(s)

    for tid in ref:
        grup = ref[tid]["grup"]
        terbaik = None
        for v in kandidat.get(tid, []):
            baris, _ = ambil_data(domain, v["var_id"], tahun)
            if baris is None:
                h = {"status": "⚠️", "catatan": f"tabel ada, isi {tahun} belum tersedia di API "
                     "(kemungkinan baru diunggah) - cek tangkapan layar"}
            else:
                b = bandingkan(ref[tid]["baris"], baris, grup)
                sym, cat = status(b)
                h = {"status": sym, "catatan": cat, "beda": b["beda"]}
            h.update(var_id=v["var_id"], judul_web=v.get("title"), url=url_web(sub, v["var_id"]),
                     jenis_tabel="dinamis")
            # pilih kandidat terbaik: ✅ > ⚠️
            if terbaik is None or (h["status"] == "✅" and terbaik["status"] != "✅"):
                terbaik = h
        if terbaik:
            if len(kandidat.get(tid, [])) > 1:
                terbaik["catatan"] += f" ({len(kandidat[tid])} tabel serupa)"
            hasil[tid] = terbaik
        elif statis.get(tid):
            s = statis[tid][0]
            hasil[tid] = {"status": "⚠️", "catatan": "ada sebagai tabel statis, cek angka manual",
                          "judul_web": s.get("title"), "jenis_tabel": "statis",
                          "table_id": s.get("table_id")}
    return hasil


def tulis_excel(semua, waktu, nama_file="rekap.xlsx", sumber="Web API BPS"):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    tids = [f"T{i:02d}" for i in range(1, 17)]
    warna = {"✅": "C6EFCE", "⚠️": "FFEB9C", "❌": "FFC7CE", "❓": "D9D9D9"}
    wb = Workbook()
    ws = wb.active
    ws.title = "Matriks"
    ws.append([f"Rekap unggahan 16 tabel PDRB triwulanan, dicek via {sumber} {waktu}"])
    ws.append(["Kode", "Wilayah"] + [f"{t}\n{nama_tabel(t)}" for t in tids] + ["✅", "⚠️", "❌"])
    for c in ws[2]:
        c.font = Font(bold=True)
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
    for dom in sorted(semua):
        h = semua[dom]
        row = [dom, WILAYAH[dom][0]] + [h[t]["status"] for t in tids]
        row += [sum(h[t]["status"] == s for t in tids) for s in ("✅", "⚠️", "❌")]
        ws.append(row)
        for i, t in enumerate(tids):
            c = ws.cell(ws.max_row, 3 + i)
            c.fill = PatternFill("solid", fgColor=warna.get(h[t]["status"], "FFFFFF"))
            c.alignment = Alignment(horizontal="center")
            if h[t].get("url"):
                c.hyperlink = h[t]["url"]
    ws.column_dimensions["B"].width = 28
    ws.row_dimensions[2].height = 60
    for i in range(16):
        ws.column_dimensions[ws.cell(2, 3 + i).column_letter].width = 11
    ws.freeze_panes = "C3"
    ws.append([])
    ws.append(["Keterangan: ✅ ada & angka cocok dengan rilis | ⚠️ ada tapi Tw III kosong/angka beda/"
               "tabel statis | ❌ belum ditemukan | ❓ gagal dicek"])

    d = wb.create_sheet("Detail")
    d.append(["Kode", "Wilayah", "Tabel", "Nama tabel", "Status", "Catatan", "Judul di web", "URL"])
    for dom in sorted(semua):
        for t in tids:
            h = semua[dom][t]
            d.append([dom, WILAYAH[dom][0], t, nama_tabel(t), h["status"], h.get("catatan"),
                      h.get("judul_web"), h.get("url")])
    for col, w in zip("ABCDEFGH", [7, 26, 6, 18, 7, 60, 80, 60]):
        d.column_dimensions[col].width = w
    out = HERE / nama_file
    wb.save(out)
    return out


def main():
    global DUMP
    ap = argparse.ArgumentParser()
    ap.add_argument("wilayah", nargs="*", default=sorted(WILAYAH))
    ap.add_argument("--tahun", type=int, default=2026)
    ap.add_argument("--dump", action="store_true")
    ap.add_argument("--lanjut", action="store_true", help="lewati wilayah yang sudah tercek")
    a = ap.parse_args()
    DUMP = a.dump
    if not KEY:
        sys.exit("BPS_API_KEY belum di-set.")
    ref = json.loads((HERE / "referensi.json").read_text())
    out_json = HERE / "hasil_api.json"
    semua = json.loads(out_json.read_text()) if out_json.exists() else {}
    semua.pop("_waktu", None)
    for dom in a.wilayah:
        if a.lanjut and dom in semua and all(h["status"] != "❓" for h in semua[dom].values()):
            print(f"== {dom} sudah ada, dilewati", flush=True)
            continue
        print(f"== {dom} {WILAYAH[dom][0]}", flush=True)
        try:
            semua[dom] = cek_wilayah(dom, ref[dom], a.tahun)
        except Exception as e:
            semua[dom] = {t: {"status": "❓", "catatan": f"gagal: {e}"} for t in ref[dom]}
        for t, h in semua[dom].items():
            print(f"   {t} {nama_tabel(t):<20} {h['status']} {h.get('catatan', '')}", flush=True)
        out_json.write_text(json.dumps(semua, ensure_ascii=False, indent=1))  # simpan per wilayah
    waktu = datetime.now().strftime("%Y-%m-%d %H:%M")
    out_json.write_text(json.dumps({"_waktu": waktu, **semua}, ensure_ascii=False, indent=1))
    print("Tersimpan:", out_json, tulis_excel(semua, waktu))


if __name__ == "__main__":
    main()
