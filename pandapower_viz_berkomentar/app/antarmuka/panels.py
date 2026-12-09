"""Panel samping: analisis hasil power flow dan properti komponen dalam satu jendela.

Jendelanya ada di sisi kanan lembar visualisasi dan bisa dibuka / ditutup. Isinya dibagi
ke beberapa tab; hanya yang terpenting tampil, rinciannya bisa dibuka.
"""
# Docstring: panel samping, yaitu analisis hasil power flow dan properti komponen dalam satu
# jendela. Ada di sisi kanan lembar visualisasi, bisa dibuka/ditutup, dan isinya dibagi ke beberapa
# tab: hanya yang terpenting tampil, rinciannya bisa dibuka.
#
# Impor `Decimal`, `escape`, `math`; kelas Qt untuk animasi (`QEasingCurve`, `QVariantAnimation`),
# geometri, validator teks (`QRegularExpression`, `QRegularExpressionValidator`), kelas gambar, dan
# banyak widget (`QFormLayout`, `QScrollArea`, `QSplitter`, `QTableWidget`, `QTabWidget`, dll.).
from decimal import Decimal
from html import escape
import math

from PySide6.QtCore import (QEasingCurve, QPointF, QRectF, QRegularExpression, Qt, QTimer,
                            QVariantAnimation, Signal)
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen,
                           QRegularExpressionValidator)
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QFormLayout, QMessageBox,
                               QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QPushButton, QScrollArea,
                               QSizePolicy, QSplitter, QTableWidget, QTableWidgetItem, QTabWidget,
                               QToolButton, QVBoxLayout, QWidget)

# Impor proyek: `tema`, `analisis` (untuk teks dan kartu), `NAMA_TIPE` dan `SPEC` dari model, fungsi
# tema (`P`, `angka`, `angka_param`, `hex_warna`, `rgba`, `warna_loading`), `ikon`, `DialogSalin`,
# dan `TombolIkon`. `JUDUL_KARTU` adalah alias dari `analisis.JUDUL_KARTU`.
from .. import tema
from ..inti import analisis
from ..inti.model import NAMA_TIPE, SPEC
from ..tema import (P, angka, angka_param, hex_warna, rgba, warna_loading)
from . import ikon
from .dialog import DialogSalin
from .komponen import TombolIkon

JUDUL_KARTU = analisis.JUDUL_KARTU


# `_kosongkan_layout(layout)`: mengosongkan layout secara rekursif. Selama masih ada item, ambil
# item pertama (`takeAt(0)`). Jika itu widget: lepas dari induk (`setParent(None)`) dan jadwalkan
# penghapusan (`deleteLater`); jika itu layout bersarang, kosongkan secara rekursif. Dipakai sebelum
# membangun ulang isi panel.
def _kosongkan_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        w = item.widget()
        if w is not None:
            w.setParent(None)
            w.deleteLater()
        elif item.layout() is not None:
            _kosongkan_layout(item.layout())


# `_label_teks(teks, warna, kecil)`: pembuat `QLabel` yang membungkus baris (`setWordWrap`), bergaya
# "kecil" (redup) bila diminta, dan berwarna khusus bila `warna` diberikan lewat stylesheet inline.
def _label_teks(teks, warna=None, kecil=False):
    lb = QLabel(teks)
    lb.setWordWrap(True)
    if kecil:
        lb.setObjectName("kecil")
    if warna:
        lb.setStyleSheet(f"color:{warna};")
    return lb


# `_seksi(teks)`: label judul seksi huruf kapital (`upper()`), objectName `seksi`.
def _seksi(teks):
    lb = QLabel(teks.upper())
    lb.setObjectName("seksi")
    return lb


# `_huruf(tebal, ukuran)` membuat `QFont`; `_c(rgb, alfa)` membuat `QColor` dengan transparansi.
# Dipakai semua kode penggambaran widget grafik.
def _huruf(tebal=False, ukuran=9):
    f = QFont()
    f.setPointSize(ukuran)
    f.setBold(tebal)
    return f


def _c(rgb, alfa=255):
    c = QColor(*rgb)
    c.setAlpha(alfa)
    return c


# `TIPE_IKON` memetakan tipe komponen ke nama ikon (`gen` memakai ikon "pv", `sambung` memakai
# "line"). `BADGE` memetakan level temuan ke teks lencana: Bahaya, Perlu perhatian, Info, Aman.
TIPE_IKON = {"bus": "bus", "grid": "grid", "load": "beban", "gen": "pv",
             "trafo": "trafo", "line": "line", "sambung": "line"}
BADGE = {"bahaya": "Bahaya", "peringatan": "Perlu perhatian", "info": "Info", "ok": "Aman"}


# `_siapkan_animasi(w)`: menambahkan animasi nilai 0 sampai 1 pada widget. `w._t` = progres animasi
# (awal 1,0 = selesai). `QVariantAnimation` berdurasi 700 ms dengan kurva `OutCubic` (cepat di awal,
# melambat di akhir); tiap nilai baru memanggil `_isi_t`. `lambda v, w=w` menangkap widget saat itu.
def _siapkan_animasi(w):
    """Beri widget nilai w._t yang bergerak 0 -> 1 setiap kali data baru masuk."""
    w._t = 1.0
    w._anim = QVariantAnimation(w)
    w._anim.setDuration(700)
    w._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
    w._anim.valueChanged.connect(lambda v, w=w: _isi_t(w, v))


# `_isi_t(w, v)` menyimpan progres dan meminta gambar ulang. `_mulai_animasi(w, animasi)`
# menghentikan animasi sebelumnya; bila `animasi` benar, dijalankan dari 0 ke 1; bila tidak,
# langsung `_t = 1.0` (tanpa animasi). Widget grafik mengalikan ukuran gambarnya dengan `_t` agar
# batang tumbuh saat data baru masuk.
def _isi_t(w, v):
    w._t = float(v)
    w.update()


def _mulai_animasi(w, animasi):
    w._anim.stop()
    if animasi:
        w._anim.setStartValue(0.0)
        w._anim.setEndValue(1.0)
        w._anim.start()
    else:
        w._t = 1.0
        w.update()


# `Kartu(QFrame)`: kotak kecil berisi judul dan satu angka besar (objectName `kartu`, dipakai gaya
# QSS). Berisi dua label: `cap` (judul, redup) dan `val` (angka, font mono). `set(nilai, warna,
# judul)` memperbarui teks; warna angka dari argumen atau warna teks, dengan gaya inline 18 px
# tebal.
# ══ kartu angka ═══════════════════════════════════════════════════════════
class Kartu(QFrame):
    """Kotak kecil berisi judul dan satu angka besar."""

    def __init__(self, judul, nilai="-", warna=None):
        super().__init__()
        self.setObjectName("kartu")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(2)
        self.cap = QLabel(judul)
        self.cap.setObjectName("kecil")
        self.val = QLabel()
        self.val.setObjectName("angka")
        lay.addWidget(self.cap)
        lay.addWidget(self.val)
        self.set(nilai, warna)

    def set(self, nilai, warna=None, judul=None):
        if judul is not None:
            self.cap.setText(judul)
        self.val.setText(nilai)
        w = hex_warna(warna) if warna else hex_warna(P["teks"])
        self.val.setStyleSheet(f"font-size:18px; font-weight:600; color:{w};")


# Komentar pembuka dan docstring `GrafikProfilTegangan`: grafik profil tegangan seluruh bus, alat
# evaluasi visual cepat yang memperlihatkan kurva tegangan terhadap batas aman SPLN (0,95 sampai
# 1,05 pu), garis nominal 1,00 pu, batas kritis (0,90 dan 1,10), indikator warna per bus, label
# angka, dan tooltip HUD interaktif.
# ══ grafik kecil (digambar sendiri agar ikut tema) ════════════════════════
# ══ grafik profil tegangan bus (evaluasi stabilitas jaringan) ═════════════
class GrafikProfilTegangan(QWidget):
    """Grafik Profil Tegangan Seluruh Bus (Bus Voltage Profile Chart).

    Alat evaluasi visual cepat untuk memeriksa kesehatan dan stabilitas jaringan listrik.
    Menampilkan profil kurva tegangan bus terhadap batas aman SPLN (0,95 - 1,05 pu),
    garis nominal (1,00 pu), batas kritis (0,90 & 1,10 pu), dengan indikator warna per-bus,
    label angka nilai tegangan, dan tooltip HUD interaktif.
    """
    # Konstanta kelas: `LO_BASE`, `HI_BASE` (rentang sumbu Y dasar 0,88 sampai 1,12), `TINGGI` 240
    # px, serta `KIRI`, `KANAN`, `LEBAR_BUS` (ruang label Y, tepi kanan, lebar minimum per bus).
    LO_BASE, HI_BASE = 0.88, 1.12
    TINGGI = 240
    KIRI, KANAN, LEBAR_BUS = 40, 10, 54    # ruang label Y, tepi kanan, lebar minimum per bus

    # Konstruktor: `data` (daftar kamus bus), tinggi tetap, lebar minimum 300, melebar horizontal,
    # `setMouseTracking(True)` agar `mouseMoveEvent` dipanggil walau tombol tidak ditekan, indeks
    # bus yang di-hover, daftar koordinat titik, dan animasi disiapkan.
    def __init__(self):
        super().__init__()
        self.data = []      # list of dict: {id, label, vm, vn_kv, v_kv, va, status, warna}
        self.setFixedHeight(self.TINGGI)
        self.setMinimumWidth(300)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setMouseTracking(True)
        self._hover_idx = None
        self._titik_koordinat = []
        _siapkan_animasi(self)

    # `set_data(data_bus, animasi)` menerima daftar bus dalam dua format. Bila elemen berupa kamus:
    # nilai `vm` (default 1,0), label, `vn_kv` (default 20), `v_kv` (default `vm * vn_kv`), `va`,
    # status teks, dan warna ditentukan dari `tema.status_tegangan` kecuali diberikan.
    def set_data(self, data_bus, animasi=True):
        """data_bus: list of dict atau tuple: (label, vm, [vn_kv, v_kv, va, status, warna])"""
        bersih = []
        for item in data_bus:
            if isinstance(item, dict):
                vm = float(item["vm"]) if item.get("vm") is not None else 1.0
                label = item.get("label", str(item.get("id", "")))
                vn_kv = float(item.get("vn_kv", 20.0))
                v_kv = float(item.get("v_kv", vm * vn_kv))
                va = float(item.get("va", 0.0))
                status = item.get("status", tema.status_tegangan(vm)[0])
                k_warna = tema.status_tegangan(vm)[1]
                warna = item.get("warna", P[k_warna])
                # Kamus bersih disusun (id, label, vm, vn_kv, v_kv, va, status, warna) dan, bila
                # ada, kunci `induk` (bus sebelumnya dalam jalur daya) disalin. Kunci `induk`
                # menentukan garis profil menghubungkan bus yang mana.
                bersih.append({
                    "id": item.get("id", label),
                    "label": label,
                    "vm": vm,
                    "vn_kv": vn_kv,
                    "v_kv": v_kv,
                    "va": va,
                    "status": status,
                    "warna": warna,
                })
                if "induk" in item:
                    bersih[-1]["induk"] = item["induk"]
            # Bila elemen berupa tuple/list `(label, vm, [vn_kv, v_kv, va])`: nilai opsional dibaca
            # dengan pemeriksaan panjang dan `None`, status dan warna dihitung dari tegangan, lalu
            # kamus bersih disusun dengan format sama.
            elif isinstance(item, (tuple, list)):
                label = str(item[0])
                vm = float(item[1]) if item[1] is not None else 1.0
                vn_kv = float(item[2]) if len(item) > 2 and item[2] is not None else 20.0
                v_kv = float(item[3]) if len(item) > 3 and item[3] is not None else vm * vn_kv
                va = float(item[4]) if len(item) > 4 and item[4] is not None else 0.0
                status, k_warna = tema.status_tegangan(vm)
                warna = P[k_warna]
                bersih.append({
                    "id": label,
                    "label": label,
                    "vm": vm,
                    "vn_kv": vn_kv,
                    "v_kv": v_kv,
                    "va": va,
                    "status": status,
                    "warna": warna,
                })
        # Menyimpan `data`, mereset hover dan koordinat, mengatur lebar minimum sesuai jumlah bus
        # (agar grafik bisa digulir bila banyak bus), dan memulai animasi.
        self.data = bersih
        self._hover_idx = None
        self._titik_koordinat = []
        self.setMinimumWidth(max(300, self.KIRI + self.KANAN + len(bersih) * self.LEBAR_BUS))
        _mulai_animasi(self, animasi)

    # `mouseMoveEvent`: mencari bus terdekat dari kursor. `pos` diambil dari `e.position()` (Qt 6)
    # atau `e.pos()`. Bila belum ada data, perilaku bawaan. Untuk tiap titik koordinat dihitung
    # jarak (`math.hypot`); yang terdekat dalam radius 36 px menjadi `_hover_idx`; gambar ulang
    # hanya bila berubah.
    def mouseMoveEvent(self, e):
        pos = e.position() if hasattr(e, "position") else e.pos()
        if not self.data or not self._titik_koordinat:
            return super().mouseMoveEvent(e)
        terdekat = None
        jarak_min = 36.0
        for i, (pt_x, pt_y) in enumerate(self._titik_koordinat):
            d = math.hypot(pos.x() - pt_x, pos.y() - pt_y)
            if d < jarak_min:
                jarak_min = d
                terdekat = i
        if terdekat != self._hover_idx:
            self._hover_idx = terdekat
            self.update()
        super().mouseMoveEvent(e)

    # `leaveEvent`: bila kursor keluar dan ada hover, dihapus dan digambar ulang.
    def leaveEvent(self, e):
        if self._hover_idx is not None:
            self._hover_idx = None
            self.update()
        super().leaveEvent(e)

    # `paintEvent` (menggambar seluruh grafik). Antialiasing untuk bentuk dan teks. `w, h` = ukuran
    # widget; digambar kartu latar persegi membulat bergaris tipis dengan warna `kartu`.
    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        w, h = self.width(), self.height()
        r_total = QRectF(0, 0, w, h)

        # Latar belakang kontainer kartu grafis CAD
        p.setPen(QPen(_c(P["garis"]), 1))
        p.setBrush(QBrush(_c(P["kartu"])))
        p.drawRoundedRect(r_total.adjusted(0.5, 0.5, -0.5, -0.5), 2, 2)

        # Legenda di kiri atas: tiga item "● Aman" (hijau), "● Di luar batas" (merah), "-- Batas
        # SPLN" (oranye). Lebar tiap teks diukur dengan `QFontMetrics.horizontalAdvance` supaya item
        # berikutnya digeser sesuai (`leg_x += lt + 14`).
        # Legenda
        f_leg = _huruf(False, 8)
        p.setFont(f_leg)
        fm = QFontMetrics(f_leg)
        leg_x = 10
        for teks, kunci in (("● Aman", "hijau"), ("● Di luar batas", "merah"),
                            ("-- Batas SPLN", "oranye")):
            lt = fm.horizontalAdvance(teks)
            p.setPen(_c(P[kunci]))
            p.drawText(QRectF(leg_x, 6, lt + 2, 18), Qt.AlignmentFlag.AlignVCenter, teks)
            leg_x += lt + 14

        # Menentukan area plot: margin kiri/kanan dari konstanta, 42 px atas, 48 px bawah; `pw`,
        # `ph` = lebar dan tinggi plot (minimal 10). Bila tak ada data, ditulis "Belum ada data
        # tegangan." di tengah dan fungsi berhenti.
        # Daerah bidang plot
        kiri, kanan, atas, bawah = self.KIRI, self.KANAN, 42, 48
        pw = max(10, w - kiri - kanan)
        ph = max(10, h - atas - bawah)

        # Jika data kosong
        if not self.data:
            p.setFont(_huruf(False, 10))
            p.setPen(_c(P["redup"]))
            p.drawText(QRectF(kiri, atas, pw, ph), Qt.AlignmentFlag.AlignCenter,
                       "Belum ada data tegangan.")
            return

        # Skala Y: rentang dasar 0,88..1,12 diperluas bila ada bus di luar rentang (±0,03 dari nilai
        # ekstrem). Fungsi dalam `y_px(v)` mengubah tegangan menjadi koordinat piksel (nilai dijepit
        # ke rentang lalu diskalakan linear; y piksel bertambah ke bawah sehingga dikurangkan dari
        # dasar plot).
        # Skala Y
        v_lo, v_hi = self.LO_BASE, self.HI_BASE
        semua_vm = [d["vm"] for d in self.data if d.get("vm") is not None]
        if semua_vm:
            v_lo = min(v_lo, min(semua_vm) - 0.03)
            v_hi = max(v_hi, max(semua_vm) + 0.03)

        def y_px(v):
            clamped = min(max(v, v_lo), v_hi)
            return atas + ph - (clamped - v_lo) / (v_hi - v_lo) * ph

        # Zona aman: persegi dari y(1,05) sampai y(0,95) sepanjang plot diisi hijau transparan (alfa
        # 24).
        # Zona Aman SPLN (0.95 s.d. 1.05 pu) diarsir hijau tipis
        y_top_safe = y_px(tema.V_MAKS)
        y_bot_safe = y_px(tema.V_MIN)
        p.fillRect(QRectF(kiri, y_top_safe, pw, y_bot_safe - y_top_safe), _c(P["hijau"], 24))

        # Garis kisi horizontal dan label Y: daftar `ticks` berisi nilai, label, warna, dan gaya
        # garis: 1,10 dan 0,90 merah dash-dot, 1,05 dan 0,95 oranye putus-putus, 1,00 redup
        # bertitik. Tiap garis digambar dengan transparansi 120; label di kiri, berwarna khusus bagi
        # batas aman dan redup untuk lainnya.
        # Garis horizontal grid & label Y
        f_axis = _huruf(False, 8)
        p.setFont(f_axis)

        ticks = [
            (1.10, "1,10", P["merah"], Qt.PenStyle.DashDotLine),
            (tema.V_MAKS, "1,05", P["oranye"], Qt.PenStyle.DashLine),
            (1.00, "1,00", P["redup"], Qt.PenStyle.DotLine),
            (tema.V_MIN, "0,95", P["oranye"], Qt.PenStyle.DashLine),
            (0.90, "0,90", P["merah"], Qt.PenStyle.DashDotLine),
        ]
        for v_val, label_y, warna_kunci, gaya_garis in ticks:
            yp = y_px(v_val)
            p.setPen(QPen(_c(warna_kunci, 120), 1, gaya_garis))
            p.drawLine(int(kiri), int(yp), int(kiri + pw), int(yp))

            # Label Y di sebelah kiri
            p.setPen(_c(warna_kunci if v_val in (tema.V_MIN, tema.V_MAKS) else P["redup"]))
            p.drawText(QRectF(4, yp - 7, kiri - 8, 14),
                       Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, label_y)

        # Stasiun sumbu X: lebar tiap bus `dx = pw / n_bus`; koordinat titik tiap bus di tengah
        # kolomnya. Nilai y dihitung dari `1.0 + (vm - 1.0) * _t`: bus bergerak dari garis nominal
        # 1,00 menuju tegangan sebenarnya seiring animasi `_t` (0 ke 1). Koordinat disimpan untuk
        # hover.
        # Stasiun sumbu X untuk tiap bus
        n_bus = len(self.data)
        dx = pw / n_bus
        coords = [(kiri + (i + 0.5) * dx, y_px(1.0 + (d["vm"] - 1.0) * self._t))
                  for i, d in enumerate(self.data)]
        self._titik_koordinat = coords

        # Garis profil: hanya menghubungkan bus yang benar-benar tersambung (penting bila jaringan
        # bercabang). `posisi` memetakan id ke indeks; untuk tiap bus `asal` adalah indeks induknya
        # (atau bus sebelumnya bila tak ada kunci `induk`). Bila `asal` bukan ujung jalur terakhir,
        # jalur dipindah (`moveTo`) ke asal; lalu `lineTo` ke bus ini. Digambar dengan pena aksen
        # 1,8 px.
        # Garis profil kurva tegangan
        if len(coords) > 1:
            # garis hanya menghubungkan bus yang tersambung (penting bila jaringan bercabang)
            jalur_kurva = QPainterPath()
            posisi = {d["id"]: i for i, d in enumerate(self.data)}
            ujung = None
            for i, d in enumerate(self.data):
                asal = posisi.get(d["induk"]) if "induk" in d else (i - 1 if i else None)
                if asal is None:
                    continue
                if asal != ujung:
                    jalur_kurva.moveTo(*coords[asal])
                jalur_kurva.lineTo(*coords[i])
                ujung = i

            p.setPen(QPen(_c(P["aksen"]), 1.8, Qt.PenStyle.SolidLine,
                          Qt.PenCapStyle.FlatCap, Qt.PenJoinStyle.MiterJoin))
            p.drawPath(jalur_kurva)

        # Menyiapkan tiga font (nama bus tebal 9, subjudul 8, nilai tebal 8) untuk bagian berikutnya
        # yang menggambar penanda tiap bus.
        # Gambar stasiun bus, titik penanda, dan pill nilai
        f_bus = _huruf(True, 9)
        f_sub = _huruf(False, 8)
        f_val = _huruf(True, 8)

        for i, d in enumerate(self.data):
            # Perulangan menggambar tiap bus: `cx, cy` = koordinat titik, `vm` tegangan, `c_warna`
            # warna status bus (hijau/merah).
            cx, cy = coords[i]
            vm = d["vm"]
            c_warna = _c(d["warna"])

            # Garis vertikal tipis titik-titik dari sumbu X ke titik data, lalu penanda bus:
            # lingkaran jari-jari 6 berisi warna status dengan tepi warna kartu (membuatnya tampak
            # "terpisah" dari garis di belakangnya).
            # Garis vertikal tipis dari sumbu X ke titik
            p.setPen(QPen(_c(P["garis"]), 1, Qt.PenStyle.DotLine))
            p.drawLine(int(cx), int(atas + ph), int(cx), int(cy))

            # Titik penanda bus
            p.setPen(QPen(_c(P["kartu"]), 2))
            p.setBrush(QBrush(c_warna))
            p.drawEllipse(QPointF(cx, cy), 6, 6)

            # Pil nilai tegangan di atas titik: teks `angka(vm, 3)`, lebar pil = lebar teks + 10.
            # Bila ruang di atas tidak cukup (dekat tepi atas plot), pil ditaruh di bawah titik
            # (`ry`). Pil digambar persegi membulat berbingkai warna status dengan teks berwarna
            # sama.
            # Nilai tegangan di atas titik (pill kecil)
            teks_val = angka(vm, 3)
            fm_val = QFontMetrics(f_val)
            tw = fm_val.horizontalAdvance(teks_val) + 10
            rx = cx - tw / 2
            ry = cy - 22 if cy - 22 > atas - 6 else cy + 10
            r_pill = QRectF(rx, ry, tw, 15)

            p.setPen(QPen(c_warna, 1))
            p.setBrush(QBrush(_c(P["input"])))
            p.drawRoundedRect(r_pill, 2, 2)
            p.setFont(f_val)
            p.setPen(c_warna)
            p.drawText(r_pill, Qt.AlignmentFlag.AlignCenter, teks_val)

            # Label nama bus di bawah sumbu X (tebal). `elidedText(..., ElideRight, lebar)` memotong
            # teks terlalu panjang dengan "…" agar muat di lebar kolom.
            # Label bus di bawah sumbu X
            p.setFont(f_bus)
            p.setPen(_c(P["teks"]))
            nama = QFontMetrics(f_bus).elidedText(d["label"], Qt.TextElideMode.ElideRight,
                                                  int(dx) - 2)
            p.drawText(QRectF(cx - dx / 2, atas + ph + 6, dx, 14),
                       Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, nama)

            # Sub-label tegangan nominal (mis. "20 kV") di bawah nama bus dengan huruf lebih kecil
            # dan warna redup.
            # Sub-label tegangan nominal (kV)
            p.setFont(f_sub)
            p.setPen(_c(P["redup"]))
            p.drawText(QRectF(cx - dx / 2, atas + ph + 22, dx, 14),
                       Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                       angka_param(d["vn_kv"], "kV"))

        # Tooltip HUD saat hover: bila ada bus yang disorot, digambar garis bantu vertikal
        # putus-putus (komentar menyebutnya "crosshair gaya AutoCAD") dan lingkaran sorot jari-jari
        # 10 di titik itu.
        # Tooltip HUD Interaktif saat disorot kursor
        if self._hover_idx is not None and 0 <= self._hover_idx < len(self.data):
            d = self.data[self._hover_idx]
            hx, hy = coords[self._hover_idx]

            # Crosshair vertikal AutoCAD
            p.setPen(QPen(_c(P["aksen"], 180), 1, Qt.PenStyle.DashLine))
            p.drawLine(int(hx), int(atas), int(hx), int(atas + ph))

            # Lingkaran sorot
            p.setPen(QPen(_c(P["pilih"]), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(hx, hy), 10, 10)

            # Kotak HUD ukuran 190×84. Posisi x: di kanan titik, tetapi bila melewati tepi kanan
            # widget dipindah ke kiri. Posisi y dijepit agar tetap di dalam area plot. Digambar
            # persegi membulat berbingkai aksen dengan latar panel 96 % opak.
            # Kotak HUD Tooltip
            kotak_w, kotak_h = 190, 84
            kx = hx + 14
            if kx + kotak_w > w - 10:
                kx = max(4, hx - kotak_w - 14)
            ky = min(max(hy - kotak_h / 2, atas + 4), atas + ph - kotak_h - 4)

            r_hud = QRectF(kx, ky, kotak_w, kotak_h)
            p.setPen(QPen(_c(P["aksen"]), 1.2))
            p.setBrush(QBrush(_c(P["panel"], 245)))
            p.drawRoundedRect(r_hud, 2, 2)

            # Isi HUD: judul "● nama bus" (aksen, tebal) dan empat baris: tegangan 4 desimal dan kV,
            # nominal serta sudut, deviasi persen dari 1,0 (`:+.2f` selalu menampilkan tanda), dan
            # status. Baris "Status" digambar tebal dengan warna status, baris lain biasa. Tiap
            # baris berjarak 13 px.
            p.setFont(_huruf(True, 9))
            p.setPen(_c(P["aksen"]))
            p.drawText(QRectF(kx + 10, ky + 6, kotak_w - 20, 16),
                       Qt.AlignmentFlag.AlignLeft, f"● {d['label']}")

            p.setFont(_huruf(False, 8))
            p.setPen(_c(P["teks"]))
            lines = [
                f"Tegangan : {d['vm']:.4f} pu (≈ {d['v_kv']:.2f} kV)",
                f"Nominal  : {angka_param(d['vn_kv'], 'kV')}  ·  Sudut: {d['va']:.1f}°",
                f"Deviasi  : {(d['vm'] - 1.0) * 100:+.2f}%",
                f"Status   : {d['status']}",
            ]
            for j, t in enumerate(lines):
                if "Status" in t:
                    p.setFont(_huruf(True, 8))
                    p.setPen(_c(d["warna"]))
                else:
                    p.setFont(_huruf(False, 8))
                    p.setPen(_c(P["teks"]))
                p.drawText(QRectF(kx + 10, ky + 24 + j * 13, kotak_w - 20, 14),
                           Qt.AlignmentFlag.AlignLeft, t)


# `DaftarLoading`: bar horizontal seberapa penuh tiap saluran/trafo; garis tegak menandai batas
# waspada. Tinggi tiap baris 38 px. `set_data(data)` menerima daftar `(nama, loading)`, mengatur
# tinggi widget sesuai jumlah baris, dan memulai animasi.
class DaftarLoading(QWidget):
    """Bar horizontal: seberapa penuh tiap saluran / trafo. Garis = batas waspada."""
    TINGGI = 28

    def __init__(self):
        super().__init__()
        self.data = []
        _siapkan_animasi(self)

    def set_data(self, data, animasi=True):
        self.data = list(data)
        self.setFixedHeight(max(1, len(self.data)) * self.TINGGI + 2)
        _mulai_animasi(self, animasi)

    # `paintEvent`: font 9 pt tebal. Area bar dari `kiri=74` px (ruang nama) sampai `lebar - 52`
    # (ruang angka persen); `lebar` = panjang bar penuh.
    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        f = self.font()
        f.setPointSize(9)
        f.setBold(True)
        p.setFont(f)
        kiri, kanan = 74, 52
        x0, x1 = kiri, self.width() - kanan
        lebar = max(1, x1 - x0)
        # Tiap baris: nama (dipotong dengan elipsis bila panjang), latar bar abu (persegi membulat
        # 10 px), isi bar sepanjang `loading` persen (dijepit 0 sampai 100, dikali `_t` untuk
        # animasi) berwarna `warna_loading`, garis batas waspada di posisi 80 %, dan angka persen di
        # kanan (juga dikali `_t` sehingga angka ikut "naik" saat animasi).
        for i, (nama, loading) in enumerate(self.data):
            y = i * self.TINGGI
            warna = warna_loading(loading)
            p.setPen(_c(P["teks"]))
            fm = QFontMetrics(f)
            p.drawText(QRectF(0, y, kiri - 6, self.TINGGI), Qt.AlignmentFlag.AlignVCenter,
                       fm.elidedText(nama, Qt.TextElideMode.ElideRight, kiri - 8))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(_c(P["garis"])))
            p.drawRoundedRect(QRectF(x0, y + 9, lebar, 10), 1.5, 1.5)
            isi = min(max(loading, 0.0), 100.0) / 100.0 * lebar * self._t
            p.setBrush(QBrush(_c(warna)))
            p.drawRoundedRect(QRectF(x0, y + 9, isi, 10), 1.5, 1.5)
            xb = x0 + tema.LOADING_WASPADA / 100.0 * lebar
            p.setPen(QPen(_c(P["teks"], 200), 1.5))
            p.drawLine(int(xb), y + 5, int(xb), y + 23)
            p.setPen(_c(warna))
            p.drawText(QRectF(x1 + 8, y, kanan - 8, self.TINGGI),
                       Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                       angka(loading * self._t, 0, "%"))


# `BarAliran`: satu bar porsi pembangkitan, bagian Grid (aksen) dan PV (hijau). `set_data(grid_mw,
# pv_mw)` menyimpan nilai non-negatif (`or 0.0` untuk `None`). `paintEvent`: jalur persegi membulat
# dipakai sebagai clip (isi tidak keluar dari sudut bulat), latar abu, lalu bila total > 0, lebar
# terisi `w * _t` dibagi proporsional: bagian Grid lalu bagian PV.
class BarAliran(QWidget):
    """Satu bar: porsi pembangkitan dari Grid (amber) dan PV (hijau)."""

    def __init__(self):
        super().__init__()
        self.grid = 0.0
        self.pv = 0.0
        self.setFixedHeight(22)
        _siapkan_animasi(self)

    def set_data(self, grid_mw, pv_mw, animasi=True):
        self.grid = max(grid_mw or 0.0, 0.0)
        self.pv = max(pv_mw or 0.0, 0.0)
        _mulai_animasi(self, animasi)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width()
        jalur = QPainterPath()
        jalur.addRoundedRect(QRectF(0, 4, w, 14), 2, 2)
        p.setClipPath(jalur)
        p.fillRect(QRectF(0, 4, w, 14), _c(P["garis"]))
        total = self.grid + self.pv
        if total > 1e-9:
            wk = w * self._t
            wg = wk * self.grid / total
            p.fillRect(QRectF(0, 4, wg, 14), _c(P["aksen"]))
            p.fillRect(QRectF(wg, 4, wk - wg, 14), _c(P["hijau"]))


# `KolomAngka(QLineEdit)`: kolom isian angka. Docstring: tampak sama dengan kolom Nama; menerima
# koma atau titik sebagai pemisah desimal; nilai diterapkan saat Enter atau saat kehilangan fokus;
# isian tidak valid dikembalikan ke nilai terakhir; angka ditampilkan apa adanya (0,25 tetap 0,25);
# panah atas/bawah menaik-turunkan nilai dengan `Decimal` agar tanpa galat float. Sinyal
# `nilai_berubah(float)`.
# ══ panel properti ════════════════════════════════════════════════════════
class KolomAngka(QLineEdit):
    """Kolom isian angka berbasis QLineEdit (teks selalu tampil, tampak sama dengan kolom Nama).

    Menerima koma atau titik sebagai pemisah desimal. Nilai diterapkan saat Enter atau saat
    kolom kehilangan fokus; isian yang tidak valid dikembalikan ke nilai terakhir.
    Angka ditampilkan apa adanya (tanpa pembulatan): 0,25 tetap 0,25.
    Panah atas/bawah menaik-turunkan nilai (dihitung dengan Decimal agar tanpa galat float).
    """
    nilai_berubah = Signal(float)

    # Konstruktor: menyimpan `langkah` (selisih panah) dan `batas` (maks ±1.000.000), nilai awal,
    # objectName `angka_input` (gaya mono), rata kanan, tinggi minimal 38, melebar horizontal.
    # Validator regex `^[-+]?[0-9]*[.,]?[0-9]*$` hanya mengizinkan tanda opsional, digit, satu
    # pemisah desimal. Teks awal diformat dan sinyal `editingFinished` (Enter/fokus hilang)
    # dihubungkan ke `_selesai`.
    def __init__(self, nilai, langkah=0.1, batas=1_000_000.0):
        super().__init__()
        self.langkah, self.batas = langkah, batas
        self._nilai = float(nilai)
        self.setObjectName("angka_input")
        self.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.setMinimumHeight(38)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setValidator(QRegularExpressionValidator(
            QRegularExpression(r"^[-+]?[0-9]*[.,]?[0-9]*$"), self))
        self.setText(self._format(self._nilai))
        self.editingFinished.connect(self._selesai)

    # `_format(v)` memakai `angka_param`. `nilai()` mengembalikan nilai terakhir yang sah.
    # `_terapkan(v)`: nilai dijepit ke `±batas`, teks diperbarui, dan sinyal dipancarkan hanya bila
    # nilai benar-benar berubah.
    def _format(self, v):
        return angka_param(v)

    def nilai(self):
        return self._nilai

    def _terapkan(self, v):
        v = max(-self.batas, min(self.batas, v))
        self.setText(self._format(v))
        if v != self._nilai:
            self._nilai = v
            self.nilai_berubah.emit(v)

    # `_selesai()`: teks dibersihkan (spasi dibuang, koma menjadi titik) lalu diubah `float`. Jika
    # gagal (`ValueError`) atau hasilnya NaN (`v != v` benar hanya untuk NaN) atau tak hingga,
    # tampilan dikembalikan ke nilai terakhir; selain itu `_terapkan`.
    def _selesai(self):
        teks = self.text().strip().replace(" ", "").replace(",", ".")
        try:
            v = float(teks)
        except ValueError:
            self.setText(self._format(self._nilai))   # isian tidak valid: kembalikan
            return
        if v != v or v in (float("inf"), float("-inf")):
            self.setText(self._format(self._nilai))
            return
        self._terapkan(v)

    # `keyPressEvent`: panah atas/bawah. Isian yang sedang diketik diselesaikan dulu, lalu nilai
    # baru dihitung dengan `Decimal(repr(nilai)) ± Decimal(repr(langkah))` (tepat tanpa galat 0,1 +
    # 0,2), diterapkan, dan seluruh teks dipilih. Tombol lain diteruskan.
    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            arah = 1 if e.key() == Qt.Key.Key_Up else -1
            self._selesai()
            baru = Decimal(repr(self._nilai)) + arah * Decimal(repr(self.langkah))
            self._terapkan(float(baru))
            self.selectAll()
            return
        super().keyPressEvent(e)

    # `focusInEvent`: saat mendapat fokus, `QTimer.singleShot(0, selectAll)` memilih semua teks
    # setelah event selesai sehingga satu klik langsung siap menimpa angka.
    def focusInEvent(self, e):
        super().focusInEvent(e)
        QTimer.singleShot(0, self.selectAll)   # satu klik, langsung siap menimpa angka


# `PanelProperti(QScrollArea)`: properti komponen terpilih, plus hasil dan penjelasan. Sinyal
# `berubah(jenis, id)` (parameter diubah) dan `parameter_disalin(jumlah_komponen,
# jumlah_parameter)`.
class PanelProperti(QScrollArea):
    """Properti komponen terpilih, ditambah hasil dan penjelasannya."""
    berubah = Signal(str, str)  # jenis ("node" / "link"), id
    parameter_disalin = Signal(int, int)  # jumlah komponen berubah, jumlah parameter

    # Konstruktor: menyimpan `proyek`, jenis dan id terpilih (awal `None`), `hasil`;
    # `setWidgetResizable(True)` membuat isi mengikuti lebar. Isi berupa `QWidget` dengan layout
    # vertikal bermargin 16/14.
    def __init__(self, proyek):
        super().__init__()
        self.proyek = proyek
        self.jenis = None
        self.id_ = None
        self.hasil = {}
        self.setWidgetResizable(True)

        isi = QWidget()
        self.setWidget(isi)
        lay = QVBoxLayout(isi)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(8)

        # Kepala panel: kotak ikon tipe 46×46, judul 15 px tebal (nama komponen), dan sub-judul
        # kecil (tipe). Judul dan sub disusun vertikal di kolom yang diapit `addStretch` (rata
        # tengah), lalu kolom dan ikon disusun horizontal dalam `kepala_w`.
        self._nama_ikon = "contoh"
        self.ikon_tipe = QLabel()
        self.ikon_tipe.setObjectName("ikon_tipe")
        self.ikon_tipe.setFixedSize(46, 46)
        self.ikon_tipe.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.judul = QLabel()
        self.judul.setStyleSheet("font-size:15px; font-weight:600;")
        self.sub = QLabel()
        self.sub.setObjectName("kecil")
        kol = QVBoxLayout()
        kol.setSpacing(0)
        kol.addStretch()
        kol.addWidget(self.judul)
        kol.addWidget(self.sub)
        kol.addStretch()
        self.kepala_w = QWidget()
        self.kepala_w.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        kh = QHBoxLayout(self.kepala_w)
        kh.setContentsMargins(0, 0, 0, 0)
        kh.setSpacing(12)
        kh.addWidget(self.ikon_tipe)
        kh.addLayout(kol, 1)

        # Formulir parameter: `QFormLayout` (label di kiri, isian di kanan) dengan jarak, rata kiri,
        # dan isian yang melebar. Tombol Salin parameter (ikon salin, varian ghost) disembunyikan
        # sampai ada komponen yang bisa disalin. Garis pemisah tipis.
        self.form_w = QWidget()
        self.form = QFormLayout(self.form_w)
        self.form.setContentsMargins(0, 6, 0, 6)
        self.form.setHorizontalSpacing(14)
        self.form.setVerticalSpacing(10)
        self.form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        self.btn_salin = TombolIkon("salin", "Salin parameter ke komponen lain…", "ghost",
                                    "Salin parameter ini ke Line / komponen sejenis lainnya")
        self.btn_salin.clicked.connect(lambda _=False: self._salin_parameter())
        self.btn_salin.setVisible(False)
        self.garis = QFrame()
        self.garis.setObjectName("garis")
        self.garis.setFixedHeight(1)
        # Bagian hasil: judul seksi "Hasil" dan wadah `hasil_w` berlayout vertikal. Semua bagian
        # dimasukkan ke layout utama berurutan, `addStretch` mendorong ke atas, dan `kosongkan()`
        # mengatur keadaan awal (tak ada pilihan).
        self.cap_hasil = _seksi("Hasil")
        self.hasil_w = QWidget()
        self.hasil_lay = QVBoxLayout(self.hasil_w)
        self.hasil_lay.setContentsMargins(0, 0, 0, 0)
        self.hasil_lay.setSpacing(8)

        for w in (self.kepala_w, self.form_w, self.btn_salin, self.garis, self.cap_hasil,
                  self.hasil_w):
            lay.addWidget(w)
        lay.addStretch()
        self.kosongkan()

    # `_set_ikon(nama)`: menyimpan nama ikon dan memasang pixmap 24 px berwarna aksen pada kotak
    # ikon.
    # ── tampilan ──────────────────────────────────────────────────────────
    def _set_ikon(self, nama):
        self._nama_ikon = nama
        self.ikon_tipe.setPixmap(ikon.pixmap(nama, P["aksen"], 24))

    # `_lb(teks)` (statis): label kecil untuk nama kolom formulir. `_bersihkan_form()` menghapus
    # semua baris formulir (`removeRow(0)` berulang selama masih ada baris).
    @staticmethod
    def _lb(teks):
        lb = QLabel(teks)
        lb.setObjectName("kecil")
        return lb

    def _bersihkan_form(self):
        while self.form.rowCount():
            self.form.removeRow(0)

    # `kosongkan()`: keadaan tanpa pilihan. Jenis dan id dikosongkan, formulir dibersihkan, judul
    # "Belum ada pilihan" dengan petunjuk "Klik komponen di kanvas", ikon "contoh", dan semua bagian
    # (formulir, tombol salin, garis, judul hasil) disembunyikan. `_render_hasil()` menampilkan teks
    # petunjuk.
    def kosongkan(self):
        self.jenis = None
        self.id_ = None
        self._bersihkan_form()
        self.judul.setText("Belum ada pilihan")
        self.sub.setText("Klik komponen di kanvas")
        self._set_ikon("contoh")
        self.form_w.setVisible(False)
        self.btn_salin.setVisible(False)
        self.garis.setVisible(False)
        self.cap_hasil.setVisible(False)
        self._render_hasil()

    # `_target()`: kamus komponen yang sedang ditampilkan, diambil dari `nodes` atau `links` sesuai
    # `jenis`.
    def _target(self):
        sumber = self.proyek.nodes if self.jenis == "node" else self.proyek.links
        return sumber.get(self.id_)

    # `tampilkan(jenis, id_)`: menampilkan properti komponen terpilih. Bila id tak ada, panel
    # dikosongkan. Selain itu: judul = label (atau nama tipe), sub = nama tipe ramah (`NAMA_TIPE`),
    # ikon sesuai tipe (`TIPE_IKON`). Formulir dan tombol salin tampil kecuali untuk `sambung`
    # (tidak punya parameter). Tombol salin aktif hanya bila ada komponen sejenis, dengan tooltip
    # jumlah tujuan atau penjelasan mengapa nonaktif.
    def tampilkan(self, jenis, id_):
        sumber = self.proyek.nodes if jenis == "node" else self.proyek.links
        target = sumber.get(id_)
        if target is None:
            self.kosongkan()
            return
        self.jenis, self.id_ = jenis, id_
        self._bersihkan_form()
        nama_tipe = NAMA_TIPE.get(target["tipe"], target["tipe"])
        self.judul.setText(target["label"] or nama_tipe)
        self.sub.setText(nama_tipe)
        self._set_ikon(TIPE_IKON.get(target["tipe"], "line"))
        self.form_w.setVisible(target["tipe"] != "sambung")
        sejenis = self.proyek.sejenis(id_)
        self.btn_salin.setVisible(target["tipe"] != "sambung")
        self.btn_salin.setEnabled(bool(sejenis))
        self.btn_salin.setToolTip(
            f"Salin parameter ini ke {len(sejenis)} komponen sejenis lainnya" if sejenis
            else "Belum ada komponen sejenis lain sebagai tujuan")
        self.garis.setVisible(True)
        self.cap_hasil.setVisible(True)

        # Untuk komponen berparameter: kolom Nama berupa `QLineEdit` setinggi 38 px; saat
        # `editingFinished` (Enter/fokus hilang) memanggil `_set_label`. Bila yang dipilih link,
        # ditambahkan dua baris informasi (Dari dan Ke) berisi nama bus ujung-ujungnya (lambda
        # `nama` pembantu).
        if target["tipe"] != "sambung":
            kolom_label = QLineEdit(target["label"])
            kolom_label.setMinimumHeight(38)
            kolom_label.editingFinished.connect(lambda: self._set_label(kolom_label.text()))
            self.form.addRow(self._lb("Nama"), kolom_label)

            if jenis == "link":
                nama = lambda nid: self.proyek.nodes[nid]["label"]
                self.form.addRow(self._lb("Dari"), QLabel(nama(target["dari"])))
                self.form.addRow(self._lb("Ke"), QLabel(nama(target["ke"])))

            # Satu baris formulir per parameter di `SPEC`: bila nilai awal bertipe `bool`, dibuat
            # `QCheckBox`; selain itu `KolomAngka`. Sinyal dihubungkan ke `_set_param(kunci, nilai)`
            # (`k=kunci` menangkap nilai kunci saat itu). Lalu hasil dirender.
            for kunci, label, awal in SPEC[target["tipe"]]:
                nilai = target["params"].get(kunci, awal)
                if isinstance(awal, bool):
                    w = QCheckBox()
                    w.setChecked(bool(nilai))
                    w.toggled.connect(lambda c, k=kunci: self._set_param(k, bool(c)))
                else:
                    w = KolomAngka(float(nilai))
                    w.nilai_berubah.connect(lambda v, k=kunci: self._set_param(k, float(v)))
                self.form.addRow(self._lb(label), w)
        self._render_hasil()

    # `set_hasil(hasil)` menyimpan hasil power flow (kamus kosong bila `None`) dan merender ulang.
    # `segarkan()` dipanggil setelah ganti tema: ikon, tombol salin, dan hasil digambar ulang dengan
    # warna baru.
    def set_hasil(self, hasil):
        self.hasil = hasil or {}
        self._render_hasil()

    def segarkan(self):
        """Warnai ulang setelah tema berganti."""
        self._set_ikon(self._nama_ikon)
        self.btn_salin.terapkan_tema()
        self._render_hasil()

    # `_salin_parameter()`: membuka `DialogSalin`; `dlg.exec()` mengembalikan benar bila diterima.
    # Hasil dialog (kunci dan tujuan) diteruskan ke `Proyek.salin_parameter` di dalam `try`;
    # `ValueError` ditampilkan sebagai peringatan. Untuk tiap tujuan dipancarkan `berubah` (agar
    # kanvas menyegarkan komponen itu), lalu `parameter_disalin(jumlah_berubah, jumlah_parameter)`.
    def _salin_parameter(self):
        if self.id_ is None or self._target() is None:
            return
        dlg = DialogSalin(self.proyek, self.jenis, self.id_, self)
        if not dlg.exec():
            return
        kunci, tujuan = dlg.hasil()
        try:
            berubah = self.proyek.salin_parameter(self.id_, tujuan, kunci)
        except ValueError as galat:
            QMessageBox.warning(self, "Tidak bisa menyalin", str(galat))
            return
        for tid in tujuan:
            self.berubah.emit("node" if tid in self.proyek.nodes else "link", tid)
        self.parameter_disalin.emit(berubah, len(kunci))

    # `_render_hasil()` membangun bagian "Hasil": layout dikosongkan; tanpa pilihan hanya teks
    # petunjuk redup. Dengan pilihan: kartu angka dari `analisis.kartu_komponen` disusun satu baris
    # horizontal, lalu tiap penjelasan dari `analisis.jelaskan` menjadi label berwarna sesuai level
    # (atau redup bila `None`).
    def _render_hasil(self):
        _kosongkan_layout(self.hasil_lay)
        if self.jenis is None:
            self.hasil_lay.addWidget(_label_teks(
                "Data dan hasil komponen muncul di sini setelah dipilih.",
                hex_warna(P["redup"])))
            return

        kartu = analisis.kartu_komponen(self.proyek, self.jenis, self.id_, self.hasil)
        if kartu:
            baris = QHBoxLayout()
            for judul, nilai, warna in kartu:
                baris.addWidget(Kartu(judul, nilai, warna))
            self.hasil_lay.addLayout(baris)
        for teks, level in analisis.jelaskan(self.proyek, self.jenis, self.id_, self.hasil):
            warna = hex_warna(tema.warna_level(level)) if level else hex_warna(P["redup"])
            self.hasil_lay.addWidget(_label_teks(teks, warna))

    # `_set_label(teks)`: mengganti nama komponen bila tidak kosong dan berbeda; judul panel
    # diperbarui dan sinyal `berubah` dipancarkan. `_set_param(kunci, nilai)` menulis nilai
    # parameter ke model dan memancarkan `berubah`. Dari sini jendela utama menyegarkan kanvas dan
    # menandai proyek berubah.
    # ── perubahan nilai ───────────────────────────────────────────────────
    def _set_label(self, teks):
        t = self._target()
        if t is not None and teks.strip() and t["label"] != teks.strip():
            t["label"] = teks.strip()
            self.judul.setText(t["label"])
            self.berubah.emit(self.jenis, self.id_)

    def _set_param(self, kunci, nilai):
        t = self._target()
        if t is not None:
            t["params"][kunci] = nilai
            self.berubah.emit(self.jenis, self.id_)


# `TINGGI_BARIS = 30`. `_tabel(kepala)`: membuat tabel ringkas dengan judul kolom: tak bisa diedit,
# tak ada seleksi, baris selang-seling, lebar kolom mengikuti isi (kolom terakhir meregang), header
# vertikal disembunyikan, tinggi baris tetap, tanpa gulir vertikal sendiri, tanpa garis kisi, tanpa
# fokus keyboard.
# ══ tabel hasil ═══════════════════════════════════════════════════════════
TINGGI_BARIS = 30


def _tabel(kepala):
    """Tabel ringkas: lebar kolom mengikuti isi, tinggi mengikuti jumlah baris."""
    t = QTableWidget(0, len(kepala))
    t.setHorizontalHeaderLabels(kepala)
    t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    t.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
    t.setAlternatingRowColors(True)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    t.horizontalHeader().setStretchLastSection(True)
    t.verticalHeader().setVisible(False)
    t.verticalHeader().setDefaultSectionSize(TINGGI_BARIS)
    t.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    t.setShowGrid(False)
    t.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    return t


# `_isi_tabel(tabel, baris)`: mengisi tabel; tiap sel berupa `(teks, warna atau None)`. Teks dibuat
# `QTableWidgetItem` dan diberi warna depan bila ada. Tinggi tabel dihitung pas dengan isi (tinggi
# header + jumlah baris × 30 + 16) sehingga hanya panel yang digulir, bukan tabel.
def _isi_tabel(tabel, baris):
    """baris: daftar baris, tiap sel berupa (teks, warna atau None)."""
    tabel.setRowCount(len(baris))
    for i, sel in enumerate(baris):
        for j, (teks, warna) in enumerate(sel):
            item = QTableWidgetItem(teks)
            if warna is not None:
                item.setForeground(QBrush(QColor(*warna)))
            tabel.setItem(i, j, item)
    # tinggi pas dengan isi (plus ruang scrollbar mendatar), jadi hanya panel yang digulung
    kepala = tabel.horizontalHeader().sizeHint().height()
    tabel.setFixedHeight(kepala + len(baris) * TINGGI_BARIS + 16)


# `_halaman()`: satu halaman tab yang bisa digulung; mengembalikan `(area gulir, layout isi)`. Gulir
# horizontal dimatikan dan margin 14/12.
def _halaman():
    """Satu halaman tab yang bisa digulung. Kembalikan (area gulung, layout isinya)."""
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    isi = QWidget()
    area.setWidget(isi)
    lay = QVBoxLayout(isi)
    lay.setContentsMargins(14, 12, 14, 14)
    lay.setSpacing(8)
    return area, lay


# `_wadah()`: widget kosong berlayout vertikal untuk bagian yang ditampilkan atau disembunyikan
# sekaligus.
def _wadah():
    """Widget kosong berlayout vertikal, untuk bagian yang ditampilkan / disembunyikan."""
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(8)
    return w, lay


# `_kisi_jumlah(proyek)`: kartu kecil jumlah komponen, tiga per baris. Daftar `ada` berisi pasangan
# (nama, jumlah) hanya untuk jenis yang jumlahnya bukan nol; posisi kartu di grid dihitung `i // 3`
# (baris) dan `i % 3` (kolom).
def _kisi_jumlah(proyek):
    """Kartu kecil jumlah komponen, tiga per baris."""
    j = proyek.jumlah()
    ada = [(nama, j[k]) for k, nama in (("bus", "Bus"), ("line", "Line"), ("trafo", "Trafo"),
                                        ("load", "Beban"), ("gen", "PV"), ("grid", "Grid"))
           if j[k]]
    kisi = QGridLayout()
    kisi.setSpacing(8)
    for i, (nama, jumlah) in enumerate(ada):
        kisi.addWidget(Kartu(nama, str(jumlah)), i // 3, i % 3)
    return kisi


# `_teks_stabilitas(bus_data)`: satu kalimat evaluasi profil tegangan (teks kaya). Kosong bila tak
# ada data. Tiga daftar nama bus: `rendah` (< V_MIN), `tinggi` (> V_MAKS), `kritis` (di luar batas
# kritis).
def _teks_stabilitas(bus_data):
    """Satu kalimat evaluasi profil tegangan (rich text)."""
    if not bus_data:
        return ""
    rendah = [d["label"] for d in bus_data if d["vm"] < tema.V_MIN]
    tinggi = [d["label"] for d in bus_data if d["vm"] > tema.V_MAKS]
    kritis = [d["label"] for d in bus_data
              if d["vm"] < tema.V_KRITIS_MIN or d["vm"] > tema.V_KRITIS_MAKS]

    # Fungsi kecil `kepala(warna, teks)` (label berwarna tebal) dan `daftar(nama)` (nama bus
    # di-escape dan ditebalkan). Keputusan berurutan: ada kritis ("STABILITAS KRITIS"); rendah dan
    # tinggi sekaligus ("TEGANGAN TIDAK SEIMBANG"); hanya rendah ("UNDER-VOLTAGE", saran kompensasi
    # daya reaktif atau tap trafo); hanya tinggi ("OVER-VOLTAGE", periksa injeksi PV); selain itu
    # "PROFIL TEGANGAN STABIL" hijau. `&lt;` dan `&gt;` adalah tanda < dan > dalam HTML.
    def kepala(warna, teks):
        return f"<span style='color:{hex_warna(P[warna])}; font-weight:600;'>{teks}</span> "

    def daftar(nama):
        return f"<b>{escape(', '.join(nama))}</b>"

    if kritis:
        return (kepala("merah", "✖ STABILITAS KRITIS:")
                + f"Tegangan {daftar(kritis)} jauh di luar batas kritis. "
                  "Berbahaya untuk isolasi dan beban.")
    if rendah and tinggi:
        return (kepala("oranye", "⚠ TEGANGAN TIDAK SEIMBANG:")
                + f"Under-voltage pada {daftar(rendah)} dan over-voltage pada {daftar(tinggi)}.")
    if rendah:
        return (kepala("oranye", "⚠ UNDER-VOLTAGE:")
                + f"{daftar(rendah)} di bawah standar SPLN (&lt; {angka(tema.V_MIN, 2)} pu). "
                  "Tambah kompensasi daya reaktif atau atur tap trafo.")
    if tinggi:
        return (kepala("oranye", "⚠ OVER-VOLTAGE:")
                + f"{daftar(tinggi)} di atas standar SPLN (&gt; {angka(tema.V_MAKS, 2)} pu). "
                  "Periksa injeksi daya dari PV atau generator.")
    return (kepala("hijau", "✔ PROFIL TEGANGAN STABIL:")
            + f"Semua bus dalam rentang SPLN ({angka(tema.V_MIN, 2)}–"
              f"{angka(tema.V_MAKS, 2)} pu).")


# `PanelSamping(QFrame)`: jendela di sisi kanan yang bisa dibuka dan ditutup. Docstring: empat tab
# (Ringkasan, Tegangan, Loading, Komponen). Sinyal `tutup_diminta`. `TAB_RINGKASAN, ... = range(4)`
# memberi konstanta indeks tab 0 sampai 3 (dipakai `window._run`).
# ══ panel samping: analisis + properti dalam satu jendela ═════════════════
class PanelSamping(QFrame):
    """Jendela di sisi kanan lembar visualisasi, bisa dibuka dan ditutup.

    Isinya dibagi empat tab supaya tidak menumpuk:
      Ringkasan  status, angka utama, temuan, aliran daya
      Tegangan   grafik profil tegangan dan tabel bus
      Loading    seberapa penuh saluran / trafo dan tabel dayanya
      Komponen   properti komponen yang dipilih di kanvas
    """
    tutup_diminta = Signal()
    TAB_RINGKASAN, TAB_TEGANGAN, TAB_LOADING, TAB_KOMPONEN = range(4)

    # Konstruktor: menyimpan `proyek` dan `properti` (panel properti yang dimasukkan sebagai tab
    # keempat), `laporan`, keadaan terakhir, `_tab_sebelum` (tab yang ditinggalkan saat otomatis
    # pindah ke Komponen), dan penanda `_otomatis`. objectName `panel_samping`, lebar minimum 380
    # px.
    def __init__(self, proyek, properti):
        super().__init__()
        self.proyek = proyek
        self.properti = properti
        self.laporan = None
        self._terakhir = None
        self._tab_sebelum = None    # tab yang ditinggalkan saat pindah otomatis ke Komponen
        self._otomatis = False
        self.setObjectName("panel_samping")
        self.setMinimumWidth(380)

        # Layout vertikal tanpa margin. Kepala panel: judul "Analisis Jaringan" dan tombol tutup "✕"
        # (objectName `tutup_panel`, memancarkan `tutup_diminta`); `addStretch` memisahkan judul dan
        # tombol.
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        kepala = QHBoxLayout()
        kepala.setContentsMargins(14, 8, 8, 4)
        judul = QLabel("Analisis Jaringan")
        judul.setStyleSheet("font-size:15px; font-weight:600;")
        self.btn_tutup = QToolButton()
        self.btn_tutup.setObjectName("tutup_panel")
        self.btn_tutup.setText("✕")
        self.btn_tutup.setToolTip("Tutup panel  [F4]")
        self.btn_tutup.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_tutup.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_tutup.clicked.connect(lambda _=False: self.tutup_diminta.emit())
        kepala.addWidget(judul)
        kepala.addStretch()
        kepala.addWidget(self.btn_tutup)
        lay.addLayout(kepala)

        # `QTabWidget` bermode dokumen (tampilan datar) dan tab bar tanpa fokus. Empat tab
        # ditambahkan: Ringkasan, Tegangan, Loading (dibuat oleh metode `_buat_*`), dan Komponen
        # (panel properti dari luar). `currentChanged` terhubung ke `_tab_berganti`. Tab mengambil
        # sisa ruang (faktor 1) dan `kosongkan()` mengatur keadaan awal.
        self.tab = QTabWidget()
        self.tab.setObjectName("tab_panel")
        self.tab.setDocumentMode(True)
        self.tab.tabBar().setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.tab.addTab(self._buat_ringkasan(), "Ringkasan")
        self.tab.addTab(self._buat_tegangan(), "Tegangan")
        self.tab.addTab(self._buat_loading(), "Loading")
        self.tab.addTab(properti, "Komponen")
        self.tab.currentChanged.connect(self._tab_berganti)
        lay.addWidget(self.tab, 1)
        self.kosongkan()

    # `_buat_ringkasan()`: halaman tab Ringkasan. Dimulai dengan spanduk status (`QLabel` berformat
    # HTML) di paling atas.
    # ── susunan tab ───────────────────────────────────────────────────────
    def _buat_ringkasan(self):
        area, lay = _halaman()
        self.spanduk = QLabel()
        self.spanduk.setWordWrap(True)
        self.spanduk.setTextFormat(Qt.TextFormat.RichText)
        lay.addWidget(self.spanduk)

        # Bagian sebelum ada hasil (`awal_w`): judul "Isi jaringan", kartu jumlah komponen (diisi
        # nanti), dan tiga langkah singkat: pasang komponen dari rel alat, sambung dengan Line, lalu
        # tekan Run (F5).
        # sebelum ada hasil: isi jaringan dan langkah singkat
        self.awal_w, awal = _wadah()
        awal.addWidget(_seksi("Isi jaringan"))
        self.jumlah_w, self.jumlah_lay = _wadah()
        awal.addWidget(self.jumlah_w)
        awal.addWidget(_label_teks(
            "1   Pasang Grid, Bus, Beban atau PV dari rel alat di kiri.\n"
            "2   Pakai Line untuk menyambung dua komponen.\n"
            "3   Tekan Run (F5), lalu hasilnya muncul di panel ini.", kecil=True))
        lay.addWidget(self.awal_w)

        # Bagian sesudah ada hasil (`hasil_w`): grid dua kolom berisi empat kartu angka (dibuat dari
        # `JUDUL_KARTU.values()`), label kalimat ringkasan jaringan, judul "Temuan dan saran", dan
        # wadah `temuan_w` tempat kartu temuan disusun.
        # sesudah ada hasil
        self.hasil_w, hasil = _wadah()
        kisi = QGridLayout()
        kisi.setSpacing(8)
        self.kartu = [Kartu(j) for j in JUDUL_KARTU.values()]
        for i, k in enumerate(self.kartu):
            kisi.addWidget(k, i // 2, i % 2)
        hasil.addLayout(kisi)
        self.lbl_isi = _label_teks("", kecil=True)
        hasil.addWidget(self.lbl_isi)
        hasil.addWidget(_seksi("Temuan dan saran"))
        self.temuan_w, self.temuan_lay = _wadah()
        hasil.addWidget(self.temuan_w)
        # Bagian "Ke mana daya mengalir": `BarAliran` (bar porsi Grid dan PV) dan label teks kalimat
        # aliran inti.
        hasil.addWidget(_seksi("Ke mana daya mengalir"))
        self.bar_aliran = BarAliran()
        self.teks_aliran = _label_teks("")
        hasil.addWidget(self.bar_aliran)
        hasil.addWidget(self.teks_aliran)
        # Tombol tautan "Istilah singkat" (objectName `tautan`) memanggil `_toggle_istilah`, dan
        # label berformat HTML untuk glosarium. Keduanya ditambahkan ke bagian hasil, lalu `hasil_w`
        # ke halaman dan regangan `addStretch`; `return area` mengembalikan halaman siap dipasang
        # sebagai tab.
        self.btn_istilah = QPushButton()
        self.btn_istilah.setObjectName("tautan")
        self.btn_istilah.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_istilah.clicked.connect(lambda _=False: self._toggle_istilah())
        self.teks_istilah = QLabel()
        self.teks_istilah.setWordWrap(True)
        self.teks_istilah.setTextFormat(Qt.TextFormat.RichText)
        hasil.addWidget(self.btn_istilah)
        hasil.addWidget(self.teks_istilah)
        lay.addWidget(self.hasil_w)
        lay.addStretch()
        return area

    # `_buat_tegangan()`: halaman tab Tegangan. Label "Tekan Run (F5) ..." tampil saat belum ada
    # hasil. Wadah `tegangan_w` berisi: judul seksi, `GrafikProfilTegangan` yang dibungkus
    # `QScrollArea` (agar banyak bus bisa digeser ke samping; bilah vertikal dimatikan, tinggi tetap
    # = tinggi grafik + 16), catatan "Urutan bus mengikuti jalur dari Grid", label evaluasi
    # stabilitas (teks kaya), judul "Data tiap bus", dan tabel lima kolom (Bus, V pu, V kV, Sudut,
    # Status).
    def _buat_tegangan(self):
        area, lay = _halaman()
        self.kosong_tegangan = _label_teks(
            "Tekan Run (F5) untuk melihat profil tegangan bus.", kecil=True)
        lay.addWidget(self.kosong_tegangan)

        self.tegangan_w, isi = _wadah()
        isi.addWidget(_seksi("Profil tegangan bus (pu)"))
        self.grafik_tegangan = GrafikProfilTegangan()
        gulung = QScrollArea()      # bus yang banyak bisa digeser ke samping
        gulung.setWidgetResizable(True)
        gulung.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        gulung.setWidget(self.grafik_tegangan)
        gulung.setFixedHeight(self.grafik_tegangan.TINGGI + 16)
        isi.addWidget(gulung)
        isi.addWidget(_label_teks("Urutan bus mengikuti jalur dari Grid. Arahkan kursor ke "
                                  "titik untuk rinciannya.", kecil=True))
        self.lbl_stabilitas = _label_teks("")
        self.lbl_stabilitas.setTextFormat(Qt.TextFormat.RichText)
        isi.addWidget(self.lbl_stabilitas)
        isi.addWidget(_seksi("Data tiap bus"))
        self.tbl_bus = _tabel(["Bus", "V (pu)", "V (kV)", "Sudut (°)", "Status"])
        isi.addWidget(self.tbl_bus)
        lay.addWidget(self.tegangan_w)
        lay.addStretch()
        return area

    # `_buat_loading()`: halaman tab Loading: label kosong (isi diatur di `kosongkan`/`tampilkan`),
    # lalu wadah berisi judul "Seberapa penuh saluran / trafo", `DaftarLoading`, catatan garis putih
    # = batas waspada 80 %, judul "Daya dan rugi", dan tabel empat kolom (Elemen, P, Q, Rugi).
    def _buat_loading(self):
        area, lay = _halaman()
        self.kosong_loading = _label_teks("", kecil=True)
        lay.addWidget(self.kosong_loading)

        self.loading_w, isi = _wadah()
        isi.addWidget(_seksi("Seberapa penuh saluran / trafo"))
        self.daftar_loading = DaftarLoading()
        isi.addWidget(self.daftar_loading)
        isi.addWidget(_label_teks(
            f"Garis putih = batas waspada {angka(tema.LOADING_WASPADA, 0)}%.", kecil=True))
        isi.addWidget(_seksi("Daya dan rugi"))
        self.tbl_cabang = _tabel(["Elemen", "P (MW)", "Q (MVAr)", "Rugi (kW)"])
        isi.addWidget(self.tbl_cabang)
        lay.addWidget(self.loading_w)
        lay.addStretch()
        return area

    # `_tab_berganti(_indeks)`: slot `currentChanged`. Bila perpindahan bukan otomatis (`_otomatis`
    # salah), `_tab_sebelum` direset karena pengguna memilih sendiri. `_pindah(indeks)` berpindah
    # tab sambil menandai `_otomatis=True` supaya `_tab_berganti` tahu ini bukan klik pengguna.
    # ── perpindahan tab ───────────────────────────────────────────────────
    def _tab_berganti(self, _indeks):
        if not self._otomatis:      # pengguna memilih tab sendiri
            self._tab_sebelum = None

    def _pindah(self, indeks):
        self._otomatis = True
        self.tab.setCurrentIndex(indeks)
        self._otomatis = False

    # `pilih_komponen()`: saat komponen dipilih di kanvas, tab yang sedang aktif diingat
    # (`_tab_sebelum`) lalu otomatis pindah ke tab Komponen. `lepas_komponen()`: saat pilihan
    # dilepas, kembali ke tab sebelumnya (bila perpindahan tadi otomatis) lalu mengosongkan ingatan.
    def pilih_komponen(self):
        """Sebuah komponen dipilih di kanvas: tampilkan propertinya."""
        if self.tab.currentIndex() != self.TAB_KOMPONEN:
            self._tab_sebelum = self.tab.currentIndex()
            self._pindah(self.TAB_KOMPONEN)

    def lepas_komponen(self):
        """Pilihan dilepas: kembali ke tab sebelumnya bila tadi dipindah otomatis."""
        if self._tab_sebelum is not None:
            self._pindah(self._tab_sebelum)
            self._tab_sebelum = None

    # `_atur_istilah(buka)` menampilkan/menyembunyikan teks istilah dan mengubah teks tombol ("▾"
    # terbuka, "▸" tertutup). `_toggle_istilah()` membalik keadaan memakai `isHidden()`.
    # ── bagian dinamis ────────────────────────────────────────────────────
    def _atur_istilah(self, buka):
        self.teks_istilah.setVisible(buka)
        self.btn_istilah.setText("Istilah singkat  ▾" if buka else "Istilah singkat  ▸")

    def _toggle_istilah(self):
        self._atur_istilah(self.teks_istilah.isHidden())

    # `_spanduk(level, status, teks)`: spanduk status di puncak tab Ringkasan. Warna dari level;
    # gaya inline: latar transparan 12 %, bingkai 45 %, sudut membulat, padding. Isinya status (15
    # px tebal) dan teks pendukung (12 px, normal) yang di-escape.
    def _spanduk(self, level, status, teks):
        c = tema.warna_level(level)
        self.spanduk.setStyleSheet(
            f"background:{rgba(c, 0.12)}; color:{hex_warna(c)}; "
            f"border:1px solid {rgba(c, 0.45)}; border-radius:3px; padding:10px 12px;")
        isi = f"<b style='font-size:15px'>{escape(status)}</b>"
        if teks:
            isi += f"<br><span style='font-weight:400; font-size:12px;'>{escape(teks)}</span>"
        self.spanduk.setText(isi)

    # `_kartu_temuan(t)`: kartu satu temuan. Bingkai `QFrame#temuan` dengan latar tipis, bingkai
    # abu, dan garis tebal 3 px di kiri berwarna level. Selektor memakai `{{`/`}}` karena di dalam
    # f-string. Isi: lencana level (`BADGE`, berlatar warna level, ukuran tetap) dan judul temuan
    # (teks polos, membungkus baris) disusun horizontal.
    def _kartu_temuan(self, t):
        c = tema.warna_level(t.level)
        f = QFrame()
        f.setObjectName("temuan")
        f.setStyleSheet(
            f"QFrame#temuan {{ background:{rgba(c, 0.08)}; "
            f"border:1px solid {hex_warna(P['garis'])}; "
            f"border-left:3px solid {hex_warna(c)}; border-radius:3px; }}")
        lay = QVBoxLayout(f)
        lay.setContentsMargins(12, 9, 10, 9)
        lay.setSpacing(5)
        badge = QLabel(BADGE.get(t.level, ""))
        badge.setStyleSheet(
            f"background:{rgba(c, 0.18)}; color:{hex_warna(c)}; border-radius:2px; "
            "padding:2px 8px; font-size:11px; font-weight:600;")
        badge.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        judul = QLabel(t.judul)
        judul.setTextFormat(Qt.TextFormat.PlainText)
        judul.setWordWrap(True)
        judul.setStyleSheet("font-size:13px; font-weight:600;")
        baris = QHBoxLayout()
        baris.setSpacing(8)
        baris.addWidget(badge, 0, Qt.AlignmentFlag.AlignTop)
        baris.addWidget(judul, 1)
        lay.addLayout(baris)

        # Penjelasan panjang dilipat agar daftar ringkas: wadah `rinci` berisi penjelasan dan, bila
        # ada, baris "Saran:" (label "Saran:" berwarna aksen, teks di-escape). Temuan berkategori
        # `aman` tidak dilipat: wadah langsung ditampilkan.
        # penjelasan panjang dilipat supaya daftar temuan tetap ringkas
        rinci, isi = _wadah()
        isi.addWidget(_label_teks(t.penjelasan))
        if t.saran:
            saran = QLabel(f"<b style='color:{hex_warna(P['aksen'])}'>Saran:</b> "
                           f"{escape(t.saran)}")
            saran.setTextFormat(Qt.TextFormat.RichText)
            saran.setWordWrap(True)
            isi.addWidget(saran)
        if t.kategori == "aman":
            lay.addWidget(rinci)
            return f
        # Untuk temuan lain: tombol tautan "Penjelasan & saran ▸" dan wadah awalnya tersembunyi.
        # Fungsi dalam `ganti` membalik tampilan dan mengganti panah ▸ atau ▾ pada teks tombol.
        # Tombol dan wadah ditambahkan ke kartu, kartu dikembalikan.
        tombol = QPushButton("Penjelasan & saran  ▸")
        tombol.setObjectName("tautan")
        tombol.setCursor(Qt.CursorShape.PointingHandCursor)
        rinci.setVisible(False)

        def ganti(_=False):
            buka = rinci.isHidden()
            rinci.setVisible(buka)
            tombol.setText("Penjelasan & saran  ▾" if buka else "Penjelasan & saran  ▸")
        tombol.clicked.connect(ganti)
        lay.addWidget(tombol)
        lay.addWidget(rinci)
        return f

    # `_render_temuan(temuan)`: layout dikosongkan; tiga temuan teratas (`MAKS_TEMUAN_UTAMA`)
    # langsung tampil. Sisanya (bila ada) dimasukkan ke wadah tersembunyi dengan tombol "Tampilkan N
    # temuan lain ▸" yang berganti menjadi "Sembunyikan ... ▾" saat dibuka.
    def _render_temuan(self, temuan):
        _kosongkan_layout(self.temuan_lay)
        n = analisis.MAKS_TEMUAN_UTAMA
        for t in temuan[:n]:
            self.temuan_lay.addWidget(self._kartu_temuan(t))
        sisa = temuan[n:]
        if sisa:
            lain, lay = _wadah()
            for t in sisa:
                lay.addWidget(self._kartu_temuan(t))
            lain.setVisible(False)
            tombol = QPushButton(f"Tampilkan {len(sisa)} temuan lain  ▸")
            tombol.setObjectName("tautan")
            tombol.setCursor(Qt.CursorShape.PointingHandCursor)

            def ganti(_=False):
                buka = lain.isHidden()
                lain.setVisible(buka)
                tombol.setText(f"Sembunyikan {len(sisa)} temuan lain  ▾" if buka
                               else f"Tampilkan {len(sisa)} temuan lain  ▸")
            tombol.clicked.connect(ganti)
            self.temuan_lay.addWidget(tombol)
            self.temuan_lay.addWidget(lain)

    # `kosongkan()`: keadaan tanpa hasil. Laporan dan data terakhir dihapus; spanduk "Belum ada
    # hasil, Tekan Run (F5)". Kartu jumlah komponen dirender ulang (atau "Jaringan masih kosong"
    # bila tak ada komponen). Bagian awal tampil, bagian hasil disembunyikan; grafik tegangan
    # dikosongkan dan wadahnya disembunyikan dengan label petunjuk; tab Loading diperlakukan sama.
    # ── API untuk jendela ─────────────────────────────────────────────────
    def kosongkan(self):
        """Keadaan tanpa hasil (awal, atau jaringan baru saja diubah)."""
        self.laporan = None
        self._terakhir = None
        self._spanduk("info", "Belum ada hasil", "Tekan Run (F5) untuk menghitung aliran daya.")
        _kosongkan_layout(self.jumlah_lay)
        if self.proyek.nodes:
            self.jumlah_lay.addLayout(_kisi_jumlah(self.proyek))
        else:
            self.jumlah_lay.addWidget(_label_teks("Jaringan masih kosong."))
        self.awal_w.setVisible(True)
        self.hasil_w.setVisible(False)
        self.grafik_tegangan.set_data([])
        self.tegangan_w.setVisible(False)
        self.kosong_tegangan.setVisible(True)
        self.loading_w.setVisible(False)
        self.kosong_loading.setText("Tekan Run (F5) untuk melihat loading saluran dan trafo.")
        self.kosong_loading.setVisible(True)

    # `tampilkan_error(pesan)`: mengosongkan panel lalu menampilkan spanduk berlevel `bahaya`
    # "Simulasi belum berhasil" berisi pesan galat, dan memilih tab Ringkasan.
    def tampilkan_error(self, pesan):
        self.kosongkan()
        self._spanduk("bahaya", "Simulasi belum berhasil", pesan)
        self.tab.setCurrentIndex(self.TAB_RINGKASAN)

    # `tampilkan(laporan, hasil, proyek, animasi)`: mengisi seluruh panel dari hasil analisis.
    # Menyimpan laporan dan data terakhir (untuk `segarkan`). Spanduk: ikon level, status, dan
    # judul. Empat kartu diisi dari `laporan.kartu` (`zip` memasangkan widget kartu dan data). Label
    # isi jaringan, daftar temuan, bar aliran, kalimat aliran inti, dan teks istilah (tertutup).
    def tampilkan(self, laporan, hasil, proyek, animasi=True):
        self.laporan = laporan
        self._terakhir = (hasil, proyek)
        vis = laporan.visual

        # Ringkasan
        self._spanduk(laporan.level, f"{analisis.IKON[laporan.level]}  {laporan.status}",
                      laporan.judul)
        for k, (judul, nilai, warna) in zip(self.kartu, laporan.kartu):
            k.set(nilai, warna, JUDUL_KARTU.get(judul, judul))
        self.lbl_isi.setText(f"Isi jaringan: {proyek.ringkas_teks()}.")
        self._render_temuan(laporan.temuan)
        self.bar_aliran.set_data(vis["grid_mw"], vis["gen_mw"], animasi)
        self.teks_aliran.setText(" ".join(vis["aliran_inti"]))
        self.teks_istilah.setText(analisis.html_istilah(judul=False))
        self._atur_istilah(False)

        # Tab Tegangan: untuk tiap bus pada `urutan_bus` (urutan jalur dari grid) yang punya hasil:
        # ambil nama, tegangan nominal, dan `vm`. Bila `vm` kosong, status "-" abu. Jika tidak,
        # status dan warna dari `tema.status_tegangan`, dan kamus ditambahkan ke `bus_data` (untuk
        # grafik, termasuk kunci `induk`). Baris tabel dibuat dengan lima sel (nama, V pu 4 desimal,
        # V kV 3 desimal, sudut 2 desimal, status berwarna).
        # Tegangan: grafik dan tabel dalam urutan jalur dari Grid
        bus_data, baris_bus = [], []
        for bid, induk in analisis.urutan_bus(proyek):
            h = hasil["bus"].get(bid)
            if h is None:
                continue
            n = proyek.nodes[bid]
            vn = float(n["params"]["vn_kv"])
            vm = h["vm"]
            if vm is None:
                status, warna = "-", P["abu"]
            else:
                status, kunci = tema.status_tegangan(vm)
                warna = P[kunci]
                bus_data.append({
                    "id": bid, "induk": induk, "label": n["label"], "vm": vm, "vn_kv": vn,
                    "v_kv": vm * vn, "va": h["va"] or 0.0, "status": status, "warna": warna,
                })
            baris_bus.append([
                (n["label"], None), (angka(vm, 4), warna),
                (angka(None if vm is None else vm * vn, 3), None),
                (angka(h["va"], 2), None), (status, warna)])
        # Grafik menerima `bus_data`, kalimat stabilitas diisi, tabel diisi, label kosong
        # disembunyikan dan wadah tegangan ditampilkan.
        self.grafik_tegangan.set_data(bus_data, animasi=animasi)
        self.lbl_stabilitas.setText(_teks_stabilitas(bus_data))
        _isi_tabel(self.tbl_bus, baris_bus)
        self.kosong_tegangan.setVisible(False)
        self.tegangan_w.setVisible(True)

        # Tab Loading: baris tabel untuk tiap cabang dari `urutan_cabang` (nama, P, Q 4 desimal,
        # rugi 3 desimal). Daftar bar loading diisi bila ada elemen; tabel diisi. Bila tak ada
        # cabang (tidak ada saluran/trafo), label "Jaringan ini belum punya saluran atau trafo."
        # tampil dan wadah disembunyikan.
        # Loading
        baris_cabang = [
            [(nama, None), (angka(h["p_mw"], 4), None), (angka(h["q_mvar"], 4), None),
             (angka(h["rugi_kw"], 3), None)]
            for nama, _jenis, h in analisis.urutan_cabang(proyek, hasil)]
        if vis["elemen"]:
            self.daftar_loading.set_data(vis["elemen"], animasi)
        _isi_tabel(self.tbl_cabang, baris_cabang)
        self.kosong_loading.setText("Jaringan ini belum punya saluran atau trafo.")
        self.kosong_loading.setVisible(not baris_cabang)
        self.loading_w.setVisible(bool(baris_cabang))

        # Bagian awal (petunjuk langkah) disembunyikan dan bagian hasil ditampilkan.
        self.awal_w.setVisible(False)
        self.hasil_w.setVisible(True)

    # `segarkan()` (setelah ganti tema): bila ada hasil terakhir, panel diisi ulang tanpa animasi
    # (`animasi=False`) agar warna baru terpakai; bila tidak, dikosongkan.
    def segarkan(self):
        """Warnai ulang saat tema berganti."""
        if self.laporan is not None and self._terakhir is not None:
            hasil, proyek = self._terakhir
            self.tampilkan(self.laporan, hasil, proyek, animasi=False)
        else:
            self.kosongkan()


# `LembarVisualisasi(QWidget)`: lembar kerja yang menyatukan rel alat, kanvas, dan panel.
# Konstruktor menyimpan panel, lebar panel terakhir (440 px), dan status terbuka. Layout horizontal
# tanpa margin; rel alat ditaruh paling kiri.
# ══ lembar kerja: rel alat | kanvas | panel samping ═══════════════════════
class LembarVisualisasi(QWidget):
    """Satu lembar kerja: gambar diagram di tengah, analisis di jendela sebelah kanan."""

    def __init__(self, rel, canvas, panel):
        super().__init__()
        self.panel = panel
        self._lebar_panel = 440
        self._terbuka = True
        hl = QHBoxLayout(self)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(0)
        hl.addWidget(rel)

        # Kanvas dan panel dipisah `QSplitter` horizontal (garis pembatas yang dapat digeser):
        # kanvas diberi lebar minimum 420 px; bagian tidak bisa diciutkan sepenuhnya
        # (`setChildrenCollapsible(False)`); faktor regang kanvas 1 (menyerap perubahan ukuran) dan
        # panel 0 (tetap); ukuran awal 760 dan 440 px. Splitter mengisi sisa ruang.
        # Kanvas dan panel dipisah garis pembatas yang dapat digeser
        canvas.setMinimumWidth(420)
        self.pisah = QSplitter(Qt.Orientation.Horizontal)
        self.pisah.setChildrenCollapsible(False)
        self.pisah.addWidget(canvas)
        self.pisah.addWidget(panel)
        self.pisah.setStretchFactor(0, 1)
        self.pisah.setStretchFactor(1, 0)
        self.pisah.setSizes([760, self._lebar_panel])
        hl.addWidget(self.pisah, 1)

    # `panel_terbuka()` mengembalikan status terbuka (dipakai `window._toggle_panel`).
    def panel_terbuka(self):
        return self._terbuka

    # `atur_panel(buka)`: membuka/menutup panel dan mengingat lebar terakhir. Bila status sama, tak
    # ada tindakan. Saat dibuka: panel ditampilkan dan ukuran splitter diatur ulang agar panel
    # kembali selebar `_lebar_panel` (bila total cukup). Saat ditutup: lebar sekarang disimpan (bila
    # lebih dari 0) lalu panel disembunyikan; kanvas otomatis mengisi ruang.
    def atur_panel(self, buka):
        """Buka / tutup panel; lebar terakhirnya diingat."""
        if buka == self._terbuka:
            return
        self._terbuka = buka
        if buka:
            self.panel.setVisible(True)
            total = sum(self.pisah.sizes())
            if total > self._lebar_panel:
                self.pisah.setSizes([total - self._lebar_panel, self._lebar_panel])
        else:
            lebar = self.pisah.sizes()[1]
            if lebar > 0:
                self._lebar_panel = lebar
            self.panel.setVisible(False)
