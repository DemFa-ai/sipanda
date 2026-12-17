"""Runner untuk menjalankan seluruh rangkaian tes otomatis.

Jalankan dari direktori utama:
    python -m tests
"""
# Docstring: runner untuk menjalankan seluruh rangkaian tes otomatis, dengan perintah `python -m
# tests` dari direktori utama proyek. Nama `__main__.py` membuat Python menjalankan berkas ini
# ketika paket `tests` dijalankan dengan opsi `-m`.
#
# Mengimpor `sys` (untuk kode keluar program) dan ketujuh modul tes dari paket `tests`: analisis,
# engine, model, riwayat, tataletak, tema, dan urutan. Tanda kurung pada `from tests import (...)`
# memungkinkan daftar nama ditulis di beberapa baris.
import sys
from tests import (
    test_analisis,
    test_engine,
    test_model,
    test_riwayat,
    test_tataletak,
    test_tema,
    test_urutan,
)

# `DAFTAR_TES` adalah daftar tuple `(nama tampilan, modul)` yang menentukan urutan eksekusi: Model,
# Tema, Tata Letak, Analisis, Riwayat, Urutan, lalu Engine (yang butuh pandapower paling akhir).
DAFTAR_TES = [
    ("Model", test_model),
    ("Tema", test_tema),
    ("Tata Letak", test_tataletak),
    ("Analisis", test_analisis),
    ("Riwayat", test_riwayat),
    ("Urutan", test_urutan),
    ("Engine", test_engine),
]


# `main()` menyiapkan tiga penghitung (`total_lulus`, `total_gagal`, `total_lewati`) lalu mencetak
# judul "Menjalankan Pengujian Pandapower Viz" di antara dua garis `=` sepanjang 60 karakter (`"=" *
# 60` mengulang tanda sama 60 kali).
def main():
    total_lulus = 0
    total_gagal = 0
    total_lewati = 0

    print("=" * 60)
    print("Menjalankan Pengujian Pandapower Viz")
    print("=" * 60)

    # Perulangan untuk tiap modul: mencetak nama kelompok dan nama modulnya.
    # `modul.__dict__.items()` berisi semua nama di dalam modul; `list(...)` membuat salinan agar
    # aman diulang. Sebuah nama dianggap tes bila diawali `test_` dan bisa dipanggil (`callable`),
    # sehingga fungsi pembantu berawalan `_` tidak ikut dijalankan.
    for nama_modul, modul in DAFTAR_TES:
        print(f"\n[{nama_modul}] ({modul.__name__})")
        for nama, fungsi in list(modul.__dict__.items()):
            if nama.startswith("test_") and callable(fungsi):
                # Setiap tes dijalankan di blok `try`. Bila fungsi selesai tanpa pengecualian,
                # dicetak "✓ Lulus" dan `total_lulus` bertambah.
                try:
                    fungsi()
                    print(f"  ✓ Lulus: {nama}")
                    total_lulus += 1
                # Bila terjadi pengecualian (`except Exception as e`): jika nama kelas pengecualian
                # mengandung "SkipTest" (cara tes melewati dirinya, mis. pandapower tidak terpasang)
                # dicetak "Dilewati" dan dihitung ke `total_lewati`; selain itu dicetak "✗ GAGAL"
                # beserta pesan galat dan dihitung ke `total_gagal`. Satu tes gagal tidak
                # menghentikan tes lainnya.
                except Exception as e:
                    if "SkipTest" in type(e).__name__:
                        print(f"  - Dilewati: {nama} ({e})")
                        total_lewati += 1
                    else:
                        print(f"  ✗ GAGAL: {nama} -> {e}")
                        total_gagal += 1

    # Mencetak ringkasan akhir: jumlah lulus, gagal, dan dilewati di antara dua garis pemisah.
    print("\n" + "=" * 60)
    print(f"Ringkasan: {total_lulus} lulus, {total_gagal} gagal, {total_lewati} dilewati.")
    print("=" * 60)

    # Bila ada tes yang gagal, `sys.exit(1)` mengakhiri program dengan kode keluar 1 (tanda gagal
    # bagi otomasi seperti CI). Kode keluar 0 (normal) berarti semua lulus atau dilewati.
    if total_gagal > 0:
        sys.exit(1)


# Blok `if __name__ == "__main__":` menjalankan `main()` hanya ketika berkas dieksekusi langsung
# (bukan ketika diimpor).
if __name__ == "__main__":
    main()
