# YOLO + ByteTrack — Smart Object Inventory & Counting

Program ini mengembangkan praktik YOLO sebelumnya (deteksi objek lalu berhenti) menjadi modul persepsi yang **mengenali identitas objek antar-frame** dan **menghitung objek** secara otomatis.

- **YOLOv8n** mendeteksi objek dari 80 kelas COCO.
- **ByteTrack** memberi track ID yang konsisten untuk setiap objek.
- **Inventory mode** menghitung objek unik per kelas.
- **Line-crossing mode** menghitung objek yang melewati garis virtual.
- **Log CSV + screenshot** untuk analisis laporan.
- **Opsional**: kirim perintah `'0'`/`'1'` ke ESP32 ketika objek masuk zona bahaya.

Rencana implementasi lengkap ada di [`RENCANA_IMPLEMENTASI.md`](RENCANA_IMPLEMENTASI.md).

## Fitur

| Fitur | Keterangan |
|---|---|
| Deteksi multi-kelas | Semua 80 kelas COCO secara default |
| Tracking | ByteTrack, track ID stabil antar-frame |
| Mode inventory | Jumlah objek aktif dan unik per kelas |
| Mode line | Hitungan objek yang melewati garis, dengan arah |
| Filter kelas | `--classes person,bottle` atau `--classes "cell phone"` |
| Filter nama Indonesia | `--classes ponsel` juga dikenali |
| Label Indonesia | `--label-id` |
| Trail | `--show-trail` menampilkan jejak pergerakan |
| Snapshot | `--snapshots` menyimpan crop objek baru |
| CSV | Event `new_object`, `exit`, `line_cross`, `summary` |
| FPS | Ditampilkan di panel dan ringkasan akhir |
| Safety opsional | Stop via serial jika objek masuk zona bahaya |
| Drive opsional | `--drive` mengirim `'1'` saat zona aman dan `'0'` saat bahaya |
| Self-test | `--self-test` menguji logika tanpa model/kamera |

## Persyaratan

- Python **3.11 atau 3.12** (disarankan). PyTorch/Ultralytics belum tentu mendukung Python 3.14.
- Webcam atau file video.
- Windows/Linux/macOS dengan tampilan OpenCV (atau `--no-display`).

## Instalasi

```bash
cd "Praktek Robot YOLO Tracking"

python -m venv .venv
```

Windows:

```bat
.venv\Scripts\activate
```

Linux/macOS:

```bash
source .venv/bin/activate
```

Install dependency:

```bash
pip install -r requirements.txt
```

`requirements.txt` memakai `lapx`, yang menyediakan modul `lap` untuk ByteTrack dan lebih mudah dipasang di Windows. Jika ingin memakai paket `lap` standar dan berhasil, `lapx` tidak diperlukan.

Gunakan Python 3.11/3.12 agar PyTorch dan Ultralytics kompatibel.

Cek bahwa `python` benar-benar memakai environment tempat dependency dipasang:

```bash
python -c "import sys, ultralytics, torch; print(sys.executable); print(ultralytics.__version__, torch.__version__)"
```

Jika perintah di atas gagal, aktifkan venv terlebih dahulu atau panggil Python dari venv secara langsung:

```powershell
& "C:\path\ke\venv\Scripts\python.exe" robot_yolo_tracking.py --source 0 --label-id
```

## Menjalankan

### 1. Webcam, mode inventory + line

```bash
python robot_yolo_tracking.py --source 0 --mode both --conf 0.35 --csv logs/demo.csv
```

### 2. Semua kelas, label Indonesia, trail, snapshot

```bash
python robot_yolo_tracking.py --source 0 --label-id --show-trail --snapshots
```

### 3. Fokus ke orang dan ponsel

```bash
python robot_yolo_tracking.py --source 0 --classes "person,cell phone" --conf 0.30
```

Atau memakai nama Indonesia:

```bash
python robot_yolo_tracking.py --source 0 --classes "manusia,ponsel"
```

### 4. Menguji file video

```bash
python robot_yolo_tracking.py --source video_uji.mp4 --mode both --no-display --csv logs/video.csv
```

### 5. Objek kecil (HP, botol) agar lebih mudah terdeteksi

```bash
python robot_yolo_tracking.py --source 0 --conf 0.25 --imgsz 960
```

`--imgsz 960` lebih lambat, tetapi membantu objek kecil. Jika FPS terlalu rendah, kembali ke 640.

### 6. Uji logika tanpa model/kamera

```bash
python robot_yolo_tracking.py --self-test
```

## Kontrol keyboard

| Tombol | Fungsi |
|---|---|
| `q` / `ESC` | Keluar dan menulis ringkasan |
| `s` | Simpan screenshot frame ke `snapshots/` |
| `r` | Reset hitungan (objek yang masih aktif tetap dihitung) |

## Mode penghitungan

### Inventory

Objek dihitung unik berdasarkan track ID. Cocok untuk objek diam di meja:

- `botol: 1 aktif / 1 unik`
- `ponsel: 2 aktif / 2 unik`
- `manusia: 1 aktif / 3 unik` (3 orang berbeda yang pernah terlihat)

- **Aktif** = objek yang masih terlihat saat ini.
- **Unik** = jumlah track ID berbeda yang pernah terkonfirmasi.

Objek baru masuk hitungan setelah muncul minimal `--min-hits` frame (default 3) untuk mengurangi false positive. Track yang hilang lebih dari `--max-age` frame (default 30) dianggap keluar, tetapi hitungan uniknya tetap disimpan.

### Line-crossing

Garis virtual dibuat pada posisi `--line-pos` (default 0,6 dari tinggi frame). Setiap objek yang pusat bbox-nya melewati garis dihitung satu kali, dengan arah:

- horizontal: `turun` / `naik`
- vertical: `kanan` / `kiri`

`--line-margin` (default 0,02) adalah zona hysteresis agar objek yang bergetar di sekitar garis tidak dihitung berulang.

Contoh:

```bash
python robot_yolo_tracking.py --source 0 --mode line --line-pos 0.6 --line-margin 0.02
python robot_yolo_tracking.py --source 0 --mode line --line-orientation vertical --line-pos 0.5
```

## Output

### CSV

Default: `logs/session_YYYYMMDD_HHMMSS.csv`. Nonaktifkan dengan `--no-csv`, atau tentukan path dengan `--csv`.

| Kolom | Isi |
|---|---|
| `timestamp` | Waktu event |
| `frame` | Nomor frame |
| `event` | `new_object`, `exit`, `line_cross`, `summary`, `safety_stop`, `safety_clear` |
| `track_id` | ID ByteTrack |
| `class_id` | ID kelas COCO |
| `class_name` | Nama kelas bahasa Inggris |
| `label` | Label tampilan (Indonesia jika `--label-id`) |
| `confidence` | Confidence deteksi |
| `direction` | Arah garis atau status safety |
| `x1,y1,x2,y2` | Bounding box |
| `active_total` | Total objek aktif saat event |
| `unique_total` | Total objek unik saat event |
| `class_active` | Jumlah aktif untuk kelas tersebut |
| `class_unique` | Jumlah unik untuk kelas tersebut |

### Snapshot dan screenshot

- `--snapshots` menyimpan crop objek baru: `snapshots/<label>_<id>_<waktu>.jpg`.
- Tombol `s` menyimpan frame penuh: `snapshots/screenshot_<waktu>.jpg`.

## Safety stop opsional (serial)

Firmware `Robot.ino` yang sudah ada menerima:

- `'0'` = berhenti
- `'1'` = maju

Program dapat dipakai dalam dua gaya:

**1. Safety stop saja** — robot tidak diperintahkan maju; program hanya mengirim `'0'` saat bahaya.

```bash
python robot_yolo_tracking.py --source 0 --serial-port COM3
```

**2. Drive / maju otomatis** — program mengirim `'1'` saat zona aman dan `'0'` saat bahaya.

```bash
python robot_yolo_tracking.py --source 0 --serial-port COM3 --drive --clear-frames 3
```

Tanpa `--drive`, roda memang tidak akan berputar karena tidak ada perintah `'1'` yang dikirim. Ini disengaja agar robot tidak bergerak tiba-tiba.

Parameter:

- `--danger-zone x1,y1,x2,y2` — default `0.25,0.55,0.75,1.0` (tengah bawah frame).
- `--danger-height 0.35` — tinggi bbox minimal relatif terhadap tinggi frame.
- `--danger-frames 5` — jumlah frame berturut-turut sebelum stop.
- `--clear-frames 10` — jumlah frame aman berturut-turut sebelum maju/resume.
- `--drive` — maju otomatis saat aman, termasuk saat program baru dimulai.
- `--resume` — hanya mengirim `'1'` lagi setelah robot pernah berhenti karena bahaya; tidak menggerakkan robot di awal.

Warna zona menunjukkan kondisi objek saat ini:

- **Merah** = ada objek besar di zona bahaya.
- **Hijau** = zona sedang aman, meskipun robot mungkin masih berstatus `STOP` di panel karena `--resume`/`--drive` tidak aktif.

> **Peringatan:** `'1'` membuat robot maju. Uji dengan roda diangkat atau baterai dilepas. Saat program keluar, program mengirim `'0'`.

## Struktur file

```text
Praktek Robot YOLO Tracking/
├── RENCANA_IMPLEMENTASI.md
├── README.md
├── requirements.txt
├── .gitignore
├── labels_id.py
├── robot_yolo_tracking.py
├── logs/          # dibuat otomatis
└── snapshots/     # dibuat otomatis
```

## Pengujian dan data untuk laporan

Skenario yang disarankan:

| Skenario | Yang dicatat |
|---|---|
| 5–8 objek diam di meja | Jumlah manual vs sistem per kelas |
| Objek masuk/keluar frame | `new_object`/`exit`, apakah ada double-count |
| Objek melewati garis | Jumlah dan arah |
| Objek saling menutupi | ID switch atau objek hilang |
| Objek kecil (HP) | Pengaruh `--conf` dan `--imgsz` |
| Banyak objek | FPS dan keterbacaan panel |

Contoh tabel hasil:

| Kelas | Manual | Sistem (unik) | Selisih | Akurasi |
|---|---:|---:|---:|---:|
| manusia | 2 | 2 | 0 | 100% |
| botol | 3 | 3 | 0 | 100% |
| ponsel | 2 | 1 | 1 | 50% |

Rumus akurasi hitung:

```text
akurasi = (1 - |manual - sistem| / manual) x 100%
```

Catat juga FPS rata-rata dan jumlah ID switch sebagai keterbatasan.

## Troubleshooting

| Masalah | Solusi |
|---|---|
| `ModuleNotFoundError: ultralytics` | `pip install -r requirements.txt` |
| `ModuleNotFoundError: lap` | `pip install lapx` (requirements sudah memakai `lapx`) |
| PyTorch/Ultralytics gagal di Python 3.14 | Buat venv Python 3.11/3.12 |
| Kamera tidak terbuka | Coba `--source 1`; cek izin kamera Windows |
| Video tidak bisa dibuka | Konversi ke H.264 MP4: `ffmpeg -i input.mp4 -c:v libx264 -pix_fmt yuv420p output.mp4`, lalu pakai `--source output.mp4` |
| `cv2.imshow` error / tidak ada GUI | Gunakan `--no-display` |
| Model tidak terunduh | Unduh `yolov8n.pt` dan letakkan di folder yang sama |
| Objek kecil tidak terdeteksi | Turunkan `--conf` ke 0.25–0.30, naikkan `--imgsz` ke 960 |
| Hitungan dobel | Naikkan `--min-hits`, gunakan kamera statis, filter kelas |
| ID berpindah saat objek tertutup | Keterbatasan tracking; catat di laporan |
| Panel terlalu penuh | Kurangi `--panel-classes` atau filter `--classes` |
| Serial tidak terhubung | Cek `COM` di Device Manager, tutup Serial Monitor Arduino IDE |
| Roda tidak berputar | Tanpa `--drive`, program hanya mengirim `'0'` (safety stop), bukan `'1'`. Tambahkan `--drive` dan pastikan COM benar |
| Zona merah setelah objek keluar | Zona merah hanya saat objek masih terdeteksi di zona; status `STOP` di panel adalah latch. Tambahkan `--drive`/`--resume` atau turunkan `--clear-frames` |

## Keterbatasan

- Model pretrained COCO hanya mengenali 80 kelas; objek di luar kelas tersebut tidak dikenali.
- `--label-id` memakai urutan kelas COCO. Untuk model custom, gunakan tanpa `--label-id` atau sesuaikan `labels_id.py`.
- Objek kecil dan objek yang saling menutupi dapat kehilangan ID atau berganti ID.
- Hitungan unik bergantung pada `--min-hits` dan `--max-age`; nilai default perlu disesuaikan dengan FPS dan durasi objek.
- Mode line mengandalkan kamera yang relatif diam; kamera goyang dapat memicu lintasan palsu.
- Program ini belum melakukan training model custom.

## Pengembangan lanjutan

- Model custom untuk objek spesifik (mis. peralatan laboratorium).
- Dashboard web atau Telegram.
- Object search: robot mencari objek berdasarkan kelas yang diminta.
- Integrasi LED/buzzer pada ESP32 saat objek baru terdeteksi.
- Penyimpanan hasil ke database (SQLite) selain CSV.
