"""Engine: mengubah Proyek menjadi jaringan pandapower, menjalankan power flow,
lalu mengembalikan hasil sebagai dict biasa (tanpa GUI).

hasil = {
  "bus":   {id_bus:   {"vm": pu, "va": derajat}},
  "line":  {id_line:  {"loading": %, "p_mw": MW, "q_mvar": MVAr, "rugi_kw": kW, "i_ka": kA}},
  "trafo": {id_trafo: {"loading": %, "p_mw": MW, "q_mvar": MVAr, "rugi_kw": kW}},
  "grid":  {id_grid:  {"p_mw": MW, "q_mvar": MVAr}},
  "gen":   {id_gen:   {"p_mw": MW, "q_mvar": MVAr}},
  "load":  {id_load:  {"p_mw": MW, "q_mvar": MVAr}},
  "ringkas": {"vmin", "vmaks", "loading_maks", "rugi_total_kw", "rugi_persen",
              "beban_mw", "gen_mw", "grid_mw", "grid_mvar"},
}
Nilai yang tidak terhitung (misalnya bus terisolasi) bernilai None.

pandapower baru diimpor saat power flow dijalankan, jadi validasi() bisa dipakai
dan dites tanpa pandapower.
"""
# Docstring modul. Engine mengubah `Proyek` menjadi jaringan pandapower, menjalankan power flow
# (aliran daya), lalu mengembalikan hasil sebagai kamus Python biasa tanpa GUI. Bentuk `hasil`
# didokumentasikan di sini: `bus` (tegangan `vm` dalam per-unit dan sudut `va` dalam derajat),
# `line` (loading %, daya P/Q, rugi kW, arus kA), `trafo`, `grid`, `gen`, `load`, serta `ringkas`
# berisi angka rekap (tegangan min/maks, loading maksimum, rugi total, beban, pembangkitan). Nilai
# yang tak terhitung (mis. bus terisolasi) bernilai `None`. pandapower baru diimpor saat dijalankan,
# sehingga `validasi()` bisa dites tanpa pandapower. Ini adalah kontrak data yang dipakai kanvas dan
# panel.
#
# Mengimpor `math`, dipakai untuk `math.isnan` pada fungsi `_f`.
import math


# `_f(x)` membersihkan satu angka hasil pandapower. Mencoba mengubah ke `float`; bila gagal (`None`
# atau teks aneh, ditangkap `TypeError`/`ValueError`) mengembalikan `None`. Bila hasilnya NaN (not a
# number, tanda bus tak terhitung) juga `None`; selain itu angkanya dikembalikan. Ekspresi `None if
# ... else x` adalah if-else satu baris.
def _f(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(x) else x


# `_jumlah(seri)` menjumlahkan satu kolom pandapower (objek *pandas Series*). `fillna(0)` mengganti
# nilai kosong dengan 0 sebelum dijumlahkan, lalu hasilnya dijadikan `float` biasa.
def _jumlah(seri):
    return float(seri.fillna(0).sum())


# `validasi(proj)` memeriksa model sebelum dihitung dan mengembalikan daftar pesan galat (kosong
# berarti siap). Baris 58-60: kumpulkan semua bus; bila tidak ada, langsung kembali dengan satu
# pesan. Baris 62-64: kumpulkan semua Grid (sumber); tanpa grid power flow tidak punya titik acuan
# (slack), jadi ditambahkan pesan galat.
# ── validasi ──────────────────────────────────────────────────────────────
def validasi(proj):
    """Kembalikan daftar pesan galat. Daftar kosong berarti model siap dijalankan."""
    galat = []
    buses = [n for n in proj.nodes.values() if n["tipe"] == "bus"]
    if not buses:
        return ["Belum ada bus."]

    grids = [n for n in proj.nodes.values() if n["tipe"] == "grid"]
    if not grids:
        galat.append("Tambahkan minimal satu Grid (sumber) lalu hubungkan ke sebuah bus.")

    # Tiap bus: tegangan nominal `vn_kv` harus lebih dari 0. Pesan memakai *f-string* (`f"..."`)
    # yang menyisipkan label bus ke dalam teks.
    for b in buses:
        if b["params"]["vn_kv"] <= 0:
            galat.append(f"{b['label']}: tegangan nominal harus lebih besar dari 0.")

    # Loop semua komponen. `t, label` = tipe dan nama. Grid, beban (load), dan PV (gen) wajib
    # tersambung ke tepat satu bus (`len(bus_terhubung) != 1`). Grid juga harus punya `vm_pu` lebih
    # dari 0.
    for n in proj.nodes.values():
        t, label = n["tipe"], n["label"]
        if t in ("grid", "load", "gen") and len(proj.bus_terhubung(n["id"])) != 1:
            galat.append(f"{label} harus terhubung ke tepat satu bus.")
        if t == "grid" and n["params"]["vm_pu"] <= 0:
            galat.append(f"{label}: tegangan sumber harus lebih besar dari 0.")
        # Pemeriksaan trafo. Ambil bus yang tersambung; harus tepat dua (baris 86-87). Jika sudah
        # dua, bandingkan tegangan nominal kedua bus: bila sama (baris 88) itu bukan trafo yang
        # bermakna, sehingga diberi pesan agar sisi HV dan LV dibuat berbeda.
        if t == "trafo":
            bs = proj.bus_terhubung(n["id"])
            if len(bs) != 2:
                galat.append(f"{label} harus terhubung ke tepat dua bus.")
            elif proj.nodes[bs[0]]["params"]["vn_kv"] == proj.nodes[bs[1]]["params"]["vn_kv"]:
                galat.append(
                    f"{label}: kedua bus punya tegangan nominal sama. "
                    "Atur tegangan agar sisi HV dan LV berbeda."
                )
            # Parameter trafo: daya nominal `sn_mva` harus > 0 (66-67). Baris 99 memakai *chained
            # comparison* `vk > vkr >= 0`, artinya vk harus lebih besar dari vkr dan vkr tidak
            # negatif. Bila salah, tambah pesan galat.
            p = n["params"]
            if p["sn_mva"] <= 0:
                galat.append(f"{label}: daya nominal harus lebih besar dari 0.")
            if not (p["vk_percent"] > p["vkr_percent"] >= 0):
                galat.append(f"{label}: vk harus lebih besar dari vkr, dan vkr tidak boleh negatif.")

    # Pemeriksaan tiap saluran (line). Link bertipe lain dilewati dengan `continue`. Panjang harus >
    # 0, arus maksimum harus > 0, dan R serta X tidak boleh negatif.
    for l in proj.links.values():
        if l["tipe"] != "line":
            continue
        p, nama = l["params"], l["label"]
        if p["length_km"] <= 0:
            galat.append(f"{nama}: panjang harus lebih besar dari 0.")
        if p["max_i_ka"] <= 0:
            galat.append(f"{nama}: arus maksimum harus lebih besar dari 0.")
        if p["r_ohm_per_km"] < 0 or p["x_ohm_per_km"] < 0:
            galat.append(f"{nama}: R dan X tidak boleh negatif.")
        # Saluran harus menghubungkan bus bertegangan nominal sama. `a`, `b` adalah kedua bus ujung.
        # Bila `vn_kv` berbeda, pesan menyebut nama dan tegangan keduanya (format `:g` menampilkan
        # angka tanpa nol berlebih, mis. `20` bukan `20.0`) dan menyarankan memakai trafo.
        a, b = proj.nodes[l["dari"]], proj.nodes[l["ke"]]
        if a["params"]["vn_kv"] != b["params"]["vn_kv"]:
            galat.append(
                f"{nama}: menghubungkan {a['label']} ({a['params']['vn_kv']:g} kV) dengan "
                f"{b['label']} ({b['params']['vn_kv']:g} kV). Saluran harus menghubungkan "
                "bus bertegangan sama; pakai trafo untuk beda tegangan."
            )

    # Pengecekan konektivitas: setiap bus harus tersambung ke sumber. `bus_sumber` adalah bus tempat
    # tiap Grid terpasang (hanya grid yang tepat tersambung ke satu bus, agar tidak error di `[0]`).
    # semua bus harus terhubung ke sumber (lewat saluran atau trafo)
    bus_sumber = [proj.bus_terhubung(g["id"])[0] for g in grids
                  if len(proj.bus_terhubung(g["id"])) == 1]
    # Bila ada bus sumber, bangun graf tetangga: `tetangga` adalah kamus tiap bus ke himpunan (set)
    # bus tetangganya. Tiap saluran menambah hubungan dua arah (96-97). Tiap trafo yang punya dua
    # bus juga menghubungkan kedua busnya (98-103), karena arus bisa lewat trafo.
    if bus_sumber:
        tetangga = {b["id"]: set() for b in buses}
        for l in proj.links.values():
            if l["tipe"] == "line":
                tetangga[l["dari"]].add(l["ke"])
                tetangga[l["ke"]].add(l["dari"])
        for n in proj.nodes.values():
            if n["tipe"] == "trafo":
                bs = proj.bus_terhubung(n["id"])
                if len(bs) == 2:
                    tetangga[bs[0]].add(bs[1])
                    tetangga[bs[1]].add(bs[0])
        # Penelusuran graf (pencarian dengan antrean/tumpukan): mulai dari bus sumber. Ambil satu
        # bus (`pop`), lewati bila sudah dikunjungi, tandai terjangkau, lalu tambahkan tetangga yang
        # belum dikunjungi (`tetangga[cur] - terjangkau` adalah selisih himpunan). Berhenti saat
        # antrean habis.
        terjangkau = set()
        antrean = list(bus_sumber)
        while antrean:
            cur = antrean.pop()
            if cur in terjangkau:
                continue
            terjangkau.add(cur)
            antrean.extend(tetangga[cur] - terjangkau)
        # Bus yang tidak ada di `terjangkau` berarti terisolasi dari sumber, diberi pesan. Baris 162
        # mengembalikan seluruh daftar galat.
        for b in buses:
            if b["id"] not in terjangkau:
                galat.append(f"{b['label']} tidak terhubung ke sumber (Grid).")
    return galat


# `bangun_net(proj)` membangun jaringan pandapower. `import pandapower as pp` ada di dalam fungsi
# (impor tertunda) agar modul tetap bisa dipakai tanpa pandapower. `pp.create_empty_network()`
# membuat jaringan kosong. `peta` adalah kamus pemetaan id model ke indeks pandapower untuk tiap
# jenis komponen, dibutuhkan nanti saat membaca hasil.
# ── bangun jaringan pandapower ────────────────────────────────────────────
def bangun_net(proj):
    import pandapower as pp

    net = pp.create_empty_network()
    peta = {k: {} for k in ("bus", "line", "trafo", "grid", "load", "gen")}

    # Membuat semua bus: tiap node bertipe bus dibuat dengan `pp.create_bus`, memakai tegangan
    # nominal dan nama. Indeks yang dikembalikan pandapower disimpan di `peta["bus"]`.
    for n in proj.nodes.values():
        if n["tipe"] == "bus":
            peta["bus"][n["id"]] = pp.create_bus(
                net, vn_kv=n["params"]["vn_kv"], name=n["label"])

    # Membuat saluran dengan `create_line_from_parameters` (saluran berparameter manual).
    # `from_bus`/`to_bus` diambil dari peta bus; R, X, C, panjang, dan arus maks dari `params`. Bus
    # harus dibuat lebih dulu karena saluran mereferensikan indeksnya.
    for l in proj.links.values():
        if l["tipe"] != "line":
            continue
        p = l["params"]
        peta["line"][l["id"]] = pp.create_line_from_parameters(
            net,
            from_bus=peta["bus"][l["dari"]],
            to_bus=peta["bus"][l["ke"]],
            length_km=p["length_km"],
            r_ohm_per_km=p["r_ohm_per_km"],
            x_ohm_per_km=p["x_ohm_per_km"],
            c_nf_per_km=p["c_nf_per_km"],
            max_i_ka=p["max_i_ka"],
            name=l["label"],
        )

    # Membuat grid, beban, dan PV. Baris 209 mencari indeks bus tempat komponen terpasang. Grid
    # menjadi `create_ext_grid` (sumber eksternal/slack dengan tegangan `vm_pu`). Beban menjadi
    # `create_load` (P, Q). PV/generator menjadi `create_sgen` (static generator: injeksi P dan Q
    # tetap).
    for n in proj.nodes.values():
        t, p = n["tipe"], n["params"]
        if t in ("grid", "load", "gen"):
            bus = peta["bus"][proj.bus_terhubung(n["id"])[0]]
            if t == "grid":
                peta["grid"][n["id"]] = pp.create_ext_grid(
                    net, bus=bus, vm_pu=p["vm_pu"], name=n["label"])
            elif t == "load":
                peta["load"][n["id"]] = pp.create_load(
                    net, bus=bus, p_mw=p["p_mw"], q_mvar=p["q_mvar"], name=n["label"])
            else:
                peta["gen"][n["id"]] = pp.create_sgen(
                    net, bus=bus, p_mw=p["p_mw"], q_mvar=p["q_mvar"], name=n["label"])
        # Membuat trafo. Baris 226-228: dua bus diurutkan menurut tegangan nominal dari tinggi ke
        # rendah, sehingga `hv` = sisi tegangan tinggi dan `lv` = sisi rendah.
        # `create_transformer_from_parameters` diberi bus HV/LV, daya nominal, tegangan kedua sisi,
        # vk dan vkr; `pfe_kw=0` dan `i0_percent=0` berarti rugi besi dan arus tanpa beban
        # diabaikan. Baris 242 mengembalikan jaringan dan peta.
        elif t == "trafo":
            # sisi HV = bus dengan tegangan nominal lebih tinggi
            bs = sorted(proj.bus_terhubung(n["id"]),
                        key=lambda b: proj.nodes[b]["params"]["vn_kv"], reverse=True)
            hv, lv = bs[0], bs[1]
            peta["trafo"][n["id"]] = pp.create_transformer_from_parameters(
                net,
                hv_bus=peta["bus"][hv],
                lv_bus=peta["bus"][lv],
                sn_mva=p["sn_mva"],
                vn_hv_kv=proj.nodes[hv]["params"]["vn_kv"],
                vn_lv_kv=proj.nodes[lv]["params"]["vn_kv"],
                vkr_percent=p["vkr_percent"],
                vk_percent=p["vk_percent"],
                pfe_kw=0.0,
                i0_percent=0.0,
                name=n["label"],
            )
    return net, peta


# `kumpulkan_hasil(net, peta)` membaca tabel hasil pandapower (`net.res_*`) dan menyusun kamus
# `hasil`. Baris 250 membuat kamus kosong tiap jenis. Untuk tiap bus: `net.res_bus.at[idx, "vm_pu"]`
# mengambil satu sel tabel (baris `idx`, kolom `vm_pu`) dan `_f` membersihkannya.
# ── kumpulkan hasil ───────────────────────────────────────────────────────
def kumpulkan_hasil(net, peta):
    hasil = {k: {} for k in ("bus", "line", "trafo", "grid", "gen", "load")}
    for bid, idx in peta["bus"].items():
        hasil["bus"][bid] = {
            "vm": _f(net.res_bus.at[idx, "vm_pu"]),
            "va": _f(net.res_bus.at[idx, "va_degree"]),
        }
    # Hasil tiap saluran: `loading_percent` (persen pembebanan terhadap arus maks), `p_from_mw` dan
    # `q_from_mvar` (daya di ujung pengirim), `pl_mw` (rugi daya) dikali 1000 menjadi kW (`or 0.0`
    # mengganti `None` dengan 0), dan `i_ka` (arus).
    for lid, idx in peta["line"].items():
        hasil["line"][lid] = {
            "loading": _f(net.res_line.at[idx, "loading_percent"]),
            "p_mw": _f(net.res_line.at[idx, "p_from_mw"]),
            "q_mvar": _f(net.res_line.at[idx, "q_from_mvar"]),
            "rugi_kw": (_f(net.res_line.at[idx, "pl_mw"]) or 0.0) * 1000,
            "i_ka": _f(net.res_line.at[idx, "i_ka"]),
        }
    # Hasil trafo (sisi HV: `p_hv_mw`, `q_hv_mvar`, plus loading dan rugi), grid (`res_ext_grid`:
    # daya yang dipasok sumber), PV (`res_sgen`), dan beban (`res_load`). Polanya sama: ulangi peta,
    # ambil nilai dari tabel hasil.
    for tid, idx in peta["trafo"].items():
        hasil["trafo"][tid] = {
            "loading": _f(net.res_trafo.at[idx, "loading_percent"]),
            "p_mw": _f(net.res_trafo.at[idx, "p_hv_mw"]),
            "q_mvar": _f(net.res_trafo.at[idx, "q_hv_mvar"]),
            "rugi_kw": (_f(net.res_trafo.at[idx, "pl_mw"]) or 0.0) * 1000,
        }
    for gid, idx in peta["grid"].items():
        hasil["grid"][gid] = {
            "p_mw": _f(net.res_ext_grid.at[idx, "p_mw"]),
            "q_mvar": _f(net.res_ext_grid.at[idx, "q_mvar"]),
        }
    for gid, idx in peta["gen"].items():
        hasil["gen"][gid] = {
            "p_mw": _f(net.res_sgen.at[idx, "p_mw"]),
            "q_mvar": _f(net.res_sgen.at[idx, "q_mvar"]),
        }
    for lid, idx in peta["load"].items():
        hasil["load"][lid] = {
            "p_mw": _f(net.res_load.at[idx, "p_mw"]),
            "q_mvar": _f(net.res_load.at[idx, "q_mvar"]),
        }

    # Menyiapkan angka ringkasan. `vm`: daftar tegangan bus yang valid. `loading`: gabungan loading
    # semua saluran dan trafo yang valid (comprehension dengan dua `for`). `rugi_kw`: total rugi
    # saluran + trafo dikali 1000. `grid_mw` dan `gen_mw`: total daya dari grid dan PV.
    # `pembangkitan` = keduanya, yang secara fisik sama dengan beban + rugi.
    vm = [r["vm"] for r in hasil["bus"].values() if r["vm"] is not None]
    loading = [r["loading"] for k in ("line", "trafo")
               for r in hasil[k].values() if r["loading"] is not None]
    rugi_kw = (_jumlah(net.res_line.pl_mw) + _jumlah(net.res_trafo.pl_mw)) * 1000
    grid_mw = _jumlah(net.res_ext_grid.p_mw)
    gen_mw = _jumlah(net.res_sgen.p_mw)
    pembangkitan = grid_mw + gen_mw  # = beban + rugi
    # Mengisi `hasil["ringkas"]`: tegangan min dan maks (`None` bila kosong), loading maksimum (0
    # bila kosong), rugi total kW, `rugi_persen` (rugi dibagi pembangkitan dikali 100; dijaga dengan
    # `> 1e-9` agar tidak membagi nol), total beban, PV, grid, dan daya reaktif grid. Mengembalikan
    # `hasil`.
    hasil["ringkas"] = {
        "vmin": min(vm) if vm else None,
        "vmaks": max(vm) if vm else None,
        "loading_maks": max(loading) if loading else 0.0,
        "rugi_total_kw": rugi_kw,
        "rugi_persen": rugi_kw / 1000 / pembangkitan * 100 if pembangkitan > 1e-9 else 0.0,
        "beban_mw": _jumlah(net.res_load.p_mw),
        "gen_mw": gen_mw,
        "grid_mw": grid_mw,
        "grid_mvar": _jumlah(net.res_ext_grid.q_mvar),
    }
    return hasil


# `jalankan(proj)` adalah pintu masuk untuk GUI; mengembalikan tuple `(ok, pesan, hasil)`. Pertama
# `validasi`; bila ada galat, kembalikan `False`, pesan galat digabung dengan baris baru, dan hasil
# kosong.
# ── titik masuk untuk GUI ─────────────────────────────────────────────────
def jalankan(proj):
    """Kembalikan (ok, pesan, hasil)."""
    galat = validasi(proj)
    if galat:
        return False, "\n".join(galat), {}
    # Mencoba mengimpor pandapower dan kelas galat `LoadflowNotConverged`. Jika paket belum
    # terpasang (`ImportError`), kembalikan pesan yang menyuruh menjalankan `pip install -r
    # requirements.txt`.
    try:
        import pandapower as pp
        from pandapower.auxiliary import LoadflowNotConverged
    except ImportError:
        return False, ("Paket pandapower belum terpasang. "
                       "Jalankan: pip install -r requirements.txt"), {}
    # Menjalankan perhitungan. `bangun_net` lalu `pp.runpp(net)` (menjalankan power flow
    # Newton-Raphson). Jika tidak konvergen (`LoadflowNotConverged`) dikembalikan pesan dengan
    # kemungkinan penyebab: beban terlalu besar, saluran terlalu panjang, atau tegangan nominal
    # tidak cocok. Galat lain (`Exception`) dilaporkan sebagai teks. Bila sukses: `(True, "Power
    # flow konvergen.", hasil)`.
    try:
        net, peta = bangun_net(proj)
        pp.runpp(net)
    except LoadflowNotConverged:
        return False, (
            "Power flow tidak konvergen. Periksa beban yang terlalu besar, "
            "saluran terlalu panjang, atau tegangan nominal yang tidak cocok."
        ), {}
    except Exception as e:  # kesalahan lain dari pandapower
        return False, f"Gagal menjalankan pandapower: {e}", {}
    return True, "Power flow konvergen.", kumpulkan_hasil(net, peta)
