"""Riwayat perubahan untuk Urungkan (Ctrl+Z) dan Ulangi (Ctrl+Shift+Z).

Tanpa GUI, jadi bisa dites langsung. Yang disimpan adalah salinan utuh data proyek
(Proyek.to_dict()) setiap kali ada perubahan, bukan daftar perintah. Cara ini sederhana
dan tidak bisa "tidak sinkron": mengurungkan berarti memuat kembali keadaan sebelumnya.
"""
# Docstring modul. Riwayat untuk Urungkan (Ctrl+Z) dan Ulangi (Ctrl+Shift+Z). Strateginya sederhana:
# yang disimpan adalah salinan utuh `Proyek.to_dict()` tiap kali ada perubahan, bukan daftar
# perintah. Keuntungannya: tidak mungkin "tidak sinkron", karena mengurungkan berarti memuat ulang
# keadaan sebelumnya.
#
# Mengimpor `copy` untuk `copy.deepcopy` (salinan dalam: kamus bersarang ikut tersalin, sehingga
# perubahan nanti tidak merusak riwayat).
import copy


# Kelas `Riwayat`. Konstruktor menerima `batas` (jumlah langkah maksimum, default 100). Ada tiga
# penyimpan: `_undo` (tumpukan keadaan sebelumnya), `_redo` (tumpukan keadaan yang baru diurungkan),
# dan `_kini` (keadaan sekarang, awalnya `None`).
class Riwayat:
    def __init__(self, batas=100):
        self.batas = batas      # jumlah langkah urungkan yang disimpan
        self._undo = []         # keadaan sebelum keadaan sekarang
        self._redo = []         # keadaan yang baru saja diurungkan
        self._kini = None

    # `@property` membuat `kini` bisa dibaca seperti atribut (`riwayat.kini`) tanpa tanda kurung,
    # tetapi tidak bisa ditimpa dari luar. Dipakai `window.py` untuk membandingkan dengan keadaan
    # yang terakhir disimpan (penanda "belum tersimpan").
    @property
    def kini(self):
        return self._kini

    # `mulai(keadaan)` memulai riwayat baru (saat Baru, Buka, atau Contoh): kedua tumpukan
    # dikosongkan dan keadaan sekarang diisi salinan dalam dari `keadaan`.
    def mulai(self, keadaan):
        """Mulai riwayat baru (saat Baru, Buka, atau memuat Contoh)."""
        self._undo.clear()
        self._redo.clear()
        self._kini = copy.deepcopy(keadaan)

    # `catat(keadaan)` mencatat perubahan. Jika sudah ada keadaan sekarang dan isinya sama persis
    # (`==` membandingkan kamus), tidak dicatat dan mengembalikan `False`. Jika berbeda: keadaan
    # lama didorong ke `_undo` (baris 51-52); bila melebihi `batas` entri paling lama dibuang (`del
    # self._undo[0]`). Keadaan baru disalin dan dijadikan sekarang, lalu `_redo` dikosongkan karena
    # perubahan baru memutus jalur "ulangi" (perilaku standar editor). Mengembalikan `True`.
    def catat(self, keadaan):
        """Catat keadaan baru. Kembali True jika berbeda dari keadaan sekarang."""
        if self._kini is not None and keadaan == self._kini:
            return False
        if self._kini is not None:
            self._undo.append(self._kini)
            if len(self._undo) > self.batas:
                del self._undo[0]
        self._kini = copy.deepcopy(keadaan)
        self._redo.clear()      # perubahan baru menghapus jalur "ulangi"
        return True

    # `bisa_undo()` dan `bisa_redo()` mengembalikan `True` jika tumpukannya tidak kosong
    # (`bool(list)`). Dipakai untuk mengaktifkan atau menonaktifkan tombol di header.
    def bisa_undo(self):
        return bool(self._undo)

    def bisa_redo(self):
        return bool(self._redo)

    # `undo()` mundur satu langkah. Jika tidak ada yang bisa diurungkan, mengembalikan `None`. Jika
    # ada: keadaan sekarang dipindah ke `_redo`, keadaan terakhir dari `_undo` diambil (`pop`)
    # menjadi sekarang, dan salinannya dikembalikan agar pemanggil memuatnya ke `Proyek`.
    def undo(self):
        """Mundur satu langkah. Kembalikan keadaan yang harus dimuat, atau None."""
        if not self._undo:
            return None
        self._redo.append(self._kini)
        self._kini = self._undo.pop()
        return copy.deepcopy(self._kini)

    # `redo()` kebalikannya: keadaan sekarang masuk `_undo`, keadaan teratas `_redo` menjadi
    # sekarang dan dikembalikan. Mengembalikan `None` bila tidak ada.
    def redo(self):
        """Maju satu langkah. Kembalikan keadaan yang harus dimuat, atau None."""
        if not self._redo:
            return None
        self._undo.append(self._kini)
        self._kini = self._redo.pop()
        return copy.deepcopy(self._kini)
