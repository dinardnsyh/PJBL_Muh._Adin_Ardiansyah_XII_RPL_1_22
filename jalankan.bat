@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === ADF CONCEPT - mode uji coba ===
python -m pip install -q -r requirements.txt || goto galat
set FLASK_APP=app
python -m flask create-admin --username admin --password Demo12345 --hanya-jika-kosong
echo.
echo  Laptop : http://127.0.0.1:5000
echo  Admin  : http://127.0.0.1:5000/admin   (username: admin, sandi: Demo12345)
echo  HP     : satu Wi-Fi dengan laptop, buka http://ALAMAT-IP-LAPTOP:5000
echo           (alamat IPv4 laptop: lihat baris "IPv4 Address" di bawah)
echo.
ipconfig | findstr /i "IPv4"
echo.
echo  Tekan Ctrl+C untuk berhenti.
python -m flask run --host 0.0.0.0 --port 5000
goto :eof
:galat
echo Gagal memasang paket. Pastikan Python sudah terpasang dan internet aktif.
pause
