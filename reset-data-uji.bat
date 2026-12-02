@echo off
cd /d "%~dp0"
echo Ini akan MENGHAPUS semua data uji (livery, pesanan, foto upload, akun admin).
set /p y=Lanjut? Ketik Y lalu Enter: 
if /i "%y%"=="Y" (rmdir /s /q instance & echo Selesai. Jalankan jalankan.bat lagi.) else (echo Dibatalkan.)
pause
