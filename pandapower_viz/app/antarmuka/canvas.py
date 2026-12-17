"""Kanvas PySide6: diagram satu garis (bus = batang tebal, grid = lingkaran bergelombang,
PV = kotak diagonal, beban = panah, trafo = dua lingkaran) yang bisa digeser dan dihubungkan
lewat titik-titik port di tepi simbol.

Warna diambil dari palet aktif (tema.P). Kedua mode tanpa efek cahaya; latar berupa kisi garis tipis.
"""
# Docstring modul. Kanvas PySide6 untuk diagram satu garis: bus digambar sebagai batang tebal, grid
# sebagai lingkaran bergelombang, PV kotak diagonal, beban panah, trafo dua lingkaran. Komponen bisa
# digeser dan dihubungkan lewat titik port di tepi simbol. Warna diambil dari palet aktif `tema.P`;
# kedua mode tanpa efek cahaya dan latar berupa kisi garis tipis.
#
# Impor: `math`, `re`; kelas Qt: `QPointF`/`QRectF` (titik dan persegi desimal),
# `QPropertyAnimation`, `Qt`, `QTimer`, `Signal`; kelas gambar `QBrush`, `QColor`, `QFont`,
# `QFontMetrics` (ukuran teks), `QImage`, `QPainter`, `QPainterPath`, `QPainterPathStroker`, `QPen`,
# `QPolygonF`; kelas `QGraphicsItem`, `QGraphicsPathItem`, `QGraphicsScene`, `QGraphicsView`
# (kerangka kanvas Qt) dan widget bantu. Dari proyek: `tema`, `tataletak`, dan konstanta/fungsi tema
# (batas tegangan `V_MIN`/`V_MAKS`, `LOADING_WASPADA`, `P` palet, pemformat angka, pewarna).
import math
import re

from PySide6.QtCore import QPointF, QPropertyAnimation, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetrics, QImage, QPainter, QPainterPath,
                           QPainterPathStroker, QPen, QPolygonF)
from PySide6.QtWidgets import (QFrame, QGraphicsItem, QGraphicsPathItem,
                               QGraphicsOpacityEffect, QGraphicsScene, QGraphicsView,
                               QHBoxLayout, QLabel, QPushButton, QToolButton, QVBoxLayout)

from .. import tema
from ..inti import tataletak
from ..tema import (LOADING_WASPADA, P, V_MAKS, V_MIN, angka, angka_param, hex_warna,
                   warna_loading, warna_tegangan)

# Konstanta geometri dan tampilan. `KISI` = ukuran kisi penempatan (20 px). `TEKS_X` = awal teks di
# kanan simbol per tipe. `PORT_BUS` = 5 titik sambung per sisi atas/bawah bus. `PORT_RADIUS` = jarak
# port dari pusat simbol bulat. `PORT_TRAFO` = koordinat empat port trafo (atas, kanan, bawah,
# kiri). `PORT_ARAH` = untuk tiap sisi: nama, vektor arah keluar `(nx, ny)`, dan vektor sepanjang
# sisi `(tx, ty)`. `GESER_PORT` = jarak antar-line bila satu port terpaksa dipakai bersama.
# `GESER_JALUR` = jarak antar-jalur siku. `STUB_SIKU` = panjang keluar dari port sebelum belok.
# `LANGKAH_ANIMASI` = geseran titik aliran daya per detak. `SKALA_EKSPOR`, `SISI_MAKS_EKSPOR`,
# `TEPI_EKSPOR` = pengaturan gambar ekspor (3× ukuran, batas 8000 px, margin 36 px).
KISI = 20                      # ukuran kisi penempatan (px)
TEKS_X = {"grid": 32, "gen": 32, "trafo": 28, "load": 22}   # awal teks di kanan simbol
PORT_BUS = 5                   # titik sambung per sisi atas / bawah bus
PORT_RADIUS = {"grid": 22.0, "gen": 22.0, "load": 16.0}     # jarak port dari pusat simbol
PORT_TRAFO = {"atas": (0.0, -23.0), "kanan": (14.0, 0.0),
              "bawah": (0.0, 23.0), "kiri": (-14.0, 0.0)}
PORT_ARAH = (("atas", 0.0, -1.0, 1.0, 0.0),
             ("kanan", 1.0, 0.0, 0.0, 1.0),
             ("bawah", 0.0, 1.0, 1.0, 0.0),
             ("kiri", -1.0, 0.0, 0.0, 1.0))
GESER_PORT = 12.0              # jarak antar-line bila satu port terpaksa dipakai bersama
GESER_JALUR = 9.0              # jarak antar-jalur siku agar segmen mendatar tidak bertumpuk
STUB_SIKU = 18.0               # panjang keluar dari port sebelum line membelok (routing siku)
LANGKAH_ANIMASI = 0.3          # geseran titik aliran daya per detak (satuan lebar pena)
SKALA_EKSPOR = 3.0             # gambar ekspor 3x ukuran kanvas agar tajam saat dicetak
SISI_MAKS_EKSPOR = 8000        # batas sisi terpanjang gambar ekspor (px)
TEPI_EKSPOR = 36               # ruang kosong di sekeliling diagram pada gambar ekspor


# Pembantu: `_huruf(tebal, ukuran)` membuat `QFont` dengan ukuran titik dan tebal tertentu.
# `_warna(rgb, alfa)` membuat `QColor` dari tuple RGB dengan transparansi (`*rgb` membuka tuple jadi
# tiga argumen).
def _huruf(tebal=False, ukuran=9):
    f = QFont()
    f.setPointSize(ukuran)
    f.setBold(tebal)
    return f


def _warna(rgb, alfa=255):
    c = QColor(*rgb)
    c.setAlpha(alfa)
    return c


# `_kunci_id(teks)` menghasilkan kunci urut alami untuk id seperti `line2`: pola `([^\d]*)(\d+)$`
# memisahkan awalan huruf dan angka akhir; hasilnya tuple `(awalan, angka)` sehingga `line2`
# mendahului `line10`. Bila tak cocok pola, `(teks, 0)`.
def _kunci_id(teks):
    """Urut alami supaya line2 tetap sebelum line10."""
    m = re.match(r"([^\d]*)(\d+)$", teks)
    return (m.group(1), int(m.group(2))) if m else (teks, 0)


# `_rute_siku(p1, n1, p2, n2, geser)` menghitung titik-titik jalur siku (orthogonal) dari port `p1`
# ke port `p2`. `n1`/`n2` adalah vektor arah keluar port. Docstring: jika kedua port menghadap arah
# sama, garis dibelokkan sekali tanpa "stub" kecil agar sambungan hampir lurus tampil lurus; `geser`
# menggeser segmen penghubung supaya jalur dari satu sisi bus tidak menimpa satu sama lain.
def _rute_siku(p1, n1, p2, n2, geser=0.0):
    """Titik-titik jalur siku (orthogonal) dari port p1 menuju port p2.

    Bila kedua port menghadap arah yang sama (dua-duanya mendatar atau dua-duanya
    tegak), garis dibelokkan sekali tanpa "stub" kecil. Sambungan yang hampir
    lurus jadi tampil lurus, bukan berkelok kecil di dekat komponen.
    `geser` menggeser segmen penghubung agar jalur dari satu sisi bus tidak
    saling menimpa.
    """
    # Baris 102-104: hitung selisih posisi `dx, dy`; bila kedua port hampir berimpit (`hypot` <
    # 1e-6) kembalikan dua titik. Baris 105-108: bila vektor arah port nol (tidak ada arah), dipilih
    # arah default berdasarkan dominasi selisih horizontal atau vertikal. Baris 109-110: `h1`/`h2`
    # benar bila arah keluar port dominan mendatar.
    dx, dy = p2.x() - p1.x(), p2.y() - p1.y()
    if math.hypot(dx, dy) < 1e-6:
        return [p1, p2]
    if abs(n1.x()) < 1e-6 and abs(n1.y()) < 1e-6:
        n1 = QPointF(1, 0) if abs(dx) >= abs(dy) else QPointF(0, 1)
    if abs(n2.x()) < 1e-6 and abs(n2.y()) < 1e-6:
        n2 = QPointF(-1, 0) if abs(dx) >= abs(dy) else QPointF(0, -1)
    h1 = abs(n1.x()) > abs(n1.y())        # keluar mendatar?
    h2 = abs(n2.x()) > abs(n2.y())
    # Kasus kedua port mendatar (`h1 and h2`). Bila ketinggiannya hampir sama, garis lurus. Jika
    # keduanya menghadap arah sama (`n1.x * n2.x > 0`), belok di luar keduanya: x = ujung terjauh ±
    # `STUB_SIKU`. Jika berhadapan, belok di tengah (rata-rata x); bila jaraknya cukup (>2 px)
    # segmen tengah digeser `geser` tetapi dijepit tetap di antara kedua port (`min(max(...))`).
    # Hasil empat titik: p1, belokan, belokan, p2.
    if h1 and h2:
        if abs(p1.y() - p2.y()) < 0.5:
            return [p1, p2]
        if n1.x() * n2.x() > 0:
            # kedua port menghadap arah yang sama: belok di luar keduanya
            x = (max(p1.x(), p2.x()) + STUB_SIKU if n1.x() > 0
                 else min(p1.x(), p2.x()) - STUB_SIKU)
        else:
            lo, hi = sorted((p1.x(), p2.x()))
            x = (p1.x() + p2.x()) / 2.0
            if hi - lo > 2.0:
                x = min(max(x + geser, lo + 1.0), hi - 1.0)
        return [p1, QPointF(x, p1.y()), QPointF(x, p2.y()), p2]
    # Kasus kedua port tegak (`not h1 and not h2`): logika sama dengan sumbu dipertukarkan (x dengan
    # y): lurus bila x sama, belok di luar bila searah, atau belok di tengah dengan `geser`.
    if not h1 and not h2:
        if abs(p1.x() - p2.x()) < 0.5:
            return [p1, p2]
        if n1.y() * n2.y() > 0:
            y = (max(p1.y(), p2.y()) + STUB_SIKU if n1.y() > 0
                 else min(p1.y(), p2.y()) - STUB_SIKU)
        else:
            lo, hi = sorted((p1.y(), p2.y()))
            y = (p1.y() + p2.y()) / 2.0
            if hi - lo > 2.0:
                y = min(max(y + geser, lo + 1.0), hi - 1.0)
        return [p1, QPointF(p1.x(), y), QPointF(p2.x(), y), p2]
    # Kasus satu mendatar dan satu tegak: cukup satu belokan siku; titik belok berada pada x milik
    # port tegak dan y milik port mendatar (atau sebaliknya sesuai `h1`).
    # satu mendatar, satu tegak: cukup satu belokan
    if h1:
        return [p1, QPointF(p2.x(), p1.y()), p2]
    return [p1, QPointF(p1.x(), p2.y()), p2]


# `lebar_pil(teks, ukuran)` menghitung lebar label "pil" = lebar teks tebal
# (`QFontMetrics.horizontalAdvance`) + 16 px padding.
def lebar_pil(teks, ukuran=9):
    return QFontMetrics(_huruf(True, ukuran)).horizontalAdvance(teks) + 16


# `gambar_pil(p, rect, teks, rgb)` menggambar label saluran berbentuk pil: simpan keadaan painter,
# aktifkan antialiasing, persegi dikecilkan 0,5 px agar garis tajam, radius sudut 2,5. Dilukis dulu
# latar putih, lalu latar berwarna tipis (alfa 44) dengan garis tepi (alfa 150), kemudian teks tebal
# berwarna di tengah. `restore()` mengembalikan keadaan painter.
def gambar_pil(p, rect, teks, rgb):
    """Label saluran: kotak bersudut kecil, latar berwarna tipis, garis tipis, teks berwarna."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    r = rect.adjusted(0.5, 0.5, -0.5, -0.5)
    rad = 2.5
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_warna((255, 255, 255)))
    p.drawRoundedRect(r, rad, rad)
    p.setBrush(_warna(rgb, 44))
    p.setPen(QPen(_warna(rgb, 150), 1))
    p.drawRoundedRect(r, rad, rad)
    p.setFont(_huruf(True, 9))
    p.setPen(_warna(rgb))
    p.drawText(r, Qt.AlignmentFlag.AlignCenter, teks)
    p.restore()


# Kelas `LabelPil(QGraphicsItem)`: label saluran; sebelum ada hasil berupa teks biasa, sesudahnya
# pil berwarna. Konstruktor menerima item induk (`LinkItem`), menyimpan teks, warna, dan flag `pil`;
# `setZValue(5)` menempatkannya di atas item lain.
class LabelPil(QGraphicsItem):
    """Label saluran. Sebelum ada hasil hanya teks; sesudahnya berupa pil berwarna."""

    def __init__(self, induk):
        super().__init__(induk)
        self.teks = ""
        self.warna = P["teks"]
        self.pil = False
        self.setZValue(5)

    # `set(teks, warna, pil)` memperbarui isi (dengan `prepareGeometryChange()` karena ukurannya
    # mungkin berubah, lalu `update()` meminta gambar ulang). `boundingRect()` menyatakan area item
    # (lebar pil + 2, tinggi 22). `paint()` menggambar: tidak ada teks berarti tidak menggambar;
    # mode pil memanggil `gambar_pil`; selain itu hanya teks tebal berwarna.
    def set(self, teks, warna, pil):
        self.prepareGeometryChange()
        self.teks, self.warna, self.pil = teks, warna, pil
        self.update()

    def boundingRect(self):
        return QRectF(0, 0, lebar_pil(self.teks) + 2, 22)

    def paint(self, p, option, widget=None):
        if not self.teks:
            return
        r = QRectF(0, 0, lebar_pil(self.teks), 22)
        if self.pil:
            gambar_pil(p, r, self.teks, self.warna)
        else:
            p.setFont(_huruf(True, 9))
            p.setPen(_warna(self.warna))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, self.teks)


# `NodeItem(QGraphicsItem)`: satu komponen di kanvas; posisi item = titik tengah simbol. Konstruktor
# menyimpan referensi canvas, id, tipe, daftar `links` yang menempel, nama, baris info, lebar bus,
# baris hasil, warna hasil, warna bar, `arah` panah beban, `catatan` (keterangan di bus yang
# melanggar batas), `slot` (posisi label hasil penataan), dan keadaan hover. Mengaktifkan event
# hover, z-value 1, memanggil `perbarui(node)`, menaruh item di koordinat model, dan menetapkan
# flag: bisa digeser, bisa dipilih, mengirim event saat geometri berubah.
class NodeItem(QGraphicsItem):
    """Satu komponen. Posisi item = titik tengah simbol."""

    def __init__(self, canvas, node):
        super().__init__()
        self.canvas = canvas
        self.node_id = node["id"]
        self.tipe = node["tipe"]
        self.links = []
        self.nama = ""
        self.info = []
        self.lebar = 240.0
        self.hasil_baris = []
        self.hasil_warna = P["abu"]
        self.warna_bar = None
        self.arah = QPointF(0, 1)      # arah panah beban (menjauhi bus)
        self.catatan = ""              # keterangan singkat di bus yang melanggar batas
        self.slot = {}                 # letak label hasil penataan (offset dari titik tengah)
        self._hover = False
        self._port_hover = None        # id port yang sedang ditunjuk kursor
        self.setAcceptHoverEvents(True)
        self.setZValue(1)
        self.perbarui(node)
        self.setPos(node["x"], node["y"])
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)

    # `perbarui(node)` menyegarkan data tampilan dari model: nama dari label; untuk bus lebar
    # minimal 80 px dan info "x kV"; grid "Vref x pu"; load dua baris "P ... MW" dan "Q ... MVAr";
    # gen "P ... MW"; trafo "x MVA" dan "vk x %". Lalu memasang tooltip dan meminta gambar ulang.
    # `prepareGeometryChange()` wajib dipanggil sebelum mengubah ukuran agar Qt memperbarui cache
    # area.
    # ── data tampilan ─────────────────────────────────────────────────────
    def perbarui(self, node):
        p = node["params"]
        self.prepareGeometryChange()
        self.nama = node["label"]
        t = node["tipe"]
        if t == "bus":
            self.lebar = max(80.0, float(p.get("lebar", 240.0)))
            self.info = [f"{angka_param(p['vn_kv'])} kV"]
        elif t == "grid":
            self.info = [f"Vref {angka_param(p['vm_pu'])} pu"]
        elif t == "load":
            self.info = [f"P {angka_param(p['p_mw'])} MW", f"Q {angka_param(p['q_mvar'])} MVAr"]
        elif t == "gen":
            self.info = [f"P {angka_param(p['p_mw'])} MW"]
        elif t == "trafo":
            self.info = [f"{angka_param(p['sn_mva'])} MVA", f"vk {angka_param(p['vk_percent'])} %"]
        self._pasang_tooltip()
        self.update()

    # `set_hasil(baris, warna, warna_bar, catatan)` menyimpan hasil power flow untuk komponen ini
    # (baris teks, warna, warna batang bus, dan keterangan), memperbarui tooltip dan gambar.
    def set_hasil(self, baris, warna, warna_bar=None, catatan=""):
        self.hasil_baris = list(baris)
        self.hasil_warna = warna
        self.warna_bar = warna_bar
        self.catatan = catatan
        self.prepareGeometryChange()
        self._pasang_tooltip()
        self.update()

    # `atur_slot(slot)` menerima posisi label hasil `tataletak`; hanya bila berubah, item
    # memperbarui geometri dan menggambar ulang (menghindari gambar ulang tak perlu).
    # ── letak label (diatur Canvas.tata_label) ────────────────────────────
    def atur_slot(self, slot):
        if slot != self.slot:
            self.prepareGeometryChange()
            self.slot = slot
            self.update()

    # `teks_info_bus()` memilih teks tegangan bus: baris hasil pertama bila ada, jika tidak info
    # nominal. `ukuran_label()` mengukur label bus dengan `QFontMetrics` (nama huruf tebal 10 pt,
    # info huruf biasa) dan badge (pil keterangan) bila ada catatan dan warna bar; mengembalikan
    # kamus ukuran untuk `tataletak`. `ukuran_teks()` mengukur blok teks komponen non-bus: lebar
    # baris terpanjang + 4, tinggi 15 px per baris.
    def teks_info_bus(self):
        if self.hasil_baris:
            return self.hasil_baris[0]
        return self.info[0] if self.info else ""

    def ukuran_label(self):
        """Ukuran (lebar, tinggi) label bus: nama, tegangan/nominal, dan keterangan (atau None)."""
        nama = QFontMetrics(_huruf(True, 10)).horizontalAdvance(self.nama) + 4
        info = QFontMetrics(_huruf()).horizontalAdvance(self.teks_info_bus()) + 4
        badge = None
        if self.catatan and self.warna_bar:
            badge = (lebar_pil(self.catatan), 20)
        return {"nama": (nama, 16), "info": (info, 16), "badge": badge}

    def ukuran_teks(self):
        """Ukuran blok teks komponen non-bus (nama, data, dan hasil)."""
        baris = [self.nama] + self.info + self.hasil_baris
        fm = QFontMetrics(_huruf(True))      # huruf tebal: perkiraan lebar yang aman
        return (max(fm.horizontalAdvance(t) for t in baris) + 4, len(baris) * 15)

    # `rect_nama`, `rect_info`, `rect_badge`, `rect_teks` mengembalikan `QRectF` tiap label dalam
    # koordinat lokal item: posisi dari `slot` (hasil penataan) atau posisi bawaan bila belum ada.
    # Badge `None` bila tak ada catatan.
    def rect_nama(self):
        w, h = self.ukuran_label()["nama"]
        x, y = self.slot.get("nama", (-self.lebar / 2, -30))
        return QRectF(x, y, w, h)

    def rect_info(self):
        w, h = self.ukuran_label()["info"]
        x, y = self.slot.get("info", (-self.lebar / 2, 12))
        return QRectF(x, y, w, h)

    def rect_badge(self):
        if not (self.catatan and self.warna_bar):
            return None
        lp = lebar_pil(self.catatan)
        x, y = self.slot.get("badge") or (self.lebar / 2 + 6 - lp, -35)
        return QRectF(x, y, lp, 20)

    def rect_teks(self):
        w, h = self.ukuran_teks()
        x, y = self.slot.get("teks", (TEKS_X[self.tipe], -h / 2))
        return QRectF(x, y, w, h)

    # `_pasang_tooltip()` menyusun tooltip dari nama, info, hasil, dan catatan.
    # `hoverEnterEvent`/`hoverLeaveEvent` menandai status hover (dan menghapus port yang ditunjuk
    # saat kursor keluar) serta meminta gambar ulang; keduanya memanggil versi induk (`super()`).
    def _pasang_tooltip(self):
        baris = [self.nama] + self.info + self.hasil_baris
        if self.catatan:
            baris.append(self.catatan)
        self.setToolTip("\n".join(baris))

    def hoverEnterEvent(self, e):
        self._hover = True
        self.update()
        super().hoverEnterEvent(e)

    def hoverLeaveEvent(self, e):
        self._hover = False
        self._port_hover = None
        self.update()
        super().hoverLeaveEvent(e)

    # `set_arah(vektor)` mengatur arah panah beban: vektor dinormalkan (dibagi panjangnya), hanya
    # diterapkan bila panjangnya bermakna dan arahnya berubah.
    def set_arah(self, vektor):
        panjang = math.hypot(vektor.x(), vektor.y())
        if panjang > 1e-6:
            baru = QPointF(vektor.x() / panjang, vektor.y() / panjang)
            if baru != self.arah:
                self.arah = baru
                self.update()

    # `boundingRect()`: untuk bus adalah persegi sepanjang batang (ditambah margin) yang digabung
    # (`united`) dengan area label nama, info, dan badge; untuk komponen lain persegi tetap digabung
    # dengan area teks. Qt memakai ini untuk menentukan area gambar dan deteksi klik.
    # ── geometri ──────────────────────────────────────────────────────────
    def boundingRect(self):
        if self.tipe == "bus":
            r = QRectF(-self.lebar / 2 - 14, -40, self.lebar + 28, 80)
            for k in (self.rect_nama(), self.rect_info(), self.rect_badge()):
                if k is not None:
                    r = r.united(k.adjusted(-4, -4, 4, 4))
            return r
        return QRectF(-40, -42, 270, 84).united(self.rect_teks().adjusted(-4, -4, 4, 4))

    # `shape()` menentukan area yang bisa diklik/dipilih. Untuk bus: persegi bersudut membulat lebih
    # tebal dari batangnya (28 px tinggi) agar mudah diklik; untuk komponen lain lingkaran
    # berjari-jari 30.
    def shape(self):
        jalur = QPainterPath()
        if self.tipe == "bus":
            w = self.lebar
            jalur.addRoundedRect(QRectF(-w / 2 - 8, -14, w + 16, 28), 8, 8)
        else:
            jalur.addEllipse(QPointF(0, 0), 30, 30)
        return jalur

    # `port_positions()` mengembalikan daftar port `(id, titik scene, tangent geseran, normal
    # keluar)`. Untuk bus: `tepi` memberi jarak dari ujung (maks. 5 % lebar, min. 12 px, dijepit 20
    # %); lima port di sisi atas (`atas:0..4`) dan lima di sisi bawah (`bawah:0..4`) tersebar merata
    # sepanjang batang (interpolasi `i/(PORT_BUS-1)`), serta dua port ujung `kiri` dan `kanan`.
    # "Normal" menunjukkan arah keluar port; "tangent" arah geser bila port dipakai bersama.
    def port_positions(self):
        """Daftar port: (id, titik scene, tangent geseran, normal keluar)."""
        c = self.pos()
        if self.tipe == "bus":
            w, hasil = self.lebar, []
            # beri jarak dari ujung kiri/kanan supaya titik sudut tidak bertumpuk
            tepi = min(max(12.0, w * 0.05), w * 0.2)
            for i in range(PORT_BUS):
                x = -w / 2 + tepi + (w - 2 * tepi) * i / (PORT_BUS - 1)
                hasil.append((f"atas:{i}", QPointF(c.x() + x, c.y() - 4),
                              QPointF(1, 0), QPointF(0, -1)))
                hasil.append((f"bawah:{i}", QPointF(c.x() + x, c.y() + 4),
                              QPointF(1, 0), QPointF(0, 1)))
            hasil.append(("kiri", QPointF(c.x() - w / 2, c.y()),
                          QPointF(0, 1), QPointF(-1, 0)))
            hasil.append(("kanan", QPointF(c.x() + w / 2, c.y()),
                          QPointF(0, 1), QPointF(1, 0)))
            return hasil
        # Port trafo: empat port (atas, kanan, bawah, kiri) di posisi `PORT_TRAFO` relatif pusat,
        # lengkap dengan normal dan tangent per sisi. Port grid/PV/beban: empat port di sekeliling
        # lingkaran berjari-jari `PORT_RADIUS` berdasarkan tabel `PORT_ARAH`.
        if self.tipe == "trafo":
            normal = {"atas": QPointF(0, -1), "kanan": QPointF(1, 0),
                      "bawah": QPointF(0, 1), "kiri": QPointF(-1, 0)}
            tangent = {"atas": QPointF(1, 0), "kanan": QPointF(0, 1),
                       "bawah": QPointF(1, 0), "kiri": QPointF(0, 1)}
            return [(pid, QPointF(c.x() + PORT_TRAFO[pid][0], c.y() + PORT_TRAFO[pid][1]),
                     tangent[pid], normal[pid])
                    for pid in ("atas", "kanan", "bawah", "kiri")]
        r = PORT_RADIUS[self.tipe]
        return [(pid, QPointF(c.x() + dx * r, c.y() + dy * r),
                 QPointF(tx, ty), QPointF(dx, dy))
                for pid, dx, dy, tx, ty in PORT_ARAH]

    # `port_ids()` mengembalikan himpunan id port. `set_port_hover(pid)` menandai port yang sedang
    # ditunjuk kursor (menggambar ulang hanya bila berubah). `_tampil_port()` menentukan apakah port
    # perlu digambar: tidak saat ekspor gambar, dan hanya saat mode "hubungkan", saat kursor di
    # atas, atau saat item terpilih.
    def port_ids(self):
        return {pid for pid, _p, _t, _n in self.port_positions()}

    def set_port_hover(self, pid):
        if pid != self._port_hover:
            self._port_hover = pid
            self.update()

    def _tampil_port(self):
        return (not self.canvas._ekspor and
                (self.canvas.mode == "hubungkan" or self._hover or self.isSelected()))

    # `_gambar_port(p)` menggambar titik-titik port. `lokal = titik - pos` mengubah koordinat scene
    # ke koordinat lokal item. Port yang sedang dipilih sebagai asal sambungan atau yang ditunjuk
    # kursor digambar lebih besar (jari-jari 5,4) dengan warna sorot; port lain lebih kecil (3,6):
    # terisi bila sudah terpakai oleh link, kosong (warna latar) bila belum.
    def _gambar_port(self, p):
        if not self._tampil_port():
            return
        terpakai = self.canvas.port_terpakai(self.node_id)
        for pid, titik, _t, _n in self.port_positions():
            lokal = titik - self.pos()
            dipilih = self.canvas._asal == self.node_id and self.canvas._asal_port == pid
            if dipilih or self._port_hover == pid:
                r, rgb = 5.4, (P["pilih"] if dipilih else P["aksen"])
                p.setPen(QPen(_warna(rgb), 1.6))
                p.setBrush(QBrush(_warna(rgb, 220)))
            else:
                r = 3.6
                p.setPen(QPen(_warna(P["aksen"], 190), 1.2))
                isi = _warna(P["aksen"], 150) if pid in terpakai else _warna(P["latar"])
                p.setBrush(QBrush(isi))
            p.drawEllipse(lokal, r, r)

    # `kotak_isi()` mengembalikan area yang benar-benar tergambar (koordinat scene) untuk memotong
    # gambar ekspor: area `boundingRect` untuk bus, atau persegi 68×68 di sekitar simbol digabung
    # area teks untuk komponen lain.
    def kotak_isi(self):
        """Luas yang benar-benar tergambar (koordinat scene), untuk memotong gambar ekspor."""
        if self.tipe == "bus":
            return self.mapRectToScene(self.boundingRect())
        return self.mapRectToScene(QRectF(-34, -34, 68, 68).united(self.rect_teks()))

    # `paint()` dipanggil Qt tiap kali item perlu digambar. Antialiasing diaktifkan; bus digambar
    # lewat `_gambar_bus`, komponen lain lewat `_gambar_simbol` ditambah `_gambar_teks`; terakhir
    # port.
    # ── gambar ────────────────────────────────────────────────────────────
    def paint(self, p, option, widget=None):
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.tipe == "bus":
            self._gambar_bus(p)
        else:
            self._gambar_simbol(p)
            self._gambar_teks(p)
        self._gambar_port(p)

    # `_gambar_bus(p)`: warna batang = warna status hasil (`warna_bar`) atau warna bus bawaan. Jika
    # terpilih digambar bingkai berwarna sorot; jika hover digambar latar transparan. Batang
    # digambar sebagai persegi membulat 6 px tinggi. Lalu nama bus (huruf tebal), info tegangan
    # (berwarna status bila ada hasil, abu bila tidak), dan badge keterangan (mis. "Tegangan
    # rendah") bila ada.
    def _gambar_bus(self, p):
        w = self.lebar
        rgb = self.warna_bar or P["bus"]
        rata = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        if self.isSelected():
            p.setPen(QPen(_warna(P["pilih"]), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QRectF(-w / 2 - 6, -10, w + 12, 20), 2, 2)
        elif self._hover:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(_warna(P["aksen"], 34)))
            p.drawRoundedRect(QRectF(-w / 2 - 6, -10, w + 12, 20), 2, 2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(_warna(rgb)))
        p.drawRoundedRect(QRectF(-w / 2, -3, w, 6), 1, 1)

        p.setFont(_huruf(True, 10))
        p.setPen(_warna(P["teks"]))
        p.drawText(self.rect_nama(), rata, self.nama)
        p.setFont(_huruf())
        p.setPen(_warna(self.hasil_warna if self.hasil_baris else P["abu"]))
        p.drawText(self.rect_info(), rata, self.teks_info_bus())
        badge = self.rect_badge()
        if badge is not None:
            gambar_pil(p, badge, self.catatan, self.warna_bar)

    # `_sorot(p)`: cincin sorotan di sekitar simbol non-bus. Terpilih: lingkaran putus-putus
    # berwarna sorot dengan isi transparan; hover: lingkaran isi tipis. Jari-jari 20 untuk beban, 32
    # untuk lainnya.
    def _sorot(self, p):
        """Cincin tipis saat kursor di atas komponen, cincin putus-putus saat terpilih."""
        r = 20 if self.tipe == "load" else 32
        if self.isSelected():
            p.setPen(QPen(_warna(P["pilih"], 170), 1.4, Qt.PenStyle.DashLine))
            p.setBrush(QBrush(_warna(P["pilih"], 22)))
            p.drawEllipse(QPointF(0, 0), r, r)
        elif self._hover:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(_warna(P["aksen"], 34)))
            p.drawEllipse(QPointF(0, 0), r, r)

    # `_gambar_simbol(p)` menggambar simbol sesuai tipe, tanpa isi (`NoBrush`). Grid: lingkaran
    # jari-jari 22 dengan gelombang sinus di dalamnya (dua kurva Bezier kubik `cubicTo`), simbol
    # sumber AC.
    def _gambar_simbol(self, p):
        dipilih = self.isSelected()
        self._sorot(p)
        p.setBrush(Qt.BrushStyle.NoBrush)
        if self.tipe == "grid":
            rgb = P["pilih"] if dipilih else P["grid_sym"]
            p.setPen(QPen(_warna(rgb), 1.8))
            p.drawEllipse(QPointF(0, 0), 22, 22)
            gelombang = QPainterPath()
            gelombang.moveTo(-11, 0)
            gelombang.cubicTo(-7, -10, -2, -10, 0, 0)
            gelombang.cubicTo(2, 10, 7, 10, 11, 0)
            p.drawPath(gelombang)
        # PV/generator: persegi 44×44 dengan garis diagonal, lingkaran kecil di pojok kiri-atas
        # sebagai matahari, dan empat sinar pendek (loop atas, bawah, kiri, kanan yang dihitung dari
        # titik pusat matahari). Pena memakai ujung datar dan sambungan runcing (`MiterJoin`).
        elif self.tipe == "gen":
            rgb = P["pilih"] if dipilih else P["pv_sym"]
            p.setPen(QPen(_warna(rgb), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap,
                          Qt.PenJoinStyle.MiterJoin))
            p.drawRect(QRectF(-22, -22, 44, 44))
            p.drawLine(QPointF(-22, 22), QPointF(22, -22))
            p.drawEllipse(QPointF(-10, -10), 4, 4)
            for dx, dy in ((0, -9), (0, 9), (-9, 0), (9, 0)):
                p.drawLine(QPointF(-10 + dx * 0.85, -10 + dy * 0.85),
                           QPointF(-10 + dx * 1.2, -10 + dy * 1.2))
        # Trafo: dua lingkaran jari-jari 14 yang saling bertumpu (pusat di y = -9 dan y = +9).
        # Beban: segitiga (panah) yang diputar mengikuti `arah` (menjauh dari bus): `atan2`
        # menghitung sudut, dikurangi 90° karena gambar dasar menghadap ke bawah;
        # `p.save()/restore()` memastikan rotasi tidak mempengaruhi gambar lain.
        elif self.tipe == "trafo":
            rgb = P["pilih"] if dipilih else P["trafo"]
            p.setPen(QPen(_warna(rgb), 1.8))
            p.drawEllipse(QPointF(0, -9), 14, 14)
            p.drawEllipse(QPointF(0, 9), 14, 14)
        elif self.tipe == "load":
            rgb = P["pilih"] if dipilih else P["beban_sym"]
            p.save()
            sudut = math.degrees(math.atan2(self.arah.y(), self.arah.x())) - 90
            p.rotate(sudut)
            p.setPen(QPen(_warna(rgb), 1.5))
            p.setBrush(QBrush(_warna(rgb)))
            p.drawPolygon(QPolygonF([QPointF(-9, -12), QPointF(9, -12), QPointF(0, 12)]))
            p.restore()

    # `_gambar_teks(p)`: blok teks komponen non-bus. Baris: nama (tebal, warna teks), baris info
    # (redup), baris hasil (warna status). Tiap baris digambar 15 px di bawah sebelumnya mulai dari
    # sisi atas `rect_teks()`.
    def _gambar_teks(self, p):
        baris = [(self.nama, _warna(P["teks"]), True)]
        baris += [(t, _warna(P["redup"]), False) for t in self.info]
        baris += [(t, _warna(self.hasil_warna), False) for t in self.hasil_baris]
        kotak = self.rect_teks()
        tinggi = 15
        y = kotak.top()
        rata = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        for teks, warna, tebal in baris:
            p.setFont(_huruf(tebal))
            p.setPen(warna)
            p.drawText(QRectF(kotak.left(), y, kotak.width() + 40, tinggi), rata, teks)
            y += tinggi

    # `itemChange(change, value)` adalah hook Qt saat properti item berubah. Pada
    # `ItemPositionChange` (sedang digeser), posisi dibulatkan ke kelipatan kisi 20 px
    # (`round(x/KISI)*KISI`) sehingga komponen menempel ke kisi. Pada `ItemPositionHasChanged`
    # (sudah pindah), semua link disegarkan (port otomatis node lain bisa ikut berubah) dan canvas
    # diberi tahu posisi baru agar model diperbarui. Lainnya diteruskan ke versi induk.
    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange:
            return QPointF(round(value.x() / KISI) * KISI, round(value.y() / KISI) * KISI)
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            # port otomatis di node lain bisa ikut berubah, jadi segarkan semuanya
            self.canvas.segarkan_semua_link()
            self.canvas.node_dipindah(self.node_id, value.x(), value.y())
        return super().itemChange(change, value)


# `LinkItem(QGraphicsPathItem)`: satu garis penghubung di kanvas. Menyimpan id, data model, jenis
# (line/sambung), nama, dua ujung `a` dan `b` (NodeItem), warna kabel, `alir` (+1 dari a ke b, -1
# sebaliknya, 0 tidak ada), `fase` animasi titik aliran, hasil (loading dan P), `geser_jalur`,
# posisi label dari penataan, dan daftar titik jalur. Komentar: nama atribut `model` dipilih karena
# `data` bentrok dengan `QGraphicsItem.data()`. Item ini mendaftarkan diri ke daftar `links` kedua
# ujungnya, membuat `LabelPil`, dan menerapkan pena serta posisi awal.
class LinkItem(QGraphicsPathItem):
    def __init__(self, link, a, b):
        super().__init__()
        self.link_id = link["id"]
        self.model = link          # jangan pakai nama "data": bentrok dengan QGraphicsItem.data()
        self.jenis = link["tipe"]
        self.nama = link["label"]
        self.a, self.b = a, b
        self.canvas = a.canvas
        self.warna = QColor(*P["kabel"])
        self.alir = 0          # +1: dari a ke b, -1: dari b ke a, 0: tidak ada / belum dihitung
        self.fase = 0.0        # posisi animasi titik aliran
        self.punya_hasil = False
        self.loading = None
        self.p_mw = None
        self._hover = False
        self.geser_jalur = 0.0  # geseran segmen siku (diatur Canvas._hitung_jalur)
        self.pos_label = None   # letak label hasil penataan (scene); None = bawaan
        self.titik = []
        self.setZValue(0)
        self.setAcceptHoverEvents(True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.label = LabelPil(self)
        a.links.append(self)
        b.links.append(self)
        self._pasang_label()
        self._terapkan_pen()
        self.perbarui_posisi()

    # `_pasang_label()` menentukan isi label: tanpa hasil, hanya nama (warna teks); ada hasil tapi
    # loading `None`, "Nama · -" berwarna abu; ada loading, "Nama · 85%" berwarna sesuai
    # `warna_loading`, dengan tooltip "Terisi x % dari kemampuan" dan daya MW bila ada. Lalu label
    # ditaruh.
    def _pasang_label(self):
        if not self.punya_hasil:
            self.label.set(self.nama, P["teks"], False)
            self.setToolTip(self.nama)
        elif self.loading is None:
            self.label.set(f"{self.nama} · -", P["abu"], True)
            self.setToolTip(self.nama)
        else:
            rgb = warna_loading(self.loading)
            self.label.set(f"{self.nama} · {self.loading:.0f}%", rgb, True)
            tip = f"{self.nama}\nTerisi {angka(self.loading, 1)} % dari kemampuan"
            if self.p_mw is not None:
                tip += f"\nDaya {angka(self.p_mw, 2)} MW"
            self.setToolTip(tip)
        self._taruh_label()

    # Event hover: `hoverEnter/Leave` menyalakan/mematikan `_hover`, menerapkan ulang pena (garis
    # lebih tebal saat hover) dan menggambar ulang.
    def hoverEnterEvent(self, e):
        self._hover = True
        self._terapkan_pen()
        self.update()
        super().hoverEnterEvent(e)

    def hoverLeaveEvent(self, e):
        self._hover = False
        self._terapkan_pen()
        self.update()
        super().hoverLeaveEvent(e)

    # `_terapkan_pen()`: lebar garis 3 px untuk saluran (`line`) dan 1,6 px untuk sambungan,
    # ditambah 1,5 saat hover. Bila terpilih: warna sorot dengan lebar +1 dan sambungan runcing;
    # bila tidak: warna status (`self.warna`) dengan ujung datar dan sambungan runcing.
    def _terapkan_pen(self):
        lebar = 3.0 if self.jenis == "line" else 1.6
        if self._hover:
            lebar += 1.5
        if self.isSelected():
            pena = QPen(QColor(*P["pilih"]), lebar + 1)
            pena.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
            self.setPen(pena)
        else:
            pena = QPen(self.warna, lebar)
            pena.setCapStyle(Qt.PenCapStyle.FlatCap)
            pena.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
            self.setPen(pena)

    # `perbarui_posisi()`: meminta ke `Canvas` port sambungan kedua ujung (`port_sambung`
    # mengembalikan titik dan normal). Bila satu ujung adalah beban dan ujung lain bus, arah panah
    # beban diatur berlawanan dengan normal port bus (panah menunjuk menjauh dari bus). `_rute_siku`
    # menghitung titik jalur siku dan disimpan di `self.titik`; `pos_label=None` sehingga label ikut
    # garis dulu sebelum ditata ulang.
    def perbarui_posisi(self):
        a, b = self.a, self.b
        pa, na = self.canvas.port_sambung(self, "dari")
        pb, nb = self.canvas.port_sambung(self, "ke")
        if a.tipe == "bus" and b.tipe == "load":
            b.set_arah(QPointF(-nb.x(), -nb.y()))
        elif b.tipe == "bus" and a.tipe == "load":
            a.set_arah(QPointF(-na.x(), -na.y()))
        titik = _rute_siku(pa, na, pb, nb, self.geser_jalur)
        self.titik = titik
        self.pos_label = None       # ikuti garis dulu; Canvas.tata_label menata ulang
        # Jalur digambar sebagai `QPainterPath`: mulai dari titik pertama dan `lineTo` ke tiap titik
        # berikut; `prepareGeometryChange()` sebelum `setPath`. Lalu dicari segmen terpanjang (`max`
        # atas pasangan titik berdasarkan panjang Manhattan) untuk menaruh label: tengah segmen dan
        # penanda apakah segmen mendatar. Label ditaruh.
        jalur = QPainterPath(titik[0])
        for t in titik[1:]:
            jalur.lineTo(t)
        self.prepareGeometryChange()
        self.setPath(jalur)
        # label di segmen terpanjang: di atas garis jika mendatar, di samping jika tegak
        a1, a2 = max(zip(titik, titik[1:]),
                     key=lambda s: abs(s[1].x() - s[0].x()) + abs(s[1].y() - s[0].y()))
        self._tengah_label = (QPointF((a1.x() + a2.x()) / 2, (a1.y() + a2.y()) / 2),
                              abs(a2.x() - a1.x()) > abs(a2.y() - a1.y()))
        self._taruh_label()

    # `_taruh_label()`: bila ada posisi hasil penataan (`pos_label`), dipakai langsung. Jika tidak,
    # bawaan: segmen mendatar menaruh pil di atas garis (tengah, 30 px di atas); segmen tegak di
    # kanan garis (12 px).
    def _taruh_label(self):
        info = getattr(self, "_tengah_label", None)
        if info is None:
            return
        if self.pos_label is not None:
            self.label.setPos(*self.pos_label)
            return
        tengah, mendatar = info
        if mendatar:
            self.label.setPos(tengah.x() - lebar_pil(self.label.teks) / 2, tengah.y() - 30)
        else:
            self.label.setPos(tengah.x() + 12, tengah.y() - 11)

    # `set_nama(nama)` memperbarui nama. `set_hasil(loading, p_mw)`: hanya untuk `line`; arah aliran
    # ditentukan tanda P (positif = a ke b, negatif = b ke a, mendekati nol = tak ada). Menyimpan
    # hasil, warna garis (abu bila loading `None`, selain itu warna status), lalu memperbarui label,
    # pena, dan gambar.
    def set_nama(self, nama):
        self.nama = nama
        self._pasang_label()

    def set_hasil(self, loading, p_mw=None):
        if self.jenis != "line":
            return
        if p_mw is None or abs(p_mw) < 1e-6:
            self.alir = 0
        else:
            self.alir = 1 if p_mw > 0 else -1
        self.punya_hasil = True
        self.loading = loading
        self.p_mw = p_mw
        self.warna = QColor(*P["abu"]) if loading is None else QColor(*warna_loading(loading))
        self._pasang_label()
        self._terapkan_pen()
        self.update()

    # `hapus_hasil()` mengembalikan link ke keadaan tanpa hasil (warna kabel bawaan, tanpa animasi).
    # `boundingRect()` diperlebar 8 px ke semua sisi agar titik animasi dan garis tebal tidak
    # terpotong.
    def hapus_hasil(self):
        self.alir = 0
        self.punya_hasil = False
        self.loading = None
        self.p_mw = None
        self.warna = QColor(*P["kabel"])
        self._pasang_label()
        self._terapkan_pen()
        self.update()

    def boundingRect(self):
        return super().boundingRect().adjusted(-8, -8, 8, 8)

    # `paint()`: menggambar garis lewat induk, lalu bila ada aliran pada saluran digambar titik
    # bergerak berwarna teks: garis putus-putus dengan pola `[0.1, 4.0]` (titik sangat pendek dengan
    # ujung bulat), dan `setDashOffset(fase * alir)` menggeser pola sehingga tampak bergerak searah
    # aliran daya. `shape()` memperlebar area klik garis menjadi 14 px (`QPainterPathStroker`).
    # `itemChange` memperbarui pena saat status terpilih berubah.
    def paint(self, painter, option, widget=None):
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        super().paint(painter, option, widget)
        if self.alir and self.jenis == "line":
            # titik bergerak = arah aliran daya. Offset yang mengecil menggeser pola maju.
            titik = QPen(_warna(P["teks"], 235), 3)
            titik.setCapStyle(Qt.PenCapStyle.RoundCap)
            titik.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            titik.setDashPattern([0.1, 4.0])
            titik.setDashOffset(self.fase * self.alir)
            painter.setPen(titik)
            painter.drawPath(self.path())

    def shape(self):
        pena = QPainterPathStroker()
        pena.setWidth(14)
        return pena.createStroke(self.path())

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemSelectedHasChanged:
            self._terapkan_pen()
        return super().itemChange(change, value)


# `Toast(QFrame)`: pesan singkat melayang di atas kanvas. Memberi nama objek "toast" (dipakai oleh
# stylesheet) dan layout horizontal berisi satu `QLabel`.
class Toast(QFrame):
    """Pesan singkat melayang di atas kanvas; muncul perlahan lalu hilang sendiri."""

    def __init__(self, induk):
        super().__init__(induk)
        self.setObjectName("toast")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.teks = QLabel()
        # Lanjutan konstruktor `Toast`. Label ditambahkan ke layout. `WA_TransparentForMouseEvents`
        # membuat toast tidak menangkap klik (klik menembus ke kanvas). Efek transparansi
        # (`QGraphicsOpacityEffect`) diawali opasitas 0, `QPropertyAnimation` menganimasikan
        # properti `opacity` efek itu; sinyal `finished` memanggil `_selesai`. `QTimer` sekali jalan
        # akan memanggil `_tutup` setelah toast tampil beberapa saat. Awalnya toast disembunyikan.
        lay.addWidget(self.teks)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._efek = QGraphicsOpacityEffect(self)
        self._efek.setOpacity(0.0)
        self.setGraphicsEffect(self._efek)
        self._anim = QPropertyAnimation(self._efek, b"opacity", self)
        self._anim.finished.connect(self._selesai)
        self._waktu = QTimer(self)
        self._waktu.setSingleShot(True)
        self._waktu.timeout.connect(self._tutup)
        self.hide()

    # `pusatkan()` menaruh toast di tengah horizontal induk, 16 px dari atas. `tampil(teks,
    # ms=3200)`: mengisi teks, menyesuaikan ukuran, memusatkan, menampilkan di atas semua widget
    # (`raise_`), lalu menganimasikan muncul (180 ms, opasitas ke 1,0) dan menyalakan timer penutup
    # (3,2 detik).
    def pusatkan(self):
        induk = self.parentWidget()
        if induk is not None:
            self.move(max(0, (induk.width() - self.width()) // 2), 16)

    def tampil(self, teks, ms=3200):
        self.teks.setText(teks)
        self.adjustSize()
        self.pusatkan()
        self.show()
        self.raise_()
        self._anim.stop()
        self._anim.setDuration(180)
        self._anim.setStartValue(self._efek.opacity())
        self._anim.setEndValue(1.0)
        self._anim.start()
        self._waktu.start(ms)

    # `_tutup()` menganimasikan menghilang (320 ms ke opasitas 0). `_selesai()` dipanggil di akhir
    # animasi: bila opasitas nyaris 0, widget benar-benar disembunyikan.
    def _tutup(self):
        self._anim.stop()
        self._anim.setDuration(320)
        self._anim.setStartValue(self._efek.opacity())
        self._anim.setEndValue(0.0)
        self._anim.start()

    def _selesai(self):
        if self._efek.opacity() < 0.01:
            self.hide()


# `Canvas(QGraphicsView)` adalah kelas kanvas utama. Sembilan sinyal Qt dideklarasikan sebagai
# atribut kelas: `node_dipilih(str)`, `link_dipilih(str)`, `tidak_ada_pilihan`, `berubah` (struktur
# berubah: tambah/hapus/sambung), `posisi_berubah` (hanya posisi), `pesan(str)` (ke bilah status),
# `mode_berubah(str)`, `minta_properti` (klik ganda), `minta_contoh(str)` (dari kartu kanvas
# kosong). Penerimanya adalah `window.py`.
class Canvas(QGraphicsView):
    node_dipilih = Signal(str)
    link_dipilih = Signal(str)
    tidak_ada_pilihan = Signal()
    berubah = Signal()           # struktur berubah (tambah / hapus / sambung)
    posisi_berubah = Signal()    # hanya posisi yang bergeser
    pesan = Signal(str)
    mode_berubah = Signal(str)
    minta_properti = Signal()    # klik ganda pada komponen
    minta_contoh = Signal(str)   # "3bus" | "radial" | "ring" dari kartu kanvas kosong

    # Konstruktor: menyimpan `proyek` (model), membuat `QGraphicsScene` seluas -3000..+3000 px,
    # memasangnya ke view. Antialiasing aktif; zoom berpusat di bawah mouse (`AnchorUnderMouse`);
    # saat ukuran berubah (panel dibuka/tutup) diagram tetap di tengah (`AnchorViewCenter`); tanpa
    # bingkai; bilah gulir dimatikan (navigasi lewat zoom dan geser mouse).
    def __init__(self, proyek):
        super().__init__()
        self.proyek = proyek
        self.sc = QGraphicsScene(self)
        self.sc.setSceneRect(-3000, -3000, 6000, 6000)
        self.setScene(self.sc)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        # saat panel samping dibuka / ditutup, diagram tetap di tengah
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        # Atribut keadaan: kamus `item_node` dan `item_link` (id ke item grafis), `mode` aktif
        # ("pilih"), `_asal`/`_asal_port` (komponen dan port asal saat menghubungkan), `_pan` (geser
        # dengan tombol tengah), `_ekspor` (sedang merender gambar ekspor), `_hasil`, `_fase`
        # animasi. `_timer` berinterval 40 ms memanggil `_animasi` (animasi titik aliran daya).
        self.item_node = {}
        self.item_link = {}
        self.mode = "pilih"
        self._asal = None
        self._asal_port = None
        self._pan = None
        self._ekspor = False
        self._hasil = None
        self._fase = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._animasi)
        # `_tata_tunda`: timer sekali jalan 60 ms untuk menunda `tata_label`, supaya penataan tidak
        # dihitung ulang di tiap gerakan mouse. Lalu dibuat lapisan legenda, zoom, dan kartu
        # "kosong"; objek `Toast`; mode awal "pilih"; sinyal `selectionChanged` scene disambungkan
        # ke `_seleksi_berubah`; gaya overlay, label zoom, dan posisi overlay diterapkan.
        # penataan label ditunda sebentar agar tidak dihitung ulang di tiap gerakan mouse
        self._tata_tunda = QTimer(self)
        self._tata_tunda.setSingleShot(True)
        self._tata_tunda.setInterval(60)
        self._tata_tunda.timeout.connect(self.tata_label)

        self._buat_legenda()
        self._buat_zoom()
        self._buat_kosong()
        self.toast = Toast(self.viewport())

        self.set_mode("pilih")
        self.sc.selectionChanged.connect(self._seleksi_berubah)
        self._gaya_overlay()
        self._segarkan_zoom()
        self._atur_overlay()

    # `_buat_legenda()`: bingkai melayang di viewport (nama objek "overlay" untuk stylesheet) berisi
    # `QLabel` berformat teks kaya (HTML); transparan terhadap mouse.
    # ── lapisan melayang di atas kanvas ───────────────────────────────────
    def _buat_legenda(self):
        self.legenda = QFrame(self.viewport())
        self.legenda.setObjectName("overlay")
        lay = QHBoxLayout(self.legenda)
        lay.setContentsMargins(16, 9, 16, 9)
        self.lbl_legenda = QLabel()
        self.lbl_legenda.setTextFormat(Qt.TextFormat.RichText)
        lay.addWidget(self.lbl_legenda)
        self.legenda.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    # `_buat_zoom()`: kotak berisi tiga tombol: perkecil "−" (`zoom_langkah(1/1.2)`), tombol Fit
    # (menampilkan persentase zoom dan memanggil `fit()`), dan perbesar "+" (`zoom_langkah(1.2)`).
    # Tooltip memuat pintasan dan petunjuk (scroll = zoom, tombol tengah mouse = geser). Kursor
    # tangan dan tanpa fokus keyboard agar tidak mencuri tombol pintasan.
    def _buat_zoom(self):
        self.zoom_box = QFrame(self.viewport())
        self.zoom_box.setObjectName("overlay")
        lay = QHBoxLayout(self.zoom_box)
        lay.setContentsMargins(5, 4, 5, 4)
        lay.setSpacing(2)
        self.btn_kecil = QToolButton()
        self.btn_kecil.setText("−")
        self.btn_kecil.setToolTip("Perkecil  [-]")
        self.btn_kecil.clicked.connect(lambda _=False: self.zoom_langkah(1 / 1.2))
        self.btn_fit = QToolButton()
        self.btn_fit.setObjectName("zoom_fit")
        self.btn_fit.setToolTip("Pas ke layar  [0]\nScroll = zoom, tombol tengah mouse = geser")
        self.btn_fit.clicked.connect(lambda _=False: self.fit())
        self.btn_besar = QToolButton()
        self.btn_besar.setText("+")
        self.btn_besar.setToolTip("Perbesar  [+]")
        self.btn_besar.clicked.connect(lambda _=False: self.zoom_langkah(1.2))
        for b in (self.btn_kecil, self.btn_besar):
            b.setObjectName("zoom")
        for b in (self.btn_kecil, self.btn_fit, self.btn_besar):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            lay.addWidget(b)

    # `_buat_kosong()`: kartu sambutan saat kanvas kosong: judul "Kanvas masih kosong", petunjuk,
    # dan tiga tombol contoh. Tiap tombol memancarkan `minta_contoh(kode)`; `k=kode` pada lambda
    # menangkap nilai kode saat itu.
    def _buat_kosong(self):
        self.kosong = QFrame(self.viewport())
        self.kosong.setObjectName("kosong")
        lay = QVBoxLayout(self.kosong)
        lay.setContentsMargins(26, 22, 26, 22)
        lay.setSpacing(10)
        judul = QLabel("Kanvas masih kosong")
        judul.setObjectName("judul_kosong")
        isi = QLabel("Mulai dari jaringan contoh, atau gambar sendiri: pasang Grid lalu Bus "
                     "dari rel alat di sebelah kiri.")
        isi.setObjectName("kecil")
        isi.setWordWrap(True)
        lay.addWidget(judul)
        lay.addWidget(isi)
        lay.addSpacing(4)
        for kode, teks in (("3bus", "Jaringan 3 bus sederhana"),
                           ("radial", "Radial dengan trafo"),
                           ("ring", "Ring 3 bus")):
            b = QPushButton(teks)
            b.setObjectName("contoh")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.clicked.connect(lambda _=False, k=kode: self.minta_contoh.emit(k))
            lay.addWidget(b)

    # `_teks_legenda()` merakit HTML legenda: titik berwarna "Aman" (hijau), "Loading di atas 80%"
    # (oranye), "Di luar batas" (merah), dan keterangan "Titik bergerak = arah daya".
    # `_gaya_overlay()` memasangnya ke label.
    def _teks_legenda(self):
        def k(rgb, teks):
            return f"<span style='color:{hex_warna(rgb)}'>●</span>&nbsp;&nbsp;{teks}"
        bagian = [
            k(P["hijau"], "Aman"),
            k(P["oranye"], f"Loading di atas {angka(LOADING_WASPADA, 0)}%"),
            k(P["merah"], "Di luar batas"),
        ]
        redup = hex_warna(P["redup"])
        return ("&nbsp;&nbsp;&nbsp;&nbsp;".join(bagian)
                + f"&nbsp;&nbsp;&nbsp;&nbsp;<span style='color:{redup}'>"
                  "Titik bergerak = arah daya</span>")

    def _gaya_overlay(self):
        self.lbl_legenda.setText(self._teks_legenda())

    # `terapkan_tema()`: dipanggil setelah mode tema berganti. Mengubah warna latar kanvas, legenda,
    # menggambar ulang hasil dengan warna baru bila ada (`tampilkan_hasil`) atau menghapusnya,
    # menata ulang overlay, dan memaksa gambar ulang scene dan viewport.
    def terapkan_tema(self):
        """Panggil setelah tema.set_mode(): warnai ulang latar, item, dan hasil."""
        self.setBackgroundBrush(QBrush(QColor(*P["kanvas"])))
        self._gaya_overlay()
        hasil = self._hasil
        if hasil:
            self.tampilkan_hasil(hasil)
        else:
            self.hapus_hasil()
        self._atur_overlay()
        self.sc.update()
        self.viewport().update()

    # `_atur_overlay()` menata posisi lapisan melayang: legenda di kiri-bawah, tombol zoom di
    # kanan-bawah (bila kanvas terlalu sempit, naik ke atas legenda), kartu kosong di tengah dengan
    # tinggi dihitung dari layout (terlihat hanya bila proyek tak punya node), toast dipusatkan,
    # lalu semua lapisan diangkat ke depan.
    def _atur_overlay(self):
        v = self.viewport()
        self.legenda.adjustSize()
        self.legenda.move(16, max(0, v.height() - self.legenda.height() - 16))
        self.zoom_box.adjustSize()
        y_zoom = v.height() - self.zoom_box.height() - 16
        if self.legenda.width() + self.zoom_box.width() + 44 > v.width():
            # kanvas sempit (panel samping lebar): tombol zoom naik ke atas legenda
            y_zoom = self.legenda.y() - self.zoom_box.height() - 8
        self.zoom_box.move(max(0, v.width() - self.zoom_box.width() - 16), max(0, y_zoom))
        w = 380
        h = self.kosong.layout().totalHeightForWidth(w)
        if h <= 0:
            h = self.kosong.sizeHint().height()
        self.kosong.setFixedSize(w, h)
        self.kosong.move(max(0, (v.width() - w) // 2), max(0, (v.height() - h) // 2))
        self.kosong.setVisible(not self.proyek.nodes)
        self.toast.pusatkan()
        for lapisan in (self.legenda, self.zoom_box, self.kosong):
            lapisan.raise_()
        self.toast.raise_()

    # `resizeEvent` menata ulang overlay saat ukuran berubah. `kabar(teks)` menampilkan pesan lewat
    # toast dan status bar. `_info(teks, toast)` mengirim pesan ke status bar lewat sinyal `pesan`;
    # toast hanya bila diminta dan kanvas terlihat.
    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._atur_overlay()

    def kabar(self, teks):
        """Pesan singkat di atas kanvas (dan di status bar)."""
        self._info(teks, True)

    def _info(self, teks, toast=False):
        """Kirim pesan ke status bar; untuk pesan penting tampilkan juga di atas kanvas."""
        self.pesan.emit(teks)
        if toast and self.isVisible():
            self.toast.tampil(teks)

    # `_segarkan_zoom()` menulis persentase zoom (`transform().m11()` = faktor skala horizontal) ke
    # tombol Fit. `zoom_langkah(faktor)`: zoom dari tombol berpusat di tengah layar; hanya jika
    # hasil skala di antara 0,2 dan 4,0.
    # ── zoom ──────────────────────────────────────────────────────────────
    def _segarkan_zoom(self):
        self.btn_fit.setText(f"Fit · {round(self.transform().m11() * 100)}%")

    def zoom_langkah(self, faktor):
        """Zoom dari tombol: berpusat di tengah layar, bukan di bawah kursor."""
        skala = self.transform().m11() * faktor
        if 0.2 <= skala <= 4.0:
            self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
            self.scale(faktor, faktor)
            self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self._segarkan_zoom()
        self._atur_overlay()

    # `drawBackground(painter, rect)` menggambar latar: mengisi warna kanvas, lalu kisi garis tiap
    # 40 px (`KISI * 2`) memakai pena tipis (lebar 0 = garis 1 px selalu). Posisi awal dibulatkan ke
    # kelipatan langkah dengan operator sisa bagi `%`.
    # ── latar: kisi garis (malam) atau titik-titik (terang) ───────────────
    def drawBackground(self, painter, rect):
        painter.fillRect(rect, QColor(*P["kanvas"]))
        langkah = KISI * 2
        painter.setPen(QPen(QColor(*P["kisi"]), 0))
        x = int(rect.left()) - (int(rect.left()) % langkah)
        while x < rect.right():
            painter.drawLine(x, int(rect.top()), x, int(rect.bottom()))
            x += langkah
        y = int(rect.top()) - (int(rect.top()) % langkah)
        while y < rect.bottom():
            painter.drawLine(int(rect.left()), y, int(rect.right()), y)
            y += langkah

    # `set_mode(mode, info)`: mengganti alat. Mereset asal sambungan dan hover port. Mode pilih:
    # seret kotak seleksi (`RubberBandDrag`), kursor panah. Mode hubungkan: tanpa seret, kursor
    # tangan. Mode tambah:* : kursor silang. Tiap mode menampilkan petunjuk di bilah status; lalu
    # memancarkan `mode_berubah` agar rel alat ikut menyorot.
    # ── mode alat ─────────────────────────────────────────────────────────
    def set_mode(self, mode, info=True):
        self.mode = mode
        self._asal = None
        self._asal_port = None
        for it in self.item_node.values():
            it.set_port_hover(None)
        if mode == "pilih":
            self.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
            self.viewport().setCursor(Qt.CursorShape.ArrowCursor)
            self._info("Mode pilih: klik untuk memilih, seret untuk memindah.")
        elif mode == "hubungkan":
            self.setDragMode(QGraphicsView.DragMode.NoDrag)
            self.viewport().setCursor(Qt.CursorShape.PointingHandCursor)
            self._info("Line: klik port atau komponen pertama, lalu port atau komponen kedua.", info)
        else:
            self.setDragMode(QGraphicsView.DragMode.NoDrag)
            self.viewport().setCursor(Qt.CursorShape.CrossCursor)
            self._info("Klik di kanvas kosong untuk menaruh komponen. Esc untuk berhenti.", info)
        self.mode_berubah.emit(mode)

    # `_nama_sisi(pid)` (metode statis) mengambil nama sisi dari id port: "atas:2" menjadi "atas".
    # ── port sambung ──────────────────────────────────────────────────────
    @staticmethod
    def _nama_sisi(pid):
        return pid.split(":", 1)[0] if ":" in pid else pid

    # `_sisi_node(node)` menyiapkan geometri tiap sisi untuk penataan port otomatis. Untuk bus:
    # hitung rentang `x0..x1` dan lima posisi `xs`; untuk sisi "atas" (tanda -1) dan "bawah" (+1)
    # disimpan normal keluar, tangent (arah geser), port dasar (tengah), titik dasar, daftar slot
    # `(port, koordinat relatif)`, dan rentang.
    def _sisi_node(self, node):
        """Geometri tiap sisi komponen untuk penataan port otomatis.

        Kunci: nama sisi. Isi: normal keluar, tangent (arah geseran), port dasar,
        titik dasar, daftar (port, koordinat relatif), dan rentang sisi (bus).
        """
        c = node.pos()
        hasil = {}
        if node.tipe == "bus":
            w = node.lebar
            tepi = min(max(12.0, w * 0.05), w * 0.2)
            x0, x1 = c.x() - w / 2 + tepi, c.x() + w / 2 - tepi
            xs = [x0 + (x1 - x0) * i / (PORT_BUS - 1) for i in range(PORT_BUS)]
            for nama, tanda in (("atas", -1), ("bawah", 1)):
                pids = [f"{nama}:{i}" for i in range(PORT_BUS)]
                hasil[nama] = {
                    "normal": QPointF(0, tanda),
                    "tangent": QPointF(1, 0),
                    "base": pids[PORT_BUS // 2],
                    "base_titik": QPointF(c.x(), c.y() + tanda * 4),
                    "slots": [(pid, x - c.x()) for pid, x in zip(pids, xs)],
                    "span": (x0, x1),
                }
            # Sisi "kiri" dan "kanan" bus berupa satu titik di ujung batang (tanpa rentang). Untuk
            # komponen non-bus, tiap port adalah satu sisi dengan satu slot, sehingga hasilnya
            # langsung dari `port_positions()`.
            for nama, tanda in (("kiri", -1), ("kanan", 1)):
                hasil[nama] = {
                    "normal": QPointF(tanda, 0),
                    "tangent": QPointF(0, 1),
                    "base": nama,
                    "base_titik": QPointF(c.x() + tanda * w / 2, c.y()),
                    "slots": [(nama, 0.0)],
                    "span": None,
                }
            return hasil
        for pid, titik, tangent, normal in node.port_positions():
            hasil[pid] = {
                "normal": normal,
                "tangent": tangent,
                "base": pid,
                "base_titik": titik,
                "slots": [(pid, 0.0)],
                "span": None,
            }
        return hasil

    # `_pilih_sisi(node, lain, sisi)` memilih sisi paling masuk akal untuk line otomatis menuju
    # komponen `lain`. Vektor `(nx, ny)` adalah arah ternormalisasi ke komponen lain. Bila keduanya
    # bus: berdampingan (selisih x ≥ selisih y) hanya memakai kiri/kanan, bertumpuk hanya
    # atas/bawah. `menghadap` menyaring sisi yang normalnya searah (hasil kali titik > -0,05); bila
    # tak ada, semua sisi dipakai. Fungsi `jarak` (bersambung) memberi skor tiap sisi.
    def _pilih_sisi(self, node, lain, sisi):
        """Sisi yang paling masuk akal untuk line otomatis menuju `lain`."""
        c, t = node.pos(), lain.pos()
        dx, dy = t.x() - c.x(), t.y() - c.y()
        panjang = math.hypot(dx, dy)
        nx, ny = (dx / panjang, dy / panjang) if panjang > 1e-6 else (0.0, 0.0)
        pilihan = list(sisi.items())
        if node.tipe == "bus" and lain.tipe == "bus":
            # bus berdampingan memakai ujung; bus bertumpuk memakai sisi atas/bawah
            if abs(dx) >= abs(dy):
                pilihan = [(n, d) for n, d in pilihan if n in ("kiri", "kanan")]
            else:
                pilihan = [(n, d) for n, d in pilihan if n in ("atas", "bawah")]
        menghadap = [(n, d) for n, d in pilihan
                     if d["normal"].x() * nx + d["normal"].y() * ny > -0.05]
        dasar = menghadap or pilihan

        # Lanjutan `_pilih_sisi`: fungsi dalam `jarak(item)` menghitung jarak kuadrat dari titik di
        # sisi itu ke komponen tujuan `t`. Untuk sisi bus yang punya rentang, titik terdekat
        # dihitung dengan menjepit x tujuan ke dalam rentang (`min(max(...))`); untuk sisi lain
        # dipakai titik dasarnya. Dikembalikan nama sisi dengan jarak terkecil (`min(...,
        # key=jarak)[0]`).
        def jarak(item):
            d = item[1]
            if d["span"] is not None:
                x0, x1 = d["span"]
                p = QPointF(min(max(t.x(), x0), x1), d["base_titik"].y())
            else:
                p = d["base_titik"]
            return (p.x() - t.x()) ** 2 + (p.y() - t.y()) ** 2
        return min(dasar, key=jarak)[0]

    # `_koord_target(node, lain, data)` menghitung posisi ideal titik sambung sepanjang sisi
    # (relatif terhadap port dasar). Bila dua bus bertumpuk dan sisi punya rentang, dipakai titik
    # tengah daerah tumpang-tindih kedua batang (bila tidak tumpang-tindih, tujuan dijepit ke
    # rentang), sehingga garis tegak lurus bila memungkinkan. Selain itu, proyeksi vektor ke tujuan
    # pada arah tangent (hasil kali titik) memberi koordinat sepanjang sisi.
    def _koord_target(self, node, lain, data):
        """Koordinat komponen tujuan sepanjang sisi (relatif ke port dasar)."""
        t = lain.pos()
        base, tan = data["base_titik"], data["tangent"]
        if node.tipe == "bus" and lain.tipe == "bus" and data["span"] is not None:
            # bus bertumpuk: pakai titik tengah daerah tumpang-tindih kedua bar
            n0, n1 = data["span"]
            o0, o1 = self._sisi_node(lain)["atas"]["span"]
            kiri, kanan = max(n0, o0), min(n1, o1)
            x = (kiri + kanan) / 2 if kiri <= kanan else min(max(t.x(), n0), n1)
            return x - base.x()
        return (t.x() - base.x()) * tan.x() + (t.y() - base.y()) * tan.y()

    # `_sebar(awal, akhir, anchors, targets)` (metode statis): meletakkan titik sambung sedekat
    # mungkin dengan target tanpa bertumpuk. Port manual (`anchors`) tidak digeser. `tetap` =
    # jangkar yang berada di rentang; `batas` = awal, jangkar, akhir; `keras` menandai batas yang
    # berupa jangkar (perlu jarak ekstra). `celah` adalah daftar kelompok target untuk tiap celah
    # antar-batas.
    @staticmethod
    def _sebar(awal, akhir, anchors, targets):
        """Letakkan titik sambung sedekat mungkin dengan target, tanpa bertumpuk.

        Port manual (anchors) tidak digeser. Target di tiap celah dijepit ke dalam
        celah dan diberi jarak minimum, jadi garis tetap dekat dengan tujuannya.
        """
        tetap = sorted({a for a in anchors if awal <= a <= akhir})
        batas = [awal] + [a for a in tetap if awal < a < akhir] + [akhir]
        keras = [False] + [True] * (len(batas) - 2) + [False]
        if tetap and tetap[0] == awal:
            keras[0] = True
        if tetap and tetap[-1] == akhir:
            keras[-1] = True
        celah = [[] for _ in range(len(batas) - 1)]
        # Tiap target (terurut) dimasukkan ke celah yang memuatnya. Untuk tiap celah berisi target:
        # batas efektif `kiri..kanan` dikurangi `GESER_PORT` di sisi jangkar. Bila celah terlalu
        # sempit, titik disebar merata. Selain itu posisi = target dijepit ke celah; bila lebih dari
        # satu, jarak minimum `GESER_PORT` dipaksakan: dari kiri ke kanan didorong ke kanan bila
        # terlalu dekat dengan yang sebelumnya, dan bila titik terakhir melampaui batas kanan,
        # dirapikan balik dari kanan ke kiri. Mengembalikan semua posisi.
        for t in sorted(targets):
            i = 0
            while i < len(batas) - 2 and t > batas[i + 1]:
                i += 1
            celah[i].append(t)
        hasil = []
        for i, isi in enumerate(celah):
            if not isi:
                continue
            a, b = batas[i], batas[i + 1]
            kiri = a + (GESER_PORT if keras[i] else 0.0)
            kanan = b - (GESER_PORT if keras[i + 1] else 0.0)
            n = len(isi)
            if kanan <= kiri:
                # celah sempit di antara dua port manual: sebar merata saja
                hasil += [a + (b - a) * (j + 1) / (n + 1) for j in range(n)]
                continue
            pos = [min(max(t, kiri), kanan) for t in isi]
            if n > 1 and kanan > kiri:
                jarak = min(GESER_PORT, (kanan - kiri) / (n - 1))
                for j in range(1, n):
                    pos[j] = max(pos[j], pos[j - 1] + jarak)
                if pos[-1] > kanan:
                    pos[-1] = kanan
                    for j in range(n - 2, -1, -1):
                        pos[j] = min(pos[j], pos[j + 1] - jarak)
            hasil += pos
        return hasil

    # `_layout_port(node)`: menghasilkan peta `link_id -> (port_id, geseran)` untuk semua line yang
    # menempel di node. Aturan: port pilihan pengguna dipakai apa adanya; line otomatis menempel di
    # titik sejajar komponen tujuan sehingga garis lurus bila memungkinkan; titik berdekatan diberi
    # jarak. Fungsi `prioritas` mengurutkan: saluran antar-bus lebih dulu, lalu urut id. `valid` =
    # id port yang ada pada node ini; `sisi` = geometri sisi; `c` = posisi node.
    def _layout_port(self, node):
        """Peta link_id -> (port_id, geseran) untuk semua line yang menempel di node.

        Port pilihan pengguna dipakai apa adanya. Line otomatis menempel di titik
        yang sejajar dengan komponen tujuan (dijepit ke panjang sisi bus), jadi
        garisnya lurus bila memungkinkan; titik yang berdekatan diberi jarak.
        """
        def prioritas(l):
            antar_bus = l.a.tipe == "bus" and l.b.tipe == "bus"
            return (0 if antar_bus else 1, _kunci_id(l.link_id))
        link_items = sorted(node.links, key=prioritas)
        valid = node.port_ids()
        sisi = self._sisi_node(node)
        c = node.pos()

        # Port manual: bila model link menyimpan `port_dari`/`port_ke` yang valid, dipakai tanpa
        # geseran. Bila beberapa line memilih port manual yang sama, mereka dikelompokkan dan
        # digeser simetris di sekitar port itu (`(i - (n-1)/2) * GESER_PORT`) agar tidak bertumpuk.
        hasil = {}                       # lid -> (pid, geser)
        for l in link_items:
            kunci = "port_dari" if l.a is node else "port_ke"
            pid = l.model.get(kunci)
            if pid in valid:
                hasil[l.link_id] = (pid, 0.0)

        # beberapa line boleh memilih port manual yang sama: geser sedikit
        kelompok = {}
        for lid, (pid, _g) in hasil.items():
            kelompok.setdefault(pid, []).append(lid)
        for pid, lids in kelompok.items():
            if len(lids) < 2:
                continue
            lids.sort(key=_kunci_id)
            n = len(lids)
            for i, lid in enumerate(lids):
                hasil[lid] = (pid, (i - (n - 1) / 2.0) * GESER_PORT)

        # Mengumpulkan koordinat port manual per sisi (`manual_koord`, `manual_geser`) sebagai
        # jangkar, lalu mengelompokkan line otomatis (yang belum punya port) berdasarkan sisi
        # pilihan `_pilih_sisi` menuju komponen di ujung lain.
        manual_koord = {}                # nama sisi -> [koordinat relatif]
        manual_geser = {}                # nama sisi -> [geseran]
        for lid, (pid, g) in hasil.items():
            nama = self._nama_sisi(pid)
            manual_koord.setdefault(nama, []).append(
                dict(sisi[nama]["slots"]).get(pid, 0.0) + g)
            manual_geser.setdefault(nama, []).append(g)

        otomatis = {}                    # nama sisi -> [LinkItem]
        for l in link_items:
            if l.link_id in hasil:
                continue
            lain = l.b if l.a is node else l.a
            nama = self._pilih_sisi(node, lain, sisi)
            otomatis.setdefault(nama, []).append(l)

        # Untuk tiap sisi yang berisi line otomatis: `koord(l)` menghitung koordinat target tiap
        # line; daftar diurutkan menurut koordinat itu. Bila sisi punya rentang (bus atas/bawah),
        # `_sebar` meletakkan semua titik sepanjang batang, dan tiap line mendapat port dasar dengan
        # geseran sesuai posisi.
        for nama, daftar in otomatis.items():
            data = sisi[nama]

            def koord(l):
                lain = l.b if l.a is node else l.a
                return self._koord_target(node, lain, data)

            daftar.sort(key=koord)
            targets = [koord(l) for l in daftar]

            if data["span"] is not None:
                sp = (data["span"][0] - c.x(), data["span"][1] - c.x())
                posisi = self._sebar(sp[0], sp[1],
                                     manual_koord.get(nama, []), targets)
                for l, p in zip(daftar, posisi):
                    hasil[l.link_id] = (data["base"], p)
            # Sisi dengan satu port (ujung bus, komponen bulat): bila belum ada penggunaan manual,
            # line disebar simetris di sekitar port. Bila sudah ada geseran terpakai manual, dibuat
            # daftar kandidat geseran bergantian kiri/kanan (`0, +12, -12, +24, ...`) dan tiap line
            # mengambil kandidat pertama yang tidak bentrok (`next(... if all(...))`). Mengembalikan
            # peta lengkap.
            else:
                # satu port per sisi: hindari titik yang sudah dipakai manual
                terpakai = list(manual_geser.get(nama, []))
                if not terpakai:
                    n = len(daftar)
                    for i, l in enumerate(daftar):
                        hasil[l.link_id] = (data["base"],
                                            (i - (n - 1) / 2.0) * GESER_PORT)
                else:
                    kandidat = [0.0]
                    for i in range(1, len(daftar) + len(terpakai) + 1):
                        kandidat += [i * GESER_PORT, -i * GESER_PORT]
                    for l in daftar:
                        g = next(k for k in kandidat
                                 if all(abs(k - t) > 1e-6 for t in terpakai))
                        hasil[l.link_id] = (data["base"], g)
                        terpakai.append(g)
        return hasil

    # `port_terpakai(nid)` mengembalikan himpunan port yang dipakai link pada node (untuk mewarnai
    # titik port terisi). `port_sambung(link, sisi)` mengembalikan `(titik, normal keluar)` ujung
    # line: mencari port dari `_layout_port`, menghitung titik = posisi port + tangent × geseran;
    # untuk bus atas/bawah titik dijepit di dalam panjang batang. Jika tak ketemu, mengembalikan
    # pusat node dan normal nol (ditangani `_rute_siku`).
    def port_terpakai(self, nid):
        node = self.item_node.get(nid)
        if node is None:
            return set()
        return {pid for pid, _g in self._layout_port(node).values()}

    def port_sambung(self, link, sisi):
        """(titik, normal keluar) ujung line pada salah satu sisinya."""
        node = link.a if sisi == "dari" else link.b
        pid, geser = self._layout_port(node).get(link.link_id, (None, 0.0))
        for kandidat, titik, tangent, normal in node.port_positions():
            if kandidat == pid:
                x = titik.x() + tangent.x() * geser
                y = titik.y() + tangent.y() * geser
                if node.tipe == "bus" and kandidat.startswith(("atas:", "bawah:")):
                    x = min(max(x, node.pos().x() - node.lebar / 2),
                            node.pos().x() + node.lebar / 2)
                return QPointF(x, y), normal
        return node.pos(), QPointF(0, 0)

    # `_hitung_jalur()` menghitung geseran jalur siku supaya segmen mendatar dari satu sisi bus
    # tidak bertumpuk: link dikelompokkan menurut sisi pada ujung bus, diurutkan menurut id (hasil
    # tetap sama tiap digambar ulang), dan tiap link mendapat `geser_jalur` simetris (`GESER_JALUR`
    # = 9 px). Hanya diterapkan dari sisi bus (jangkar).
    def _hitung_jalur(self):
        """Geseran jalur per link agar segmen mendatar dari satu sisi bus tidak bertumpuk.

        Link dikelompokkan menurut sisi pada ujung bus-nya dan diurutkan menurut id,
        jadi hasilnya tetap sama setiap kali diagram digambar ulang.
        """
        for node in self.item_node.values():
            kelompok = {}
            for lid, (pid, _g) in self._layout_port(node).items():
                if pid:
                    kelompok.setdefault(self._nama_sisi(pid), []).append(lid)
            for lids in kelompok.values():
                lids.sort(key=_kunci_id)
                n = len(lids)
                for i, lid in enumerate(lids):
                    it = self.item_link.get(lid)
                    if it is None:
                        continue
                    jangkar = it.a if it.a.tipe == "bus" else it.b
                    if jangkar is node:
                        it.geser_jalur = (i - (n - 1) / 2.0) * GESER_JALUR

    # `segarkan_semua_link()` menghitung jalur, memperbarui posisi semua link, dan menjadwalkan
    # penataan label lewat timer tunda 60 ms.
    def segarkan_semua_link(self):
        self._hitung_jalur()
        for it in self.item_link.values():
            it.perbarui_posisi()
        self._tata_tunda.start()

    # `tata_label()` mengumpulkan data untuk `tataletak.tata_diagram`: untuk tiap bus kamus id,
    # posisi, lebar, dan ukuran label (`it.ukuran_label()` menyisipkan nama/info/badge); tiap
    # komponen lain jenis, ukuran teks, dan `teks_x`; tiap link** titik jalur dan ukuran labelnya
    # (`None` bila tanpa teks).
    def tata_label(self):
        """Atur letak semua label agar tidak saling menimpa dan tidak tertimpa garis.

        Perhitungannya ada di tataletak.py (tanpa GUI); di sini hanya mengumpulkan ukuran dan
        posisi dari item, lalu menerapkan hasilnya.
        """
        self._tata_tunda.stop()
        bus, simpul, saluran = [], [], []
        for it in self.item_node.values():
            c = it.pos()
            if it.tipe == "bus":
                bus.append({"id": it.node_id, "cx": c.x(), "cy": c.y(), "lebar": it.lebar,
                            **it.ukuran_label()})
            else:
                simpul.append({"id": it.node_id, "cx": c.x(), "cy": c.y(), "jenis": it.tipe,
                               "teks": it.ukuran_teks(), "teks_x": TEKS_X[it.tipe]})
        for it in self.item_link.values():
            saluran.append({"id": it.link_id, "titik": [(t.x(), t.y()) for t in it.titik],
                            "label": (lebar_pil(it.label.teks), 22) if it.label.teks else None})
        # Memanggil `tata_diagram`, lalu menerapkan hasil: posisi label bus dan komponen diubah
        # menjadi offset relatif terhadap pusat item (`atur_slot`), dan label saluran diposisikan di
        # koordinat scene (`pos_label` + `setPos`).
        hasil = tataletak.tata_diagram(bus, simpul, saluran)
        for nid, r in hasil["bus"].items():
            it = self.item_node[nid]
            c = it.pos()
            it.atur_slot({k: (v[0] - c.x(), v[1] - c.y()) for k, v in r.items() if v is not None})
        for nid, (x, y) in hasil["simpul"].items():
            it = self.item_node[nid]
            c = it.pos()
            it.atur_slot({"teks": (x - c.x(), y - c.y())})
        for lid, (x, y) in hasil["saluran"].items():
            it = self.item_link[lid]
            it.pos_label = (x, y)
            it.label.setPos(x, y)

    # `_port_di(titik_scene)`: mencari `(NodeItem, id_port)` terdekat dari titik klik. Ambang 11 px
    # layar dibagi skala zoom (dikuadratkan, agar tak perlu akar). Mengembalikan `(None, None)` bila
    # tidak ada yang cukup dekat.
    def _port_di(self, titik_scene):
        """(NodeItem, port_id) terdekat dari sebuah titik scene, atau (None, None)."""
        skala = max(self.transform().m11(), 0.05)
        batas = (11.0 / skala) ** 2
        terbaik, jarak = (None, None), None
        for node in self.item_node.values():
            for pid, p, _t, _n in node.port_positions():
                d = (p.x() - titik_scene.x()) ** 2 + (p.y() - titik_scene.y()) ** 2
                if d <= batas and (jarak is None or d < jarak):
                    terbaik, jarak = (node, pid), d
        return terbaik

    # `muat_dari_model()` membangun ulang seluruh gambar: hentikan animasi, hapus hasil lama dan isi
    # scene, lalu gambar tiap node, tiap link, perbarui posisi link, tata label, dan atur overlay.
    # ── gambar dari model ─────────────────────────────────────────────────
    def muat_dari_model(self):
        self._timer.stop()
        self._hasil = None
        self.sc.clear()
        self.item_node.clear()
        self.item_link.clear()
        for nid in self.proyek.nodes:
            self._gambar_node(nid)
        for lid in self.proyek.links:
            self._gambar_link(lid)
        self.segarkan_semua_link()
        self.tata_label()
        self._atur_overlay()

    # `_gambar_node` dan `_gambar_link` membuat item grafis dari model dan menambahkannya ke scene
    # serta kamus. `segarkan_node(nid)` memperbarui tampilan node dari model (lalu semua link,
    # karena lebar bus mempengaruhi port). `segarkan_link(lid)` memperbarui nama saluran.
    # `node_dipindah(nid, x, y)` menulis posisi baru ke model dan memancarkan `posisi_berubah`.
    def _gambar_node(self, nid):
        item = NodeItem(self, self.proyek.nodes[nid])
        self.sc.addItem(item)
        self.item_node[nid] = item
        return item

    def _gambar_link(self, lid):
        l = self.proyek.links[lid]
        item = LinkItem(l, self.item_node[l["dari"]], self.item_node[l["ke"]])
        self.sc.addItem(item)
        self.item_link[lid] = item
        return item

    def segarkan_node(self, nid):
        if nid in self.item_node and nid in self.proyek.nodes:
            self.item_node[nid].perbarui(self.proyek.nodes[nid])
            self.segarkan_semua_link()  # lebar bus memengaruhi port semua line

    def segarkan_link(self, lid):
        if lid in self.item_link and lid in self.proyek.links:
            self.item_link[lid].set_nama(self.proyek.links[lid]["label"])

    def node_dipindah(self, nid, x, y):
        if nid in self.proyek.nodes:
            self.proyek.nodes[nid]["x"] = x
            self.proyek.nodes[nid]["y"] = y
            self.posisi_berubah.emit()

    # `_animasi()` dipanggil timer tiap 40 ms: `_fase` dikurangi `LANGKAH_ANIMASI` dan diteruskan ke
    # link yang memiliki aliran; `update()` meminta gambar ulang sehingga titik tampak bergerak.
    # ── animasi titik aliran daya ─────────────────────────────────────────
    def _animasi(self):
        self._fase -= LANGKAH_ANIMASI
        for it in self.item_link.values():
            if it.alir:
                it.fase = self._fase
                it.update()

    # `hapus_hasil()` menghapus semua hasil: menghentikan animasi, mengosongkan hasil di tiap node
    # dan link, lalu menata ulang label.
    # ── hasil power flow ──────────────────────────────────────────────────
    def hapus_hasil(self):
        self._hasil = None
        self._timer.stop()
        for it in self.item_node.values():
            it.set_hasil([], P["abu"])
        for it in self.item_link.values():
            it.hapus_hasil()
        self.tata_label()

    # `tampilkan_hasil(hasil)` menerapkan hasil power flow ke diagram. Hasil lama dihapus, hasil
    # baru disimpan. Untuk tiap bus: bila `vm` kosong, tampil "V --" abu-abu. Jika ada: tegangan
    # nominal `vn`, `aman` = di rentang `V_MIN..V_MAKS`; `catatan` kosong bila aman, selain itu
    # "Tegangan rendah" atau "Tegangan tinggi". Baris hasil "0,933 pu · 18,66 kV" diberi warna
    # `warna_tegangan`; batang bus menjadi merah bila tidak aman.
    def tampilkan_hasil(self, hasil):
        self.hapus_hasil()
        self._hasil = hasil
        for nid, r in hasil.get("bus", {}).items():
            it = self.item_node.get(nid)
            if it is None:
                continue
            if r["vm"] is None:
                it.set_hasil(["V --"], P["abu"], P["abu"])
                continue
            vn = self.proyek.nodes[nid]["params"]["vn_kv"]
            aman = V_MIN <= r["vm"] <= V_MAKS
            catatan = "" if aman else ("Tegangan rendah" if r["vm"] < V_MIN else "Tegangan tinggi")
            it.set_hasil([f"{angka(r['vm'], 3)} pu · {angka(r['vm'] * vn, 2)} kV"],
                         warna_tegangan(r["vm"]), None if aman else P["merah"], catatan)
        # Saluran: `set_hasil(loading, p_mw)` (mewarnai garis dan memberi label persen). Trafo: dua
        # baris "Loading x %" dan "Rugi x kW" berwarna sesuai loading. Grid: "menyuplai x MW" atau
        # "menerima x MW" berwarna aksen. PV: "keluar x MW" berwarna hijau. Elemen tanpa hasil
        # dilewati.
        for lid, r in hasil.get("line", {}).items():
            it = self.item_link.get(lid)
            if it is not None:
                it.set_hasil(r["loading"], r.get("p_mw"))
        for nid, r in hasil.get("trafo", {}).items():
            it = self.item_node.get(nid)
            if it is None or r["loading"] is None:
                continue
            it.set_hasil([f"Loading {angka(r['loading'], 1)} %",
                          f"Rugi {angka(r['rugi_kw'], 2)} kW"], warna_loading(r["loading"]))
        for nid, r in hasil.get("grid", {}).items():
            it = self.item_node.get(nid)
            if it is not None and r["p_mw"] is not None:
                kata = "menyuplai" if r["p_mw"] >= 0 else "menerima"
                it.set_hasil([f"{kata} {angka(abs(r['p_mw']), 2)} MW"], P["aksen"])
        for nid, r in hasil.get("gen", {}).items():
            it = self.item_node.get(nid)
            if it is not None and r["p_mw"] is not None:
                it.set_hasil([f"keluar {angka(r['p_mw'], 2)} MW"], P["hijau"])
        # Setelah semua terisi, label ditata ulang (ukuran teks berubah). Bila ada saluran dengan
        # arah aliran, timer animasi dinyalakan.
        self.tata_label()
        if any(it.alir for it in self.item_link.values()):
            self._timer.start()

    # `gambar_diagram(latar_putih)` merender seluruh diagram menjadi `QImage` (tanpa kisi, legenda,
    # dan tanda pilihan). `latar_putih=True` memakai tema terang (cocok untuk cetak/laporan).
    # Mengembalikan `None` bila kanvas kosong.
    # ── ekspor gambar ─────────────────────────────────────────────────────
    def gambar_diagram(self, latar_putih=True):
        """Seluruh diagram sebagai QImage (tanpa kisi, legenda, dan tanda pilihan).

        latar_putih=True memakai tema terang (cocok untuk laporan dan cetak); False
        mengikuti tema layar. Mengembalikan None jika kanvas kosong.
        """
        if not self.item_node:
            return None
        # Langkah aman: simpan tema awal dan item terpilih; blokir sinyal scene (panel properti
        # tidak perlu berubah); `_ekspor=True` agar titik port tidak ikut tergambar. Dalam `try`:
        # tata label terbaru, hapus pilihan, ganti ke tema terang bila diminta, lalu melukis. Blok
        # `finally` selalu dijalankan walau terjadi galat: mengembalikan flag ekspor, tema asal,
        # pilihan, dan sinyal scene.
        tema_awal = tema.mode()
        terpilih = self.sc.selectedItems()
        self.sc.blockSignals(True)       # panel properti tidak perlu ikut berubah
        self._ekspor = True              # port sambung tidak ikut tergambar
        try:
            self.tata_label()            # letak label terbaru, tanpa menunggu penundaan
            self.sc.clearSelection()
            if latar_putih and tema_awal != "terang":
                tema.set_mode("terang")
                self.terapkan_tema()
            return self._lukis_diagram((255, 255, 255) if latar_putih else P["kanvas"])
        finally:
            self._ekspor = False
            if tema.mode() != tema_awal:
                tema.set_mode(tema_awal)
                self.terapkan_tema()
            for it in terpilih:
                it.setSelected(True)
            self.sc.blockSignals(False)

    # `_lukis_diagram(latar)`: menghitung persegi pembatas semua node, link, dan labelnya
    # (`united`), ditambah margin `TEPI_EKSPOR`. Skala = 3× tetapi dibatasi agar sisi terpanjang ≤
    # 8000 px. Membuat `QImage` format RGB32, menyamakan DPI dengan layar (agar ukuran huruf
    # sebanding dengan simbol), mengisi latar, lalu `scene.render` menggambar isi scene ke gambar.
    # `p.end()` menutup painter.
    def _lukis_diagram(self, latar):
        kotak = QRectF()
        for it in self.item_node.values():
            kotak = kotak.united(it.kotak_isi())
        for it in self.item_link.values():
            kotak = kotak.united(it.sceneBoundingRect())
            kotak = kotak.united(it.label.sceneBoundingRect())
        kotak = kotak.adjusted(-TEPI_EKSPOR, -TEPI_EKSPOR, TEPI_EKSPOR, TEPI_EKSPOR)

        skala = min(SKALA_EKSPOR, SISI_MAKS_EKSPOR / max(kotak.width(), kotak.height()))
        gambar = QImage(round(kotak.width() * skala), round(kotak.height() * skala),
                        QImage.Format.Format_RGB32)
        # samakan DPI dengan layar supaya ukuran huruf sebanding dengan simbolnya
        gambar.setDotsPerMeterX(round(self.logicalDpiX() / 0.0254))
        gambar.setDotsPerMeterY(round(self.logicalDpiY() / 0.0254))
        gambar.fill(QColor(*latar))
        p = QPainter(gambar)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        self.sc.render(p, QRectF(0, 0, gambar.width(), gambar.height()), kotak)
        p.end()
        return gambar

    # `_node_di(titik_view)`: mengembalikan `NodeItem` pertama di titik layar, atau `None`.
    # ── interaksi ─────────────────────────────────────────────────────────
    def _node_di(self, titik_view):
        for it in self.items(titik_view):
            if isinstance(it, NodeItem):
                return it
        return None

    # `mousePressEvent`: tombol tengah memulai geser kanvas (`_pan`, kursor tangan menggenggam).
    # Tombol kiri: pada mode `tambah:*` di tempat kosong, memanggil `_tambah_node` dengan tipe dari
    # nama mode (`split(":", 1)[1]`); pada mode `hubungkan` mencari port atau komponen di titik dan
    # memanggil `_klik_hubungkan`. Selain itu diteruskan ke perilaku bawaan (pilih/seret).
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.MiddleButton:
            self._pan = e.position().toPoint()
            self.viewport().setCursor(Qt.CursorShape.ClosedHandCursor)
            return
        if e.button() == Qt.MouseButton.LeftButton:
            titik = e.position().toPoint()
            item = self._node_di(titik)
            if self.mode.startswith("tambah:") and item is None:
                self._tambah_node(self.mode.split(":", 1)[1], self.mapToScene(titik))
                return
            if self.mode == "hubungkan":
                node, port = self._port_di(self.mapToScene(titik))
                self._klik_hubungkan(node or item, port)
                return
        super().mousePressEvent(e)

    # `mouseDoubleClickEvent`: pada mode pilih dengan klik kiri ganda di atas node atau link,
    # memancarkan `minta_properti` agar panel properti terbuka.
    def mouseDoubleClickEvent(self, e):
        super().mouseDoubleClickEvent(e)
        if self.mode == "pilih" and e.button() == Qt.MouseButton.LeftButton:
            if any(isinstance(it, (NodeItem, LinkItem))
                   for it in self.items(e.position().toPoint())):
                self.minta_properti.emit()

    # `mouseMoveEvent`: saat sedang geser (`_pan`), selisih gerakan mouse menggeser bilah gulir
    # (walau tak terlihat) dan selesai. Pada mode hubungkan tanpa tombol ditekan, mencari port atau
    # node di bawah kursor untuk menyorot port dan mengubah kursor (tangan bila ada target).
    def mouseMoveEvent(self, e):
        if self._pan is not None:
            sekarang = e.position().toPoint()
            d = sekarang - self._pan
            self._pan = sekarang
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - d.x())
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - d.y())
            return
        super().mouseMoveEvent(e)
        if self.mode == "hubungkan" and not e.buttons():
            node, port = self._port_di(self.mapToScene(e.position().toPoint()))
            if node is None:
                node = self._node_di(e.position().toPoint())
            for it in self.item_node.values():
                it.set_port_hover(port if it is node else None)
            self.viewport().setCursor(Qt.CursorShape.PointingHandCursor if node is not None
                                      else Qt.CursorShape.ArrowCursor)

    # `mouseReleaseEvent`: melepas tombol tengah mengakhiri geser dan memulihkan kursor sesuai mode
    # (tanpa pesan). `leaveEvent`: saat kursor keluar kanvas, sorot port dihapus.
    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.MiddleButton and self._pan is not None:
            self._pan = None
            self.set_mode(self.mode, info=False)
            return
        super().mouseReleaseEvent(e)

    def leaveEvent(self, e):
        for it in self.item_node.values():
            it.set_port_hover(None)
        super().leaveEvent(e)

    # `wheelEvent`: roda mouse memperbesar (×1,15) atau memperkecil (÷1,15) selama skala tetap
    # antara 0,2 dan 4,0; tombol Fit menampilkan skala baru.
    def wheelEvent(self, e):
        faktor = 1.15 if e.angleDelta().y() > 0 else 1 / 1.15
        skala = self.transform().m11() * faktor
        if 0.2 <= skala <= 4.0:
            self.scale(faktor, faktor)
        self._segarkan_zoom()

    # `keyPressEvent`: pintasan di kanvas. Delete/Backspace menghapus yang terpilih; Esc kembali ke
    # mode pilih; + atau = memperbesar; − memperkecil; 0 fit; selain itu perilaku bawaan.
    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.hapus_terpilih()
        elif e.key() == Qt.Key.Key_Escape:
            self.set_mode("pilih")
        elif e.key() in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            self.zoom_langkah(1.2)
        elif e.key() == Qt.Key.Key_Minus:
            self.zoom_langkah(1 / 1.2)
        elif e.key() == Qt.Key.Key_0:
            self.fit()
        else:
            super().keyPressEvent(e)

    # `_tambah_node(tipe, pos)`: posisi klik dibulatkan ke kisi 20 px, node dibuat di model
    # (`tambah_node`), digambar, dipilih sebagai satu-satunya pilihan, overlay diperbarui (kartu
    # kosong hilang), dan sinyal `berubah` dipancarkan.
    def _tambah_node(self, tipe, pos):
        x = round(pos.x() / KISI) * KISI
        y = round(pos.y() / KISI) * KISI
        nid = self.proyek.tambah_node(tipe, x, y)
        item = self._gambar_node(nid)
        self.sc.clearSelection()
        item.setSelected(True)
        self._atur_overlay()
        self.berubah.emit()

    # `_klik_hubungkan(item, port)`: logika dua klik. Klik di ruang kosong membatalkan asal. Klik
    # pertama menyimpan komponen dan port asal dan menyorotnya, lalu meminta komponen tujuan.
    def _klik_hubungkan(self, item, port=None):
        if item is None:
            self._asal = None
            self._asal_port = None
            self._info("Klik sebuah komponen untuk memulai sambungan.")
            return
        if self._asal is None:
            self._asal = item.node_id
            self._asal_port = port
            self.sc.clearSelection()
            item.setSelected(True)
            self._info("Sekarang klik komponen tujuan" +
                       (" atau port tujuannya." if port else "."), True)
            return
        # Klik kedua: mencoba `proyek.tambah_link` dengan port asal dan tujuan. Jika model menolak
        # (`ValueError`), pesan galat ditampilkan; jika berhasil (`else`), garis digambar, semua
        # link disegarkan, pesan "Tersambung." dan sinyal `berubah`. Blok `finally` mereset asal
        # baik sukses maupun gagal.
        try:
            lid = self.proyek.tambah_link(self._asal, item.node_id,
                                          port_dari=self._asal_port, port_ke=port)
        except ValueError as galat:
            self._info(str(galat), True)
        else:
            self._gambar_link(lid)
            self.segarkan_semua_link()
            self.sc.clearSelection()
            self._info("Tersambung.", True)
            self.berubah.emit()
        finally:
            self._asal = None
            self._asal_port = None

    # `hapus_terpilih()`: menghapus tiap item terpilih dari model (node ikut menghapus link-nya
    # lewat `Proyek.hapus_node`), lalu menggambar ulang dari model dan memancarkan `berubah`.
    def hapus_terpilih(self):
        terpilih = self.sc.selectedItems()
        if not terpilih:
            return
        for it in terpilih:
            if isinstance(it, NodeItem):
                self.proyek.hapus_node(it.node_id)
            elif isinstance(it, LinkItem):
                self.proyek.hapus_link(it.link_id)
        self.muat_dari_model()
        self.berubah.emit()

    # `fit()`: menyesuaikan zoom agar seluruh isi scene terlihat (`fitInView` dengan margin 60 px
    # dan rasio tetap), lalu memperbarui tombol zoom dan overlay. Tidak berbuat apa-apa bila scene
    # kosong.
    def fit(self):
        rect = self.sc.itemsBoundingRect()
        if rect.isNull():
            return
        self.fitInView(rect.adjusted(-60, -60, 60, 60), Qt.AspectRatioMode.KeepAspectRatio)
        self._segarkan_zoom()
        self._atur_overlay()

    # `_seleksi_berubah()`: slot sinyal `selectionChanged` scene. Bila tepat satu item terpilih dan
    # berupa `NodeItem` memancarkan `node_dipilih(id)`; jika `LinkItem` memancarkan
    # `link_dipilih(id)`; selain itu `tidak_ada_pilihan`. Sinyal ini diterima `window.py` untuk
    # memperbarui panel properti.
    def _seleksi_berubah(self):
        terpilih = self.sc.selectedItems()
        if len(terpilih) == 1 and isinstance(terpilih[0], NodeItem):
            self.node_dipilih.emit(terpilih[0].node_id)
        elif len(terpilih) == 1 and isinstance(terpilih[0], LinkItem):
            self.link_dipilih.emit(terpilih[0].link_id)
        else:
            self.tidak_ada_pilihan.emit()
