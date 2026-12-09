"""Komponen antarmuka berulang: kepala aplikasi, rel alat di kiri, tombol berikon.

Ikon digambar dari kode (lihat ikon.py) sehingga warnanya ikut tema. Setiap komponen
punya terapkan_tema() yang dipanggil setelah tema.set_mode() dan stylesheet dipasang ulang.
"""
# Docstring: komponen antarmuka berulang (kepala aplikasi, rel alat di kiri, tombol berikon). Ikon
# digambar dari kode (lihat `ikon.py`) sehingga warnanya ikut tema. Setiap komponen punya
# `terapkan_tema()` yang dipanggil setelah `tema.set_mode()` dan stylesheet dipasang ulang.
#
# Impor: `escape` (HTML aman), kelas Qt (`QEvent`, `QRectF`, `QSize`, `Qt`, `Signal`, `QColor`,
# `QPainter`, dan widget `QButtonGroup`, `QFrame`, layout, `QLabel`, `QPushButton`, `QSizePolicy`,
# `QToolButton`, `QWidget`), serta `tema`, palet `P`, `hex_warna`, dan modul `ikon`.
from html import escape

from PySide6.QtCore import QEvent, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton,
                               QSizePolicy, QToolButton, QVBoxLayout, QWidget)

from .. import tema
from ..tema import P, hex_warna
from . import ikon

# `ALAT`: daftar alat gambar, tiap elemen `(teks tombol, nama ikon, mode kanvas, petunjuk)`.
# Urutannya menentukan pintasan angka 1..7 (dipakai `window._buat_pintasan`): Pilih, Bus
# (`tambah:bus`), Grid, Line (`hubungkan`), Beban, PV, Trafo. Mode "tambah:xxx" memberi tahu
# `Canvas` komponen apa yang harus dibuat.
# (teks, nama ikon, mode kanvas, petunjuk). Urutannya juga menentukan pintasan 1..7.
ALAT = [
    ("Pilih", "pilih", "pilih", "Pilih dan geser komponen"),
    ("Bus", "bus", "tambah:bus", "Tambah bus (titik pertemuan listrik)"),
    ("Grid", "grid", "tambah:grid", "Tambah Grid (sumber utama)"),
    ("Line", "line", "hubungkan", "Hubungkan port/komponen (bus ke bus menjadi saluran)"),
    ("Beban", "beban", "tambah:load", "Tambah beban"),
    ("PV", "pv", "tambah:gen", "Tambah PV / generator"),
    ("Trafo", "trafo", "tambah:trafo", "Tambah trafo (hubungkan ke dua bus beda tegangan)"),
]


# `TombolAlat(QToolButton)`: tombol di rel kiri, ikon di atas teks. Parameter `bahaya` (merah untuk
# Hapus) dan `checkable` (bisa tetap tertekan). Konstruktor menyimpan nama ikon, status hover,
# mengatur teks, tooltip, objectName (`alat` atau `alat_bahaya` untuk selektor stylesheet), gaya
# teks di bawah ikon, ukuran ikon 20 px, kursor tangan, ukuran tetap 62×54, dan tanpa fokus keyboard
# (agar fokus tetap di kanvas sehingga Delete/Esc bekerja). Sinyal `toggled` menggambar ulang ikon
# dengan warna sesuai.
# ══ tombol di rel kiri ════════════════════════════════════════════════════
class TombolAlat(QToolButton):
    """Ikon di atas, teks di bawah. Ikon berganti warna saat disorot atau terpilih."""

    def __init__(self, teks, nama_ikon, petunjuk, bahaya=False, checkable=True):
        super().__init__()
        self.nama_ikon = nama_ikon
        self._hover = False
        self._bahaya = bahaya
        self.setText(teks)
        self.setToolTip(petunjuk)
        self.setCheckable(checkable)
        self.setObjectName("alat_bahaya" if bahaya else "alat")
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        self.setIconSize(QSize(20, 20))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)   # fokus tetap di kanvas (Delete, Esc)
        self.setFixedSize(62, 54)
        self.toggled.connect(lambda _c: self.terapkan_tema())
        self.terapkan_tema()

    # `terapkan_tema()` memilih warna ikon: aksen bila tombol tercentang, saat hover merah (tombol
    # bahaya) atau warna teks, selain itu redup. `ikon.ikon(nama, rgb, 20)` menggambar ikon dengan
    # warna itu.
    def terapkan_tema(self):
        if self.isChecked():
            rgb = P["aksen"]
        elif self._hover:
            rgb = P["merah"] if self._bahaya else P["teks"]
        else:
            rgb = P["redup"]
        self.setIcon(ikon.ikon(self.nama_ikon, rgb, 20))

    # `enterEvent` dan `leaveEvent` (event Qt saat kursor masuk dan keluar) mengubah `_hover` dan
    # menggambar ulang ikon, lalu meneruskan ke versi induk.
    def enterEvent(self, e):
        self._hover = True
        self.terapkan_tema()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self.terapkan_tema()
        super().leaveEvent(e)


# `RelAlat(QFrame)`: kolom alat gambar di sisi kiri kanvas. Dua sinyal: `alat_dipilih(str)` (mode
# kanvas yang dipilih) dan `hapus_diminta` (tombol Hapus ditekan).
class RelAlat(QFrame):
    """Kolom alat gambar di sisi kiri kanvas."""
    alat_dipilih = Signal(str)     # mode kanvas
    hapus_diminta = Signal()

    # Konstruktor: objectName `rel`, lebar tetap 72 px, layout vertikal. `QButtonGroup` dengan
    # `setExclusive(True)` memastikan hanya satu alat tercentang sekaligus. Untuk tiap alat di
    # `ALAT`: dibuat `TombolAlat` dengan tooltip "petunjuk  [nomor]", klik memancarkan
    # `alat_dipilih(mode)` (`m=mode` menangkap nilai saat itu), ditambahkan ke grup dan layout (rata
    # tengah), dan disimpan di kamus `tombol` menurut mode. Alat "pilih" dicentang di awal.
    def __init__(self):
        super().__init__()
        self.setObjectName("rel")
        self.setFixedWidth(72)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(5, 8, 5, 8)
        lay.setSpacing(2)
        self.grup = QButtonGroup(self)
        self.grup.setExclusive(True)
        self.tombol = {}
        for i, (teks, nama_ikon, mode, petunjuk) in enumerate(ALAT):
            b = TombolAlat(teks, nama_ikon, f"{petunjuk}  [{i + 1}]")
            b.clicked.connect(lambda _=False, m=mode: self.alat_dipilih.emit(m))
            self.grup.addButton(b)
            lay.addWidget(b, 0, Qt.AlignmentFlag.AlignHCenter)
            self.tombol[mode] = b
        self.tombol["pilih"].setChecked(True)

        # Garis pemisah tipis (objectName `garis`, tinggi 1 px) dengan jarak 6 px di atas dan bawah,
        # lalu tombol Hapus (`bahaya=True`, tidak bisa dicentang) yang memancarkan `hapus_diminta`.
        # `addStretch()` mendorong semua tombol ke atas.
        lay.addSpacing(6)
        garis = QFrame()
        garis.setObjectName("garis")
        garis.setFixedHeight(1)
        lay.addWidget(garis)
        lay.addSpacing(6)

        self.btn_hapus = TombolAlat("Hapus", "hapus", "Hapus komponen terpilih  [Delete]",
                                    bahaya=True, checkable=False)
        self.btn_hapus.clicked.connect(lambda _=False: self.hapus_diminta.emit())
        lay.addWidget(self.btn_hapus, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addStretch()

    # `pilih(mode)` menandai tombol alat aktif tanpa memancarkan sinyal (dipakai saat kanvas sendiri
    # berganti mode, mis. Esc). `terapkan_tema()` meneruskan ke semua tombol, termasuk Hapus.
    def pilih(self, mode):
        """Tandai alat aktif tanpa memancarkan sinyal (dipakai saat kanvas ganti mode)."""
        b = self.tombol.get(mode)
        if b is not None:
            b.setChecked(True)

    def terapkan_tema(self):
        for b in list(self.tombol.values()) + [self.btn_hapus]:
            b.terapkan_tema()


# `TombolIkon(QPushButton)`: tombol di kepala dengan ikon; varian `ghost` (berteks dan bergaris)
# atau `ikon` (kotak tanpa teks). objectName diset sesuai varian agar kena aturan stylesheet yang
# sesuai; ukuran ikon 16 px, kursor tangan, tanpa fokus keyboard.
# ══ tombol di kepala ══════════════════════════════════════════════════════
class TombolIkon(QPushButton):
    """Tombol dengan ikon. varian 'ghost' (berteks, bergaris) atau 'ikon' (kotak, tanpa teks)."""

    def __init__(self, nama_ikon, teks="", varian="ghost", petunjuk=""):
        super().__init__(teks)
        self.nama_ikon = nama_ikon
        self.varian = varian
        self._hover = False
        self.setObjectName(varian)
        self.setToolTip(petunjuk)
        self.setIconSize(QSize(16, 16))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.terapkan_tema()

    # `terapkan_tema()` memilih warna ikon: bila tombol dinonaktifkan (`isEnabled()` salah) warnanya
    # campuran redup dan panel (kelihatan pudar); varian `ikon` yang tidak di-hover redup; selain
    # itu warna teks. `changeEvent` menangkap `EnabledChange` agar ikon diperbarui saat tombol
    # diaktif/nonaktifkan (mis. tombol Urungkan). `enterEvent`/`leaveEvent` mengatur hover seperti
    # `TombolAlat`.
    def terapkan_tema(self):
        if not self.isEnabled():
            rgb = tema.campur(P["redup"], P["panel"], 0.6)
        elif self.varian == "ikon" and not self._hover:
            rgb = P["redup"]
        else:
            rgb = P["teks"]
        self.setIcon(ikon.ikon(self.nama_ikon, rgb, 16))

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.Type.EnabledChange:
            self.terapkan_tema()

    def enterEvent(self, e):
        self._hover = True
        self.terapkan_tema()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self.terapkan_tema()
        super().leaveEvent(e)


# `TombolRun`: tombol utama berukuran tetap 108×30 dengan tiga elemen di dalamnya yang disusun
# layout horizontal: ikon putar (`QLabel` 14×14), teks "Run", dan petunjuk pintasan "F5" (objectName
# `kunci_run` untuk gaya redup), dengan `addStretch()` di antaranya. Ketiganya
# `WA_TransparentForMouseEvents` sehingga klik jatuh ke tombol, bukan label.
class TombolRun(QPushButton):
    """Tombol utama: ikon putar, teks 'Run', dan petunjuk pintasan F5. Datar, tanpa bayangan."""

    def __init__(self):
        super().__init__()
        self.setObjectName("run")
        self.setFixedSize(108, 30)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setToolTip("Jalankan power flow  [F5]")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(11, 0, 10, 0)
        lay.setSpacing(6)
        self.ik = QLabel()
        self.ik.setFixedSize(14, 14)
        teks = QLabel("Run")
        kunci = QLabel("F5")
        kunci.setObjectName("kunci_run")
        for w in (self.ik, teks, kunci):
            w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        lay.addWidget(self.ik)
        lay.addWidget(teks)
        lay.addStretch()
        lay.addWidget(kunci)
        self.terapkan_tema()

    # `terapkan_tema()` memasang pixmap ikon "play" berwarna `tombol_teks` ukuran 14 px.
    def terapkan_tema(self):
        self.ik.setPixmap(ikon.pixmap("play", P["tombol_teks"], 14))


# `TombolPanel`: tombol buka/tutup panel analisis (bisa dicentang: tercentang = panel terbuka). Ikon
# berwarna aksen saat tercentang dan redup saat tidak; `toggled` memicu penggambaran ulang ikon.
class TombolPanel(QPushButton):
    """Tombol buka / tutup panel analisis di sisi kanan."""

    def __init__(self, teks, nama_ikon):
        super().__init__(teks)
        self.nama_ikon = nama_ikon
        self.setObjectName("tombol_panel")
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setIconSize(QSize(16, 16))
        self.toggled.connect(lambda _c: self.terapkan_tema())
        self.terapkan_tema()

    def terapkan_tema(self):
        rgb = P["aksen"] if self.isChecked() else P["redup"]
        self.setIcon(ikon.ikon(self.nama_ikon, rgb, 16))


# `Logo(QWidget)`: kotak aksen dengan simbol petir, ukuran tetap 34×34. `paintEvent(_e)` dipanggil
# Qt saat widget perlu digambar: antialiasing, tanpa garis tepi, kuas warna aksen, persegi bersudut
# membulat 30×30, lalu pixmap ikon "petir" 18 px di posisi (8, 8). Datar tanpa gradasi dan cahaya.
# ══ kepala aplikasi ═══════════════════════════════════════════════════════
class Logo(QWidget):
    """Kotak berwarna aksen dengan simbol petir (datar, tanpa gradasi dan cahaya)."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(34, 34)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(*P["aksen"]))
        p.drawRoundedRect(QRectF(2, 2, 30, 30), 3, 3)
        p.drawPixmap(8, 8, ikon.pixmap("petir", P["tombol_teks"], 18))


# `Kepala(QFrame)`: baris atas aplikasi (tinggi tetap 50 px). Menyimpan nama berkas dan status
# kotor. Layout horizontal dengan margin. Terdiri dari logo, judul "Pandapower Viz" (di kolom
# vertikal yang diapit `addStretch` agar rata tengah vertikal), dan chip berformat teks kaya (tinggi
# tetap 26 px) yang menampilkan nama berkas.
class Kepala(QFrame):
    """Baris atas: logo, nama berkas, aksi berkas, tema, tombol panel analisis, dan Run."""

    def __init__(self):
        super().__init__()
        self.setObjectName("kepala")
        self.setFixedHeight(50)
        self._nama, self._kotor = "tanpa nama", False

        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 0, 14, 0)
        lay.setSpacing(6)

        self.logo = Logo()
        judul = QLabel("Pandapower Viz")
        judul.setObjectName("judul_app")
        kol = QVBoxLayout()
        kol.setSpacing(0)
        kol.addStretch()
        kol.addWidget(judul)
        kol.addStretch()

        self.chip = QLabel()
        self.chip.setObjectName("chip")
        self.chip.setTextFormat(Qt.TextFormat.RichText)
        self.chip.setFixedHeight(26)
        self.chip.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

        # Membuat tombol-tombol: `btn_panel` (Analisis, F4), `btn_contoh` (menu Contoh), `btn_baru`,
        # `btn_buka`, `btn_urungkan`, `btn_ulangi`, `btn_simpan`, `btn_ekspor` (menu Ekspor),
        # `btn_tema` (ikon matahari), dan `btn_run`. Tooltip memuat pintasan. Nama atribut ini
        # dipakai `window.py` untuk menyambungkan sinyal dan menu.
        self.btn_panel = TombolPanel("Analisis", "analisis")
        self.btn_panel.setToolTip("Buka / tutup panel analisis  [F4]")

        self.btn_contoh = TombolIkon("contoh", "Contoh  ▾", "ghost", "Muat jaringan contoh")
        self.btn_baru = TombolIkon("baru", "", "ikon", "Proyek baru  [Ctrl+N]")
        self.btn_buka = TombolIkon("buka", "", "ikon", "Buka proyek  [Ctrl+O]")
        self.btn_urungkan = TombolIkon("urungkan", "", "ikon", "Urungkan  [Ctrl+Z]")
        self.btn_ulangi = TombolIkon("ulangi", "", "ikon", "Ulangi  [Ctrl+Shift+Z]")
        self.btn_simpan = TombolIkon("simpan", "Simpan", "ghost", "Simpan proyek  [Ctrl+S]")
        self.btn_ekspor = TombolIkon("ekspor", "Ekspor  ▾", "ghost",
                                     "Simpan laporan analisis atau gambar diagram")
        self.btn_tema = TombolIkon("matahari", "", "ikon", "Ganti tema  [Ctrl+T]")
        self.btn_run = TombolRun()

        # Menyusun tombol ke layout dari kiri ke kanan: logo, judul, jarak, chip, regang (mendorong
        # sisanya ke kanan), kelompok Contoh/Baru/Buka, Urungkan/Ulangi, Simpan/Ekspor/Tema, tombol
        # panel, dan Run; jarak antar-kelompok memakai `addSpacing`. Akhirnya chip dan tema
        # diterapkan.
        lay.addWidget(self.logo)
        lay.addLayout(kol)
        lay.addSpacing(12)
        lay.addWidget(self.chip)
        lay.addStretch()
        lay.addWidget(self.btn_contoh)
        lay.addWidget(self.btn_baru)
        lay.addWidget(self.btn_buka)
        lay.addSpacing(8)
        lay.addWidget(self.btn_urungkan)
        lay.addWidget(self.btn_ulangi)
        lay.addSpacing(8)
        lay.addWidget(self.btn_simpan)
        lay.addWidget(self.btn_ekspor)
        lay.addWidget(self.btn_tema)
        lay.addSpacing(4)
        lay.addWidget(self.btn_panel)
        lay.addWidget(self.btn_run)
        self._set_chip()
        self.terapkan_tema()

    # `set_panel_aktif(buka)` menyinkronkan status centang tombol panel dengan keadaan panel.
    # `set_berkas(nama, kotor)` dipanggil `window._judul` untuk memperbarui chip.
    def set_panel_aktif(self, buka):
        self.btn_panel.setChecked(buka)

    def set_berkas(self, nama, kotor):
        self._nama, self._kotor = nama, kotor
        self._set_chip()

    # `_set_chip()` menyusun isi chip: titik "●" berwarna oranye bila ada perubahan belum disimpan
    # atau hijau bila tersimpan, diikuti nama berkas (di-escape agar aman HTML) dan tulisan "· belum
    # disimpan" bila kotor. `&nbsp;` adalah spasi HTML yang tidak dilipat.
    def _set_chip(self):
        c = hex_warna(P["oranye"] if self._kotor else P["hijau"])
        akhir = "&nbsp;·&nbsp;belum disimpan" if self._kotor else ""
        self.chip.setText(f"<span style='color:{c}'>●</span>&nbsp;&nbsp;"
                          f"{escape(self._nama)}{akhir}")

    # `terapkan_tema()` kepala: tombol tema menawarkan mode yang akan dipilih, bukan yang aktif
    # (ikon matahari saat sedang malam, bulan saat terang) beserta tooltip yang sesuai. Lalu semua
    # tombol, chip, dan logo digambar ulang dengan warna baru.
    def terapkan_tema(self):
        # tombol tema menawarkan mode yang akan dipilih, bukan yang sedang aktif
        malam = tema.mode() == "malam"
        self.btn_tema.nama_ikon = "matahari" if malam else "bulan"
        self.btn_tema.setToolTip(
            f"Ganti ke tema {'terang' if malam else 'malam'}  [Ctrl+T]")
        for b in (self.btn_panel, self.btn_contoh,
                  self.btn_baru, self.btn_buka, self.btn_urungkan,
                  self.btn_ulangi, self.btn_simpan, self.btn_ekspor, self.btn_tema,
                  self.btn_run):
            b.terapkan_tema()
        self._set_chip()
        self.logo.update()
