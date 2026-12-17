"""Pemuat font. Memasang berkas .ttf/.otf dari folder fonts di samping berkas ini (jika ada), lalu memilih
font antarmuka pertama yang tersedia dari tema.FONT_UI dan menjadikannya font aplikasi.

Font aplikasi dibutuhkan karena teks di kanvas (QGraphicsItem) tidak mengikuti stylesheet.
Panggil muat() sekali, setelah QApplication dibuat dan sebelum jendela dibangun.
"""
# Docstring: pemuat font. Memasang berkas `.ttf`/`.otf` dari folder `fonts` di samping berkas ini
# (jika ada), lalu memilih font antarmuka pertama yang tersedia dari `tema.FONT_UI` dan
# menjadikannya font aplikasi. Font aplikasi diperlukan karena teks di kanvas (QGraphicsItem) tidak
# mengikuti stylesheet. `muat()` dipanggil sekali setelah `QApplication` dibuat dan sebelum jendela
# dibangun (di proyek ini dipanggil dari `JendelaUtama.__init__`).
#
# Impor `os`, `QFontDatabase` (daftar dan pemasang font), `QApplication`, dan modul `tema`.
import os

from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication

# `FOLDER` adalah path folder `fonts` di samping berkas ini: `os.path.abspath(__file__)` memberi
# path lengkap berkas, `dirname` mengambil foldernya, dan `join` menambah "fonts".
from .. import tema

FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")


# `muat()`: bila folder `fonts` ada, tiap berkas berakhiran `.ttf`/`.otf` (diurutkan, huruf kecil
# dibandingkan) dipasang ke aplikasi lewat `addApplicationFont`. Di folder proyek ini `fonts/` tidak
# ada, sehingga langkah ini dilewati.
def muat():
    """Kembalikan nama font antarmuka yang dipakai (atau None jika tidak ada yang cocok)."""
    if os.path.isdir(FOLDER):
        for nama in sorted(os.listdir(FOLDER)):
            if nama.lower().endswith((".ttf", ".otf")):
                QFontDatabase.addApplicationFont(os.path.join(FOLDER, nama))
    ada = set(QFontDatabase.families())
    # `ada` = himpunan semua keluarga font terpasang. Untuk tiap nama di `FONT_UI` secara berurutan:
    # font pertama yang tersedia dijadikan font aplikasi (`setFamily` pada font bawaan lalu
    # `QApplication.setFont`) dan namanya dikembalikan. Bila tidak ada yang cocok, `None`
    # dikembalikan dan font bawaan sistem dipakai.
    for keluarga in tema.FONT_UI:
        if keluarga in ada:
            f = QApplication.font()
            f.setFamily(keluarga)
            QApplication.setFont(f)
            return keluarga
    return None
