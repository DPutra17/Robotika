# Laporan UAS Praktikum Robotika — Kendali Robot Bela Negara BNU 4.0 Generasi II dengan Deteksi Objek YOLOv8

| Nama / NIM | Effandy Perwira Dwi Putra / 23081010308 |
|---|---|
| Kelompok | 1 |
| Mata kuliah | Robotika |
| Tanggal praktik | 26 November 2026 |
| Perangkat | Robot Bela Negara BNU 4.0 Generasi II (ESP32 + driver motor + 2 motor DC) |
| Kode program | `robot_yolo.py`, `Robot/Robot.ino` |


## 1. Tujuan

1. Mengimplementasikan deteksi objek YOLOv8 pada kamera robot Bela Negara BNU 4.0 Generasi II.
2. Memakai hasil deteksi untuk mengambil keputusan kendali: mengirim perintah berhenti (`'0'`) atau maju (`'1'`) ke ESP32 melalui serial.
3. Menganalisis perilaku sistem, keterbatasan, dan potensi perbaikan dari kendali berbasis persepsi kamera.

## 2. Dasar Teori (ringkas)

- **Robot Bela Negara BNU 4.0 Generasi II** — robot edukasi yang tersusun dari papan akrilik, dua motor DC sebagai penggerak roda, driver motor H-bridge, mikrokontroler ESP32, dan laptop yang diletakkan di atas robot. Pada artikel referensi, driver yang dipakai adalah L298N, tinggi laptop 24 cm, papan akrilik komponen 12,71 cm, serta kamera webcam 4 MegaPixel (Rasjid dkk., 2024). Laptop berfungsi sebagai pengolah citra sekaligus pengirim perintah ke ESP32.
- **Komunikasi serial (UART)** — UART mengirim data bit demi bit secara asinkron, sehingga kedua sisi harus memakai baud rate yang sama. Praktik ini memakai 115200 baud, format 8N1. Di sisi laptop, port serial dibuka dengan PySerial; di sisi robot, ESP32 membaca byte dengan `Serial.read()`.
- **Protokol perintah satu byte** — Python mengirim karakter ASCII `'0'`/`'1'` (satu byte, tanpa newline). Firmware membandingkan byte tersebut dengan `'0'`–`'5'` dan menggerakkan motor sesuai tabel perintah. Protokol ini sederhana dan hemat, tetapi tidak memiliki nomor urut, checksum, atau balasan (ACK).
- **PWM dan driver H-bridge** — kecepatan motor diatur duty cycle PWM; arah putar diatur kombinasi pin IN1/IN2 pada driver. ESP32 membangkitkan PWM lewat peripheral LEDC dengan frekuensi 30 kHz, resolusi 8 bit (duty 0–255), dan duty tetap 215 (≈84,3%). Karena kedua pin enable berada pada channel LEDC yang sama, kedua motor selalu menerima duty yang sama.
- **YOLOv8** — algoritma deteksi objek berbasis CNN yang memproses gambar sekali jalan (*single-stage detector*) dan menghasilkan *bounding box*, kelas, serta skor keyakinan (*confidence*). Praktik ini memakai model `yolov8n.pt` (versi nano) yang sudah dilatih pada dataset COCO (80 kelas umum), bukan model yang dilatih khusus seperti pada artikel referensi.
- **Ambang keyakinan** — pada `robot_yolo.py`, deteksi dengan confidence > 0,70 dianggap valid dan robot dihentikan; deteksi dengan confidence ≤ 0,70 diabaikan dan robot diperintahkan maju.
- **OpenCV** — dipakai untuk membuka kamera (`cv2.VideoCapture`), menggambar *bounding box* dan nama kelas, serta menampilkan jendela `Webcam`.

Referensi:

1. Rasjid, A. A., Rahmat, B., & Sihananto, A. N. (2024). Implementasi YOLOv8 Pada Robot Deteksi Objek. *Journal of Technology and System Information*, 1(3), 1–9. https://doi.org/10.47134/jtsi.v1i3.2969
2. Ultralytics. *YOLOv8 Documentation*. https://docs.ultralytics.com
3. pySerial Documentation. https://pyserial.readthedocs.io
4. OpenCV Documentation. https://docs.opencv.org
5. Espressif Systems. *ESP32 Series Datasheet*. https://www.espressif.com/sites/default/files/documentation/esp32_datasheet_en.pdf
6. Espressif. *Arduino-ESP32 LEDC (PWM) API*. https://docs.espressif.com/projects/arduino-esp32/en/latest/api/ledc.html

## 3. Alat dan Bahan

| No | Alat/Bahan | Keterangan |
|---|---|---|
| 1 | Robot Bela Negara BNU 4.0 Generasi II | ESP32, driver motor, 2 motor DC, roda, papan akrilik |
| 2 | Laptop | Windows, Python 3.14 (terlihat pada terminal saat praktik) |
| 3 | Kabel USB | Penghubung laptop–ESP32 (sekaligus port COM) |
| 4 | Webcam | Kamera untuk praktik YOLO (terpasang/menghadap depan robot) |
| 5 | Arduino IDE | Untuk mengunggah `Robot.ino` ke ESP32 |
| 6 | Library Python | `pyserial`, `opencv-python`, `ultralytics` (skrip masih mengimpor `keyboard` meski tidak memakainya) |

## 4. Arsitektur Sistem

```
Webcam --> OpenCV --> YOLOv8n --> confidence > 0,70 ?
                                     | ya            | tidak
                                     v               v
                                kirim '0'       kirim '1'
                                     |               |
                            (jika ada objek)  (jika ada objek)
                                     +-----> ESP32 <-+
                                               |
                                        driver motor
```

Laptop menjadi pengendali utama. Manusia tidak lagi memilih perintah secara langsung; keputusan `'0'` atau `'1'` diambil dari hasil inferensi YOLO pada setiap objek yang terdeteksi di frame.

## 5. Konfigurasi Perangkat Keras dan Firmware

### 5.1 Konfigurasi pin

| Fungsi | GPIO ESP32 | Keterangan |
|---|---|---|
| Motor kiri IN1 | 22 | Arah putar motor kiri |
| Motor kiri IN2 | 23 | Arah putar motor kiri |
| Motor kiri EN | 21 | Enable/PWM, channel LEDC 0 |
| Motor kanan IN1 | 17 | Arah putar motor kanan |
| Motor kanan IN2 | 18 | Arah putar motor kanan |
| Motor kanan EN | 16 | Enable/PWM, channel LEDC 0 |
| Serial USB | — | 115200 baud, 8N1 |

Parameter PWM pada firmware: `freq = 30000` Hz, `resolution = 8` bit, `dutyCycle = 215` (215/255 ≈ 84,3%). Kedua pin enable dihubungkan ke channel LEDC 0, sehingga tidak ada pengaturan kecepatan kiri dan kanan secara terpisah.

### 5.2 Tabel perintah firmware

| Perintah | Aksi | Logika pin (IN1/IN2) | Sifat gerak |
|---|---|---|---|
| `'1'` | Maju | Kiri HIGH/LOW, kanan HIGH/LOW | Terus berjalan sampai perintah berikutnya |
| `'2'` | Belok kiri | Kiri LOW/HIGH, kanan HIGH/LOW | Pivot kiri; motor tetap aktif setelah `delay(200)` |
| `'3'` | Belok kanan | Kiri HIGH/LOW, kanan LOW/HIGH | Pivot kanan; motor tetap aktif setelah `delay(200)` |
| `'4'` | Mundur | Kiri LOW/HIGH, kanan LOW/HIGH | Terus berjalan sampai perintah berikutnya |
| `'5'` | Berhenti lalu belok kiri | Semua LOW → pivot kiri | Berhenti 200 ms, lalu berputar kiri terus |
| `'0'` | Berhenti | Semua LOW | Motor berhenti (mode *coast*, bukan *brake*) |

Program YOLO pada praktik ini hanya memakai perintah `'0'` (berhenti) dan `'1'` (maju), sehingga perilaku belok dan mundur tidak dipakai oleh loop deteksi.

## 6. Prosedur

1. Hubungkan robot ke laptop dengan kabel USB.
2. Buka `Robot/Robot.ino` di Arduino IDE, pilih board ESP32 dan port yang sesuai, lalu unggah.
3. Tutup Serial Monitor Arduino IDE agar port COM tidak dipakai dua program.
4. Pastikan library Python terpasang:
   ```bash
   pip install pyserial opencv-python ultralytics
   ```
5. Sesuaikan nilai `port` pada `robot_yolo.py` dengan port COM yang muncul di Device Manager (praktik ini memakai `COM11`; port yang terdeteksi saat ini adalah `COM3`).
6. Letakkan robot di area pengujian dan arahkan kamera ke depan.
7. Jalankan `python robot_yolo.py`.
8. Tunggu model `yolov8n.pt` termuat (file akan diunduh otomatis bila belum ada).
9. Arahkan objek (mis. orang, kursi, botol) ke kamera dan amati *bounding box*, nama kelas, serta respons robot.
10. Tekan `q` pada jendela `Webcam` untuk berhenti; program mengirim `'0'` sebelum keluar.
11. Rekam video praktik dan catat objek yang terdeteksi beserta respons robot.

## 7. Hasil Percobaan

Program berhasil memuat model dan membuka kamera. Setiap frame diproses oleh YOLOv8n; untuk setiap objek yang terdeteksi, program menggambar kotak dan nama kelas, lalu mengambil keputusan berdasarkan nilai confidence.

Mekanisme keputusan yang dijalankan kode:

| Kondisi | Perintah serial | Perilaku robot yang dirancang |
|---|---|---|
| Ada objek dengan confidence > 0,70 | `'0'` | Robot berhenti |
| Ada objek dengan confidence ≤ 0,70 | `'1'` | Robot maju |
| Tidak ada objek terdeteksi | Tidak ada byte dikirim | Robot melanjutkan perintah terakhir |
| Objek lebih dari satu dalam satu frame | Beberapa byte dikirim | Perintah objek terakhir yang diproses yang berlaku |

![Robot BNU dan laptop saat praktik](../laporan/gambar/01_robot_bnu.jpg)

*Gambar 7.1 — Robot Bela Negara BNU 4.0 Generasi II yang terhubung ke laptop saat praktik. Bukti video praktik YOLO tersedia pada tautan di bagian Lampiran.*

**Catatan pengambilan data kuantitatif.** Nilai confidence dihitung di dalam kode (`confidence = math.ceil((box.conf[0] * 100)) / 100`), tetapi tidak dicetak ke jendela maupun terminal, dan program tidak menyimpan log CSV atau screenshot. Karena itu tabel kuantitatif per objek (objek, nilai confidence, perkiraan jarak, respons) tidak dapat direkonstruksi dari artefak kode yang ada. Pengamatan pada praktik ini bersifat kualitatif: robot merespons objek yang dikenali kamera sesuai logika di atas, sedangkan angka confidence dan FPS tidak tercatat.

Agar pengukuran kuantitatif dapat dilakukan, confidence perlu ditampilkan pada gambar atau dicetak, misalnya:

```python
cv2.putText(img, f"{classNames[cls]} {confidence:.2f}", (x1, y1 - 10),
            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 0, 0), 2)
```

Keterbatasan pencatatan ini menjadi salah satu alasan pengembangan program **YOLO Tracking** yang menambahkan track ID, log CSV, snapshot, FPS, dan zona bahaya ([`Laporan_YOLO_Tracking.md`](../Praktek%20Robot%20YOLO%20Tracking/Laporan_YOLO_Tracking.md)).

## 8. Analisis

1. **Apakah komunikasi serial berjalan sesuai rancangan?** Ya, setelah port yang benar dipilih dan Serial Monitor ditutup. Pengiriman satu byte dari Python langsung direspons oleh firmware. Pesan balasan firmware (`Robot Maju !!!`, `Robot Berhenti !!!`) tidak dibaca oleh Python, sehingga komunikasi bersifat satu arah untuk perintah. Program mengirim `'0'` saat menekan `q`, tetapi tidak menangani kondisi error di tengah loop.

2. **Bagaimana alur keputusan YOLO?** Kamera menghasilkan frame 640×480, model YOLOv8n mendeteksi objek, lalu kode memeriksa confidence setiap kotak. Jika confidence > 0,70, robot dihentikan; jika tidak, robot dimajukan. Secara fungsional, sistem ini merupakan **penghindar objek sederhana**: robot berhenti ketika melihat objek yang dikenal, bukan mendekati objek. Ini berbeda dari artikel referensi yang melatih model khusus 7 kelas (botol, kursi, manusia, pot, galon, tong sampah, ember) dengan 150 gambar per kelas dan mengevaluasi mAP. Praktik ini memakai model pretrained COCO, sehingga kelas yang dapat dideteksi jauh lebih banyak (80 kelas), tetapi tidak ada pengukuran presisi, recall, atau mAP untuk kondisi ruangan praktik.

3. **Apa kelemahan logika keputusan YOLO?** Ada tiga hal utama. Pertama, perintah dikirim untuk **setiap** kotak; jika dalam satu frame ada beberapa objek, byte terakhir yang menang, sehingga keputusan bisa tidak stabil tergantung urutan pemrosesan. Kedua, jika tidak ada objek, tidak ada byte yang dikirim, sehingga robot tetap menjalankan perintah terakhir — kondisi berbahaya jika objek sebelumnya membuat robot berhenti lalu objek hilang. Ketiga, objek di mana pun dalam frame (termasuk jauh di pinggir) dapat memicu berhenti; tidak ada pembatasan area pandang (ROI), jarak, atau kelas tertentu. Perbaikan yang disarankan: pilih kotak dengan confidence tertinggi, filter kelas yang relevan, batasi ROI di tengah/bawah frame, gunakan luas bounding box sebagai perkiraan jarak, dan kirim perintah hanya saat status berubah (mis. `maju → berhenti`).

4. **Seberapa cepat reaksi sistem?** Waktu reaksi total adalah jumlah waktu pengambilan frame, inferensi YOLOv8n, penulisan serial, pembacaan byte oleh ESP32, dan respons motor. Nilai FPS tidak diukur pada praktik ini karena kode tidak menghitungnya. Pada laptop tanpa GPU, inferensi YOLOv8n umumnya memakan puluhan hingga ratusan milidetik per frame, sehingga robot dapat bergerak beberapa sentimeter sebelum perintah berhenti diproses. Untuk aplikasi yang lebih kritis, FPS perlu diukur dan kecepatan robot diturunkan atau jarak aman ditambah.

5. **Mengapa pendekatan per-frame belum cukup?** Karena program tidak memiliki memori terhadap objek. Objek yang sama dapat memicu keputusan berulang-ulang di setiap frame, jumlah objek tidak diketahui, dan tidak ada riwayat lintasan. Pengembangan YOLO Tracking menambahkan ByteTrack agar setiap objek memiliki ID yang konsisten, lalu memakai ID tersebut untuk inventory, line-crossing, log CSV, dan pengendalian zona bahaya.

## 9. Kendala dan Solusi

| Kendala | Penyebab | Solusi yang dilakukan/diusulkan |
|---|---|---|
| `ModuleNotFoundError: No module named 'keyboard'` | `robot_yolo.py` mengimpor `keyboard` meski tidak memakainya | Hapus baris `import keyboard` yang tidak terpakai, atau pasang library dengan `pip install keyboard` |
| `SerialException: could not open port ...` | Port COM sedang dipakai Serial Monitor Arduino IDE atau program lain | Tutup Serial Monitor/program lain, cabut dan sambungkan ulang USB, lalu jalankan skrip kembali |
| Port berbeda antara praktik (`COM11` vs `COM3`) | Penomoran COM bergantung pada port USB dan driver yang terpasang | Sesuaikan variabel `port` atau buat deteksi port otomatis |
| Robot tetap bergerak saat tidak ada objek | Kode tidak mengirim perintah saat `boxes` kosong | Tambahkan `else: ser.write(b'0')` atau *watchdog* di firmware |
| Keputusan berubah-ubah saat banyak objek | Setiap kotak menulis byte secara bergantian | Pilih kotak dengan confidence tertinggi dan kirim satu perintah per frame |
| Nilai confidence tidak terlihat | Kode hanya menggambar nama kelas, bukan confidence | Tampilkan `confidence` pada `cv2.putText` atau cetak ke terminal |
| Firmware gagal dikompilasi pada Arduino-ESP32 core 3.x | `ledcSetup()`/`ledcAttachPin()` sudah dihapus pada core 3.x | Gunakan core 2.0.x (seperti pada praktik UTS) atau migrasikan ke API `ledcAttach()` |
| `yolov8n.pt` belum tersedia | Model belum diunduh | Biarkan Ultralytics mengunduh otomatis saat pertama kali dijalankan, atau letakkan file model di folder skrip |
| Kamera tidak terbuka | Indeks kamera salah atau izin kamera Windows dimatikan | Ganti `cv2.VideoCapture(0)` menjadi `1`, atau aktifkan izin kamera |

## 10. Kesimpulan

Deteksi objek YOLOv8n berhasil diimplementasikan pada kamera robot Bela Negara BNU 4.0 Generasi II. Hasil deteksi dipakai untuk mengambil keputusan kendali: objek dengan confidence > 0,70 memicu perintah `'0'` (berhenti), sedangkan objek dengan confidence ≤ 0,70 memicu `'1'` (maju). Dengan demikian robot dapat bereaksi terhadap objek di depannya tanpa operator menekan tombol.

Sistem masih memiliki keterbatasan: keputusan diambil per kotak sehingga tidak stabil saat banyak objek, tidak ada perintah saat tidak ada deteksi, seluruh area frame dianggap relevan, dan nilai confidence/FPS tidak tercatat sehingga evaluasi kuantitatif belum dilakukan. Perbaikan yang disarankan adalah pemilihan kotak dengan confidence tertinggi, ROI/jarak minimum, pengiriman perintah hanya saat status berubah, serta pencatatan FPS dan confidence. Keterbatasan inilah yang kemudian diatasi oleh program YOLO Tracking dengan ByteTrack, inventory, line-crossing, log CSV, snapshot, dan zona bahaya.

## 11. Lampiran

- Kode kendali YOLO: [`robot_yolo.py`](robot_yolo.py)
- Firmware ESP32: [`Robot/Robot.ino`](Robot/Robot.ino)
- Video praktik YOLO: https://drive.google.com/file/d/1wKdEM-h0YazkFMjDheav35tsQnilEIU-/view?usp=sharing
- Laporan pengembangan YOLO Tracking: [`../Praktek Robot YOLO Tracking/Laporan_YOLO_Tracking.md`](../Praktek%20Robot%20YOLO%20Tracking/Laporan_YOLO_Tracking.md)
- Repositori: https://github.com/DPutra17/Robotika/tree/main/Robotika/UAS
