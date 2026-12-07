"""Ambil tangkapan layar bukti unggahan 16 tabel PDRB dari website BPS kabupaten/kota.

DIJALANKAN DI KOMPUTER ANDA (website BPS menolak akses dari server cloud).

Persiapan (sekali saja, di Command Prompt / PowerShell, dari folder ini):
    pip install playwright openpyxl requests
    (Tidak perlu 'playwright install' jika Google Chrome sudah terpasang.)

Pemakaian:
    python tangkap_layar.py              # semua 17 wilayah
    python tangkap_layar.py 7472 7471    # wilayah tertentu

Yang dilakukan per wilayah:
  1. Buka Produk > Tabel Statistik > Neraca Ekonomi, tampilkan baris maksimal,
     simpan tangkapan layar halaman daftar (00_daftar.png).
  2. Cari 16 tabel berdasarkan judul, buka tiap tabel, simpan tangkapan layar (T01..T16).
  3. Baca angka di tabel dan bandingkan dengan referensi.json (rilis).
Hasil: folder bukti/<kode>_<wilayah>/ dan rekap_web.xlsx

Jika muncul halaman cek keamanan ("Just a moment..." / "Verify you are human"),
selesaikan di jendela browser; script menunggu sampai halaman terbuka.
"""
import json
import re
import sys
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

from pencocokan import WILAYAH, bandingkan, klasifikasi_web, kode_tabel, nama_tabel, status

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = Path(__file__).resolve().parent
BUKTI = HERE / "bukti"
PROFIL = HERE / ".profil_browser"  # menyimpan cookie agar cek keamanan tidak berulang
SUBJEK = 531  # Neraca Ekonomi


def tunggu_lolos_cek(page, batas_detik=300):
    """Tunggu sampai halaman cek keamanan Cloudflare selesai (oleh pengguna bila perlu)."""
    for i in range(batas_detik):
        judul = (page.title() or "").lower()
        if "just a moment" not in judul and "attention required" not in judul:
            return True
        if i == 5:
            print("   >> Halaman cek keamanan muncul. Selesaikan di jendela browser...", flush=True)
        page.wait_for_timeout(1000)
    return False


def buka(page, url):
    page.goto(url, wait_until="domcontentloaded", timeout=90000)
    tunggu_lolos_cek(page)
    try:
        page.wait_for_load_state("networkidle", timeout=30000)
    except Exception:
        pass
    page.wait_for_timeout(1500)


def pasang_label(page, teks):
    """Sisipkan pita kecil berisi URL & waktu pengambilan di atas halaman (bukti)."""
    page.evaluate(
        """t => { let d=document.getElementById('__bukti');
        if(!d){d=document.createElement('div');d.id='__bukti';document.body.prepend(d);}
        d.textContent=t;
        d.style.cssText='position:relative;z-index:99999;background:#fff3cd;color:#000;'+
          'font:13px monospace;padding:6px 10px;border-bottom:2px solid #d39e00;word-break:break-all';
        }""",
        teks,
    )


def potret(page, path):
    pasang_label(page, f"Bukti diambil {datetime.now():%d-%m-%Y %H:%M:%S}  |  {page.url}")
    page.screenshot(path=str(path), full_page=True)


def tampilkan_maksimal(page):
    """Pilih jumlah baris terbesar pada dropdown 'Menampilkan ... Tabel Statistik'."""
    for sel in page.query_selector_all("select"):
        try:
            opsi = [o.get_attribute("value") or o.inner_text() for o in sel.query_selector_all("option")]
            angka = [o for o in opsi if str(o).strip().isdigit()]
            if angka:
                sel.select_option(max(angka, key=lambda x: int(x)))
                page.wait_for_timeout(2500)
                return
        except Exception:
            continue


def kumpulkan_tautan(page):
    """Ambil semua tautan tabel statistik di halaman daftar (termasuk halaman berikutnya)."""
    tautan, halaman = {}, 0
    while True:
        halaman += 1
        for a in page.query_selector_all("a[href*='/statistics-table/']"):
            href = a.get_attribute("href") or ""
            teks = " ".join((a.inner_text() or "").split())
            if teks and "subject=" not in href:
                tautan.setdefault(href, teks)
        # tombol halaman berikutnya (jika ada)
        nxt = page.query_selector("a[rel='next'], button[aria-label*='next' i], li.next:not(.disabled) a")
        if not nxt or halaman >= 10:
            break
        try:
            nxt.click()
            page.wait_for_timeout(2500)
        except Exception:
            break
    return tautan


def angka_id(s):
    s = (s or "").strip().replace("\xa0", "").replace(" ", "")
    if s in ("", "-", "–", "…", "...", "NA"):
        return None
    s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def baca_tabel(page):
    """Baca tabel data di halaman detail -> list {'label','nilai':[tw1..tw4,tahunan]}."""
    baris = page.evaluate(
        """() => { let best=null;
        for (const t of document.querySelectorAll('table')) {
          const n=t.querySelectorAll('tbody tr').length; if(!best||n>best.n) best={t,n}; }
        if(!best) return [];
        return [...best.t.querySelectorAll('tbody tr')].map(tr =>
          [...tr.querySelectorAll('td,th')].map(td => td.innerText.trim())); }"""
    )
    hasil = []
    for sel in baris:
        if len(sel) < 2:
            continue
        nilai = [angka_id(x) for x in sel[1:6]]
        nilai += [None] * (5 - len(nilai))
        hasil.append({"label": sel[0], "nilai": nilai})
    return hasil


def cek_wilayah(page, dom, ref):
    nama, sub = WILAYAH[dom]
    folder = BUKTI / f"{dom}_{nama.replace(' ', '_')}"
    folder.mkdir(parents=True, exist_ok=True)
    hasil = {t: {"status": "❌", "catatan": "tidak ditemukan di daftar Neraca Ekonomi"} for t in ref}

    buka(page, f"https://{sub}.bps.go.id/id/statistics-table?subject={SUBJEK}")
    tampilkan_maksimal(page)
    potret(page, folder / "00_daftar.png")
    tautan = kumpulkan_tautan(page)

    temuan = {}
    for href, teks in tautan.items():
        k = klasifikasi_web(teks)
        if k:
            temuan.setdefault(kode_tabel(*k), []).append((href, teks))

    daftar_url = page.url
    if not temuan:
        # Cadangan: judul berupa baris tabel yang bisa diklik (bukan tautan <a>)
        for tr in page.query_selector_all("table tbody tr"):
            teks = " ".join((tr.inner_text() or "").split())
            k = klasifikasi_web(teks)
            if k:
                temuan.setdefault(kode_tabel(*k), []).append((None, teks))

    for tid in sorted(ref):
        if tid not in temuan:
            continue
        href, teks = temuan[tid][0]
        try:
            if href:
                url = href if href.startswith("http") else f"https://{sub}.bps.go.id{href}"
                buka(page, url)
            else:
                url = daftar_url
                buka(page, daftar_url)
                tampilkan_maksimal(page)
                cuplikan = re.sub(r"^\d+\s+", "", teks)[:70]
                page.get_by_text(cuplikan, exact=False).first.click()
                page.wait_for_load_state("domcontentloaded")
                tunggu_lolos_cek(page)
                page.wait_for_timeout(3000)
            potret(page, folder / f"{tid}_{nama_tabel(tid).replace(' ', '_')}.png")
            b = bandingkan(ref[tid]["baris"], baca_tabel(page), ref[tid]["grup"])
            sym, cat = status(b)
            if b["dicek"] == 0:
                sym, cat = "⚠️", "tabel ada, angka tidak terbaca otomatis - cek tangkapan layar"
            if len(temuan[tid]) > 1:
                cat += f" ({len(temuan[tid])} tabel serupa, yang pertama dicek)"
            hasil[tid] = {"status": sym, "catatan": cat, "judul_web": teks, "url": page.url}
        except Exception as e:
            hasil[tid] = {"status": "❓", "catatan": f"gagal dibuka: {e}", "judul_web": teks, "url": url}
        print(f"   {tid} {nama_tabel(tid):<20} {hasil[tid]['status']} {hasil[tid]['catatan']}", flush=True)
    for tid in sorted(ref):
        if tid not in temuan:
            print(f"   {tid} {nama_tabel(tid):<20} ❌", flush=True)
    return hasil


def main():
    pilih = sys.argv[1:] or sorted(WILAYAH)
    ref = json.loads((HERE / "referensi.json").read_text(encoding="utf-8"))
    out_json = HERE / "hasil_web.json"
    semua = json.loads(out_json.read_text(encoding="utf-8")) if out_json.exists() else {}
    semua.pop("_waktu", None)
    with sync_playwright() as p:
        try:
            ctx = p.chromium.launch_persistent_context(
                str(PROFIL), channel="chrome", headless=False, viewport={"width": 1440, "height": 900})
        except Exception:
            ctx = p.chromium.launch_persistent_context(
                str(PROFIL), headless=False, viewport={"width": 1440, "height": 900})
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        for dom in pilih:
            print(f"== {dom} {WILAYAH[dom][0]}", flush=True)
            try:
                semua[dom] = cek_wilayah(page, dom, ref[dom])
            except Exception as e:
                print("   gagal:", e)
                semua[dom] = {t: {"status": "❓", "catatan": f"gagal: {e}"} for t in ref[dom]}
            out_json.write_text(json.dumps(semua, ensure_ascii=False, indent=1), encoding="utf-8")
        ctx.close()
    waktu = datetime.now().strftime("%Y-%m-%d %H:%M")
    out_json.write_text(json.dumps({"_waktu": waktu, **semua}, ensure_ascii=False, indent=1), encoding="utf-8")
    from cek_api import tulis_excel
    print("Selesai:", tulis_excel(semua, waktu, "rekap_web.xlsx", "website (tangkapan layar)"))
    print("Tangkapan layar:", BUKTI)


if __name__ == "__main__":
    main()
