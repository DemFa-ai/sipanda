"""Ikon garis bergaya gambar teknik, digambar dengan QPainter (tanpa berkas gambar).

Warna mengikuti tema: panggil ulang pixmap() / ikon() setelah tema.set_mode().
Semua ikon digambar pada kisi 24 x 24, lalu diskalakan ke ukuran yang diminta.
"""
# Docstring: ikon garis bergaya gambar teknik, digambar dengan `QPainter` tanpa berkas gambar. Warna
# mengikuti tema, jadi `pixmap()`/`ikon()` dipanggil ulang setelah `tema.set_mode()`. Semua ikon
# digambar pada kisi 24×24 lalu diskalakan ke ukuran diminta. Impor `QPointF`, `QRectF`, `Qt`, dan
# kelas gambar (`QColor`, `QIcon`, `QPainter`, `QPainterPath`, `QPen`, `QPixmap`, `QPolygonF`).
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF


# Pembantu. `_titik(*xy)` membuat poligon `QPolygonF` dari sejumlah pasangan (x, y) (tanda `*xy`
# menampung semua argumen sebagai tuple). `_garis(p, *xy)` menggambar garis patah (`drawPolyline`)
# lewat titik-titik itu. `_kosong(p, c)` ikon kosong (`pass` = tidak melakukan apa-apa), dipakai
# bila nama ikon tak dikenal.
def _titik(*xy):
    return QPolygonF([QPointF(x, y) for x, y in xy])


def _garis(p, *xy):
    p.drawPolyline(_titik(*xy))


def _kosong(p, c):
    pass


# `_pilih`: ikon alat pilih berupa kursor panah, poligon tujuh titik.
def _pilih(p, c):
    p.drawPolygon(_titik((6, 3.5), (6, 18.5), (10, 14.8), (12.8, 20.5),
                         (15.4, 19.3), (12.6, 13.7), (18, 13.2)))


# `_bus`: garis horizontal tebal (3,2 px, ujung datar) dari x=3 ke x=21 di y=12, melambangkan batang
# bus.
def _bus(p, c):
    pena = QPen(c, 3.2)
    pena.setCapStyle(Qt.PenCapStyle.FlatCap)
    p.setPen(pena)
    p.drawLine(QPointF(3, 12), QPointF(21, 12))


# `_grid`: lingkaran jari-jari 8,5 di pusat (12,12) dengan gelombang sinus di dalamnya (dua kurva
# Bezier kubik), mewakili sumber AC.
def _grid(p, c):
    p.drawEllipse(QPointF(12, 12), 8.5, 8.5)
    jalur = QPainterPath()
    jalur.moveTo(7.8, 12.6)
    jalur.cubicTo(9.2, 8.6, 11.6, 8.6, 12, 12)
    jalur.cubicTo(12.4, 15.4, 14.8, 15.4, 16.2, 11.4)
    p.drawPath(jalur)


# `_line`: garis diagonal dari kiri-bawah ke kanan-atas dengan dua kotak kecil terisi di ujungnya
# (`setBrush(c)` mengisi dengan warna ikon), melambangkan sambungan antar dua titik.
def _line(p, c):
    p.drawLine(QPointF(6, 18), QPointF(18, 6))
    p.setBrush(c)
    p.drawRect(QRectF(3.5, 16, 4, 4))
    p.drawRect(QRectF(16.5, 4, 4, 4))


# `_beban`: garis tegak pendek dengan segitiga terisi menghadap ke bawah di ujungnya (panah beban).
def _beban(p, c):
    p.drawLine(QPointF(12, 4), QPointF(12, 14))
    p.setBrush(c)
    p.drawPolygon(_titik((6.5, 12.5), (17.5, 12.5), (12, 20)))


# `_pv`: kotak 17×17 dengan diagonal, lingkaran kecil di pojok kiri-atas sebagai matahari, dan dua
# goresan pendek sebagai sinar.
def _pv(p, c):
    p.drawRect(QRectF(3.5, 3.5, 17, 17))
    p.drawLine(QPointF(3.5, 20.5), QPointF(20.5, 3.5))
    p.drawEllipse(QPointF(8.5, 8.5), 2, 2)
    p.drawLine(QPointF(8.5, 4.6), QPointF(8.5, 5.4))
    p.drawLine(QPointF(4.6, 8.5), QPointF(5.4, 8.5))


# `_trafo`: dua lingkaran berdampingan (pusat x=9 dan x=15) yang saling bersinggungan.
def _trafo(p, c):
    p.drawEllipse(QPointF(9, 12), 5.6, 5.6)
    p.drawEllipse(QPointF(15, 12), 5.6, 5.6)


# `_hapus`: ikon tong sampah: tutup (garis datar dan pegangan lewat `_garis`), badan trapesium, dan
# dua garis tegak di dalamnya.
def _hapus(p, c):
    p.drawLine(QPointF(5, 7), QPointF(19, 7))
    _garis(p, (9.5, 7), (9.5, 4.5), (14.5, 4.5), (14.5, 7))
    _garis(p, (7, 7), (8, 20), (16, 20), (17, 7))
    p.drawLine(QPointF(10.5, 11), QPointF(10.5, 16))
    p.drawLine(QPointF(13.5, 11), QPointF(13.5, 16))


# `_baru`: ikon lembar kosong (poligon dengan pojok terlipat) dengan tanda plus (+) di tengah.
def _baru(p, c):
    p.drawPolygon(_titik((6, 3), (14, 3), (19, 8), (19, 21), (6, 21)))
    p.drawLine(QPointF(12.5, 11.5), QPointF(12.5, 17.5))
    p.drawLine(QPointF(9.5, 14.5), QPointF(15.5, 14.5))


# `_buka`: ikon folder berupa satu poligon dengan tab di kiri-atas.
def _buka(p, c):
    p.drawPolygon(_titik((3, 6.5), (9, 6.5), (11, 9), (20, 9), (20, 19), (3, 19)))


# `_simpan`: ikon disket: persegi bersudut membulat, kotak kecil di atas (penutup), dan kotak di
# bawah (label).
def _simpan(p, c):
    p.drawRoundedRect(QRectF(4, 4, 16, 16), 1, 1)
    p.drawRect(QRectF(8, 4, 7, 4.5))
    p.drawRect(QRectF(7.5, 13, 9, 7))


# `_ekspor`: panah ke atas (garis tegak dengan kepala panah) di atas tatakan berbentuk U (alas).
def _ekspor(p, c):
    p.drawLine(QPointF(12, 15), QPointF(12, 4))
    _garis(p, (8, 8), (12, 4), (16, 8))
    _garis(p, (5, 14), (5, 20), (19, 20), (19, 14))


# `_contoh`: batang bus tebal (3 px) di atas, dua garis tipis (1,6 px) turun, masing-masing berakhir
# dengan segitiga terisi; melambangkan jaringan kecil dengan dua beban. Pena dibuat dua kali: satu
# tebal untuk batang, satu tipis untuk garis.
def _contoh(p, c):
    pena = QPen(c, 3)
    pena.setCapStyle(Qt.PenCapStyle.FlatCap)
    p.setPen(pena)
    p.drawLine(QPointF(3, 7), QPointF(21, 7))
    pena = QPen(c, 1.6)
    pena.setCapStyle(Qt.PenCapStyle.FlatCap)
    p.setPen(pena)
    p.drawLine(QPointF(7, 8.5), QPointF(7, 16))
    p.drawLine(QPointF(17, 8.5), QPointF(17, 16))
    p.setBrush(c)
    p.drawPolygon(_titik((4.5, 15.5), (9.5, 15.5), (7, 20)))
    p.drawPolygon(_titik((14.5, 15.5), (19.5, 15.5), (17, 20)))


# `_kontras(p, c, kiri)`: dasar ikon tema: lingkaran penuh, lalu setengah lingkaran terisi (`arcTo`
# dari sudut 90° sepanjang 180° atau -180°, ditutup dengan `closeSubpath`) pada sisi kiri atau
# kanan. Parameter `kiri` memilih sisi.
def _kontras(p, c, kiri):
    p.drawEllipse(QPointF(12, 12), 8, 8)
    jalur = QPainterPath()
    jalur.moveTo(12, 4)
    jalur.arcTo(QRectF(4, 4, 16, 16), 90 if kiri else 90, 180 if kiri else -180)
    jalur.closeSubpath()
    p.setBrush(c)
    p.drawPath(jalur)


# `_matahari` dan `_bulan` hanya memanggil `_kontras` dengan sisi berbeda; tombol tema memakai kedua
# ikon ini.
def _matahari(p, c):
    _kontras(p, c, False)


def _bulan(p, c):
    _kontras(p, c, True)


# `_play`: segitiga terisi menghadap kanan (ikon putar tombol Run).
def _play(p, c):
    p.setBrush(c)
    p.drawPolygon(_titik((8, 5.5), (18.5, 12), (8, 18.5)))


# `_urungkan`: panah melengkung ke kiri: jalur dimulai dari (5, 9), lurus ke (14, 9), berbelok turun
# lewat dua kurva Bezier kubik, lalu lurus kembali ke kiri di y=20 (bentuk huruf U miring). Kepala
# panah digambar dengan garis patah di kiri-atas.
def _urungkan(p, c):
    jalur = QPainterPath()
    jalur.moveTo(5, 9)
    jalur.lineTo(14, 9)
    jalur.cubicTo(17.5, 9, 20, 11.5, 20, 15)
    jalur.cubicTo(20, 18.5, 17.5, 20, 14, 20)
    jalur.lineTo(9, 20)
    p.drawPath(jalur)
    _garis(p, (9, 4.5), (4.5, 9), (9, 13.5))


# `_ulangi` adalah cermin horizontal `_urungkan`: jalur dimulai dari (19, 9) ke kiri, berbelok turun
# melalui kurva di sisi kiri, lalu kembali ke kanan di y=20, dengan kepala panah di kanan-atas.
def _ulangi(p, c):
    jalur = QPainterPath()
    jalur.moveTo(19, 9)
    jalur.lineTo(10, 9)
    jalur.cubicTo(6.5, 9, 4, 11.5, 4, 15)
    jalur.cubicTo(4, 18.5, 6.5, 20, 10, 20)
    jalur.lineTo(15, 20)
    p.drawPath(jalur)
    _garis(p, (15, 4.5), (19.5, 9), (15, 13.5))


# `_salin`: ikon dua persegi bertumpuk: persegi depan bersudut membulat dan garis patah bingkai
# belakang.
def _salin(p, c):
    p.drawRoundedRect(QRectF(9, 9, 10.5, 10.5), 1, 1)
    _garis(p, (5, 14.5), (5, 7), (7, 5), (14.5, 5))


# `_petir`: poligon enam titik berbentuk sambaran petir, terisi.
def _petir(p, c):
    p.setBrush(c)
    p.drawPolygon(_titik((13.5, 2.5), (5.5, 13.2), (11, 13.2),
                         (10, 21.5), (18.5, 10.3), (13, 10.3)))


# `_analisis`: ikon grafik garis: sumbu L (dua garis) dan garis patah naik-turun di dalamnya.
def _analisis(p, c):
    _garis(p, (4, 4), (4, 20), (20, 20))
    _garis(p, (7, 16), (11, 10), (15, 13), (19, 7))


# `IKON`: kamus yang memetakan nama ikon (teks) ke fungsi penggambarnya. Dipakai oleh `pixmap()`
# untuk memilih fungsi berdasarkan nama, sehingga menambah ikon cukup menulis fungsi baru dan
# mendaftarkannya di sini.
IKON = {
    "pilih": _pilih, "bus": _bus, "grid": _grid, "line": _line, "beban": _beban,
    "pv": _pv, "trafo": _trafo, "hapus": _hapus, "baru": _baru, "buka": _buka,
    "simpan": _simpan, "ekspor": _ekspor, "contoh": _contoh,
    "matahari": _matahari, "bulan": _bulan, "play": _play, "petir": _petir,
    "urungkan": _urungkan, "ulangi": _ulangi, "salin": _salin, "analisis": _analisis,
}


# `pixmap(nama, rgb, ukuran, dpr)`: membuat `QPixmap` berukuran `ukuran × dpr` piksel fisik (`dpr=2`
# untuk layar beresolusi tinggi), `setDevicePixelRatio` menjaga ukuran logis tetap `ukuran`. Diisi
# transparan, dibuka painter dengan antialiasing, dan `p.scale(ukuran/24)` mengubah kisi 24×24
# menjadi ukuran akhir.
def pixmap(nama, rgb, ukuran=20, dpr=2.0):
    """Gambar ikon `nama` berwarna `rgb` sebagai QPixmap (tajam di layar beresolusi tinggi)."""
    px = QPixmap(int(ukuran * dpr), int(ukuran * dpr))
    px.setDevicePixelRatio(dpr)
    px.fill(Qt.GlobalColor.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(ukuran / 24.0, ukuran / 24.0)
    # Menyiapkan pena standar: warna `c`, tebal 1,6, ujung datar, sambungan runcing; tanpa isi.
    # `IKON.get(nama, _kosong)(p, c)` memanggil fungsi gambar yang sesuai (atau `_kosong` bila nama
    # tak ada), lalu `p.end()` menutup painter dan pixmap dikembalikan.
    c = QColor(*rgb)
    pena = QPen(c, 1.6)
    pena.setCapStyle(Qt.PenCapStyle.FlatCap)
    pena.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
    p.setPen(pena)
    p.setBrush(Qt.BrushStyle.NoBrush)
    IKON.get(nama, _kosong)(p, c)
    p.end()
    return px


# `ikon(nama, rgb, ukuran)` membungkus pixmap menjadi `QIcon` untuk dipasang ke tombol.
def ikon(nama, rgb, ukuran=20):
    return QIcon(pixmap(nama, rgb, ukuran))


# `ikon_aplikasi()`: ikon jendela dan taskbar dalam banyak ukuran (16 sampai 256 px). Impor `tema`
# ditunda di dalam fungsi. Untuk tiap ukuran: pixmap transparan, kotak bersudut membulat (radius 14
# % ukuran) berwarna aksen, lalu ikon petir (60 % ukuran, minimal 8 px) di tengah (`geser` =
# setengah sisa ruang). Setiap pixmap ditambahkan ke `QIcon` sehingga sistem memilih ukuran yang
# paling pas.
def ikon_aplikasi():
    """Ikon jendela dan taskbar: kotak aksen dengan petir, dalam beberapa ukuran."""
    from .. import tema
    hasil = QIcon()
    for ukuran in (16, 24, 32, 48, 64, 128, 256):
        px = QPixmap(ukuran, ukuran)
        px.fill(Qt.GlobalColor.transparent)
        p = QPainter(px)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(*tema.P["aksen"]))
        sudut = ukuran * 0.14
        p.drawRoundedRect(QRectF(0, 0, ukuran, ukuran), sudut, sudut)
        sisi = max(8, int(ukuran * 0.6))
        geser = (ukuran - sisi) / 2
        p.drawPixmap(QPointF(geser, geser), pixmap("petir", tema.P["tombol_teks"], sisi))
        p.end()
        hasil.addPixmap(px)
    return hasil
