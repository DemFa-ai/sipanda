"""Titik masuk aplikasi. Jalankan:  python main.py"""
# Docstring: titik masuk aplikasi, dijalankan dengan `python main.py`. Impor `ctypes` (memanggil
# fungsi sistem Windows) dan `sys`; `QSettings` dan `QApplication` dari PySide6; modul `tema`,
# `ikon` (ikon aplikasi), dan `JendelaUtama`.
import ctypes
import sys

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from app import tema
from app.antarmuka import ikon
from app.antarmuka.window import JendelaUtama


# `main()` dimulai dengan blok `try/except`: di Windows,
# `SetCurrentProcessExplicitAppUserModelID("pandapower-viz.app")` memberi identitas aplikasi sendiri
# sehingga taskbar memakai ikon aplikasi ini, bukan ikon Python. Di sistem lain fungsi
# `ctypes.windll` tidak ada dan menimbulkan pengecualian yang sengaja diabaikan (`pass`).
def main():
    try:    # di Windows, agar taskbar memakai ikon aplikasi ini, bukan ikon Python
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("pandapower-viz.app")
    except Exception:
        pass
    # Membuat objek `QApplication(sys.argv)` (wajib ada sebelum widget apa pun), memberinya nama
    # "Pandapower Viz". `QSettings("pandapower-viz", "pandapower-viz")` membaca pengaturan
    # tersimpan; tema dipulihkan dengan `tema.set_mode(...)` (nilai awal "malam"), stylesheet
    # dipasang ke seluruh aplikasi, dan ikon aplikasi dipasang.
    aplikasi = QApplication(sys.argv)
    aplikasi.setApplicationName("Pandapower Viz")
    pengaturan = QSettings("pandapower-viz", "pandapower-viz")
    tema.set_mode(pengaturan.value("tema", "malam"))
    aplikasi.setStyleSheet(tema.style())
    aplikasi.setWindowIcon(ikon.ikon_aplikasi())
    # Membuat `JendelaUtama`, menampilkannya, lalu `aplikasi.exec()` menjalankan loop peristiwa Qt
    # (program menunggu klik, ketikan, dan sebagainya) sampai jendela ditutup; `sys.exit(...)`
    # meneruskan kode keluarnya.
    jendela = JendelaUtama()
    jendela.show()
    sys.exit(aplikasi.exec())


# Blok `if __name__ == "__main__":` memanggil `main()` hanya bila berkas dijalankan langsung.
if __name__ == "__main__":
    main()
