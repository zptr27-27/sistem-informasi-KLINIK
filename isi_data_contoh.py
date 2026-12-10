"""
Mengisi database klinik.db dengan data contoh (pasien, dokter, janji temu, rekam medis).
Jalankan: python isi_data_contoh.py
Aman dijalankan ulang: kalau database sudah berisi data, tidak ditambah lagi
(pakai --paksa untuk tetap menambah).
"""
import sys
from datetime import date, timedelta

from klinik_core import DB_PATH, Database, Dokter, Janji, Klinik, Pasien, RekamMedis

DOKTER = [
    ("dr. Andi Wijaya", "Umum", "Senin-Jumat 08.00-14.00"),
    ("dr. Sari Lestari, Sp.A", "Anak", "Senin, Rabu, Jumat 09.00-15.00"),
    ("dr. Budi Santoso, Sp.PD", "Penyakit Dalam", "Selasa, Kamis 10.00-16.00"),
    ("drg. Maya Putri", "Gigi", "Senin-Sabtu 09.00-17.00"),
    ("dr. Rina Kartika, Sp.OG", "Kandungan", "Selasa, Kamis, Sabtu 08.00-12.00"),
]

PASIEN = [
    ("Ahmad Fauzi", "1988-03-12", "Laki-laki", "081234567801", "Jl. Melati No. 5, Jakarta"),
    ("Siti Nurhaliza", "1995-07-25", "Perempuan", "081234567802", "Jl. Kenanga No. 12, Bekasi"),
    ("Budi Hartono", "1975-11-02", "Laki-laki", "081234567803", "Jl. Mawar No. 3, Depok"),
    ("Dewi Anggraini", "2001-01-18", "Perempuan", "081234567804", "Jl. Anggrek No. 8, Tangerang"),
    ("Rizky Pratama", "2015-09-09", "Laki-laki", "081234567805", "Jl. Cempaka No. 21, Jakarta"),
    ("Putri Maharani", "1990-05-30", "Perempuan", "081234567806", "Jl. Dahlia No. 17, Bogor"),
    ("Eko Prasetyo", "1968-12-14", "Laki-laki", "081234567807", "Jl. Flamboyan No. 2, Bandung"),
    ("Lestari Wulandari", "1983-08-07", "Perempuan", "081234567808", "Jl. Teratai No. 9, Jakarta"),
]

# (indeks pasien, indeks dokter, selisih hari, jam, keluhan, status,
#  rekam medis = (diagnosa, tindakan, resep, biaya) atau None)
JANJI = [
    (4, 1, -10, "09:00", "Batuk pilek", Janji.SELESAI,
     ("ISPA ringan", "Pemeriksaan tenggorokan", "Sirup batuk, Paracetamol", 120000)),
    (6, 2, -9, "11:00", "Kontrol diabetes", Janji.SELESAI,
     ("Diabetes melitus tipe 2", "Cek gula darah", "Metformin 500 mg", 275000)),
    (0, 0, -7, "09:00", "Demam dan batuk", Janji.SELESAI,
     ("Influenza", "Pemeriksaan fisik", "Paracetamol, Vitamin C", 150000)),
    (1, 1, -5, "10:30", "Kontrol rutin", Janji.SELESAI,
     ("Sehat, pertumbuhan normal", "Timbang dan ukur", "Vitamin anak", 120000)),
    (2, 2, -3, "11:00", "Nyeri lambung", Janji.SELESAI,
     ("Gastritis", "Pemeriksaan abdomen", "Antasida, Omeprazole", 250000)),
    (3, 3, -2, "13:00", "Sakit gigi geraham", Janji.BATAL, None),
    (4, 1, 0, "09:30", "Imunisasi dan timbang", Janji.MENUNGGU, None),
    (5, 4, 0, "10:00", "Pemeriksaan kehamilan", Janji.MENUNGGU, None),
    (0, 2, 1, "10:30", "Cek tekanan darah", Janji.MENUNGGU, None),
    (6, 2, 1, "13:30", "Kontrol diabetes", Janji.MENUNGGU, None),
    (7, 0, 2, "08:30", "Sakit kepala berkepanjangan", Janji.MENUNGGU, None),
    (3, 3, 3, "14:00", "Scaling karang gigi", Janji.MENUNGGU, None),
]


def isi(klinik: Klinik):
    hari_ini = date.today()
    id_dokter = [klinik.tambah_dokter(Dokter(*d)).id for d in DOKTER]
    id_pasien = [klinik.daftarkan_pasien(Pasien(*p)).id for p in PASIEN]
    for ip, idr, selisih, jam, keluhan, status, rekam in JANJI:
        tgl = (hari_ini + timedelta(days=selisih)).isoformat()
        # langsung simpan lewat repository agar janji masa lalu bisa dimasukkan
        janji = klinik.janji.simpan(
            Janji(id_pasien[ip], id_dokter[idr], tgl, jam, keluhan, status))
        if rekam:
            klinik.simpan_rekam(RekamMedis(janji.id, *rekam))


if __name__ == "__main__":
    klinik = Klinik(Database(DB_PATH))
    if klinik.pasien.jumlah() or klinik.dokter.jumlah():
        if "--paksa" not in sys.argv:
            print("Database sudah berisi data. Jalankan dengan --paksa untuk tetap menambah.")
            sys.exit(0)
    isi(klinik)
    print(f"Selesai: {klinik.dokter.jumlah()} dokter, {klinik.pasien.jumlah()} pasien, "
          f"{len(klinik.janji.semua())} janji temu, {klinik.rekam.jumlah()} rekam medis.")
