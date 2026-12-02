#!/usr/bin/env bash
# Mode uji coba di laptop (Linux/Mac). Jalankan: bash jalankan.sh
cd "$(dirname "$0")"
python3 -m pip install -q -r requirements.txt || { echo "Gagal memasang paket."; exit 1; }
export FLASK_APP=app
python3 -m flask create-admin --username admin --password Demo12345 --hanya-jika-kosong
IP=$( (hostname -I 2>/dev/null || ipconfig getifaddr en0 2>/dev/null) | awk '{print $1}')
echo
echo " Laptop : http://127.0.0.1:5000"
echo " Admin  : http://127.0.0.1:5000/admin  (username: admin, sandi: Demo12345)"
echo " HP     : satu Wi-Fi dengan laptop, buka http://${IP:-ALAMAT-IP-LAPTOP}:5000"
echo
python3 -m flask run --host 0.0.0.0 --port 5000
