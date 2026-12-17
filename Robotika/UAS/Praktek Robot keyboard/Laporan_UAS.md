# Laporan UAS Praktikum Robotika — Kendali Robot Bela Negara BNU 4.0 Generasi II dengan Keyboard dan YOLOv8

| Nama / NIM | Effandy Perwira Dwi Putra / 23081010308 |
|---|---|
| Kelompok | 1 |
| Mata kuliah | Robotika |
| Tanggal praktik | 26 November 2026 |
| Perangkat | Robot Bela Negara BNU 4.0 Generasi II (ESP32 + driver motor + 2 motor DC) |
| Kode program | `Praktek Robot keyboard/robot_keyboard.py`, `Praktek Robot YOLO/robot_yolo.py`, `Robot/Robot.ino` |

## 1. Tujuan

1. Mengendalikan gerak robot Bela Negara BNU 4.0 Generasi II dari laptop melalui komunikasi serial menggunakan Python.
2. Memetakan perintah keyboard ke arah gerak robot (maju, mundur, belok kiri, belok kanan, berhenti).
3. Mengimplementasikan deteksi objek YOLOv8 pada kamera robot dan memakai hasil deteksi untuk menghentikan robot.
4. Menganalisis perilaku sistem, keterbatasan, dan potensi perbaikan dari kedua metode kendali.

## 2. Dasar Teori (ringkas)

- **Robot Bela Negara BNU 4.0 Generasi II** — robot edukasi yang tersusun dari papan akrilik, dua motor DC sebagai penggerak roda, driver motor H-bridge, mikrokontroler ESP32, dan laptop yang diletakkan di atas robot. Pada artikel referensi, driver yang dipakai adalah L298N, tinggi laptop 24 cm, papan akrilik komponen 12,71 cm, serta kamera webcam 4 MegaPixel (Rasjid dkk., 2024). Laptop berfungsi sebagai pengolah citra sekaligus pengirim perintah ke ESP32.
- **Komunikasi serial (UART)** — UART mengirim data bit demi bit secara asinkron, sehingga kedua sisi harus memakai baud rate yang sama. Praktik ini memakai 115200 baud, format 8N1. Di sisi laptop, port serial dibuka dengan PySerial; di sisi robot, ESP32 membaca byte dengan `Serial.read()`.
- **Protokol perintah satu byte** — Python mengirim karakter ASCII `'0'`–`'4'` (satu byte, tanpa newline). Firmware membandingkan byte tersebut dengan `'0'`–`'5'` dan menggerakkan motor sesuai tabel perintah. Protokol ini sederhana dan hemat, tetapi tidak memiliki nomor urut, checksum, atau balasan (ACK).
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
| 6 | Library Python | `pyserial`, `opencv-python`, `ultralytics`, `keyboard` |

## 4. Arsitektur Sistem

```
PRAKTEK 1 — KENDALI KEYBOARD

  Keyboard --> robot_keyboard.py --(USB serial, 115200 8N1)--> ESP32
                                                                 |
                                                    GPIO 22/23/21 + 17/18/16
                                                                 |
                                                           driver motor
                                                                 |
                                                     motor kiri & kanan


PRAKTEK 2 — KENDALI YOLO

  Webcam --> OpenCV --> YOLOv8n --> confidence > 0,70 ?
                                           | ya            | tidak
                                           v               v
                                      kirim '0'       kirim '1'
                                           |               |
                                           +-----> ESP32 <-+
                                                     |
                                              driver motor
```

Pada kedua praktik, laptop menjadi pengendali utama. Praktik 1 memakai manusia sebagai pengambil keputusan (memilih perintah lewat keyboard), sedangkan Praktik 2 memakai hasil inferensi YOLO sebagai pengambil keputusan.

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

Catatan penting: pada perintah `'2'`, `'3'`, dan `'5'`, `delay(200)` hanya menahan eksekusi program selama 200 ms; setelah itu `loop()` selesai dan motor **tetap** diberi sinyal belok. Jadi perintah belok bersifat “belok terus” sampai ada perintah `'0'` atau perintah lain. Untuk belok dengan sudut tertentu, durasi belok harus dikendalikan dari sisi Python atau firmware harus menambahkan stop setelah durasi tertentu.

## 6. Prosedur

### 6.1 Persiapan

1. Hubungkan robot ke laptop dengan kabel USB.
2. Buka `Robot/Robot.ino` di Arduino IDE, pilih board ESP32 dan port yang sesuai, lalu unggah.
3. Tutup Serial Monitor Arduino IDE agar port COM tidak dipakai dua program.
4. Pastikan library Python terpasang:
   ```bash
   pip install pyserial opencv-python ultralytics keyboard
   ```
5. Sesuaikan nilai `port` pada skrip dengan port COM yang muncul di Device Manager (praktik ini memakai `COM3` untuk keyboard dan `COM11` untuk YOLO).

### 6.2 Praktik 1 — Kendali keyboard

1. Jalankan `python robot_keyboard.py`.
2. Pastikan muncul pesan `Terhubung ke COM3 pada 115200 baudrate.`
3. Kirim perintah `1`, `2`, `3`, `4`, dan `0`; amati gerak robot.
4. Tekan `q` untuk keluar.
5. Rekam video praktik dan catat urutan perintah yang diuji.

### 6.3 Praktik 2 — Kendali YOLO

1. Letakkan robot di area pengujian dan arahkan kamera ke depan.
2. Jalankan `python robot_yolo.py`.
3. Tunggu model `yolov8n.pt` termuat (file akan diunduh otomatis bila belum ada).
4. Arahkan objek (mis. orang, kursi, botol) ke kamera dan amati *bounding box*, nama kelas, serta respons robot.
5. Tekan `q` pada jendela `Webcam` untuk berhenti; program mengirim `'0'` sebelum keluar.
6. Rekam video praktik dan catat objek yang terdeteksi beserta respons robot.

## 7. Hasil Percobaan

### 7.1 Kendali keyboard

Koneksi serial berhasil setelah Serial Monitor Arduino IDE ditutup. Terminal menampilkan pesan koneksi dan urutan perintah yang dikirim (Gambar 7.1 dan 7.2).

![Robot BNU dan laptop saat praktik](laporan/gambar/01_robot_bnu.jpg)

*Gambar 7.1 — Robot Bela Negara BNU 4.0 Generasi II yang terhubung ke laptop saat praktik.*

![Koneksi serial dan perintah awal](laporan/gambar/02_koneksi_serial.png)

*Gambar 7.2 — Terminal menunjukkan koneksi `COM3` pada 115200 baud dan perintah `1` (maju) serta `0` (stop).*

![Urutan perintah 1-0-1-2-3-4](laporan/gambar/03_uji_perintah.png)

*Gambar 7.3 — Urutan pengujian `1 → 0 → 1 → 2 → 3 → 4` beserta balasan program.*

Hasil pengujian gerak:

| No | Perintah | Byte terkirim | Respons program | Respons robot yang teramati |
|---|---|---|---|---|
| 1 | `1` | `b'1'` | `Kirim: 1 (FOWARD)` | Kedua roda berputar ke depan, robot maju |
| 2 | `0` | `b'0'` | `Kirim: 0 (STOP)` | Kedua roda berhenti |
| 3 | `1` | `b'1'` | `Kirim: 1 (FOWARD)` | Robot maju kembali |
| 4 | `2` | `b'2'` | `Kirim: 2 (TURN LEFT)` | Roda kiri berputar mundur, roda kanan maju; robot berputar ke kiri dan terus berputar sampai perintah berikutnya |
| 5 | `3` | `b'3'` | `Kirim: 3 (TURN RIGHT)` | Roda kiri maju, roda kanan mundur; robot berputar ke kanan |
| 6 | `4` | `b'4'` | `Kirim: 4 (BACKWARD)` | Kedua roda berputar mundur, robot mundur |
| 7 | `q` | — | `Keluar dari program.` | Program berhenti dan port serial ditutup |

Seluruh perintah menghasilkan respons yang sesuai dengan logika firmware. Tidak ada perintah yang gagal terkirim setelah koneksi berhasil. Perbedaan utama antar perintah terletak pada kombinasi arah putar kedua motor, bukan pada kecepatan, karena duty PWM selalu 215.

### 7.2 Kendali YOLO

Program berhasil memuat model dan membuka kamera. Setiap frame diproses oleh YOLOv8n; untuk setiap objek yang terdeteksi, program menggambar kotak dan nama kelas, lalu mengambil keputusan berdasarkan nilai confidence.

Mekanisme keputusan yang dijalankan kode:

| Kondisi | Perintah serial | Perilaku robot yang dirancang |
|---|---|---|
| Ada objek dengan confidence > 0,70 | `'0'` | Robot berhenti |
| Ada objek dengan confidence ≤ 0,70 | `'1'` | Robot maju |
| Tidak ada objek terdeteksi | Tidak ada byte dikirim | Robot melanjutkan perintah terakhir |
| Objek lebih dari satu dalam satu frame | Beberapa byte dikirim | Perintah objek terakhir yang diproses yang berlaku |

Tabel pengujian per objek (diisi dari pengamatan langsung/video):

| No | Objek | Confidence | Perkiraan jarak | Respons robot | Sesuai harapan? |
|---|---|---|---|---|---|
| 1 | [ISI: mis. orang] | [ISI] | [ISI] | [ISI: berhenti/maju] | [ISI] |
| 2 | [ISI: mis. kursi] | [ISI] | [ISI] | [ISI] | [ISI] |
| 3 | [ISI: mis. botol] | [ISI] | [ISI] | [ISI] | [ISI] |
| 4 | [ISI] | [ISI] | [ISI] | [ISI] | [ISI] |
| 5 | [ISI] | [ISI] | [ISI] | [ISI] | [ISI] |

> **Catatan pengambilan data:** nilai confidence dihitung di dalam kode (`confidence = math.ceil((box.conf[0] * 100)) / 100`), tetapi **tidak dicetak** ke jendela maupun terminal. Agar tabel di atas dapat diisi dengan angka, tambahkan pencetakan nilai confidence atau tampilkan di gambar:
>
> ```python
> cv2.putText(img, f"{classNames[cls]} {confidence:.2f}", (x1, y1 - 10),
>             cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 0, 0), 2)
> ```
>
> Tanpa perubahan tersebut, pengamatan hanya bisa dilakukan secara kualitatif (robot berhenti atau tetap maju).

![Hasil deteksi YOLO](laporan/gambar/04_yolo_deteksi.png)

*Gambar 7.4 — [ISI: tambahkan screenshot jendela `Webcam` yang menampilkan bounding box dan nama objek.]*

## 8. Analisis

1. **Apakah komunikasi serial berjalan sesuai rancangan?** Ya. Setelah port yang benar dipilih dan Serial Monitor ditutup, pengiriman satu byte dari Python langsung direspons oleh firmware. Pesan balasan firmware (`Robot Maju !!!`, dan seterusnya) tidak dibaca oleh Python, sehingga komunikasi bersifat satu arah untuk perintah. Untuk pemantauan, balasan tersebut dapat dibaca dengan `ser.readline()` dan ditampilkan di terminal.

2. **Bagaimana logika arah gerak robot?** Gerak maju dan mundur menggunakan kombinasi IN1/IN2 yang sama pada kedua motor, sedangkan belok menggunakan kombinasi berlawanan (satu motor maju, satu motor mundur) sehingga robot berputar di tempat (*pivot*). Logika ini benar untuk robot diferensial dua roda. Namun, perintah belok tidak dihentikan setelah `delay(200)`, sehingga robot terus berputar. Pada pengujian, hal ini terlihat sebagai putaran menerus sampai perintah `'0'` atau perintah arah lain dikirim. Jika diinginkan belok 90°, durasi PWM belok harus dihitung dari kecepatan sudut robot, atau firmware harus memanggil stop setelah durasi tertentu.

3. **Mengapa kecepatan tidak dapat diatur per motor?** Karena `enable1Pin` (GPIO 21) dan `enable2Pin` (GPIO 16) dihubungkan ke channel LEDC yang sama (`pwmChannel = 0`). Akibatnya duty kedua motor selalu identik. Robot hanya bisa berbelok dengan memutar salah satu motor ke arah berlawanan, bukan dengan mempercepat salah satu roda. Untuk perbaikan, gunakan dua channel PWM berbeda (mis. channel 0 dan 1) dan simpan `pwmChanne2 = 1`, lalu panggil `ledcWrite` untuk masing-masing channel. Tanpa ini, koreksi penyimpangan arah saat maju lurus tidak mungkin dilakukan lewat perangkat lunak.

4. **Apa kelebihan dan kekurangan kendali keyboard?** Kelebihannya sederhana, responsif, dan mudah diuji karena setiap perintah langsung terlihat efeknya. Kekurangannya, manusia harus terus mengawasi dan menekan tombol; program berhenti pada `input()` sehingga tidak ada pemrosesan lain selama menunggu. Selain itu, `finally` hanya menutup port serial tanpa mengirim `'0'`. Jika program ditutup paksa atau kabel USB tercabut, firmware akan mempertahankan perintah terakhir dan robot dapat terus bergerak. Perbaikan yang disarankan: kirim `'0'` di blok `finally`, tangani `KeyboardInterrupt`, dan tambahkan *watchdog* di firmware (mis. berhenti jika tidak ada byte masuk selama 500 ms).

5. **Bagaimana alur keputusan YOLO?** Kamera menghasilkan frame 640×480, model YOLOv8n mendeteksi objek, lalu kode memeriksa confidence setiap kotak. Jika confidence > 0,70, robot dihentikan; jika tidak, robot dimajukan. Secara fungsional, sistem ini merupakan **penghindar objek sederhana**: robot berhenti ketika melihat objek yang dikenal, bukan mendekati objek. Ini berbeda dari artikel referensi yang melatih model khusus 7 kelas (botol, kursi, manusia, pot, galon, tong sampah, ember) dengan 150 gambar per kelas dan mengevaluasi mAP. Praktik ini memakai model pretrained COCO, sehingga kelas yang dapat dideteksi jauh lebih banyak (80 kelas), tetapi tidak ada pengukuran presisi, recall, atau mAP untuk kondisi ruangan praktik.

6. **Apa kelemahan logika keputusan YOLO?** Ada tiga hal utama. Pertama, perintah dikirim untuk **setiap** kotak; jika dalam satu frame ada beberapa objek, byte terakhir yang menang, sehingga keputusan bisa tidak stabil tergantung urutan pemrosesan. Kedua, jika tidak ada objek, tidak ada byte yang dikirim, sehingga robot tetap menjalankan perintah terakhir — kondisi berbahaya jika objek sebelumnya membuat robot berhenti lalu objek hilang. Ketiga, objek di mana pun dalam frame (termasuk jauh di pinggir) dapat memicu berhenti; tidak ada pembatasan area pandang (ROI), jarak, atau kelas tertentu. Perbaikan yang disarankan: pilih kotak dengan confidence tertinggi, filter kelas yang relevan, batasi ROI di tengah/bawah frame, gunakan luas bounding box sebagai perkiraan jarak, dan kirim perintah hanya saat status berubah (mis. `maju → berhenti`).

7. **Seberapa cepat reaksi sistem?** Waktu reaksi total adalah jumlah waktu pengambilan frame, inferensi YOLOv8n, penulisan serial, pembacaan byte oleh ESP32, dan respons motor. Nilai FPS tidak diukur pada praktik ini karena kode tidak menghitungnya. Pada laptop tanpa GPU, inferensi YOLOv8n umumnya memakan puluhan hingga ratusan milidetik per frame, sehingga robot dapat bergerak beberapa sentimeter sebelum perintah berhenti diproses. Untuk aplikasi yang lebih kritis, FPS perlu diukur dan kecepatan robot diturunkan atau jarak aman ditambah.

8. **Apa perbedaan mendasar kedua metode?** Kendali keyboard bersifat *teleoperasi*: keputusan sepenuhnya ada pada manusia, sehingga cocok untuk pengujian aktuator dan pengambilan data gerak. Kendali YOLO bersifat *otomatis*: keputusan diambil dari persepsi kamera, sehingga dipengaruhi kualitas cahaya, sudut pandang, dan performa model. Keduanya memakai jalur komunikasi dan firmware yang sama; perbedaannya hanya pada sumber perintah.

## 9. Kendala dan Solusi

| Kendala | Penyebab | Solusi yang dilakukan/diusulkan |
|---|---|---|
| `ModuleNotFoundError: No module named 'keyboard'` | Library `keyboard` belum terpasang, padahal diimpor pada versi awal `robot_keyboard.py`. `robot_yolo.py` juga masih mengimpor `keyboard` meski tidak memakainya | Pasang dengan `pip install keyboard`, atau hapus baris `import keyboard` yang tidak terpakai |
| `SerialException: could not open port 'COM3': PermissionError(13, 'Access is denied.')` | Port COM sedang dipakai Serial Monitor Arduino IDE atau program lain | Tutup Serial Monitor/program lain, cabut dan sambungkan ulang USB, lalu jalankan skrip kembali |
| Port berbeda antara dua praktik (`COM3` dan `COM11`) | Penomoran COM bergantung pada port USB dan driver yang terpasang | Sesuaikan variabel `port` atau buat deteksi port otomatis |
| Robot terus berputar setelah perintah `2`/`3` | `delay(200)` tidak menghentikan motor; motor tetap diberi sinyal belok | Kirim `'0'` setelah durasi belok yang diinginkan, atau ubah firmware agar berhenti otomatis |
| Robot tetap bergerak saat tidak ada objek | Kode tidak mengirim perintah saat `boxes` kosong | Tambahkan `else: ser.write(b'0')` atau *watchdog* di firmware |
| Keputusan berubah-ubah saat banyak objek | Setiap kotak menulis byte secara bergantian | Pilih kotak dengan confidence tertinggi dan kirim satu perintah per frame |
| Nilai confidence tidak terlihat | Kode hanya menggambar nama kelas, bukan confidence | Tampilkan `confidence` pada `cv2.putText` atau cetak ke terminal |
| Firmware gagal dikompilasi pada Arduino-ESP32 core 3.x | `ledcSetup()`/`ledcAttachPin()` sudah dihapus pada core 3.x | Gunakan core 2.0.x (seperti pada praktik UTS) atau migrasikan ke API `ledcAttach()` |
| `yolov8n.pt` belum tersedia | Model belum diunduh | Biarkan Ultralytics mengunduh otomatis saat pertama kali dijalankan, atau letakkan file model di folder skrip |
| Kamera tidak terbuka | Indeks kamera salah atau izin kamera Windows dimatikan | Ganti `cv2.VideoCapture(0)` menjadi `1`, atau aktifkan izin kamera |

## 10. Kesimpulan

Kedua metode kendali berhasil diimplementasikan pada Robot Bela Negara BNU 4.0 Generasi II. Pada praktik pertama, perintah keyboard `1`, `2`, `3`, `4`, dan `0` berhasil dikirim melalui serial 115200 baud dan dijalankan oleh firmware: robot maju, mundur, berputar kiri, berputar kanan, dan berhenti. Pada praktik kedua, YOLOv8n berhasil mendeteksi objek dari kamera dan memakai ambang confidence 0,70 untuk memutuskan berhenti atau maju.

Sistem masih memiliki keterbatasan: perintah belok berlangsung terus sampai dihentikan, kecepatan kedua motor tidak dapat diatur terpisah, tidak ada watchdog saat komunikasi terputus, dan logika YOLO belum memilih objek yang paling relevan serta tidak mengirim perintah saat tidak ada deteksi. Nilai confidence juga belum ditampilkan sehingga evaluasi kuantitatif belum dilakukan. Perbaikan yang disarankan adalah menambahkan stop otomatis pada belok, dua channel PWM terpisah, watchdog serial, pemilihan kotak dengan confidence tertinggi, ROI/jarak minimum, serta pencatatan FPS dan confidence agar hasil pengujian dapat dianalisis secara kuantitatif.

## 11. Lampiran

- Kode kendali keyboard: [`Praktek Robot keyboard/robot_keyboard.py`](Praktek%20Robot%20keyboard/robot_keyboard.py)
- Kode kendali YOLO: [`Praktek Robot YOLO/robot_yolo.py`](Praktek%20Robot%20YOLO/robot_yolo.py)
- Firmware ESP32: [`Praktek Robot keyboard/Robot/Robot.ino`](Praktek%20Robot%20keyboard/Robot/Robot.ino)
- Video praktik keyboard: https://drive.google.com/file/d/1SXeWQQZF_488UW5DPxNNbZmgiUhnsMPq/view?usp=sharing
- Video praktik YOLO: https://drive.google.com/file/d/1wKdEM-h0YazkFMjDheav35tsQnilEIU-/view?usp=sharing
- Artikel referensi: [Artikel+Azka+Avicenna+Rasjid.pdf](Artikel+Azka+Avicenna+Rasjid.pdf)
- Repositori: https://github.com/DPutra17/Robotika/tree/main/Robotika/UAS
