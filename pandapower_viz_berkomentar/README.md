# Pandapower Viz

Aplikasi desktop untuk menggambar jaringan listrik (bus, grid, line, beban, PV, trafo),
menjalankan power flow dengan pandapower, dan membaca hasilnya dalam bahasa awam.

## Menjalankan

    pip install -r requirements.txt
    python main.py            (atau F5 di VS Code)

## Susunan folder

    main.py                   titik masuk aplikasi
    requirements.txt          paket yang dibutuhkan (PySide6, pandapower)
    app/
      tema.py                 palet warna, ambang batas, dan stylesheet (dipakai kedua sisi)
      inti/                   logika tanpa GUI, bisa dites tanpa PySide6
        model.py              data proyek, simpan/buka JSON
        engine.py             validasi dan power flow pandapower
        analisis.py           hasil -> temuan, saran, dan laporan HTML/teks
        riwayat.py            urungkan / ulangi
        contoh.py             jaringan contoh
        tataletak.py          penataan label agar tidak saling menimpa
      antarmuka/              PySide6
        window.py             jendela utama
        canvas.py             kanvas diagram satu garis
        panels.py             panel properti dan panel analisis
        komponen.py           kepala aplikasi, rel alat, tombol
        dialog.py             dialog salin parameter
        ikon.py               ikon yang digambar dari kode
        huruf.py              pemuat font
    tests/                    tes tanpa GUI (runner: python -m tests)

## Tes

    # Menjalankan seluruh tes sekaligus:
    python -m tests

    # Atau menjalankan tes tertentu:
    python -m tests.test_model
    python -m tests.test_tema
    python -m tests.test_tataletak
    python -m tests.test_analisis
    python -m tests.test_riwayat
    python -m tests.test_urutan
    python -m tests.test_engine      (butuh pandapower untuk bagian power flow)
