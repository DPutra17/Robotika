# Rencana Implementasi — YOLO + ByteTrack: Smart Object Inventory & Counting

## 1. Latar belakang

Praktik YOLO sebelumnya hanya melakukan deteksi per frame: jika ada objek dengan confidence tinggi, robot berhenti. Program tersebut belum memiliki memori terhadap objek, sehingga:

- objek yang sama dapat memicu keputusan berulang-ulang,
- jumlah objek tidak diketahui,
- tidak ada informasi lintasan atau riwayat objek.

Program baru menambahkan **ByteTrack** agar setiap objek memiliki track ID yang konsisten antar-frame. Dengan ID tersebut, program dapat menghitung objek unik per kelas, menghitung objek yang melewati garis, mencatat log, dan (opsional) mengirim sinyal berhenti ke robot ketika objek masuk zona bahaya.

## 2. Tujuan

1. Mendeteksi objek multi-kelas (80 kelas COCO) menggunakan YOLOv8n.
2. Melacak objek antar-frame menggunakan ByteTrack dan memberikan track ID.
3. Menghitung jumlah objek unik per kelas (mode inventory).
4. Menghitung objek yang melewati garis virtual (mode line-crossing).
5. Menyediakan tampilan real-time: bounding box, ID, label, confidence, hitungan, dan FPS.
6. Menyimpan log CSV dan screenshot untuk analisis laporan.
7. Menyediakan opsi zona bahaya yang dapat mengirim perintah berhenti ke ESP32 tanpa mengubah firmware.

## 3. Ruang lingkup

### Termasuk (MVP)

- Input webcam (`--source 0`) atau file video.
- Model `yolov8n.pt` pretrained COCO, semua kelas secara default.
- Filter kelas opsional (`--classes person,cell phone`).
- Mode `inventory`, `line`, dan `both`.
- Track ID, trail lintasan, hitungan aktif dan kumulatif per kelas.
- Garis virtual horizontal/vertikal dengan hysteresis untuk mengurangi hitungan ganda.
- Panel statistik dan FPS.
- Log CSV per event.
- Screenshot manual (`s`) dan snapshot objek baru (opsional).
- Label Indonesia opsional (`--label-id`).
- Kontrol keyboard: `q`/ESC keluar, `s` screenshot, `r` reset hitungan.
- `--self-test` untuk menguji logika counting tanpa model/ultralytics.
- Serial stop opsional ke ESP32 (`--serial-port`), memakai perintah `'0'`/`'1'` yang sudah ada.

### Tidak termasuk (fase berikutnya)

- Melatih model custom atau membuat dataset baru.
- Navigasi otonom, PID, atau object-following.
- Dashboard web/Telegram.
- Perubahan firmware untuk LED/buzzer (bisa ditambahkan terpisah).

## 4. Arsitektur

```text
Webcam / video
      │
      ▼
YOLOv8n (deteksi 80 kelas COCO)
      │  boxes: xyxy, conf, cls
      ▼
ByteTrack (track ID per objek)
      │
      ├── InventoryCounter
      │     ├── track aktif per kelas
      │     ├── track unik kumulatif per kelas
      │     └── event objek baru / keluar
      │
      ├── LineCounter
      │     ├── sisi objek terhadap garis
      │     ├── deteksi perpindahan sisi
      │     └── hitungan masuk/keluar per kelas
      │
      ├── CsvLogger
      ├── SnapshotSaver (opsional)
      ├── SafetyMonitor (opsional, serial)
      └── UI OpenCV (box, trail, panel, FPS)
```

## 5. Struktur file

```text
Praktek Robot YOLO Tracking/
├── RENCANA_IMPLEMENTASI.md
├── README.md
├── requirements.txt
├── .gitignore
├── labels_id.py
├── robot_yolo_tracking.py
├── logs/                 # dibuat otomatis saat runtime
└── snapshots/            # dibuat otomatis saat runtime
```

## 6. Detail desain

### 6.1 Deteksi dan tracking

- Model dimuat dengan `YOLO(args.model)`.
- Tracking memakai `model.track(..., persist=True, tracker="bytetrack.yaml", conf=..., iou=..., imgsz=..., classes=...)`.
- Track ID diambil dari `results[0].boxes.id`.
- Jika `boxes.id` belum tersedia pada frame pertama, objek tetap digambar tetapi belum dihitung.
- Semua kelas COCO dipakai secara default; filter kelas hanya jika `--classes` diisi.

### 6.2 InventoryCounter

- Menyimpan `TrackState` per track ID: kelas, label, confidence, bbox, pusat, trail, `frames_seen`, status `confirmed`.
- Objek baru dianggap `confirmed` setelah muncul minimal `--min-hits` frame (default 3) untuk mengurangi false positive.
- Hitungan:
  - **aktif**: track confirmed yang masih terlihat.
  - **unik**: jumlah track ID unik yang pernah confirmed, per kelas.
- Track yang tidak terlihat lebih dari `--max-age` frame dihapus dari daftar aktif; hitungan unik tetap disimpan.
- Event `new_object` dan `exit` dicatat ke CSV.

### 6.3 LineCounter

- Garis horizontal (default) pada `--line-pos` (0–1 dari tinggi frame) atau vertikal pada posisi x.
- Hysteresis `--line-margin` (default 0,02) mencegah hitungan berulang saat objek bergetar di sekitar garis.
- Sisi objek hanya diperbarui jika pusat bbox melewati garis ± margin.
- Perpindahan sisi dihitung satu kali, dengan arah:
  - horizontal: `down` / `up`
  - vertical: `right` / `left`
- Hitungan disimpan per kelas dan total.
- Hanya track confirmed yang dihitung.

### 6.4 Mode

| Mode | Perilaku |
|---|---|
| `inventory` | Fokus menghitung objek unik per kelas; garis tidak digambar |
| `line` | Fokus menghitung objek yang melewati garis; inventory tetap berjalan untuk ID |
| `both` | Menampilkan dan menghitung keduanya (default) |

### 6.5 Panel UI

- Bounding box berwarna per kelas.
- Label: `#ID nama_kelas confidence`.
- Trail opsional (`--show-trail`).
- Panel kiri atas: mode, FPS, total aktif, total unik, daftar kelas (aktif/unik), dan hitungan garis.
- Jumlah baris panel dibatasi `--panel-classes` (default 5); sisanya diringkas. Panel juga dibatasi maksimal 50% tinggi frame agar tidak menutupi objek/garis.
- Panduan tombol ditampilkan di bawah panel.

### 6.6 CSV

Kolom:

`timestamp, frame, event, track_id, class_id, class_name, label, confidence, direction, x1, y1, x2, y2, active_total, unique_total, class_active, class_unique`

Event:

- `new_object` — track baru confirmed.
- `exit` — track keluar dari daftar aktif.
- `line_cross` — objek melewati garis.
- `summary` — ringkasan akhir (satu baris per kelas).
- `safety_stop` / `safety_clear` — jika serial aktif.

### 6.7 Snapshot

- `--snapshots` menyimpan crop objek baru ke `snapshots/<label>_<id>_<timestamp>.jpg`.
- `s` menyimpan frame penuh ke `snapshots/screenshot_<timestamp>.jpg`.
- Nama file dibersihkan dari karakter yang tidak valid.

### 6.8 Serial safety (opsional)

- Aktif hanya jika `--serial-port` diberikan.
- Zona bahaya default: x 25–75%, y 55–100% frame.
- Objek dianggap berbahaya jika pusatnya di zona dan tinggi bbox ≥ `--danger-height` (default 0,35 dari tinggi frame) selama `--danger-frames` frame.
- Saat bahaya: kirim `'0'` (stop).
- `--drive`: kirim `'1'` saat zona aman, termasuk saat program baru mulai; setelah bahaya, maju lagi saat clear. Ini yang membuat roda berputar.
- `--resume`: hanya kirim `'1'` lagi setelah robot pernah berhenti karena bahaya; tidak menggerakkan robot di awal.
- Tanpa `--drive`/`--resume`, roda tidak bergerak; program hanya safety stop.
- Warna zona mengikuti kondisi objek saat ini: merah jika ada objek bahaya, hijau jika zona aman. Status `STOP` di panel menunjukkan latch robot.
- Saat program keluar: kirim `'0'`.
- Tidak ada perubahan firmware; perintah `'0'`/`'1'` sudah didukung `Robot.ino`.

### 6.9 CLI

```bash
python robot_yolo_tracking.py --source 0 --mode both --conf 0.35 --csv logs/hasil.csv
python robot_yolo_tracking.py --source video.mp4 --classes person,cell phone --line-pos 0.6
python robot_yolo_tracking.py --source 0 --label-id --snapshots --show-trail
python robot_yolo_tracking.py --self-test
```

Argumen utama:

- `--source` — `0` untuk webcam atau path video.
- `--model` — default `yolov8n.pt`.
- `--tracker` — default `bytetrack.yaml`.
- `--mode` — `inventory`, `line`, `both`.
- `--classes` — `all` atau daftar nama/ID.
- `--conf`, `--iou`, `--imgsz`, `--device`.
- `--line-pos`, `--line-orientation`, `--line-margin`.
- `--min-hits`, `--max-age`.
- `--label-id`, `--show-trail`, `--snapshots`, `--panel-classes`.
- `--csv`, `--no-display`, `--max-frames`.
- `--serial-port`, `--drive`, `--resume`, `--danger-zone`, `--danger-height`, `--danger-frames`, `--clear-frames`.
- `--self-test`.

## 7. Penanganan error

| Kondisi | Perilaku |
|---|---|
| `ultralytics` tidak terpasang | Pesan instalasi, keluar dengan kode 1 |
| `opencv-python` tidak terpasang | Pesan instalasi, keluar dengan kode 1 |
| Model tidak ditemukan | Ultralytics mengunduh otomatis; jika gagal, tampilkan pesan |
| Kamera/video tidak bisa dibuka | Pesan jelas + saran cek indeks/path |
| `boxes.id` kosong | Objek digambar tanpa hitungan; lanjut frame berikutnya |
| `lap`/`lapx` belum terpasang | Pesan saran `pip install lapx` |
| Port serial gagal dibuka | Peringatan, program tetap jalan tanpa serial |
| CSV tidak bisa ditulis | Peringatan, program tetap jalan tanpa CSV |

## 8. Pengujian

### 8.1 Self-test (tanpa model)

`--self-test` menguji:

1. Satu track yang sama muncul 5 frame → unik = 1.
2. Dua track berbeda dengan kelas sama → unik = 2.
3. Track muncul 2 frame dengan `min_hits=3` → belum dihitung.
4. Track melewati garis horizontal atas → bawah → hitungan `down` = 1.
5. Track melewati balik bawah → atas → hitungan `up` = 1.
6. Hysteresis: objek bergetar di sekitar garis tidak menambah hitungan.

### 8.2 Uji dengan webcam/video

| Skenario | Yang diamati |
|---|---|
| 5–8 objek diam di meja | Hitungan unik per kelas vs hitungan manual |
| Objek masuk/keluar frame | Tidak ada double-count; event `new_object`/`exit` tercatat |
| Objek melewati garis | Arah dan jumlah sesuai |
| Objek saling menutupi | ID switch / objek hilang dicatat sebagai keterbatasan |
| Objek kecil (HP) | Pengaruh `--conf` dan `--imgsz` |
| Banyak objek | FPS dan keterbacaan panel |

### 8.3 Metrik laporan

- Akurasi hitung: `(1 - |manual - sistem| / manual) × 100%`.
- FPS rata-rata.
- Jumlah ID switch.
- Jumlah false positive/negative pada sampel frame.

## 9. Kriteria selesai

- [ ] Program berjalan dengan webcam dan file video.
- [ ] Semua kelas COCO terdeteksi dan dapat difilter.
- [ ] Track ID stabil pada objek yang terlihat terus-menerus.
- [ ] Mode inventory menampilkan hitungan aktif dan unik per kelas.
- [ ] Mode line menghitung lintasan tanpa double-count saat objek bergetar.
- [ ] CSV terbentuk dan berisi event yang benar.
- [ ] `--self-test` lulus.
- [ ] README berisi cara instalasi, penggunaan, dan troubleshooting.
- [ ] Screenshot/CSV contoh siap dipakai untuk laporan.

## 10. Risiko dan mitigasi

| Risiko | Mitigasi |
|---|---|
| PyTorch/Ultralytics tidak mendukung Python 3.14 | Gunakan venv Python 3.11/3.12 |
| `lap`/`lapx` gagal dipasang di Windows | Gunakan Python 3.11/3.12 atau `pip install lapx` |
| Objek kecil sulit dideteksi | Turunkan `--conf`, naikkan `--imgsz`, dekatkan objek |
| ID switch saat objek tertutup | Catat sebagai keterbatasan; gunakan `--min-hits` dan `--max-age` yang sesuai |
| Garis bergetar karena kamera goyang | Gunakan `--line-margin`, kamera statis |
| Banyak kelas membuat panel penuh | Batasi `--panel-classes`, filter `--classes` |
| Serial menggerakkan robot tak terduga | Default `--resume` mati; uji dengan roda diangkat |

## 11. Rencana laporan

Setelah implementasi dan pengujian, laporan mencakup:

1. Tujuan dan latar belakang (deteksi reaktif vs tracking/counting).
2. Dasar teori: YOLOv8, ByteTrack, COCO, tracking ID, line-crossing.
3. Arsitektur dan alur program.
4. Penjelasan mode inventory dan line.
5. Hasil: tabel hitungan manual vs sistem, FPS, screenshot.
6. Analisis: kelebihan, keterbatasan (ID switch, objek kecil, occlusion).
7. Kesimpulan dan pengembangan lanjutan.
