# Inventarisasi dan Penghitungan Objek Berbasis YOLOv8n dan ByteTrack untuk Kendali Pengaman serta Surveillance Robot Bela Negara BNU 4.0 Generasi II

**Effandy Perwira Dwi Putra**  
NIM 23081010308 — Kelompok 1 — Praktikum Robotika  
Tanggal percobaan: 10 Desember 2026

---

## Abstrak

Praktik YOLO sebelumnya hanya melakukan deteksi objek per frame untuk menghentikan robot, sehingga tidak memiliki memori terhadap objek dan tidak menghasilkan data kuantitatif. Penelitian eksperimen ini mengembangkan sistem persepsi yang menggabungkan detektor YOLOv8n untuk 80 kelas COCO dengan pelacak ByteTrack, lalu memakai track ID untuk inventarisasi objek unik, penghitungan objek yang melewati garis virtual, pencatatan event ke CSV, penyimpanan snapshot, serta kendali pengaman opsional ke ESP32. Sistem diuji melalui self-test logika tanpa model, demonstrasi webcam, dan uji integrasi serial tiruan. Self-test lulus untuk tujuh skenario, termasuk inventarisasi, hysteresis garis, safety stop, dan mode `--drive` dengan urutan perintah `1 → 0 → 1`. Pada demonstrasi webcam, sistem mencatat 2 objek aktif dan 4 objek unik (3 manusia dan 1 ponsel), satu lintasan turun dan satu lintasan naik, serta 2 event `safety_stop` dan 1 `safety_clear`; panel menampilkan FPS 10,1. Hasil menunjukkan bahwa kombinasi YOLOv8n dan ByteTrack mampu menyediakan persepsi multi-kelas untuk kendali reaktif dan surveilans berbasis log, dengan keterbatasan pada objek kecil, oklusi, ID switch, dan beban komputasi CPU tanpa GPU.

**Kata kunci:** YOLOv8, ByteTrack, deteksi objek, pelacakan objek, kendali robot, surveillance, ESP32

---

## 1. Pendahuluan

Robot Bela Negara BNU 4.0 Generasi II adalah platform robot edukasi yang memakai ESP32, driver motor H-bridge, dua motor DC, dan laptop sebagai pengolah data [1]. Pada praktik UAS sebelumnya, robot dikendalikan dengan keyboard atau dengan deteksi objek YOLOv8 per frame: jika ada objek dengan confidence di atas 0,70 robot dihentikan, dan jika tidak robot dimajukan. Logika tersebut memiliki beberapa kelemahan: keputusan diambil untuk setiap kotak sehingga tidak stabil saat ada banyak objek, tidak ada perintah ketika tidak ada deteksi, seluruh area frame dianggap relevan, dan tidak ada pencatatan confidence, FPS, maupun riwayat objek.

Selain itu, deteksi per frame tidak mengenal identitas objek antar-frame. Objek yang sama dapat memicu keputusan berulang kali, jumlah objek unik tidak dapat diketahui, dan lintasan objek tidak terekam. Untuk keperluan kendali dan surveillance, robot membutuhkan persepsi yang tidak hanya menjawab “apa yang terlihat”, tetapi juga “objek mana yang sama” dan “apa yang terjadi pada objek tersebut dari waktu ke waktu”.

Eksperimen ini bertujuan membangun dan mengevaluasi program `robot_yolo_tracking.py` yang mendeteksi objek dari semua 80 kelas COCO memakai YOLOv8n, melacak objek antar-frame memakai ByteTrack sehingga setiap objek memiliki track ID, menghitung objek aktif dan objek unik per kelas (*inventory mode*), menghitung objek yang melewati garis virtual beserta arahnya (*line-crossing mode*), menyimpan log CSV, crop snapshot, dan screenshot untuk analisis, serta menyediakan zona bahaya yang dapat menghentikan robot melalui serial dan mode `--drive` yang mengirim perintah maju saat zona aman dan berhenti saat bahaya tanpa mengubah firmware `Robot.ino`.

Kontribusi eksperimen ini adalah integrasi deteksi, pelacakan, penghitungan, pencatatan, dan kendali pengaman dalam satu program yang tetap kompatibel dengan firmware praktik sebelumnya. Pengujian gerak fisik penuh dibatasi oleh kondisi baterai robot yang tidak stabil, sehingga verifikasi difokuskan pada demonstrasi persepsi di laptop/webcam, self-test logika, dan uji integrasi serial tiruan; firmware robot tetap sama dan sudah mendukung perintah `'0'` dan `'1'`.

## 2. Tinjauan Pustaka

**Deteksi objek YOLO.** YOLO (*You Only Look Once*) memformulasikan deteksi objek sebagai satu kali regresi pada gambar penuh, sehingga deteksi dapat berjalan dalam satu tahap [2]. Ultralytics mengembangkan keluarga YOLOv8 dengan model nano (`yolov8n.pt`) yang ringan untuk inferensi CPU [3]. Model pretrained Ultralytics dilatih pada dataset COCO yang memuat 80 kelas objek umum seperti manusia, kendaraan, hewan, perabot, dan perlengkapan sehari-hari [4], [5].

**Pelacakan objek multi-objek.** ByteTrack adalah tracker yang mengasosiasikan hampir semua kotak deteksi, termasuk kotak dengan confidence rendah, ke track yang sudah ada [6]. Asosiasi ini menjaga identitas objek antar-frame dan mengurangi kehilangan track ketika objek tertutup sementara. Pada Ultralytics, ByteTrack tersedia sebagai konfigurasi tracker (`bytetrack.yaml`) yang dijalankan dengan `model.track(..., persist=True)` [3]. Implementasi ini membutuhkan modul `lap`; pada Windows, paket `lapx` dipakai karena menyediakan modul tersebut dan lebih mudah dipasang.

**Kendali dan surveillance berbasis persepsi.** Artikel referensi Rasjid dkk. melatih model YOLOv8 khusus untuk 7 kelas (botol, kursi, manusia, pot, galon, tong sampah, ember) dengan 150 gambar per kelas dan mengevaluasi mAP [1]. Eksperimen ini berbeda: model tidak dilatih ulang, tetapi memakai model pretrained 80 kelas COCO dan menambahkan lapisan pelacakan, penghitungan, pencatatan, serta kendali pengaman. Untuk kendali, hasil persepsi diterjemahkan menjadi perintah aktuator melalui serial [7], [8]. Untuk surveillance, sistem berperan sebagai pemantau pasif yang mencatat event dan menyimpan bukti visual, bukan sebagai sistem pengenalan wajah atau identifikasi pribadi.

## 3. Metode

### 3.1 Arsitektur sistem

```
Webcam / video
      │
      ▼
YOLOv8n (deteksi 80 kelas COCO)
      │  boxes: xyxy, confidence, class
      ▼
ByteTrack (track ID per objek)
      │
      ├── InventoryCounter ──► aktif & unik per kelas, event new_object/exit
      ├── LineCounter ───────► event line_cross (naik/turun, kiri/kanan)
      ├── CsvLogger ─────────► logs/*.csv (semua event + ringkasan)
      ├── SnapshotSaver ─────► crop objek baru + screenshot manual
      ├── SafetyMonitor ─────► zona bahaya, kirim '0'/'1' via serial (opsional)
      └── UI OpenCV ─────────► bbox, ID, label, trail, panel, FPS
```

Seluruh pipeline berjalan di laptop. Kamera atau file video menjadi input; ESP32 hanya menerima byte perintah `'0'`/`'1'` melalui USB serial bila opsi serial diaktifkan.

### 3.2 Deteksi objek dengan YOLOv8n

Program memuat `yolov8n.pt` dan memanggil `model.track` pada setiap frame dengan parameter default: `imgsz=640`, `conf=0.35`, `iou=0.5`, tracker `bytetrack.yaml` [3]. Semua kelas COCO dipakai secara default (80 kelas); filter opsional `--classes` menerima nama Inggris, nama Indonesia (mis. `manusia,ponsel`), atau ID kelas. Label Bahasa Indonesia tersedia melalui `--label-id` dan dipetakan di `labels_id.py` untuk seluruh 80 kelas [5]. Setiap deteksi menghasilkan kotak `(x1, y1, x2, y2)`, kelas, confidence, dan track ID.

### 3.3 Pelacakan objek dengan ByteTrack

ByteTrack memberi ID yang konsisten untuk objek yang sama antar-frame. Program menyimpan `TrackState` per ID: kelas, label, confidence terakhir, kotak, pusat, riwayat titik untuk trail, jumlah frame terlihat, status konfirmasi, dan status snapshot. Objek baru dihitung setelah muncul minimal `--min-hits` frame (default 3) untuk menekan false positive. Track yang hilang lebih dari `--max-age` frame (default 30) dianggap keluar dari daftar aktif, tetapi hitungan uniknya tetap disimpan. Bila `boxes.id` belum tersedia pada frame awal, objek tetap digambar tetapi belum dihitung.

### 3.4 Mode inventory

Mode inventory menghitung dua besaran per kelas:

- **aktif** — track terkonfirmasi yang masih terlihat pada frame saat ini;
- **unik** — jumlah track ID berbeda yang pernah terkonfirmasi untuk kelas tersebut.

Event `new_object` dicatat saat track pertama kali terkonfirmasi, dan event `exit` dicatat saat track keluar dari daftar aktif. Tombol `r` mereset hitungan tetapi mempertahankan objek yang masih aktif.

### 3.5 Mode line-crossing

Garis virtual horizontal diletakkan pada posisi `--line-pos` (default 0,6 dari tinggi frame) atau vertikal pada posisi tertentu. Setiap track terkonfirmasi yang pusat kotaknya melewati garis dihitung satu kali dengan arah `turun`/`naik` (horizontal) atau `kanan`/`kiri` (vertikal). Margin hysteresis `--line-margin` (default 0,02) mencegah hitungan berulang ketika objek bergetar di sekitar garis. Mode `both` menjalankan inventory dan line-crossing sekaligus.

### 3.6 AI untuk kendali dan surveillance

Program menyediakan tiga mekanisme yang menjadikan hasil persepsi sebagai dasar kendali dan surveillance.

**a. Zona bahaya dan safety stop.** Zona bahaya dinyatakan dalam koordinat ternormalisasi `(x1, y1, x2, y2)` dengan default `0.25, 0.55, 0.75, 1.0` (tengah bawah frame). Sebuah track dianggap berbahaya jika pusat kotaknya berada di dalam zona dan tinggi kotaknya minimal `--danger-height` (default 0,35 dari tinggi frame). Jika kondisi bahaya bertahan `--danger-frames` frame berturut-turut (default 5), program mengirim byte `'0'` ke ESP32 sehingga motor berhenti. Warna zona mengikuti kondisi objek saat ini: merah jika ada objek bahaya, hijau jika zona aman. Status di panel dapat tetap `STOP` karena sifat *latch* keselamatan.

**b. Mode `--drive` dan `--resume`.** Tanpa opsi tambahan, program hanya melakukan safety stop dan tidak pernah mengirim `'1'`, sehingga roda tidak berputar. Dengan `--drive`, program mengirim `'1'` (maju) setelah `--clear-frames` frame aman berturut-turut (default 10), termasuk saat program baru mulai, dan mengirim `'0'` saat bahaya; setelah objek keluar dan zona kembali aman, robot maju lagi. Opsi `--resume` hanya melanjutkan setelah robot pernah berhenti karena bahaya, tanpa menggerakkan robot di awal. Saat program keluar, program selalu mengirim `'0'` lalu menutup port. Firmware `Robot.ino` tidak diubah karena sudah menerima `'0'` (berhenti) dan `'1'` (maju) [1], [8].

**c. Surveillance berbasis log.** Setiap event (`new_object`, `exit`, `line_cross`, `safety_stop`, `safety_clear`, `summary`) ditulis ke CSV dengan kolom waktu, nomor frame, ID track, kelas, label, confidence, arah/status, koordinat kotak, dan total aktif/unik. Opsi `--snapshots` menyimpan crop setiap objek baru ke `snapshots/`, sedangkan tombol `s` menyimpan screenshot frame penuh. Panel OpenCV menampilkan mode, FPS, total aktif/unik, ringkasan per kelas, hitungan garis, dan status safety. Dengan demikian surveillance bersifat pasif dan dapat diaudit: sistem mencatat apa yang terlihat tanpa mengenali identitas pribadi. Data disimpan lokal.

### 3.7 Self-test logika

Opsi `--self-test` menguji logika tanpa model dan kamera. Tujuh skenario yang diuji adalah: (1) satu track muncul 5 frame dihitung 1 unik; (2) dua track berbeda dengan kelas sama dihitung 2 unik; (3) `min_hits=3` menunda konfirmasi sampai frame ketiga; (4) lintasan garis atas→bawah→atas menghasilkan `down=1` dan `up=1` dengan hysteresis; (5) reset hitungan mempertahankan objek aktif; (6) safety monitor mengirim `'0'` setelah `danger_frames` lalu `'1'` setelah `clear_frames` pada mode resume; (7) mode `--drive` mengirim urutan `'1' → '0' → '1'` saat aman, bahaya, dan aman kembali.

### 3.8 Lingkungan dan skenario pengujian

| Komponen | Spesifikasi |
|---|---|
| Robot | Robot Bela Negara BNU 4.0 Generasi II (ESP32 + driver motor + 2 motor DC) |
| Port serial | `COM3` — Silicon Labs CP210x USB to UART Bridge, 115200 baud |
| Firmware | `../Praktek Robot YOLO/Robot/Robot.ino` (tidak diubah) |
| Python | 3.11.9 (virtual environment) |
| Library | Ultralytics 8.4.231, PyTorch 2.15.0+cpu, OpenCV 5.1.0, `lapx` 0.13.1, pyserial 3.5 |
| Model | `yolov8n.pt` pretrained COCO (80 kelas) |
| Sumber uji | Webcam (`--source 0`) |
| Kendali serial | Opsi `--drive --clear-frames 3 --danger-frames 3`; diuji dengan self-test dan modul serial tiruan |

Skenario pengujian meliputi: (a) self-test logika; (b) demonstrasi webcam mode `both` dengan person dan ponsel, label Indonesia, trail, snapshot, CSV, dan serial; (c) uji integrasi serial tiruan untuk memverifikasi byte yang dikirim mode `--drive`.

## 4. Hasil dan Pembahasan

### 4.1 Hasil self-test logika

Perintah `python robot_yolo_tracking.py --self-test` menghasilkan keluaran `Self-test logika tracking/counting: LULUS` dengan kode keluar 0. Ketujuh skenario pada Bagian 3.7 lulus, termasuk verifikasi urutan byte mode `--drive` (`1 → 0 → 1`). Hasil ini menunjukkan logika penghitungan, hysteresis, dan safety monitor berjalan terlepas dari model YOLO maupun perangkat keras.

### 4.2 Demonstrasi webcam

Demonstrasi webcam dijalankan dengan mode `both`, label Indonesia, trail, snapshot, CSV (`logs/demo.csv`), dan zona bahaya. Tampilan program ditunjukkan pada Gambar 1.

![Tampilan program YOLO Tracking pada demonstrasi webcam](laporan/gambar/01_tampilan_tracking.jpg)

*Gambar 1 — Tampilan program pada demonstrasi webcam: mode `both`, FPS 10,1, dua objek aktif dan empat objek unik (3 manusia, 1 ponsel), satu lintasan turun dan satu lintasan naik, garis 60%, zona bahaya merah, dan status `Safety: STOP`.*

Panel mencatat 2 objek aktif dan 4 objek unik: manusia 1 aktif / 3 unik dan ponsel 1 aktif / 1 unik. Garis horizontal pada posisi 60% mencatat 1 lintasan turun dan 1 lintasan naik. Zona bahaya berwarna merah karena ada objek di dalam zona dan status safety menunjukkan `STOP`.

Log CSV demonstrasi (disalin ke [`laporan/data/demo_webcam.csv`](laporan/data/demo_webcam.csv)) memuat 12 event dan 2 baris ringkasan seperti diringkas pada Tabel 1.

**Tabel 1 — Ringkasan event CSV demonstrasi webcam**

| Frame | Event | ID | Kelas | Confidence | Arah/Status | Aktif | Unik |
|---:|---|---:|---|---:|---|---:|---:|
| 3 | `new_object` | 1 | person (manusia) | 0,9312 | — | 1 | 1 |
| 5 | `safety_stop` | — | — | — | stop | 1 | 1 |
| 43 | `safety_clear` | — | — | — | clear | 1 | 1 |
| 47 | `line_cross` | 1 | person (manusia) | 0,9385 | up | 1 | 1 |
| 51 | `line_cross` | 1 | person (manusia) | 0,9385 | down | 1 | 1 |
| 68 | `safety_stop` | — | — | — | stop | 1 | 1 |
| 103 | `new_object` | 2 | cell phone (ponsel) | 0,6523 | — | 2 | 2 |
| 160 | `new_object` | 4 | person (manusia) | 0,4638 | — | 3 | 3 |
| 261 | `exit` | 4 | person (manusia) | 0,8993 | — | 2 | 3 |
| 280 | `new_object` | 10 | person (manusia) | 0,4385 | — | 3 | 4 |
| 285 | `exit` | 9 | remote | 0,5277 | — | 2 | 4 |
| 314 | `exit` | 10 | person (manusia) | 0,4855 | — | 2 | 4 |

Ringkasan akhir pada frame 400: cell phone/ponsel 1 aktif / 1 unik dan person/manusia 1 aktif / 3 unik; total 2 aktif, 4 unik. Rentang waktu log 11:42:18.193–11:42:57.709 (39,5 detik untuk 400 frame, ≈10,1 FPS) sesuai dengan FPS pada panel. Track `remote` (ID 9) tercatat keluar tanpa menambah hitungan unik kelasnya (`class_unique = 0`), contoh track sementara yang tidak dikonfirmasi sebagai objek unik.

### 4.3 Uji integrasi serial dan mode `--drive`

Uji integrasi memakai modul serial tiruan (`serial.py` pengganti) dengan argumen `--serial-port FAKE --drive --clear-frames 2 --danger-frames 2`. Program membuka port, menulis byte `b'1'` setelah dua frame aman (`safety_clear`), lalu menulis `b'0'` saat keluar dan menutup port; ringkasan akhir menampilkan `Safety monitor : STOP`. Hasil ini sesuai dengan kontrak firmware: `'1'` membuat robot maju dan `'0'` menghentikan motor. Pengujian gerak fisik penuh tidak dilakukan karena kondisi baterai robot; verifikasi perilaku aktuator mengandalkan kesamaan firmware dengan praktik sebelumnya dan uji serial tiruan.

### 4.4 Perbandingan dengan program YOLO per frame

**Tabel 2 — Perbandingan `robot_yolo.py` dan `robot_yolo_tracking.py`**

| Aspek | `robot_yolo.py` (praktik sebelumnya) | `robot_yolo_tracking.py` (eksperimen ini) |
|---|---|---|
| Model | YOLOv8n pretrained COCO | YOLOv8n pretrained COCO, semua 80 kelas |
| Identitas objek | Tidak ada, hanya per frame | Track ID ByteTrack antar-frame |
| Keputusan kendali | Per kotak, confidence > 0,70 → `'0'`, lainnya `'1'` | Zona bahaya + tinggi minimum + `danger_frames`, opsional `--drive`/`--resume` |
| Conditional saat tidak ada objek | Tidak mengirim perintah | Terus memantau; aman → tidak berubah atau maju pada `--drive` |
| Penghitungan | Tidak ada | Aktif & unik per kelas, line-crossing dengan hysteresis |
| Pencatatan | Tidak ada | CSV event + summary, snapshot, screenshot, FPS |
| Tampilan | Bounding box + nama kelas | Bounding box, ID, confidence, trail, panel, zona bahaya |
| Firmware | `Robot.ino` | `Robot.ino` yang sama, tanpa perubahan |

### 4.5 Metode AI: dari deteksi ke pelacakan dan penghitungan

YOLOv8n berperan sebagai *perception layer* yang mengubah piksel menjadi daftar objek beserta kelas, kotak, dan confidence [2], [3]. Pada eksperimen ini seluruh 80 kelas COCO dipakai sehingga sistem tidak terbatas pada satu jenis objek; label Indonesia hanya mengubah nama tampilan tanpa mengubah model. Pada demonstrasi webcam, model mendeteksi manusia dan ponsel sekaligus, termasuk ponsel dengan confidence 0,6523.

ByteTrack menambahkan *temporal layer*: objek yang sama dipertahankan ID-nya antar-frame [6]. ID inilah yang memungkinkan penghitungan unik tidak berulang setiap frame. Pada demonstrasi webcam, tiga manusia berbeda terhitung sebagai 3 unik meskipun hanya 1 yang aktif pada akhir sesi; ponsel terhitung 1 unik dengan confidence 0,6523. Mode line-crossing memakai posisi pusat kotak terhadap garis dengan margin hysteresis, sehingga gerakan maju-mundur objek di sekitar garis tidak langsung dihitung berulang. Pada demonstrasi webcam, satu objek tercatat melewati garis ke atas lalu ke bawah (masing-masing satu kali).

### 4.6 AI untuk kendali

Untuk kendali, sistem menerjemahkan persepsi menjadi aksi aktuator melalui aturan eksplisit: objek harus berada di zona bahaya, cukup tinggi relatif terhadap frame, dan bertahan beberapa frame sebelum perintah `'0'` dikirim. Aturan ini mengurangi keputusan palsu akibat deteksi sesaat dan membatasi area yang relevan ke jalur robot. Mode `--drive` menutup celah pada praktik sebelumnya: tanpa `--drive`, program hanya bisa menghentikan robot dan tidak pernah memajukannya, sehingga roda tidak berputar meski zona aman; dengan `--drive`, program mengirim `'1'` saat aman dan `'0'` saat bahaya, lalu maju kembali setelah zona bersih. Pemisahan `--drive` dan `--resume` memberikan dua tingkat kehati-hatian: `--drive` untuk demonstrasi otonom penuh, `--resume` untuk robot yang hanya melanjutkan setelah pernah berhenti, dan mode default untuk safety stop pasif. Warna zona merah/hijau memisahkan kondisi persepsi saat ini dari status latch keselamatan di panel, sehingga operator tidak salah mengira objek masih berada di zona padahal sudah keluar.

Keterbatasan kendali tetap ada. Latensi total mencakup inferensi YOLO, pelacakan, pengiriman serial, dan respons motor; pada CPU tanpa GPU, pemrosesan sekitar 10 FPS berarti satu keputusan setiap ≈100 ms. Robot dapat bergerak beberapa sentimeter sebelum perintah stop diproses. Selain itu, keputusan hanya memakai pusat dan tinggi kotak, belum memakai kedalaman atau kecepatan objek, dan belum ada watchdog firmware jika komunikasi terputus.

### 4.7 AI untuk surveillance

Dalam peran surveillance, sistem bersifat pasif: ia mengamati, menghitung, dan mencatat. Log CSV memberi jejak audit per event (waktu, frame, ID, kelas, confidence, arah, kotak, total), snapshot menyimpan bukti visual crop objek baru, dan screenshot manual menyimpan frame penuh. Panel menampilkan ringkasan real-time. Kombinasi ini berguna untuk menghitung orang atau kendaraan yang melewati garis, menginventarisasi objek di meja, dan mencatat pelanggaran zona bahaya. Namun, sistem tidak melakukan pengenalan wajah, tidak menyimpan identitas pribadi, dan seluruh data disimpan lokal di laptop. Untuk penggunaan surveillance yang lebih luas, diperlukan kebijakan privasi, pembatasan retensi data, dan transparansi kepada orang yang direkam.

### 4.8 Keterbatasan dan ancaman validitas

1. **Objek kecil dan oklusi.** Ponsel (0,6523) terdeteksi pada confidence lebih rendah; objek yang saling menutupi dapat kehilangan ID atau mengalami ID switch. Eksperimen ini belum mengukur jumlah ID switch secara sistematis.
2. **Akurasi hitung belum diuji terhadap ground truth manual.** Demonstrasi webcam menunjukkan hitungan yang konsisten dengan isi adegan, tetapi belum ada tabel perbandingan manual vs sistem pada banyak objek diam seperti yang direncanakan di README.
3. **FPS bervariasi.** Nilai 10,1 FPS berasal dari panel sesi webcam; pengukuran FPS pada kondisi beban dan perangkat keras lain belum dilakukan. Perbandingan FPS antar-kondisi memerlukan pengukuran steady-state yang terpisah dari startup.
4. **Kamera dan garis.** Mode line-crossing mengandalkan kamera relatif diam; kamera goyang dapat memicu lintasan palsu meskipun sudah ada hysteresis.
5. **Kendali fisik terbatas.** Kondisi baterai robot membatasi demonstrasi gerak; verifikasi serial dilakukan dengan self-test dan serial tiruan, bukan pengukuran gerak fisik berulang.

### 4.9 Pengembangan lanjutan

Pengembangan yang disarankan: (a) melatih model custom untuk objek laboratorium di luar 80 kelas COCO; (b) menambah dashboard web/Telegram dan basis data SQLite; (c) menambahkan navigasi atau object-following dengan PID; (d) menambahkan LED/buzzer di ESP32 saat objek baru terdeteksi; (e) mengukur akurasi hitung, ID switch, dan latensi secara kuantitatif pada dataset uji yang lebih besar; serta (f) menambahkan watchdog komunikasi di firmware.

## 5. Kesimpulan

Program YOLO Tracking berhasil mengintegrasikan YOLOv8n untuk 80 kelas COCO, ByteTrack untuk identitas objek antar-frame, inventory dan line-crossing, pencatatan CSV/snapshot, serta kendali pengaman dan mode `--drive` ke ESP32 tanpa mengubah firmware. Self-test lulus untuk tujuh skenario logika. Demonstrasi webcam mencatat 2 objek aktif dan 4 objek unik dengan FPS panel 10,1. Uji serial tiruan memverifikasi urutan perintah `'1'` saat aman dan `'0'` saat keluar/bahaya.

Sistem menunjukkan potensi metode AI untuk kendali robot (zona bahaya, safety stop, drive) dan surveillance (inventory, line-crossing, log event, snapshot). Keterbatasan utama adalah objek kecil, oklusi/ID switch, belum adanya evaluasi akurasi hitung terhadap ground truth, latensi pada CPU tanpa GPU, dan keterbatasan demonstrasi gerak fisik karena kondisi baterai. Perbaikan diarahkan pada model custom, pengukuran kuantitatif, dashboard, dan watchdog komunikasi.

## Daftar Pustaka

[1] Rasjid, A. A., Rahmat, B., & Sihananto, A. N. (2024). Implementasi YOLOv8 Pada Robot Deteksi Objek. *Journal of Technology and System Information*, 1(3), 1–9. https://doi.org/10.47134/jtsi.v1i3.2969

[2] Redmon, J., Divvala, S., Girshick, R., & Farhadi, A. (2016). You Only Look Once: Unified, Real-Time Object Detection. *Proceedings of the IEEE Conference on Computer Vision and Pattern Recognition (CVPR)*, 779–788. https://doi.org/10.1109/CVPR.2016.91

[3] Ultralytics. *YOLOv8 Documentation*. https://docs.ultralytics.com

[4] Lin, T.-Y., Maire, M., Belongie, S., Hays, J., Perona, P., Ramanan, D., Dollár, P., & Zitnick, C. L. (2014). Microsoft COCO: Common Objects in Context. *European Conference on Computer Vision (ECCV)*, 740–755. https://arxiv.org/abs/1405.0312

[5] Ultralytics. *COCO Dataset Classes and Pretrained Models*. https://docs.ultralytics.com/datasets/detect/coco/

[6] Zhang, Y., Sun, P., Jiang, Y., Yu, D., Weng, F., Yuan, Z., Luo, P., Liu, W., & Wang, X. (2022). ByteTrack: Multi-Object Tracking by Associating Every Detection Box. *European Conference on Computer Vision (ECCV)*. https://arxiv.org/abs/2110.06864

[7] pySerial Documentation. https://pyserial.readthedocs.io

[8] Espressif Systems. *ESP32 Series Datasheet*. https://www.espressif.com/sites/default/files/documentation/esp32_datasheet_en.pdf

## Lampiran: Ketersediaan Kode dan Data

- Kode program: [`robot_yolo_tracking.py`](robot_yolo_tracking.py)
- Label Indonesia 80 kelas COCO: [`labels_id.py`](labels_id.py)
- Dokumentasi penggunaan: [`README.md`](README.md)
- Rencana implementasi: [`RENCANA_IMPLEMENTASI.md`](RENCANA_IMPLEMENTASI.md)
- Firmware ESP32 (tidak diubah): [`../Praktek Robot YOLO/Robot/Robot.ino`](../Praktek%20Robot%20YOLO/Robot/Robot.ino)
- Data demonstrasi webcam: [`laporan/data/demo_webcam.csv`](laporan/data/demo_webcam.csv)
- Video praktik: https://drive.google.com/file/d/1WxbMyCTK3Bvj-qztHoSXgnaOPCnRQx_P/view?usp=sharing
- Repositori: https://github.com/DPutra17/Robotika/tree/main/Robotika/UAS
