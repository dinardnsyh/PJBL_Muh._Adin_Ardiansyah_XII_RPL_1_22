"""Konstanta, teks bawaan halaman, dan data livery awal."""

STATUS_LIVERY = {"tersedia": "Tersedia", "terjual": "Terjual"}
KATEGORI = {"garis": "Livery Garis", "lengkung": "Livery Lengkung"}

STATUS = {
    "baru": "Baru",
    "diproses": "Diproses",
    "selesai": "Selesai",
    "batal": "Dibatalkan",
}

# Kolom yang bisa diubah admin lewat menu Ubah halaman: (kunci, label, jenis, nilai bawaan)
# jenis: "teks" = satu baris, "area" = beberapa baris
DEFAULTS = {
    "brand": "ADF CONCEPT",
    "hero_label": "LIVERY BUS SIMULATOR INDONESIA",
    "hero_judul": "Livery eksklusif, bus Anda tampil beda di setiap rute.",
    "hero_sub": "Pilih gaya Garis yang tegas dan modern, atau Lengkung yang mengalir seperti ombak. Harga Rp20.000 - Rp60.000, order cukup lewat WhatsApp atau DM Instagram.",
    "cta_judul": "Mau livery sesuai ide Anda sendiri?",
    "cta_sub": "Request livery custom diterima. Harga menyesuaikan tingkat kesulitan pembuatan, dan dikonfirmasi lebih dulu lewat WhatsApp sebelum dikerjakan.",
    "cara_intro": "Tanpa ribet. Semua lewat chat.",
    "cara_1_j": "Pilih livery",
    "cara_1_i": "Lihat katalog livery Garis dan Lengkung, lalu pilih yang Anda suka.",
    "cara_2_j": "Chat WhatsApp atau DM",
    "cara_2_i": "Kirim pesan lewat tombol di website, atau DM Instagram @adfconcept.",
    "cara_3_j": "Revisi & konfirmasi",
    "cara_3_i": "Sampaikan warna yang diinginkan dan revisi lain. Kami konfirmasi harga dan estimasi.",
    "cara_4_j": "Terima & pasang",
    "cara_4_i": "Livery dikirim, pasang di game, dan bus Anda siap tampil beda.",
    "req_intro": "Ingin livery dengan corak sendiri? Ikuti langkah berikut.",
    "req_1": "Klik tombol WhatsApp di website ini, atau tautan WhatsApp di bio Instagram.",
    "req_2": "Kirimkan contoh atau inspirasi corak (opsional).",
    "req_3": "Sebutkan desain livery seperti apa yang sesuai dengan keinginan Anda.",
    "req_4": "Berikan kombinasi warna yang diinginkan, atau kami juga bisa memberikan saran warna.",
    "req_5": "Jika livery sudah sesuai, lanjutkan ke pembayaran.",
    "req_6": "Garansi revisi berlaku.",
    "cara_cta": "Merasa cocok dengan stock livery yang tersedia?",
    "cara_cta_i": "Hubungi melalui whatsapp di bawah ini",
    "req_cta": "Mau livery sesuai ide Anda sendiri?",
    "req_cta_i": "Request livery custom diterima. Harga menyesuaikan tingkat kesulitan pembuatan, dan dikonfirmasi lebih dulu lewat WhatsApp sebelum dikerjakan.",
    "bayar_intro": "Kami menerima pembayaran melalui:",
    "bayar_metode": "QRIS\nLivin\nSea-Bank\nDana\nOvo\nGoPay\nShopeepay",
    "bayar_catatan": "Detail pembayaran dikirim lewat chat setelah livery disepakati.",
    "layan_intro": "Layanan yang bisa Anda minta dari ADF CONCEPT.",
    "layan_1_j": "Request pembuatan livery",
    "layan_1_i": "Ingin livery seperti apa? Kami akan membuatnya sesuai dengan keinginan Anda.",
    "layan_2_j": "Re-edit livery",
    "layan_2_i": "Livery terlalu ramai? Kurang elegan? Atau corak dan warnanya kurang cocok? Kami bisa mengeditnya kembali sesuai keinginan Anda.",
    "layan_3_j": "Memindahkan livery",
    "layan_3_i": "Bosan dengan bus yang dipakai tetapi ingin tetap menggunakan corak livery tersebut? Kami dapat memindahkan corak livery ke bodi bus yang lain, baik bodi bus original maupun modifikasi (mod).",
    "wa": "6285755929107",
    "wa_tampil": "0857-5592-9107",
    "ig": "adfconcept",
    "email": "adfkongsef@gmail.com",
    "jam_wd": "Senin - Jumat: 15:00 - 22:00 WIB",
    "jam_we": "Sabtu - Minggu: 07:00 - 22:00 WIB",
    "kontak_intro": "Pilih cara yang paling nyaman. Kami balas secepatnya pada jam layanan.",
    "footer_tentang": "Livery eksklusif untuk Bus Simulator Indonesia. Dikerjakan detail, siap dipasang.",
    "keuntungan_1": "Rp20.000 - Rp60.000|Harga mulai terjangkau",
    "keuntungan_2": "Gratis revisi warna|Sesuaikan warna livery",
    "keuntungan_3": "Gratis revisi corak|Sampai Anda puas",
    "keuntungan_4": "Gratis ganti 3D livery|Ganti model bus",
}

# Kelompok kolom untuk halaman "Ubah halaman" di admin.
HALAMAN_TETAP = {
    "beranda": {
        "judul": "Beranda",
        "url": "publik.beranda",
        "kolom": [
            ("hero_label", "Label kecil di atas judul", "teks"),
            ("hero_judul", "Judul utama", "teks"),
            ("hero_sub", "Kalimat pengantar", "area"),
            ("keuntungan_1", "Keunggulan 1 (judul|keterangan)", "teks"),
            ("keuntungan_2", "Keunggulan 2 (judul|keterangan)", "teks"),
            ("keuntungan_3", "Keunggulan 3 (judul|keterangan)", "teks"),
            ("keuntungan_4", "Keunggulan 4 (judul|keterangan)", "teks"),
            ("cta_judul", "Judul kotak ajakan di bawah", "teks"),
            ("cta_sub", "Isi kotak ajakan di bawah", "area"),
            ("footer_tentang", "Teks tentang di footer (semua halaman)", "area"),
        ],
    },
    "cara-order": {
        "judul": "Pemesanan Stock Livery",
        "url": "publik.cara_order",
        "kolom": [
            ("cara_intro", "Kalimat pengantar", "teks"),
            ("cara_1_j", "Langkah 1: judul", "teks"), ("cara_1_i", "Langkah 1: isi", "area"),
            ("cara_2_j", "Langkah 2: judul", "teks"), ("cara_2_i", "Langkah 2: isi", "area"),
            ("cara_3_j", "Langkah 3: judul", "teks"), ("cara_3_i", "Langkah 3: isi", "area"),
            ("cara_4_j", "Langkah 4: judul", "teks"), ("cara_4_i", "Langkah 4: isi", "area"),
            ("cara_cta", "Kotak WhatsApp di bawah: judul (tebal)", "teks"),
            ("cara_cta_i", "Kotak WhatsApp di bawah: isi (tipis)", "area"),
        ],
    },
    "cara-request": {
        "judul": "Pemesanan Request Livery",
        "url": "publik.cara_request",
        "kolom": [
            ("req_intro", "Kalimat pengantar", "teks"),
            ("req_1", "Langkah 1", "area"), ("req_2", "Langkah 2", "area"), ("req_3", "Langkah 3", "area"),
            ("req_4", "Langkah 4", "area"), ("req_5", "Langkah 5", "area"), ("req_6", "Langkah 6", "area"),
            ("req_cta", "Kotak WhatsApp di bawah: judul (tebal)", "teks"),
            ("req_cta_i", "Kotak WhatsApp di bawah: isi (tipis)", "area"),
        ],
    },
    "jenis-pelayanan": {
        "judul": "Jenis Pelayanan",
        "url": "publik.jenis_pelayanan",
        "kolom": [
            ("layan_intro", "Kalimat pengantar", "teks"),
            ("layan_1_j", "Layanan 1: judul", "teks"), ("layan_1_i", "Layanan 1: isi", "area"),
            ("layan_2_j", "Layanan 2: judul", "teks"), ("layan_2_i", "Layanan 2: isi", "area"),
            ("layan_3_j", "Layanan 3: judul", "teks"), ("layan_3_i", "Layanan 3: isi", "area"),
        ],
    },
    "metode-pembayaran": {
        "judul": "Metode Pembayaran",
        "url": "publik.metode_pembayaran",
        "kolom": [
            ("bayar_intro", "Kalimat pengantar", "teks"),
            ("bayar_metode", "Daftar metode (satu per baris)", "area"),
            ("bayar_catatan", "Catatan di bawah daftar", "teks"),
        ],
    },
    "kontak": {
        "judul": "Kontak",
        "url": "publik.kontak",
        "kolom": [
            ("kontak_intro", "Kalimat pengantar", "area"),
            ("wa", "Nomor WhatsApp untuk tautan (awali 62, tanpa spasi atau tanda)", "teks"),
            ("wa_tampil", "Nomor WhatsApp yang ditampilkan", "teks"),
            ("ig", "Username Instagram (tanpa @)", "teks"),
            ("email", "Email", "teks"),
            ("jam_wd", "Jam layanan hari kerja", "teks"),
            ("jam_we", "Jam layanan akhir pekan", "teks"),
        ],
    },
}

# Livery awal (hanya 2 contoh; sisanya Anda tambah sendiri lewat admin)
# (nama berkas foto, kode livery, nama, kategori, harga, badge, deskripsi, jumlah foto)
SEED_LIVERY = [
    ("tam", "ADF-001", "Livery Lengkung Krem Emas", "lengkung", 35000, "Baru",
     "Dasar krem dengan lengkungan diagonal emas keabu-abuan dan aksen kuning tipis di sisi bus. Tampilan mewah, bersih, dan elegan. "
     "Livery ini 1 untuk 1 pembeli (tidak dijual ke beberapa orang).", 1),
    ("msj", "ADF-002", "Livery Garis Hijau Putih", "garis", 40000, "",
     "Dasar putih dengan garis geometris hitam dan aksen hijau neon. Tegas, sporty, dan mudah dikenali. "
     "Livery ini 1 untuk 1 pembeli (tidak dijual ke beberapa orang).", 1),
]

HARGA_MIN = 20000
HARGA_MAX = 60000
