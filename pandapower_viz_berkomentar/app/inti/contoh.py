"""Jaringan contoh. Tiap fungsi mengisi Proyek yang diberikan (isi lama dihapus).

Koordinat adalah titik tengah simbol dan sebaiknya kelipatan 20 (kisi kanvas).
"""


# Docstring modul. Tiap fungsi mengisi `Proyek` yang diberikan (isi lama dihapus). Koordinat adalah
# titik tengah simbol dan sebaiknya kelipatan 20 supaya pas dengan kisi (grid) kanvas.
#
# `isi_3bus(p)`: jaringan contoh paling sederhana, Grid → Bus 1 → Bus 2 → Bus 3. `p.kosongkan()`
# mengosongkan proyek dulu. Lalu dibuat node dengan `tambah_node(tipe, x, y, label=...,
# parameter...)`: satu grid, tiga bus 20 kV (lebar batang 360/220/220 px), dua beban (3 MW + 1 MVAr,
# dan 2,5 MW + 0,8 MVAr), dan satu PV 0,5 MW. Id yang dikembalikan disimpan di variabel (`grid`,
# `b1`, ...) untuk dipakai membuat link. Baris 28 membuat kamus `saluran` berisi parameter listrik
# yang dipakai bersama oleh kedua saluran.
def isi_3bus(p):
    """Grid -> Bus 1 -> Bus 2 -> Bus 3. Saluran cukup panjang agar tegangan Bus 3
    turun dan Line 1 terisi hampir penuh: contoh yang cocok untuk dibaca orang awam."""
    p.kosongkan()
    grid = p.tambah_node("grid", 440, 80, label="Grid")
    b1 = p.tambah_node("bus", 440, 200, label="Bus 1", vn_kv=20.0, lebar=360.0)
    b2 = p.tambah_node("bus", 360, 360, label="Bus 2", vn_kv=20.0, lebar=220.0)
    b3 = p.tambah_node("bus", 620, 360, label="Bus 3", vn_kv=20.0, lebar=220.0)
    l1 = p.tambah_node("load", 360, 480, label="Load 1", p_mw=3.0, q_mvar=1.0)
    l2 = p.tambah_node("load", 700, 480, label="Load 2", p_mw=2.5, q_mvar=0.8)
    pv = p.tambah_node("gen", 560, 480, label="PV 1", p_mw=0.5, q_mvar=0.0)

    saluran = dict(r_ohm_per_km=0.6, x_ohm_per_km=0.35, c_nf_per_km=10.0)
    # Membuat sambungan dengan `tambah_link`. `grid`→`b1` dan komponen→bus adalah sambungan biasa.
    # `b1`→`b2` (5 km) dan `b2`→`b3` (6 km) adalah saluran; `**saluran` memperluas kamus menjadi
    # argumen bernama. Arus maks 0,18 kA sengaja rendah supaya Line 1 terisi hampir penuh dan
    # tegangan Bus 3 turun, agar contoh ini informatif bagi orang awam (sesuai docstring).
    p.tambah_link(grid, b1)
    p.tambah_link(b1, b2, length_km=5.0, max_i_ka=0.18, **saluran)
    p.tambah_link(b2, b3, length_km=6.0, max_i_ka=0.18, **saluran)
    p.tambah_link(b2, l1)
    p.tambah_link(b3, l2)
    p.tambah_link(b3, pv)


# `isi_radial(p)`: Grid 110 kV → trafo 110/20 kV → dua cabang 20 kV. Dibuat grid, bus 110 kV, trafo
# 25 MVA (vk 12 %, vkr 0,41 %), tiga bus 20 kV, dua beban (4 MW, 3 MW), dan PV 1,5 MW. Baris-baris
# `tambah_node` hanya menentukan posisi, nama, dan parameter.
def isi_radial(p):
    """Grid 110 kV -> trafo 110/20 kV -> dua cabang 20 kV dengan beban dan PV."""
    p.kosongkan()
    grid = p.tambah_node("grid", 420, 60, label="Grid 110 kV")
    hv = p.tambah_node("bus", 420, 140, label="Bus 110 kV", vn_kv=110.0, lebar=200.0)
    tr = p.tambah_node("trafo", 420, 220, label="Trafo 110/20", sn_mva=25.0,
                       vk_percent=12.0, vkr_percent=0.41)
    b1 = p.tambah_node("bus", 420, 300, label="Bus 1", vn_kv=20.0, lebar=360.0)
    b2 = p.tambah_node("bus", 260, 460, label="Bus 2", vn_kv=20.0, lebar=200.0)
    b3 = p.tambah_node("bus", 600, 460, label="Bus 3", vn_kv=20.0, lebar=280.0)
    l1 = p.tambah_node("load", 260, 580, label="Load 1", p_mw=4.0, q_mvar=1.2)
    pv = p.tambah_node("gen", 540, 580, label="PV 1", p_mw=1.5, q_mvar=0.0)
    l2 = p.tambah_node("load", 660, 580, label="Load 2", p_mw=3.0, q_mvar=0.9)

    # Kamus `saluran` (R 0,15, X 0,10 ohm/km, arus maks 0,4 kA) dipakai untuk dua saluran 3 km dan 4
    # km. Rantai sambungan: grid→bus 110 kV→trafo→Bus 1, lalu Bus 1 bercabang ke Bus 2 dan Bus 3,
    # dan komponen beban/PV tersambung ke bus masing-masing. Perhatikan: trafo menyambung ke dua bus
    # (batas sambungannya 2).
    saluran = dict(r_ohm_per_km=0.15, x_ohm_per_km=0.10, c_nf_per_km=10.0, max_i_ka=0.4)
    p.tambah_link(grid, hv)
    p.tambah_link(hv, tr)
    p.tambah_link(tr, b1)
    p.tambah_link(b1, b2, length_km=3.0, **saluran)
    p.tambah_link(b1, b3, length_km=4.0, **saluran)
    p.tambah_link(b2, l1)
    p.tambah_link(b3, pv)
    p.tambah_link(b3, l2)


# `isi_ring(p)`: jaringan ring (cincin) 3 bus 20 kV dengan saluran relatif lemah (`max_i_ka=0.035`,
# panjang 8 km) agar pengaruh beban terlihat jelas. Dibuat grid, tiga bus, dua beban (0,8 MW dan 1,2
# MW), dan PV 0,9 MW.
def isi_ring(p):
    """Ring 3 bus 20 kV dengan saluran relatif lemah, agar efek beban terlihat."""
    p.kosongkan()
    grid = p.tambah_node("grid", 420, 60, label="Grid")
    b1 = p.tambah_node("bus", 420, 160, label="Bus 1", vn_kv=20.0, lebar=240.0)
    b2 = p.tambah_node("bus", 160, 380, label="Bus 2", vn_kv=20.0, lebar=200.0)
    b3 = p.tambah_node("bus", 680, 380, label="Bus 3", vn_kv=20.0, lebar=200.0)
    l2 = p.tambah_node("load", 160, 500, label="Load 2", p_mw=0.8, q_mvar=0.2)
    l3 = p.tambah_node("load", 620, 500, label="Load 3", p_mw=1.2, q_mvar=0.3)
    pv = p.tambah_node("gen", 740, 500, label="PV 3", p_mw=0.9, q_mvar=0.0)

    saluran = dict(length_km=8.0, r_ohm_per_km=0.6, x_ohm_per_km=0.35,
                   c_nf_per_km=10.0, max_i_ka=0.035)
    # Tiga saluran dibuat dengan kamus `saluran` yang sama: Bus1-Bus2, Bus2-Bus3, dan Bus1-Bus3,
    # sehingga membentuk cincin tertutup (dua jalur menuju tiap bus). Sisanya sambungan grid ke Bus
    # 1 serta beban dan PV ke bus-nya.
    p.tambah_link(grid, b1)
    p.tambah_link(b1, b2, **saluran)
    p.tambah_link(b2, b3, **saluran)
    p.tambah_link(b1, b3, **saluran)
    p.tambah_link(b2, l2)
    p.tambah_link(b3, l3)
    p.tambah_link(b3, pv)
