@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Memasang paket yang diperlukan (sekali saja)...
python -m pip install --quiet playwright openpyxl requests
echo.
echo Menjalankan pengecekan dan tangkapan layar...
python tangkap_layar.py %*
echo.
echo Selesai. Hasil: folder "bukti" dan file rekap_web.xlsx
pause
