"""Dialog "Salin parameter": pilih parameter dan komponen tujuan, lalu salin sekaligus."""
# Docstring: dialog "Salin parameter": pilih parameter dan komponen tujuan, lalu salin sekaligus.
# Impor `Qt`, widget dialog (`QCheckBox`, `QDialog`, layout, `QLabel`, `QListWidget`,
# `QListWidgetItem`, `QPushButton`), `SPEC` dari model, dan `angka_param`.
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QDialog, QHBoxLayout, QLabel, QListWidget,
                               QListWidgetItem, QPushButton, QVBoxLayout)

from ..inti.model import SPEC
from ..tema import angka_param


# Kelas `DialogSalin(QDialog)`. Konstruktor menerima `proyek`, `jenis` ("node"/"link"), `id_`
# komponen sumber, dan jendela induk. `sumber` diambil dari `nodes` atau `links`. Judul jendela dan
# lebar minimum 460 px.
class DialogSalin(QDialog):
    """Salin parameter satu komponen ke komponen sejenis (Line ke Line, Trafo ke Trafo, ...)."""

    def __init__(self, proyek, jenis, id_, induk=None):
        super().__init__(induk)
        self.proyek = proyek
        sumber = proyek.nodes[id_] if jenis == "node" else proyek.links[id_]
        self.setWindowTitle("Salin parameter")
        self.setMinimumWidth(460)

        # Tata letak vertikal dengan margin dan jarak. Judul "Salin parameter dari <nama>" bergaya
        # inline (`setStyleSheet`), keterangan kecil (objectName `kecil`, membungkus baris)
        # menjelaskan cara memakai dan bahwa bisa dibatalkan dengan Ctrl+Z.
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 20)
        lay.setSpacing(10)
        judul = QLabel(f"Salin parameter dari {sumber['label']}")
        judul.setStyleSheet("font-size:15px; font-weight:600;")
        ket = QLabel("Centang parameter yang ingin disalin, lalu pilih komponen tujuan. "
                     "Bisa dibatalkan dengan Ctrl+Z.")
        ket.setObjectName("kecil")
        ket.setWordWrap(True)
        lay.addWidget(judul)
        lay.addWidget(ket)

        # Bagian "PARAMETER YANG DISALIN": untuk tiap parameter tipe sumber di `SPEC`, nilai
        # sekarang diambil (`.get(kunci, awal)`) dan dibuat kotak centang berteks "label: nilai".
        # Aturan khusus: `setChecked(kunci != "length_km")`, jadi panjang saluran tidak dicentang
        # karena hampir selalu berbeda per saluran. Sinyal `toggled` memanggil `_segarkan`. Kotak
        # disimpan di kamus `self.cek` dan ditambahkan ke layout.
        lay.addWidget(self._seksi("PARAMETER YANG DISALIN"))
        self.cek = {}
        for kunci, label, awal in SPEC[sumber["tipe"]]:
            nilai = sumber["params"].get(kunci, awal)
            cb = QCheckBox(f"{label}:   {angka_param(nilai)}")
            # panjang saluran hampir selalu berbeda tiap saluran, jadi tidak dicentang dulu
            cb.setChecked(kunci != "length_km")
            cb.toggled.connect(self._segarkan)
            self.cek[kunci] = cb
            lay.addWidget(cb)

        # Bagian "SALIN KE": `QListWidget` setinggi minimal 170 px berisi komponen sejenis dari
        # `proyek.sejenis(id_)`. Tiap baris adalah item dengan nama (`_nama`), menyimpan id komponen
        # sebagai data tersembunyi (`UserRole`), dengan flag bisa dicentang dan status awal tidak
        # dicentang. `itemChanged` memanggil `_segarkan`.
        lay.addSpacing(4)
        lay.addWidget(self._seksi("SALIN KE"))
        self.daftar = QListWidget()
        self.daftar.setMinimumHeight(170)
        for tid in proyek.sejenis(id_):
            item = QListWidgetItem(self._nama(tid))
            item.setData(Qt.ItemDataRole.UserRole, tid)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            self.daftar.addItem(item)
        self.daftar.itemChanged.connect(self._segarkan)
        lay.addWidget(self.daftar)

        # Baris tombol Pilih semua dan Kosongkan (mengatur semua item lewat `_atur_semua`), dengan
        # `addStretch()` mendorong tombol ke kiri.
        pilih = QHBoxLayout()
        b_semua = QPushButton("Pilih semua")
        b_kosong = QPushButton("Kosongkan")
        b_semua.clicked.connect(lambda _=False: self._atur_semua(Qt.CheckState.Checked))
        b_kosong.clicked.connect(lambda _=False: self._atur_semua(Qt.CheckState.Unchecked))
        pilih.addWidget(b_semua)
        pilih.addWidget(b_kosong)
        pilih.addStretch()
        lay.addLayout(pilih)

        # Baris tombol bawah (rata kanan oleh `addStretch`): Batal (`reject()` menutup dialog dengan
        # hasil ditolak) dan Salin (objectName `utama` untuk gaya aksen, tombol bawaan yang aktif
        # ditekan Enter, `accept()` menutup dengan hasil diterima). `_segarkan()` dipanggil sekali
        # untuk keadaan awal.
        lay.addSpacing(6)
        bawah = QHBoxLayout()
        bawah.addStretch()
        b_batal = QPushButton("Batal")
        b_batal.clicked.connect(lambda _=False: self.reject())
        self.b_salin = QPushButton("Salin")
        self.b_salin.setObjectName("utama")
        self.b_salin.setDefault(True)
        self.b_salin.clicked.connect(lambda _=False: self.accept())
        bawah.addWidget(b_batal)
        bawah.addWidget(self.b_salin)
        lay.addLayout(bawah)
        self._segarkan()

    # `_seksi(teks)` (metode statis) membuat judul seksi bergaya kecil huruf kapital (objectName
    # `seksi`).
    @staticmethod
    def _seksi(teks):
        lb = QLabel(teks)
        lb.setObjectName("seksi")
        return lb

    # `_nama(tid)`: nama tujuan di daftar; untuk node cukup labelnya. Untuk saluran ditambahkan bus
    # yang disambung, mis. "Line 2    (Bus 2 – Bus 3)", agar mudah dikenali.
    def _nama(self, tid):
        """Nama tujuan; untuk saluran ditambah bus yang disambungnya agar mudah dikenali."""
        if tid in self.proyek.nodes:
            return self.proyek.nodes[tid]["label"]
        l = self.proyek.links[tid]
        a, b = self.proyek.nodes[l["dari"]]["label"], self.proyek.nodes[l["ke"]]["label"]
        return f"{l['label']}    ({a} – {b})"

    # `_atur_semua(keadaan)` mengatur status centang semua item daftar (Checked atau Unchecked).
    def _atur_semua(self, keadaan):
        for i in range(self.daftar.count()):
            self.daftar.item(i).setCheckState(keadaan)

    # `hasil()` mengembalikan `(daftar kunci parameter, daftar id tujuan)` yang dipilih pengguna:
    # kunci dari kotak yang dicentang dan id dari item daftar yang statusnya Checked (diambil dari
    # `UserRole`). Dipakai `PanelProperti` setelah dialog diterima.
    def hasil(self):
        """(daftar kunci parameter, daftar id komponen tujuan) yang dipilih."""
        kunci = [k for k, cb in self.cek.items() if cb.isChecked()]
        tujuan = []
        for i in range(self.daftar.count()):
            item = self.daftar.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                tujuan.append(item.data(Qt.ItemDataRole.UserRole))
        return kunci, tujuan

    # `_segarkan(*_)` menerima argumen apa pun dari sinyal. Tombol Salin hanya aktif bila minimal
    # satu parameter dan satu tujuan dipilih, dan teksnya berubah menjadi "Salin ke N komponen"
    # sesuai jumlah tujuan.
    def _segarkan(self, *_):
        kunci, tujuan = self.hasil()
        self.b_salin.setEnabled(bool(kunci) and bool(tujuan))
        self.b_salin.setText(f"Salin ke {len(tujuan)} komponen" if tujuan else "Salin")
