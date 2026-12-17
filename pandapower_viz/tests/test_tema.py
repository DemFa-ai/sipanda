"""Tes tema (tanpa GUI).  Jalankan: python -m tests.test_tema   atau   pytest"""
# Docstring dan impor modul `tema`.
from app import tema


# `teardown_function(_fungsi=None)` adalah hook pytest yang dijalankan setelah tiap tes:
# mengembalikan tema ke "malam" supaya tes yang mengubah mode tidak mempengaruhi tes lain.
# `_fungsi=None` membuatnya bisa dipanggil tanpa argumen.
def teardown_function(_fungsi=None):
    tema.set_mode("malam")


# `test_ganti_mode_mengubah_palet_aktif`: setelah `set_mode("malam")` warna `latar` di `P` sama
# dengan `NEON`; setelah "terang" sama dengan `TERANG`; `mode()` mengembalikan "terang" dan
# `mode_lain()` "malam". Nama asing ("tidak-ada") harus jatuh ke "malam".
def test_ganti_mode_mengubah_palet_aktif():
    tema.set_mode("malam")
    assert tema.P["latar"] == tema.NEON["latar"]
    tema.set_mode("terang")
    assert tema.P["latar"] == tema.TERANG["latar"]
    assert tema.mode() == "terang" and tema.mode_lain() == "malam"
    assert tema.set_mode("tidak-ada") == "malam"      # nama asing jatuh ke malam


# `test_kedua_palet_punya_kunci_sama`: himpunan kunci `NEON` dan `TERANG` harus identik; jika tidak,
# pergantian tema bisa memicu `KeyError`.
def test_kedua_palet_punya_kunci_sama():
    assert set(tema.NEON) == set(tema.TERANG)


# `test_warna_semantik_mengikuti_palet`: untuk kedua mode, tegangan 1,0 berwarna hijau dan 0,93
# merah; loading 50 hijau, 85 oranye, 120 merah; level "peringatan" berwarna oranye, semuanya
# diambil dari palet aktif `P`.
def test_warna_semantik_mengikuti_palet():
    for mode in ("malam", "terang"):
        tema.set_mode(mode)
        assert tema.warna_tegangan(1.0) == tema.P["hijau"]
        assert tema.warna_tegangan(0.93) == tema.P["merah"]
        assert tema.warna_loading(50) == tema.P["hijau"]
        assert tema.warna_loading(85) == tema.P["oranye"]
        assert tema.warna_loading(120) == tema.P["merah"]
        assert tema.warna_level("peringatan") == tema.P["oranye"]


# `test_status_tegangan`: 1,0 "Aman" hijau; 0,933 "Terlalu rendah" merah; 0,88 "Sangat rendah"; 1,07
# "Terlalu tinggi" (hanya elemen pertama tuple yang dicek untuk dua kasus terakhir).
def test_status_tegangan():
    assert tema.status_tegangan(1.0) == ("Aman", "hijau")
    assert tema.status_tegangan(0.933) == ("Terlalu rendah", "merah")
    assert tema.status_tegangan(0.88)[0] == "Sangat rendah"
    assert tema.status_tegangan(1.07)[0] == "Terlalu tinggi"


# `test_style_memuat_warna_tema`: stylesheet mode malam memuat hex warna aksen malam; mode terang
# memuat hex aksen terang; keduanya berbeda; dan jumlah `{` sama dengan jumlah `}` pada stylesheet
# (QSS seimbang, tanda kutip kurung tidak salah tulis).
def test_style_memuat_warna_tema():
    tema.set_mode("malam")
    gelap = tema.style()
    assert tema.hex_warna(tema.NEON["aksen"]) in gelap
    tema.set_mode("terang")
    terang = tema.style()
    assert tema.hex_warna(tema.TERANG["aksen"]) in terang
    assert gelap != terang
    assert terang.count("{") == terang.count("}")      # QSS seimbang


# `test_campur_dan_kanvas`: campuran (0,0,0) dan (100,200,50) pada t=0,5 menghasilkan (50,100,25);
# t=0 menghasilkan warna pertama; kedua palet punya warna `kanvas` berupa tuple tiga elemen.
def test_campur_dan_kanvas():
    assert tema.campur((0, 0, 0), (100, 200, 50), 0.5) == (50, 100, 25)
    assert tema.campur((10, 20, 30), (200, 100, 0), 0.0) == (10, 20, 30)
    for pal in (tema.NEON, tema.TERANG):
        assert "kanvas" in pal and len(pal["kanvas"]) == 3


# `test_style_memuat_gaya_komponen_baru`: untuk kedua mode, stylesheet harus memuat selektor
# penting: kepala, rel, tombol alat, tombol run, overlay, toast, dan pegangan splitter. Argumen
# kedua `assert` menunjukkan mode dan selektor yang hilang bila gagal.
def test_style_memuat_gaya_komponen_baru():
    for mode in ("malam", "terang"):
        tema.set_mode(mode)
        q = tema.style()
        for kunci in ("QFrame#kepala", "QFrame#rel", "QToolButton#alat", "QPushButton#run",
                      "QFrame#overlay", "QFrame#toast", "QSplitter::handle"):
            assert kunci in q, (mode, kunci)


# `test_angka_param_tanpa_pembulatan`: 0,25 tetap "0,25" (bug lama menampilkan "0,2"); 0,35, 20,0
# menjadi "20", 0,9876, dan 0,0000001 ditampilkan penuh; -0,0 menjadi "0"; 0,18 kA dikali 1000
# menjadi "180" tanpa galat float; satuan ditambahkan; `None` menjadi "-".
def test_angka_param_tanpa_pembulatan():
    assert tema.angka_param(0.25) == "0,25"          # dulu tampil "0,2"
    assert tema.angka_param(0.35) == "0,35"
    assert tema.angka_param(20.0) == "20"
    assert tema.angka_param(0.9876) == "0,9876"
    assert tema.angka_param(0.0000001) == "0,0000001"
    assert tema.angka_param(-0.0) == "0"
    assert tema.angka_param(0.18, kali=1000) == "180"    # kA -> A tanpa galat float
    assert tema.angka_param(0.242, "kA") == "0,242 kA"
    assert tema.angka_param(None) == "-"


# `test_rgba_dan_hex`: (255,0,16) menjadi "#ff0010" dan `rgba((1,2,3), 0.5)` menjadi
# "rgba(1,2,3,0.50)".
def test_rgba_dan_hex():
    assert tema.hex_warna((255, 0, 16)) == "#ff0010"
    assert tema.rgba((1, 2, 3), 0.5) == "rgba(1,2,3,0.50)"


# Blok eksekusi langsung: menjalankan semua tes lalu mengembalikan tema ke malam.
if __name__ == "__main__":
    for nama, fungsi in list(globals().items()):
        if nama.startswith("test_"):
            fungsi()
            print("lulus:", nama)
    tema.set_mode("malam")
