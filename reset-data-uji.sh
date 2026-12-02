#!/usr/bin/env bash
cd "$(dirname "$0")"
read -p "Hapus semua data uji (livery, pesanan, foto upload, akun admin)? ketik y: " y
[ "$y" = "y" ] && rm -rf instance && echo "Selesai. Jalankan jalankan.sh lagi." || echo "Dibatalkan."
