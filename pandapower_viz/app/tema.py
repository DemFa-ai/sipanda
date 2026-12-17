"""Tema (malam / terang), ambang batas, format angka, dan gaya (QSS).

Tanpa impor GUI, jadi bisa dites langsung. Semua warna diambil dari palet aktif `P`;
ganti palet dengan set_mode("malam" | "terang"), lalu pasang ulang style().
"""
# Docstring modul: tema (malam/terang), ambang batas, format angka, dan gaya (QSS, bahasa gaya mirip
# CSS milik Qt). Tanpa impor GUI sehingga bisa dites langsung. Semua warna diambil dari palet aktif
# `P`; palet diganti dengan `set_mode("malam" | "terang")` lalu `style()` dipasang ulang. Impor
# `math` dan `Decimal` (angka desimal presisi tepat, dipakai `angka_param`).
import math
from decimal import Decimal


# Palet malam (`NEON`): kamus nama warna ke tuple RGB (0-255). Komentar menjelaskan prinsip: dua
# tema netral hangat tanpa efek cahaya, satu aksen biru baja redup untuk pilihan aktif, sedangkan
# hijau/oranye/merah khusus untuk status (aman, waspada, di luar batas) sehingga aksen sengaja bukan
# salah satunya. Kunci: `latar`, `kanvas`, `panel`, `kartu`, `input`, `hover`, `garis`, `kisi`
# (permukaan), `teks`, `redup` (teks), `aksen`, `hijau`, `oranye`, `merah`, `abu`, `pilih`, `kabel`,
# simbol komponen (`bus`, `grid_sym`, `pv_sym`, `beban_sym`, `trafo`), dan `tombol_teks`. Nama
# variabel `NEON` dipertahankan agar modul lain tak berubah.
# ── palet ─────────────────────────────────────────────────────────────────
# Dua tema netral hangat tanpa efek cahaya. Satu aksen biru baja yang redup dipakai untuk
# pilihan aktif; hijau/oranye/merah khusus untuk status (aman, waspada, di luar batas),
# jadi aksen sengaja bukan salah satu dari ketiganya. Untuk mengganti warna aksen, ubah
# 'aksen', 'pilih', dan 'tombol_teks' di NEON dan TERANG saja.
# Nama variabel NEON tetap dipakai agar modul lain tidak berubah.
NEON = {
    "latar": (30, 30, 28),
    "kanvas": (24, 24, 22),
    "panel": (38, 38, 35),
    "kartu": (46, 46, 43),
    "input": (26, 26, 24),
    "hover": (56, 56, 52),
    "garis": (70, 69, 64),
    "kisi": (48, 48, 44),
    "teks": (226, 225, 220),
    "redup": (152, 150, 143),
    "aksen": (96, 146, 200),       # biru baja redup
    "hijau": (84, 176, 110),
    "oranye": (226, 130, 44),
    "merah": (224, 84, 76),
    "abu": (130, 128, 122),
    "pilih": (150, 192, 236),
    "kabel": (160, 158, 150),
    "bus": (232, 231, 226),
    "grid_sym": (232, 231, 226),
    "pv_sym": (84, 176, 110),
    "beban_sym": (232, 231, 226),
    "trafo": (232, 231, 226),
    "tombol_teks": (14, 22, 32),
}

# Palet terang (`TERANG`) dengan kunci yang persis sama tetapi nilai berbeda (latar terang, teks
# gelap, aksen biru lebih tua). Kunci yang sama di kedua palet wajib agar pergantian tema tidak
# menimbulkan `KeyError`.
TERANG = {
    "latar": (240, 239, 235),
    "kanvas": (252, 252, 250),
    "panel": (232, 231, 226),
    "kartu": (244, 243, 239),
    "input": (255, 255, 255),
    "hover": (222, 221, 215),
    "garis": (198, 196, 189),
    "kisi": (212, 210, 203),
    "teks": (30, 30, 28),
    "redup": (104, 102, 96),
    "aksen": (33, 98, 160),
    "hijau": (47, 125, 84),
    "oranye": (176, 98, 28),
    "merah": (172, 52, 52),
    "abu": (120, 120, 116),
    "pilih": (30, 110, 190),
    "kabel": (70, 70, 66),
    "bus": (30, 30, 28),
    "grid_sym": (30, 30, 28),
    "pv_sym": (47, 125, 84),
    "beban_sym": (30, 30, 28),
    "trafo": (30, 30, 28),
    "tombol_teks": (255, 255, 255),
}

# `PALET` memetakan nama mode ke palet. `P = dict(NEON)` adalah palet aktif, salinan yang diubah di
# tempat (in-place) sehingga semua modul yang mengimpor `P` selalu melihat nilai terbaru. `_mode`
# menyimpan nama mode aktif ("malam" awalnya).
PALET = {"malam": NEON, "terang": TERANG}

P = dict(NEON)   # palet aktif (diubah di tempat, jadi semua modul selalu melihat yang terbaru)
_mode = "malam"


# `set_mode(nama)`: bila nama tak dikenal jatuh ke "malam". `global _mode` mengizinkan fungsi
# mengubah variabel modul. `P.clear()` lalu `P.update(...)` mengganti isi kamus tanpa membuat objek
# baru (inilah yang menjaga referensi modul lain tetap valid). Mengembalikan nama yang dipakai.
def set_mode(nama):
    """Pilih palet. Nama tidak dikenal jatuh ke 'malam'. Kembalikan nama yang dipakai."""
    global _mode
    if nama not in PALET:
        nama = "malam"
    _mode = nama
    P.clear()
    P.update(PALET[nama])
    return nama


# `mode()` mengembalikan nama mode aktif. `mode_lain()` mengembalikan mode sebaliknya (dipakai
# tombol ganti tema).
def mode():
    return _mode


def mode_lain():
    return "terang" if _mode == "malam" else "malam"


# `FONT_UI` dan `FONT_MONO` adalah daftar font cadangan berurutan. Komentar: IBM Plex dipakai jika
# berkasnya ada di `app/antarmuka/fonts` (lihat `huruf.py`); jika tidak, Bahnschrift (font DIN
# bawaan Windows 10/11), lalu Segoe UI dan seterusnya. Qt memakai font pertama yang tersedia dalam
# daftar.
# IBM Plex dipakai jika berkasnya ada di app/antarmuka/fonts (lihat huruf.py). Jika tidak, Bahnschrift
# (font DIN bawaan Windows 10/11) yang dipakai, lalu Segoe UI.
FONT_UI = ["IBM Plex Sans", "Bahnschrift", "Segoe UI", "Noto Sans", "Arial"]
FONT_MONO = ["IBM Plex Mono", "Cascadia Mono", "Consolas", "Menlo", "monospace"]


# `campur(a, b, t)` mencampur dua warna RGB secara interpolasi linear: `t=0` hasilnya `a`, `t=1`
# hasilnya `b`. Per komponen: `a + (b - a) * t`, dibulatkan ke bilangan bulat, dikembalikan sebagai
# tuple.
def campur(a, b, t):
    """Campur dua warna RGB: t=0 hasilnya a, t=1 hasilnya b."""
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


# `warna(kunci, pal)` mengambil warna dari palet tertentu atau palet aktif. `hex_warna(rgb)`
# mengubah tuple menjadi teks hex `#rrggbb` (`%02x` = dua digit heksadesimal). `rgba(rgb, alfa)`
# menghasilkan teks `rgba(r,g,b,a)` untuk QSS dengan transparansi 0..1.
def warna(kunci, pal=None):
    return (pal or P)[kunci]


def hex_warna(rgb):
    return "#%02x%02x%02x" % tuple(rgb)


def rgba(rgb, alfa):
    """Untuk QSS: rgba(r,g,b,a) dengan alfa 0..1."""
    return "rgba(%d,%d,%d,%.2f)" % (rgb[0], rgb[1], rgb[2], alfa)


# Ambang batas seluruh aplikasi: tegangan aman 0,95 sampai 1,05 pu (`V_MIN`, `V_MAKS`), batas kritis
# 0,90 dan 1,10 pu, loading waspada 80 % dan kritis 100 %. Konstanta ini dipakai kanvas, tabel, dan
# analisis, sehingga mengubahnya di sini mengubah perilaku di semua tempat.
# ── batas yang dipakai di seluruh aplikasi (kanvas, tabel, analisis) ──────
V_MIN = 0.95
V_MAKS = 1.05
V_KRITIS_MIN = 0.90
V_KRITIS_MAKS = 1.10
LOADING_WASPADA = 80.0
LOADING_KRITIS = 100.0

# `_WARNA_LEVEL` memetakan level analisis ke nama warna palet (ok hijau, info aksen, peringatan
# oranye, bahaya merah). `warna_level(level, pal)` mengambilnya. `warna_tegangan(v)`: hijau bila di
# rentang aman, selain itu merah. `warna_loading(x)`: merah bila di atas kritis, oranye di atas
# waspada, selain itu hijau.
_WARNA_LEVEL = {"ok": "hijau", "info": "aksen", "peringatan": "oranye", "bahaya": "merah"}


def warna_level(level, pal=None):
    return (pal or P)[_WARNA_LEVEL[level]]


def warna_tegangan(v):
    return P["hijau"] if V_MIN <= v <= V_MAKS else P["merah"]


def warna_loading(x):
    if x > LOADING_KRITIS:
        return P["merah"]
    if x > LOADING_WASPADA:
        return P["oranye"]
    return P["hijau"]


# `status_tegangan(v)` mengembalikan `(teks status, nama warna)` untuk tabel: di bawah 0,90 "Sangat
# rendah"; di bawah 0,95 "Terlalu rendah"; di atas 1,10 "Sangat tinggi"; di atas 1,05 "Terlalu
# tinggi" (semua merah); selain itu "Aman" hijau.
def status_tegangan(v):
    """(teks status, nama warna di palet) untuk tabel."""
    if v < V_KRITIS_MIN:
        return "Sangat rendah", "merah"
    if v < V_MIN:
        return "Terlalu rendah", "merah"
    if v > V_KRITIS_MAKS:
        return "Sangat tinggi", "merah"
    if v > V_MAKS:
        return "Terlalu tinggi", "merah"
    return "Aman", "hijau"


# `angka_param(x, satuan, kali)` memformat nilai parameter yang diisi pengguna apa adanya tanpa
# pembulatan. `None` menjadi "-"; nilai tak hingga/NaN dikembalikan sebagai teks. `Decimal(repr(x))`
# memakai bentuk teks terpendek yang tepat dari float (menghindari 0,1 menjadi
# 0,1000000000000000055). Dikalikan `kali` (konversi satuan eksak, mis. kA ke A). Nol dipaksa
# positif agar tak muncul "-0". `normalize()` membuang nol di belakang (20,0 menjadi "20"), titik
# diganti koma. Satuan ditambahkan bila ada.
def angka_param(x, satuan="", kali=1):
    """Angka PARAMETER apa adanya, tanpa pembulatan, dengan koma desimal.

    Dipakai untuk nilai yang diisi pengguna (tegangan, kapasitas, P, Q, ...): 0,25 tetap
    "0,25", 20,0 menjadi "20". `kali` untuk konversi satuan (kA -> A) secara eksak.
    Hasil perhitungan power flow tetap memakai angka() dengan jumlah desimal tetap.
    """
    if x is None:
        return "-"
    x = float(x)
    if not math.isfinite(x):
        return str(x)
    d = Decimal(repr(x)) * Decimal(kali)     # repr = bentuk terpendek yang tepat
    if d == 0:
        d = Decimal(0)                       # hindari "-0"
    teks = format(d.normalize(), "f").replace(".", ",")
    return f"{teks} {satuan}".strip()


# `angka(x, desimal, satuan)` memformat hasil perhitungan dengan jumlah desimal tetap dan koma
# desimal. `None` menjadi "-". Nilai yang lebih kecil dari setengah satuan terakhir dianggap nol
# agar tidak tampil "-0,00". `f"{x:.{desimal}f}"` memakai jumlah desimal dari variabel.
def angka(x, desimal=2, satuan=""):
    """Format angka gaya Indonesia (koma desimal). None menjadi '-'."""
    if x is None:
        return "-"
    if abs(x) < 0.5 * 10 ** (-desimal):
        x = 0.0  # hindari "-0,00"
    teks = f"{x:.{desimal}f}".replace(".", ",")
    return f"{teks} {satuan}".strip()


# `_daftar_font(nama)` mengubah daftar nama font menjadi teks QSS: tiap nama diberi tanda kutip
# ganda dan digabung koma.
# ── gaya (QSS) ────────────────────────────────────────────────────────────
def _daftar_font(nama):
    return ", ".join(f'"{f}"' for f in nama)


# `style()` membangun stylesheet aplikasi untuk palet aktif. `c` = kamus warna palet dalam hex. Lalu
# dihitung warna turunan: `lembut` dan `tipis` (aksen transparan 16 % dan 8 %), `merah_tipis`,
# `overlay` (panel 95 % opak), `teks_run_redup` (teks tombol Run redup), `run_hover` (aksen dicampur
# 14 % putih pada mode malam atau hitam pada mode terang), dan `run_tekan` (aksen dicampur 22 %
# hitam).
def style():
    """Stylesheet untuk palet aktif."""
    c = {k: hex_warna(v) for k, v in P.items() if isinstance(v, tuple)}
    lembut = rgba(P["aksen"], 0.16)
    tipis = rgba(P["aksen"], 0.08)
    merah_tipis = rgba(P["merah"], 0.14)
    overlay = rgba(P["panel"], 0.95)
    teks_run_redup = rgba(P["tombol_teks"], 0.62)
    run_hover = hex_warna(campur(P["aksen"], (255, 255, 255) if _mode == "malam" else (0, 0, 0), 0.14))
    run_tekan = hex_warna(campur(P["aksen"], (0, 0, 0), 0.22))
    # `ui` dan `mono` adalah daftar font dalam format QSS; angka hasil selalu memakai font monospace
    # (`angka_font`) agar kolom rata. Baris 315 membuka f-string tiga kutip berisi seluruh
    # stylesheet. Di dalam f-string, `{c['latar']}` menyisipkan nilai variabel, sedangkan kurung
    # kurawal QSS sendiri ditulis dobel (`{{` dan `}}`) agar tidak dianggap placeholder.
    ui = _daftar_font(FONT_UI)
    mono = _daftar_font(FONT_MONO)
    angka_font = mono   # angka hasil selalu monospace agar kolomnya rata
    # Aturan dasar. `QMainWindow, QDialog, QMessageBox` memakai warna latar. `QWidget` (semua
    # widget) memakai warna panel, warna teks, daftar font, dan ukuran 12 px. `QLabel, QCheckBox`
    # transparan. Selektor `QLabel#kecil` berarti label dengan objectName "kecil" (diatur lewat
    # `setObjectName` di kode); gaya khusus untuk teks redup, judul seksi, angka monospace, kotak
    # ikon tipe, judul kartu kosong, dan tooltip.
    #
    # Kepala aplikasi: bingkai `kepala` dengan garis bawah, label tanpa latar, judul app 14 px
    # tebal, dan `chip` (nama berkas) berlatar kartu dengan sudut 2 px.
    #
    # Tombol buka/tutup panel (`tombol_panel`): transparan berbingkai, berubah warna saat `:hover`,
    # dan saat `:checked` (panel terbuka) memakai latar aksen tipis dan teks berwarna aksen.
    #
    # Panel samping: garis pemisah di sisi kiri, padding tab, dan tombol tutup panel (`tutup_panel`)
    # 30×30 px yang menyorot saat hover.
    #
    # Gaya tombol. `QPushButton` bawaan berlatar kartu dengan `:hover` dan `:pressed`. Varian
    # berdasarkan nama objek: `ghost` (transparan, tombol header), `ikon` (30×30 px, juga gaya
    # `:disabled`), `utama` (aksen penuh), `run` (tombol Run: aksen, hover lebih terang, tekan lebih
    # gelap, label di dalamnya putih dan label pintasan `kunci_run` lebih redup), `tautan` (teks
    # aksen tanpa latar), dan `contoh` (tombol contoh di kartu kosong, sorot aksen saat hover).
    #
    # Rel alat kiri: bingkai `rel` dengan garis di kanan; tombol `alat` transparan, teks redup 11
    # px, saat dicentang (`:checked`) memakai latar lembut dan teks aksen; `alat_bahaya` (tombol
    # hapus) menyorot merah saat hover.
    #
    # Lapisan melayang di atas kanvas: `overlay` (legenda dan zoom) dan `kosong` berlatar panel
    # hampir opak; `toast` berbingkai aksen; tombol `zoom` dan `zoom_fit` transparan dengan ukuran
    # minimum sehingga mudah diklik.
    #
    # Gaya pemisah `QSplitter` (transparan, 5 px, tersorot saat hover), bilah status (`QStatusBar`,
    # teks redup), dan menu (`QMenu`): item bersudut membulat, item terpilih memakai latar lembut
    # dan teks aksen.
    #
    # Tab: panel tab tanpa bingkai selain garis atas; tab transparan dengan garis bawah 2 px yang
    # menjadi aksen saat terpilih (`:selected`); `qproperty-drawBase: 0` mematikan garis dasar
    # bawaan.
    #
    # Input dan tabel: `QLineEdit` dan `QDoubleSpinBox` berlatar input dengan bingkai yang berubah
    # saat `:hover` dan `:focus` (aksen). Input angka memakai font mono; `QLineEdit` di dalam
    # spinbox dibuat transparan agar tidak ada bingkai ganda. `QTableWidget` dengan baris
    # selang-seling, header `QHeaderView` abu, dan `QPlainTextEdit`/`QTextBrowser` berfont mono.
    #
    # Area gulir dan daftar: `QScrollArea` tanpa bingkai; bilah gulir tipis (10 px) dengan pegangan
    # bersudut yang menggelap saat hover, tombol panah disembunyikan (`height: 0`); `QListWidget`
    # dan item-nya (hover); `QCheckBox` dengan kotak indikator 16 px yang terisi aksen saat
    # dicentang.
    #
    # Terakhir: `QFrame#kartu` (kartu angka berbingkai) dan `QFrame#garis` (garis pemisah tipis
    # setinggi 1 px). Tiga tanda kutip menutup f-string yang menjadi nilai kembalian `style()`.
    return f"""
QMainWindow, QDialog, QMessageBox {{ background: {c['latar']}; }}
QWidget {{ background: {c['panel']}; color: {c['teks']}; font-family: {ui}; font-size: 12px; }}
QLabel, QCheckBox {{ background: transparent; }}
QLabel#kecil {{ color: {c['redup']}; }}
QLabel#seksi {{ color: {c['redup']}; font-size: 11px; font-weight: 600; padding-top: 8px; }}
QLabel#angka {{ font-family: {angka_font}; }}
QLabel#ikon_tipe {{ background: {c['kartu']}; border: 1px solid {c['garis']};
    border-radius: 3px; }}
QLabel#judul_kosong {{ font-size: 18px; font-weight: 600; }}
QToolTip {{ background: {c['kartu']}; color: {c['teks']}; border: 1px solid {c['garis']};
    padding: 5px 8px; }}

/* kepala aplikasi */
QFrame#kepala {{ background: {c['latar']}; border: none; border-bottom: 1px solid {c['garis']}; }}
QFrame#kepala QLabel {{ background: transparent; }}
QLabel#judul_app {{ font-size: 14px; font-weight: 600; }}
QLabel#chip {{ background: {c['kartu']}; border: 1px solid {c['garis']};
    border-radius: 2px; padding: 0 12px; }}

/* tombol buka / tutup panel analisis */
QPushButton#tombol_panel {{ background: transparent; border: 1px solid {c['garis']};
    border-radius: 3px; padding: 0 12px; min-height: 30px; font-weight: 600;
    color: {c['redup']}; }}
QPushButton#tombol_panel:hover {{ background: {c['hover']}; color: {c['teks']}; }}
QPushButton#tombol_panel:checked {{ background: {tipis}; border-color: {c['aksen']};
    color: {c['aksen']}; }}

/* jendela analisis di sisi kanan */
QFrame#panel_samping {{ background: {c['panel']}; border: none;
    border-left: 1px solid {c['garis']}; }}
QTabWidget#tab_panel QTabBar::tab {{ padding: 9px 12px; }}
QToolButton#tutup_panel {{ background: transparent; border: none; border-radius: 3px;
    color: {c['redup']}; font-size: 14px; min-width: 30px; min-height: 30px; }}
QToolButton#tutup_panel:hover {{ background: {c['hover']}; color: {c['teks']}; }}

/* tombol */
QPushButton {{ background: {c['kartu']}; border: 1px solid {c['garis']}; border-radius: 3px;
    padding: 7px 16px; color: {c['teks']}; }}
QPushButton:hover {{ background: {c['hover']}; }}
QPushButton:pressed {{ background: {lembut}; }}
QPushButton#ghost {{ background: transparent; border: 1px solid {c['garis']};
    border-radius: 3px; padding: 0 12px; min-height: 30px; font-weight: 600; }}
QPushButton#ghost:hover {{ background: {c['hover']}; border-color: {c['redup']}; }}
QPushButton#ghost:pressed {{ background: {lembut}; border-color: {c['aksen']}; }}
QPushButton#ghost::menu-indicator {{ image: none; width: 0px; }}
QPushButton#ikon {{ background: transparent; border: 1px solid {c['garis']};
    border-radius: 3px; padding: 0; min-width: 30px; max-width: 30px;
    min-height: 30px; max-height: 30px; }}
QPushButton#ikon:hover {{ background: {c['hover']}; border-color: {c['redup']}; }}
QPushButton#ikon:pressed {{ background: {lembut}; border-color: {c['aksen']}; }}
QPushButton#ikon:disabled {{ background: transparent; border-color: {c['garis']}; }}
QPushButton#utama {{ background: {c['aksen']}; color: {c['tombol_teks']}; border: none;
    border-radius: 3px; padding: 9px 22px; font-weight: 600; }}
QPushButton#utama:hover {{ background: {run_hover}; }}
QPushButton#utama:disabled {{ background: {c['kartu']}; color: {c['redup']}; }}
QPushButton#run {{ background: {c['aksen']}; border: none; border-radius: 3px; padding: 0; }}
QPushButton#run:hover {{ background: {run_hover}; }}
QPushButton#run:pressed {{ background: {run_tekan}; }}
QPushButton#run QLabel {{ color: {c['tombol_teks']}; font-size: 14px; font-weight: 600; }}
QPushButton#run QLabel#kunci_run {{ color: {teks_run_redup}; font-size: 11px; font-weight: 600; }}
QPushButton#tautan {{ background: transparent; border: none; color: {c['aksen']};
    text-align: left; padding: 6px 0; font-weight: 600; }}
QPushButton#tautan:hover {{ color: {c['teks']}; }}
QPushButton#contoh {{ background: {c['kartu']}; border: 1px solid {c['garis']};
    border-radius: 3px; padding: 11px 14px; text-align: left; font-weight: 600; }}
QPushButton#contoh:hover {{ background: {tipis}; border-color: {c['aksen']}; }}

/* rel alat di kiri */
QFrame#rel {{ background: {c['panel']}; border: none; border-right: 1px solid {c['garis']}; }}
QToolButton#alat, QToolButton#alat_bahaya {{ background: transparent; border: none;
    border-radius: 3px; color: {c['redup']}; font-size: 11px; font-weight: 600;
    padding: 8px 0 5px 0; }}
QToolButton#alat:hover {{ background: {c['hover']}; color: {c['teks']}; }}
QToolButton#alat:checked {{ background: {lembut}; color: {c['aksen']}; }}
QToolButton#alat_bahaya:hover {{ background: {merah_tipis}; color: {c['merah']}; }}

/* lapisan melayang di atas kanvas */
QFrame#overlay {{ background: {overlay}; border: 1px solid {c['garis']}; border-radius: 3px; }}
QFrame#overlay QLabel {{ background: transparent; }}
QFrame#kosong {{ background: {overlay}; border: 1px solid {c['garis']}; border-radius: 3px; }}
QFrame#toast {{ background: {c['kartu']}; border: 1px solid {c['aksen']}; border-radius: 3px; }}
QFrame#toast QLabel {{ background: transparent; padding: 7px 16px; font-weight: 600; }}
QToolButton#zoom {{ background: transparent; border: none; border-radius: 3px;
    color: {c['teks']}; font-size: 17px; font-weight: 600; min-width: 32px; min-height: 32px; }}
QToolButton#zoom:hover {{ background: {c['hover']}; }}
QToolButton#zoom_fit {{ background: transparent; border: none; border-radius: 3px;
    color: {c['teks']}; font-size: 12px; font-weight: 600; min-width: 84px; min-height: 32px; }}
QToolButton#zoom_fit:hover {{ background: {c['hover']}; }}

QSplitter::handle {{ background: transparent; }}
QSplitter::handle:horizontal {{ width: 5px; }}
QSplitter::handle:hover {{ background: {lembut}; }}

QStatusBar {{ background: {c['latar']}; color: {c['redup']};
    border-top: 1px solid {c['garis']}; padding: 2px 8px; }}
QStatusBar::item {{ border: none; }}
QStatusBar QLabel {{ color: {c['redup']}; }}
QMenu {{ background: {c['kartu']}; border: 1px solid {c['garis']}; padding: 6px; }}
QMenu::item {{ padding: 8px 24px 8px 14px; border-radius: 3px; }}
QMenu::item:selected {{ background: {lembut}; color: {c['aksen']}; }}

QTabWidget::pane {{ border: none; border-top: 1px solid {c['garis']}; background: {c['panel']}; }}
QTabBar {{ background: {c['panel']}; qproperty-drawBase: 0; }}
QTabBar::tab {{ background: transparent; padding: 11px 18px; color: {c['redup']};
    border-bottom: 2px solid transparent; font-weight: 600; }}
QTabBar::tab:hover {{ color: {c['teks']}; }}
QTabBar::tab:selected {{ color: {c['aksen']}; border-bottom: 2px solid {c['aksen']}; }}

QLineEdit, QDoubleSpinBox {{ background: {c['input']}; border: 1px solid {c['garis']};
    border-radius: 3px; padding: 6px 10px;
    selection-background-color: {c['aksen']}; selection-color: {c['tombol_teks']}; }}
QLineEdit#angka_input {{ font-family: {mono}; }}
QDoubleSpinBox {{ font-family: {mono}; }}
QDoubleSpinBox QLineEdit {{ background: transparent; border: none; border-radius: 0;
    padding: 0; margin: 0; min-height: 0; font-family: {mono}; }}
QLineEdit:hover, QDoubleSpinBox:hover {{ border-color: {c['redup']}; }}
QLineEdit:focus, QDoubleSpinBox:focus {{ border: 1px solid {c['aksen']}; }}
QTableWidget {{ background: {c['input']}; gridline-color: transparent;
    border: 1px solid {c['garis']}; border-radius: 3px;
    alternate-background-color: {c['kartu']}; }}
QTableWidget::item {{ background: transparent; padding: 2px 8px; }}
QHeaderView {{ background: {c['kartu']}; }}
QHeaderView::section {{ background: {c['kartu']}; border: none;
    border-bottom: 1px solid {c['garis']}; padding: 8px; color: {c['redup']}; font-weight: 600; }}
QPlainTextEdit, QTextBrowser {{ background: {c['input']}; border: 1px solid {c['garis']};
    border-radius: 3px; padding: 6px; font-family: {mono}; }}

QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget > QWidget {{ background: {c['panel']}; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {c['garis']}; border-radius: 2px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {c['redup']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {c['garis']}; border-radius: 2px; min-width: 30px; }}

QListWidget {{ background: {c['input']}; border: 1px solid {c['garis']};
    border-radius: 3px; padding: 4px; outline: none; }}
QListWidget::item {{ padding: 7px 8px; border-radius: 3px; }}
QListWidget::item:hover {{ background: {c['hover']}; }}
QCheckBox {{ spacing: 10px; }}
QCheckBox::indicator, QListWidget::indicator {{ width: 16px; height: 16px; border-radius: 2px;
    border: 1px solid {c['redup']}; background: {c['input']}; }}
QCheckBox::indicator:checked, QListWidget::indicator:checked {{
    background: {c['aksen']}; border-color: {c['aksen']}; }}

QFrame#kartu {{ background: {c['kartu']}; border: 1px solid {c['garis']}; border-radius: 3px; }}
QFrame#garis {{ background: {c['garis']}; border: none; max-height: 1px; }}
"""
