"""Jendela utama: kepala aplikasi, rel alat, kanvas, dan panel analisis di sisi kanan."""
# Docstring modul: jendela utama berisi kepala aplikasi, rel alat, kanvas, dan panel analisis di
# sisi kanan. Impor `copy` (salinan dalam), `os` (nama berkas), `datetime` (tanggal untuk laporan).
import copy
import os
from datetime import datetime

# Impor kelas Qt dari PySide6: `QBuffer`/`QIODevice` (penampung data di memori), `QSettings`
# (menyimpan pengaturan pengguna), `Qt` (konstanta), `QTimer`; `QKeySequence`/`QShortcut` (pintasan
# keyboard); widget `QApplication`, `QFileDialog` (dialog buka/simpan berkas), `QLabel`,
# `QMainWindow`, `QMenu`, `QMessageBox`, `QVBoxLayout`, `QWidget`.
from PySide6.QtCore import QBuffer, QIODevice, QSettings, Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QFileDialog, QLabel, QMainWindow,
                               QMenu, QMessageBox, QVBoxLayout, QWidget)

# Impor internal: `tema`; `analisis`, `contoh`, `engine` dan kelas `Proyek` serta `Riwayat` dari
# lapisan inti; `huruf` (pemuat font); `Canvas`; `ALAT`, `Kepala`, `RelAlat` dari `komponen`;
# `LembarVisualisasi`, `PanelProperti`, `PanelSamping` dari `panels`. Titik tunggal (`.`) berarti
# modul di paket yang sama.
from .. import tema
from ..inti import analisis, contoh, engine
from ..inti.model import Proyek
from ..inti.riwayat import Riwayat
from . import huruf
from .canvas import Canvas
from .komponen import ALAT, Kepala, RelAlat
from .panels import LembarVisualisasi, PanelProperti, PanelSamping

# `_png_base64(gambar, lebar_maks=1800)` mengubah gambar (`QImage`) menjadi teks base64 PNG agar
# bisa ditanam di laporan HTML. Bila tidak ada gambar, hasil kosong. Gambar yang lebih lebar dari
# 1800 px diperkecil halus (`scaledToWidth` dengan `SmoothTransformation`). Gambar disimpan ke
# `QBuffer` di memori dalam format PNG, lalu data biner diubah ke base64 dan didekode menjadi teks
# ASCII.
def _png_base64(gambar, lebar_maks=1800):
    """QImage -> teks base64 (PNG), untuk ditanam di laporan HTML. Kosong jika tidak ada gambar."""
    if gambar is None:
        return ""
    if gambar.width() > lebar_maks:
        gambar = gambar.scaledToWidth(lebar_maks, Qt.TransformationMode.SmoothTransformation)
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    gambar.save(buf, "PNG")
    return bytes(buf.data().toBase64()).decode("ascii")


# `CONTOH` memetakan kode contoh ("3bus", "radial", "ring") ke fungsi pengisinya di `contoh.py`.
# `BULAN` adalah nama bulan bahasa Indonesia untuk tanggal pada laporan (karena nama bulan bawaan
# mengikuti bahasa sistem).
CONTOH = {"3bus": contoh.isi_3bus, "radial": contoh.isi_radial, "ring": contoh.isi_ring}
BULAN = ("Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus",
         "September", "Oktober", "November", "Desember")


# Kelas `JendelaUtama` turunan `QMainWindow`. `super().__init__()` menjalankan konstruktor induk.
# `huruf.muat()` memuat font aplikasi (pemanggilan ini ada di sini, bukan di `main.py`). Ukuran
# jendela: `tersedia` = area layar yang bisa dipakai; lebar maksimum 1400 px atau 94 % layar, tinggi
# 880 px atau 92 % layar, lalu `resize` dan `move` memusatkan jendela di layar (`//` pembagian
# bulat). `setMinimumSize` menetapkan ukuran minimum.
class JendelaUtama(QMainWindow):
    def __init__(self):
        super().__init__()
        huruf.muat()
        tersedia = self.screen().availableGeometry()
        lebar = min(1400, int(tersedia.width() * 0.94))
        tinggi = min(880, int(tersedia.height() * 0.92))
        self.resize(lebar, tinggi)
        self.move(tersedia.x() + (tersedia.width() - lebar) // 2,
                  tersedia.y() + (tersedia.height() - tinggi) // 2)
        self.setMinimumSize(min(1180, lebar), min(620, tinggi))
        # Atribut keadaan: `proyek` (model data), `path` (berkas aktif, `None` bila baru), `kotor`
        # (ada perubahan belum tersimpan), `laporan` (analisis terakhir), `riwayat`, dan
        # `_tersimpan` (keadaan saat terakhir disimpan/dimuat). `_waktu_riwayat` adalah `QTimer`
        # sekali jalan (`setSingleShot`) berinterval 500 ms yang memanggil `_catat_riwayat`:
        # perubahan beruntun digabung menjadi satu langkah undo.
        self.proyek = Proyek()
        self.path = None
        self.kotor = False      # ada perubahan yang belum disimpan
        self.laporan = None     # hasil analisis terakhir
        self.riwayat = Riwayat()    # untuk Urungkan / Ulangi
        self._tersimpan = None      # keadaan saat terakhir disimpan atau dimuat
        self._waktu_riwayat = QTimer(self)   # gabungkan perubahan beruntun jadi satu langkah
        self._waktu_riwayat.setSingleShot(True)
        self._waktu_riwayat.setInterval(500)
        self._waktu_riwayat.timeout.connect(self._catat_riwayat)

        # Membuat bagian-bagian UI: `Canvas(proyek)`, `PanelProperti(proyek)`, `Kepala()` (header),
        # `RelAlat()` (toolbar kiri). Lalu `PanelSamping` (panel analisis, menerima panel properti
        # sebagai tab) dan `LembarVisualisasi` yang menyatukan rel, kanvas, dan panel menjadi satu
        # lembar kerja.
        self.canvas = Canvas(self.proyek)
        self.properti = PanelProperti(self.proyek)
        self.kepala = Kepala()
        self.rel = RelAlat()

        # Satu lembar kerja: kanvas dengan jendela analisis di sisi kanan
        self.panel = PanelSamping(self.proyek, self.properti)
        self.lembar = LembarVisualisasi(self.rel, self.canvas, self.panel)

        # Menyusun tata letak: `pusat` adalah widget tengah dengan `QVBoxLayout` (susunan vertikal)
        # tanpa margin dan jarak. Kepala ditaruh di atas dan lembar di bawah dengan faktor regang 1
        # (menempati sisa ruang). `setCentralWidget` memasangnya. `lbl_ringkas` adalah label
        # permanen di bilah status (menampilkan ringkasan "3 bus, 2 line, ...").
        pusat = QWidget()
        vl = QVBoxLayout(pusat)
        vl.setContentsMargins(0, 0, 0, 0)
        vl.setSpacing(0)
        vl.addWidget(self.kepala)
        vl.addWidget(self.lembar, 1)
        self.setCentralWidget(pusat)

        self.lbl_ringkas = QLabel()
        self.statusBar().addPermanentWidget(self.lbl_ringkas)
        self.statusBar().setSizeGripEnabled(False)

        # Inisialisasi akhir: membuat menu Contoh dan Ekspor, pintasan, menyambungkan sinyal,
        # menerapkan tema ke kanvas, mengisi judul jendela dan ringkasan, serta mereset riwayat dari
        # keadaan awal. Pengaturan `panel_terbuka` dibaca dari `QSettings` (nilai awal `True`) untuk
        # membuka/menutup panel; `simpan=False` agar tidak menulis balik. Pesan awal di bilah
        # status.
        self._buat_menu_contoh()
        self._buat_menu_ekspor()
        self._buat_pintasan()
        self._sambungkan()
        self.canvas.terapkan_tema()
        self._judul()
        self._ringkas()
        self._reset_riwayat()
        pengaturan = QSettings("pandapower-viz", "pandapower-viz")
        self._atur_panel(pengaturan.value("panel_terbuka", True, type=bool), simpan=False)
        self.statusBar().showMessage("Siap. Mulai dari tombol Contoh, atau pasang Grid dan Bus.")

    # `_buat_menu_contoh()`: membuat `QMenu` berisi tiga contoh. Tiap `QAction` menyambung sinyal
    # `triggered` ke `_contoh_kode(k)`; `lambda _=False, k=kode: ...` memakai argumen bawaan
    # `k=kode` supaya setiap lambda mengingat kodenya sendiri (jebakan umum Python pada lambda dalam
    # loop). Menu dipasang ke tombol Contoh di kepala.
    # ── menu contoh dan pintasan ──────────────────────────────────────────
    def _buat_menu_contoh(self):
        self.menu_contoh = QMenu(self)
        for teks, kode in (("Jaringan 3 bus sederhana", "3bus"),
                           ("Radial dengan trafo", "radial"),
                           ("Ring 3 bus", "ring")):
            aksi = self.menu_contoh.addAction(teks)
            aksi.triggered.connect(lambda _=False, k=kode: self._contoh_kode(k))
        self.kepala.btn_contoh.setMenu(self.menu_contoh)

    # `_buat_menu_ekspor()`: menu Ekspor berisi tiga aksi (laporan HTML/teks, gambar latar putih,
    # gambar sesuai tema) dan satu pemisah (`(None, None)` menandai separator). Tiap aksi menyambung
    # ke fungsinya; teks menu memuat pintasan (Ctrl+E dll.) sebagai petunjuk.
    def _buat_menu_ekspor(self):
        self.menu_ekspor = QMenu(self)
        for teks, fungsi in (
                ("Laporan analisis (HTML / teks)…    Ctrl+E", self._ekspor),
                (None, None),
                ("Gambar diagram, latar putih…    Ctrl+Shift+E", lambda: self._ekspor_gambar(True)),
                ("Gambar diagram, sesuai tema layar…", lambda: self._ekspor_gambar(False))):
            if teks is None:
                self.menu_ekspor.addSeparator()
                continue
            aksi = self.menu_ekspor.addAction(teks)
            aksi.triggered.connect(lambda _=False, f=fungsi: f())
        self.kepala.btn_ekspor.setMenu(self.menu_ekspor)

    # `_pintasan(kunci, fungsi)` membuat satu pintasan keyboard (`QShortcut`) untuk jendela ini yang
    # memanggil `fungsi` saat ditekan.
    def _pintasan(self, kunci, fungsi):
        s = QShortcut(QKeySequence(kunci), self)
        s.activated.connect(fungsi)

    # `_buat_pintasan()` mendaftarkan semua pintasan: Ctrl+N Baru, Ctrl+O Buka, Ctrl+Z urungkan,
    # Ctrl+Shift+Z dan Ctrl+Y ulangi, Ctrl+S simpan, Ctrl+E ekspor laporan, Ctrl+Shift+E ekspor
    # gambar, Ctrl+T ganti tema, F4 buka/tutup panel, F5 jalankan. Baris 185-186: tombol angka 1
    # sampai 7 memilih alat gambar sesuai urutan daftar `ALAT` di rel kiri (`enumerate` memberi
    # indeks).
    def _buat_pintasan(self):
        for kunci, fungsi in (("Ctrl+N", self._baru), ("Ctrl+O", self._buka),
                              ("Ctrl+Z", self._urungkan), ("Ctrl+Shift+Z", self._ulangi),
                              ("Ctrl+Y", self._ulangi),
                              ("Ctrl+S", self._simpan), ("Ctrl+E", self._ekspor),
                              ("Ctrl+Shift+E", lambda: self._ekspor_gambar(True)),
                              ("Ctrl+T", self._ganti_tema), ("F4", self._toggle_panel),
                              ("F5", self._run)):
            self._pintasan(kunci, fungsi)
        # angka 1..7 memilih alat gambar sesuai urutan di rel kiri
        for i, (_teks, _ikon, mode, _petunjuk) in enumerate(ALAT):
            self._pintasan(str(i + 1), lambda m=mode: self.canvas.set_mode(m))

    # `_sambungkan()` menghubungkan sinyal ke slot (mekanisme Qt: sinyal dipancarkan komponen, slot
    # adalah fungsi penerima). Dari kanvas: `pesan` ke bilah status; `node_dipilih`/`link_dipilih`
    # ke `_pilih`; `tidak_ada_pilihan`; `minta_properti` (klik ganda); `berubah` (struktur berubah)
    # ke `_model_berubah`; `posisi_berubah` hanya menandai kotor; `mode_berubah` memperbarui rel;
    # `minta_contoh` dari kartu kanvas kosong. Dari panel properti: `berubah` dan
    # `parameter_disalin`. Dari rel: `alat_dipilih` ke `canvas.set_mode` dan `hapus_diminta` ke
    # `canvas.hapus_terpilih`.
    def _sambungkan(self):
        c, k = self.canvas, self.kepala
        c.pesan.connect(self.statusBar().showMessage)
        c.node_dipilih.connect(lambda i: self._pilih("node", i))
        c.link_dipilih.connect(lambda i: self._pilih("link", i))
        c.tidak_ada_pilihan.connect(self._lepas_pilihan)
        c.minta_properti.connect(self._buka_properti)
        c.berubah.connect(self._model_berubah)
        c.posisi_berubah.connect(self._tandai_kotor)
        c.mode_berubah.connect(self.rel.pilih)
        c.minta_contoh.connect(self._contoh_kode)
        self.properti.berubah.connect(self._properti_berubah)
        self.rel.alat_dipilih.connect(c.set_mode)
        self.rel.hapus_diminta.connect(c.hapus_terpilih)
        self.properti.parameter_disalin.connect(self._parameter_disalin)

        # Sambungan tombol di kepala: tombol panel (buka/tutup), tombol tutup di panel, Urungkan,
        # Ulangi, Baru, Buka, Simpan, Tema, dan Run. Lambda dengan `_=False` menampung argumen
        # `checked` yang dikirim sinyal `clicked` agar tidak masuk ke fungsi.
        # jendela analisis: tombol di kepala dan tombol tutup di panelnya
        k.btn_panel.clicked.connect(lambda _=False: self._toggle_panel())
        self.panel.tutup_diminta.connect(lambda: self._atur_panel(False))

        k.btn_urungkan.clicked.connect(lambda _=False: self._urungkan())
        k.btn_ulangi.clicked.connect(lambda _=False: self._ulangi())
        k.btn_baru.clicked.connect(lambda _=False: self._baru())
        k.btn_buka.clicked.connect(lambda _=False: self._buka())
        k.btn_simpan.clicked.connect(lambda _=False: self._simpan())
        k.btn_tema.clicked.connect(lambda _=False: self._ganti_tema())
        k.btn_run.clicked.connect(lambda _=False: self._run())

    # Pemilihan komponen. `_pilih(jenis, id_)` menampilkan properti komponen di panel dan berpindah
    # ke tab Komponen. `_lepas_pilihan()` mengosongkan properti. `_buka_properti()` dipanggil saat
    # klik ganda: membuka panel (bila tertutup) dan pindah ke tab Komponen.
    # ── panel analisis ────────────────────────────────────────────────────
    def _pilih(self, jenis, id_):
        self.properti.tampilkan(jenis, id_)
        self.panel.pilih_komponen()

    def _lepas_pilihan(self):
        self.properti.kosongkan()
        self.panel.lepas_komponen()

    def _buka_properti(self):
        """Klik ganda pada komponen: buka panel di tab Komponen."""
        self._atur_panel(True)
        self.panel.pilih_komponen()

    # `_atur_panel(buka, simpan)` membuka/menutup panel analisis lewat `LembarVisualisasi`,
    # memperbarui tombol di kepala, dan (jika `simpan`) menyimpan pilihan ke `QSettings` agar
    # diingat saat aplikasi dibuka lagi. `_toggle_panel()` membalik keadaan sekarang dan menampilkan
    # pesan di bilah status.
    def _atur_panel(self, buka, simpan=True):
        self.lembar.atur_panel(buka)
        self.kepala.set_panel_aktif(buka)
        if simpan:
            QSettings("pandapower-viz", "pandapower-viz").setValue("panel_terbuka", buka)

    def _toggle_panel(self):
        buka = not self.lembar.panel_terbuka()
        self._atur_panel(buka)
        self.statusBar().showMessage("Panel analisis dibuka. [F4]" if buka else
                                     "Panel analisis ditutup. Tekan F4 untuk membukanya lagi.")

    # `_ringkas()` mengisi label bilah status dengan `Proyek.ringkas_teks()`.
    def _ringkas(self):
        self.lbl_ringkas.setText(self.proyek.ringkas_teks())

    # `_ganti_tema()`: `tema.set_mode(tema.mode_lain())` berganti malam/terang,
    # `setStyleSheet(tema.style())` menerapkan stylesheet baru ke seluruh aplikasi, pilihan disimpan
    # ke `QSettings`, lalu semua bagian yang menggambar sendiri (kepala, rel, kanvas, properti,
    # panel) diminta menerapkan tema (`terapkan_tema`/`segarkan`).
    # ── tema ──────────────────────────────────────────────────────────────
    def _ganti_tema(self):
        tema.set_mode(tema.mode_lain())
        QApplication.instance().setStyleSheet(tema.style())
        QSettings("pandapower-viz", "pandapower-viz").setValue("tema", tema.mode())
        self.kepala.terapkan_tema()
        self.rel.terapkan_tema()
        self.canvas.terapkan_tema()
        self.properti.segarkan()
        self.panel.segarkan()

    # Reaksi perubahan. `_hapus_hasil()` membersihkan hasil lama di kanvas, panel, properti, dan
    # `laporan` (hasil menjadi tidak valid begitu model berubah). `_model_berubah()` = hapus hasil,
    # tandai kotor, perbarui ringkasan. `_properti_berubah(jenis, id_)` menyegarkan gambar node atau
    # link yang parameternya diubah, lalu memanggil `_model_berubah`.
    # ── reaksi perubahan ──────────────────────────────────────────────────
    def _hapus_hasil(self):
        self.canvas.hapus_hasil()
        self.panel.kosongkan()
        self.properti.set_hasil({})
        self.laporan = None

    def _model_berubah(self):
        self._hapus_hasil()
        self._tandai_kotor()
        self._ringkas()

    def _properti_berubah(self, jenis, id_):
        if jenis == "node":
            self.canvas.segarkan_node(id_)
        else:
            self.canvas.segarkan_link(id_)
        self._model_berubah()

    # `_tandai_kotor()` memulai ulang timer riwayat dan, jika sebelumnya belum kotor, menandai
    # `kotor=True` lalu memperbarui judul. `_judul()` menyusun judul jendela dari nama berkas (atau
    # "tanpa nama") dengan tanda `*` bila kotor, serta memperbarui chip nama berkas di kepala.
    def _tandai_kotor(self):
        self._waktu_riwayat.start()      # catat langkah setelah perubahan berhenti sebentar
        if not self.kotor:
            self.kotor = True
            self._judul()

    def _judul(self):
        nama = os.path.basename(self.path) if self.path else "tanpa nama"
        self.setWindowTitle(f"Pandapower Visualization — {nama}{' *' if self.kotor else ''}")
        self.kepala.set_berkas(nama, self.kotor)

    # `_muat_ulang(fit=True)` dipakai setelah Baru, Buka, atau Contoh: kanvas membangun ulang
    # gambarnya dari model (`muat_dari_model`), pilihan dilepas, hasil lama dihapus, dan bila `fit`
    # kanvas diperbesar/dikecilkan agar seluruh diagram terlihat. Status `kotor` dikembalikan ke
    # `False`, judul dan ringkasan diperbarui, dan riwayat dimulai baru.
    def _muat_ulang(self, fit=True):
        self.canvas.muat_dari_model()
        self._lepas_pilihan()
        self._hapus_hasil()
        if fit:
            self.canvas.fit()
        self.kotor = False
        self._judul()
        self._ringkas()
        self._reset_riwayat()

    # `_reset_riwayat()` memulai riwayat dari keadaan sekarang: timer dihentikan,
    # `riwayat.mulai(proyek.to_dict())`, `_tersimpan` diisi salinan keadaan awal (pembanding "belum
    # tersimpan"), dan status tombol undo/redo diperbarui.
    # ── urungkan / ulangi ─────────────────────────────────────────────────
    def _reset_riwayat(self):
        """Mulai riwayat baru dari keadaan sekarang (setelah Baru, Buka, Contoh)."""
        self._waktu_riwayat.stop()
        self.riwayat.mulai(self.proyek.to_dict())
        self._tersimpan = copy.deepcopy(self.riwayat.kini)
        self._tombol_riwayat()

    # `_catat_riwayat()` dipanggil timer 500 ms setelah perubahan berhenti. Mencatat keadaan baru ke
    # `Riwayat`. Lalu `kotor` dihitung ulang dengan membandingkan keadaan sekarang dengan keadaan
    # tersimpan: bila pengguna mengurungkan kembali ke keadaan tersimpan, tanda `*` hilang. Tombol
    # diperbarui.
    def _catat_riwayat(self):
        self._waktu_riwayat.stop()
        self.riwayat.catat(self.proyek.to_dict())
        # kembali ke keadaan yang tersimpan berarti tidak ada lagi perubahan (tanda * hilang)
        kotor = self.riwayat.kini != self._tersimpan
        if kotor != self.kotor:
            self.kotor = kotor
            self._judul()
        self._tombol_riwayat()

    # `_siapkan_riwayat()`: bila masih ada perubahan menunggu di timer (belum tercatat), catat dulu
    # supaya tidak hilang saat undo atau simpan. `_tombol_riwayat()` mengaktifkan tombol
    # Urungkan/Ulangi (`setEnabled`) sesuai `bisa_undo`/`bisa_redo`.
    def _siapkan_riwayat(self):
        """Catat dulu perubahan yang masih menunggu, supaya tidak hilang saat urungkan."""
        if self._waktu_riwayat.isActive():
            self._catat_riwayat()

    def _tombol_riwayat(self):
        self.kepala.btn_urungkan.setEnabled(self.riwayat.bisa_undo())
        self.kepala.btn_ulangi.setEnabled(self.riwayat.bisa_redo())

    # `_muat_keadaan(data)` memuat keadaan hasil undo/redo: `proyek.isi_dari(data)`, kanvas digambar
    # ulang, pilihan dan hasil dihapus, `kotor` dihitung terhadap `_tersimpan`, lalu judul,
    # ringkasan, dan tombol diperbarui.
    def _muat_keadaan(self, data):
        self.proyek.isi_dari(data)
        self.canvas.muat_dari_model()
        self._lepas_pilihan()
        self._hapus_hasil()
        self.kotor = self.riwayat.kini != self._tersimpan
        self._judul()
        self._ringkas()
        self._tombol_riwayat()

    # `_urungkan()` mencatat perubahan tertunda, meminta `riwayat.undo()`. Jika `None`, tampil pesan
    # "Tidak ada langkah yang bisa diurungkan" di bilah status; jika ada, dimuat dan kanvas
    # menampilkan toast pemberitahuan. `_ulangi()` identik untuk redo.
    def _urungkan(self):
        self._siapkan_riwayat()
        data = self.riwayat.undo()
        if data is None:
            self.statusBar().showMessage("Tidak ada langkah yang bisa diurungkan.")
            return
        self._muat_keadaan(data)
        self.canvas.kabar("Diurungkan. Ctrl+Shift+Z untuk mengulangi.")

    def _ulangi(self):
        self._siapkan_riwayat()
        data = self.riwayat.redo()
        if data is None:
            self.statusBar().showMessage("Tidak ada langkah yang bisa diulangi.")
            return
        self._muat_keadaan(data)
        self.canvas.kabar("Diulangi.")

    # `_parameter_disalin(jumlah, n_param)` adalah slot untuk sinyal `parameter_disalin`:
    # menampilkan toast berapa parameter disalin ke berapa komponen, atau "Nilainya sudah sama" bila
    # tidak ada yang berubah.
    def _parameter_disalin(self, jumlah, n_param):
        if jumlah:
            self.canvas.kabar(f"{n_param} parameter disalin ke {jumlah} komponen. "
                              "Ctrl+Z untuk membatalkan.")
        else:
            self.canvas.kabar("Nilainya sudah sama, tidak ada yang berubah.")

    # `_boleh_lanjut()` dipanggil sebelum aksi yang menghapus pekerjaan. Jika tidak ada perubahan
    # atau proyek kosong, langsung boleh. Jika tidak, tampil dialog `QMessageBox.question` dengan
    # tiga tombol (Save, Discard, Cancel; digabung dengan operator `|`). Cancel mengembalikan
    # `False`; Save memanggil `_simpan()` dan mengembalikan hasilnya; Discard mengembalikan `True`.
    # ── file ──────────────────────────────────────────────────────────────
    def _boleh_lanjut(self):
        """Tanya simpan jika ada perubahan. False jika pengguna membatalkan."""
        if not self.kotor or not self.proyek.nodes:
            return True
        tombol = QMessageBox.StandardButton
        j = QMessageBox.question(
            self, "Perubahan belum disimpan", "Simpan perubahan sebelum melanjutkan?",
            tombol.Save | tombol.Discard | tombol.Cancel)
        if j == tombol.Cancel:
            return False
        if j == tombol.Save:
            return self._simpan()
        return True

    # `closeEvent(e)` adalah event Qt saat jendela ditutup. Bila boleh lanjut, `e.accept()` (tutup),
    # jika tidak `e.ignore()` (batal menutup).
    def closeEvent(self, e):
        if self._boleh_lanjut():
            e.accept()
        else:
            e.ignore()

    # `_baru()`: setelah konfirmasi, proyek dikosongkan, `path=None`, dan `_muat_ulang(fit=False)`.
    # `_contoh_kode(kode)` mencari fungsi di `CONTOH`. `_contoh(isi)`: setelah konfirmasi, memanggil
    # fungsi pengisi (mis. `isi_3bus(proyek)`), `path=None` karena belum disimpan, memuat ulang, dan
    # menampilkan pesan bahwa contoh dimuat dan perlu menekan Run.
    def _baru(self):
        if not self._boleh_lanjut():
            return
        self.proyek.kosongkan()
        self.path = None
        self._muat_ulang(fit=False)

    def _contoh_kode(self, kode):
        isi = CONTOH.get(kode)
        if isi is not None:
            self._contoh(isi)

    def _contoh(self, isi):
        if not self._boleh_lanjut():
            return
        isi(self.proyek)
        self.path = None
        self._muat_ulang()
        self.statusBar().showMessage("Contoh dimuat. Tekan Run (F5) untuk menghitung.")

    # `_buka()`: konfirmasi, lalu `QFileDialog.getOpenFileName` menampilkan dialog pilih berkas JSON
    # (mengembalikan path dan filter; `_` mengabaikan filter). Jika dibatalkan (`path` kosong),
    # keluar. `proyek.buka(path)` dibungkus `try/except`: bila gagal (mis. file rusak atau versi
    # terlalu baru, `ValueError` dari `_migrasi`), dialog error. Jika sukses, `path` disimpan dan
    # tampilan dimuat ulang.
    def _buka(self):
        if not self._boleh_lanjut():
            return
        path, _ = QFileDialog.getOpenFileName(self, "Buka proyek", "contoh",
                                              "Proyek JSON (*.json)")
        if not path:
            return
        try:
            self.proyek.buka(path)
        except Exception as e:
            QMessageBox.critical(self, "Gagal membuka", f"File tidak bisa dibaca:\n{e}")
            return
        self.path = path
        self._muat_ulang()

    # `_simpan()` mengembalikan `True` bila tersimpan. Mencatat perubahan tertunda dulu. Bila belum
    # ada path, tampil dialog "Simpan sebagai" (dibatalkan: `False`). `proyek.simpan(path)` dalam
    # `try`; gagal menampilkan galat. Jika sukses: `_tersimpan` diperbarui, `kotor=False`, judul
    # diperbarui, pesan "Tersimpan: ..." di bilah status.
    def _simpan(self):
        """Kembalikan True jika tersimpan."""
        self._siapkan_riwayat()
        if not self.path:
            path, _ = QFileDialog.getSaveFileName(self, "Simpan proyek", "contoh/proyek.json",
                                                  "Proyek JSON (*.json)")
            if not path:
                return False
            self.path = path
        try:
            self.proyek.simpan(self.path)
        except Exception as e:
            QMessageBox.critical(self, "Gagal menyimpan", str(e))
            return False
        self._tersimpan = copy.deepcopy(self.riwayat.kini)
        self.kotor = False
        self._judul()
        self.statusBar().showMessage(f"Tersimpan: {self.path}")
        return True

    # `_nama_proyek()` mengambil nama berkas tanpa folder dan ekstensi
    # (`os.path.splitext(os.path.basename(...))[0]`) atau "jaringan" bila belum disimpan; dipakai
    # untuk nama berkas ekspor.
    def _nama_proyek(self):
        return os.path.splitext(os.path.basename(self.path))[0] if self.path else "jaringan"

    # `_ekspor_gambar(latar_putih)`: menolak jika kanvas kosong. Dialog simpan menawarkan PNG atau
    # JPG. Bila nama tak punya ekstensi gambar, ditambahkan sesuai filter yang dipilih.
    # `canvas.gambar_diagram(latar_putih)` merender diagram ke `QImage`. PNG disimpan dengan
    # kualitas bawaan (`-1`), JPG dengan kualitas 95. Jika gagal, tampil galat; jika sukses, pesan
    # di bilah status.
    def _ekspor_gambar(self, latar_putih):
        if not self.proyek.nodes:
            QMessageBox.information(self, "Kanvas masih kosong",
                                    "Gambar jaringan terlebih dulu, lalu ekspor.")
            return
        path, filt = QFileDialog.getSaveFileName(
            self, "Ekspor gambar diagram", f"diagram_{self._nama_proyek()}.png",
            "Gambar PNG (*.png);;Gambar JPG (*.jpg *.jpeg)")
        if not path:
            return
        if not path.lower().endswith((".png", ".jpg", ".jpeg")):
            path += ".jpg" if "jpg" in filt else ".png"
        gambar = self.canvas.gambar_diagram(latar_putih)
        format_, mutu = ("PNG", -1) if path.lower().endswith(".png") else ("JPG", 95)
        if gambar is None or not gambar.save(path, format_, mutu):
            QMessageBox.critical(self, "Gagal mengekspor",
                                 f"Gambar tidak bisa disimpan ke:\n{path}")
            return
        self.statusBar().showMessage(f"Gambar tersimpan: {path}")

    # `_ekspor()` mengekspor laporan analisis: wajib sudah ada `laporan` (sudah Run). Dialog simpan
    # menawarkan HTML atau teks biasa dengan nama bawaan `laporan_<proyek>.html`.
    def _ekspor(self):
        if self.laporan is None:
            QMessageBox.information(self, "Belum ada hasil",
                                    "Jalankan power flow dulu (Run / F5), lalu ekspor.")
            return
        nama = self._nama_proyek()
        path, filt = QFileDialog.getSaveFileName(
            self, "Ekspor laporan", f"laporan_{nama}.html",
            "Laporan HTML (*.html);;Teks biasa (*.txt)")
        if not path:
            return
        # Isi berkas dibuat sesuai format: jika `.txt`, `analisis.ke_teks`. Jika HTML: tanggal
        # dirangkai dengan nama bulan Indonesia (`BULAN[t.month - 1]`, jam format `%H.%M`), diagram
        # dirender latar putih lalu diubah base64, dan `analisis.ke_html(..., terang=True, ...)`
        # menghasilkan HTML bermode terang agar enak dicetak. Isi ditulis ke berkas UTF-8; galat
        # ditampilkan di dialog.
        judul = f"Laporan analisis jaringan: {nama}"
        try:
            if path.lower().endswith(".txt") or "txt" in filt:
                isi = analisis.ke_teks(self.laporan, judul)
            else:
                t = datetime.now()
                waktu = f"{t.day} {BULAN[t.month - 1]} {t.year}, {t:%H.%M}"
                png = _png_base64(self.canvas.gambar_diagram(True))
                isi = analisis.ke_html(self.laporan, judul, terang=True, waktu=waktu,
                                       gambar_png=png)
            with open(path, "w", encoding="utf-8") as f:
                f.write(isi)
        except Exception as e:
            QMessageBox.critical(self, "Gagal mengekspor", str(e))
            return
        self.statusBar().showMessage(f"Laporan tersimpan: {path}")

    # `_run()` adalah inti alur Run (F5). `engine.jalankan(proyek)` mengembalikan `(ok, pesan,
    # hasil)`; pengecualian tak terduga ditampilkan di dialog. Bila `ok` salah (validasi gagal atau
    # tak konvergen): hasil lama dihapus, panel menampilkan pesan galat, panel dibuka (tanpa
    # menyimpan pilihan), dan dialog peringatan muncul.
    # ── power flow ────────────────────────────────────────────────────────
    def _run(self):
        try:
            ok, pesan, hasil = engine.jalankan(self.proyek)
        except Exception as e:
            QMessageBox.critical(self, "Kesalahan", str(e))
            return
        if not ok:
            self._hapus_hasil()
            self.panel.tampilkan_error(pesan)
            self._atur_panel(True, simpan=False)
            QMessageBox.warning(self, "Belum bisa dijalankan", pesan)
            return
        # Bila sukses: (1) `analisis.analisis` membuat `Laporan`; (2) `canvas.tampilkan_hasil`
        # mewarnai diagram dan menampilkan angka; (3) `properti.set_hasil` memberi hasil ke panel
        # properti; (4) `panel.tampilkan` mengisi panel analisis; (5) tab Ringkasan dipilih; (6)
        # panel dibuka; (7) bilah status menampilkan pesan dan ringkasan jaringan.
        self.laporan = analisis.analisis(self.proyek, hasil)
        self.canvas.tampilkan_hasil(hasil)
        self.properti.set_hasil(hasil)
        self.panel.tampilkan(self.laporan, hasil, self.proyek)
        self.panel.tab.setCurrentIndex(self.panel.TAB_RINGKASAN)
        self._atur_panel(True, simpan=False)
        self.statusBar().showMessage(f"{pesan} · {self.proyek.ringkas_teks()}")
