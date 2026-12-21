# Laporan UAS Praktikum Robotika — Kendali Robot Bela Negara BNU 4.0 Generasi II dengan Keyboard

| Nama / NIM | Effandy Perwira Dwi Putra / 23081010308 |
|---|---|
| Kelompok | 1 |
| Mata kuliah | Robotika |
| Tanggal praktik | 26 November 2026 |
| Perangkat | Robot Bela Negara BNU 4.0 Generasi II (ESP32 + driver motor + 2 motor DC) |
| Kode program | `robot_keyboard.py`, `Robot/Robot.ino` |


## 1. Tujuan

1. Mengendalikan gerak robot Bela Negara BNU 4.0 Generasi II dari laptop melalui komunikasi serial menggunakan Python.
2. Memetakan perintah keyboard ke arah gerak robot (maju, mundur, belok kiri, belok kanan, berhenti).
3. Menganalisis perilaku sistem kendali keyboard, keterbatasan firmware, dan potensi perbaikannya.

## 2. Dasar Teori (ringkas)

- **Robot Bela Negara BNU 4.0 Generasi II** — robot edukasi yang tersusun dari papan akrilik, dua motor DC sebagai penggerak roda, driver motor H-bridge, mikrokontroler ESP32, dan laptop yang diletakkan di atas robot. Pada artikel referensi, driver yang dipakai adalah L298N, tinggi laptop 24 cm, papan akrilik komponen 12,71 cm (Rasjid dkk., 2024). Pada praktik ini laptop berfungsi sebagai pengirim perintah ke ESP32 melalui kabel USB.
- **Komunikasi serial (UART)** — UART mengirim data bit demi bit secara asinkron, sehingga kedua sisi harus memakai baud rate yang sama. Praktik ini memakai 115200 baud, format 8N1. Di sisi laptop, port serial dibuka dengan PySerial; di sisi robot, ESP32 membaca byte dengan `Serial.read()`.
- **Protokol perintah satu byte** — Python mengirim karakter ASCII `'0'`–`'4'` (satu byte, tanpa newline). Firmware membandingkan byte tersebut dengan `'0'`–`'5'` dan menggerakkan motor sesuai tabel perintah. Protokol ini sederhana dan hemat, tetapi tidak memiliki nomor urut, checksum, atau balasan (ACK).
- **PWM dan driver H-bridge** — kecepatan motor diatur duty cycle PWM; arah putar diatur kombinasi pin IN1/IN2 pada driver. ESP32 membangkitkan PWM lewat peripheral LEDC dengan frekuensi 30 kHz, resolusi 8 bit (duty 0–255), dan duty tetap 215 (≈84,3%). Karena kedua pin enable berada pada channel LEDC yang sama, kedua motor selalu menerima duty yang sama.
- **PySerial** — library Python untuk membuka port serial (`serial.Serial`), mengirim byte (`write`), dan menutup port (`close`).

Referensi:

1. Rasjid, A. A., Rahmat, B., & Sihananto, A. N. (2024). Implementasi YOLOv8 Pada Robot Deteksi Objek. *Journal of Technology and System Information*, 1(3), 1–9. https://doi.org/10.47134/jtsi.v1i3.2969
2. pySerial Documentation. https://pyserial.readthedocs.io
3. Espressif Systems. *ESP32 Series Datasheet*. https://www.espressif.com/sites/default/files/documentation/esp32_datasheet_en.pdf
4. Espressif. *Arduino-ESP32 LEDC (PWM) API*. https://docs.espressif.com/projects/arduino-esp32/en/latest/api/ledc.html

## 3. Alat dan Bahan

| No | Alat/Bahan | Keterangan |
|---|---|---|
| 1 | Robot Bela Negara BNU 4.0 Generasi II | ESP32, driver motor, 2 motor DC, roda, papan akrilik |
| 2 | Laptop | Windows, Python 3.14 (terlihat pada terminal saat praktik) |
| 3 | Kabel USB | Penghubung laptop–ESP32 (sekaligus port COM) |
| 4 | Arduino IDE | Untuk mengunggah `Robot.ino` ke ESP32 |
| 5 | Library Python | `pyserial` (library `keyboard` tidak lagi diperlukan pada versi akhir skrip) |

## 4. Arsitektur Sistem

```
Keyboard --> robot_keyboard.py --(USB serial, 115200 8N1)--> ESP32
                                                               |
                                                  GPIO 22/23/21 + 17/18/16
                                                               |
                                                         driver motor
                                                               |
                                                   motor kiri & kanan
```

Laptop menjadi pengendali utama dan manusia menjadi pengambil keputusan melalui tombol keyboard. Skrip membaca `input()`, mengirim satu byte ASCII ke ESP32, dan firmware langsung mengatur pin motor.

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

1. Hubungkan robot ke laptop dengan kabel USB.
2. Buka `Robot/Robot.ino` di Arduino IDE, pilih board ESP32 dan port yang sesuai, lalu unggah.
3. Tutup Serial Monitor Arduino IDE agar port COM tidak dipakai dua program.
4. Pastikan library Python terpasang:
   ```bash
   pip install pyserial
   ```
5. Sesuaikan nilai `port` pada `robot_keyboard.py` dengan port COM yang muncul di Device Manager (praktik ini memakai `COM3`).
6. Jalankan `python robot_keyboard.py`.
7. Pastikan muncul pesan `Terhubung ke COM3 pada 115200 baudrate.`
8. Kirim perintah `1`, `2`, `3`, `4`, dan `0`; amati gerak robot.
9. Tekan `q` untuk keluar.
10. Rekam video praktik dan catat urutan perintah yang diuji.

## 7. Hasil Percobaan

Koneksi serial berhasil setelah Serial Monitor Arduino IDE ditutup. Terminal menampilkan pesan koneksi dan urutan perintah yang dikirim (Gambar 7.1–7.3).

![Robot BNU dan laptop saat praktik](../laporan/gambar/01_robot_bnu.jpg)

*Gambar 7.1 — Robot Bela Negara BNU 4.0 Generasi II yang terhubung ke laptop saat praktik.*

![Koneksi serial dan perintah awal](../laporan/gambar/02_koneksi_serial.png)

*Gambar 7.2 — Terminal menunjukkan koneksi `COM3` pada 115200 baud dan perintah `1` (maju) serta `0` (stop).*

![Urutan perintah 1-0-1-2-3-4](../laporan/gambar/03_uji_perintah.png)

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

## 8. Analisis

1. **Apakah komunikasi serial berjalan sesuai rancangan?** Ya. Setelah port yang benar dipilih dan Serial Monitor ditutup, pengiriman satu byte dari Python langsung direspons oleh firmware. Pesan balasan firmware (`Robot Maju !!!`, dan seterusnya) tidak dibaca oleh Python, sehingga komunikasi bersifat satu arah untuk perintah. Untuk pemantauan, balasan tersebut dapat dibaca dengan `ser.readline()` dan ditampilkan di terminal.

2. **Bagaimana logika arah gerak robot?** Gerak maju dan mundur menggunakan kombinasi IN1/IN2 yang sama pada kedua motor, sedangkan belok menggunakan kombinasi berlawanan (satu motor maju, satu motor mundur) sehingga robot berputar di tempat (*pivot*). Logika ini benar untuk robot diferensial dua roda. Namun, perintah belok tidak dihentikan setelah `delay(200)`, sehingga robot terus berputar. Pada pengujian, hal ini terlihat sebagai putaran menerus sampai perintah `'0'` atau perintah arah lain dikirim. Jika diinginkan belok 90°, durasi PWM belok harus dihitung dari kecepatan sudut robot, atau firmware harus memanggil stop setelah durasi tertentu.

3. **Mengapa kecepatan tidak dapat diatur per motor?** Karena `enable1Pin` (GPIO 21) dan `enable2Pin` (GPIO 16) dihubungkan ke channel LEDC yang sama (`pwmChannel = 0`). Akibatnya duty kedua motor selalu identik. Robot hanya bisa berbelok dengan memutar salah satu motor ke arah berlawanan, bukan dengan mempercepat salah satu roda. Untuk perbaikan, gunakan dua channel PWM berbeda (mis. channel 0 dan 1) dan simpan `pwmChanne2 = 1`, lalu panggil `ledcWrite` untuk masing-masing channel. Tanpa ini, koreksi penyimpangan arah saat maju lurus tidak mungkin dilakukan lewat perangkat lunak.

4. **Apa kelebihan dan kekurangan kendali keyboard?** Kelebihannya sederhana, responsif, dan mudah diuji karena setiap perintah langsung terlihat efeknya. Kekurangannya, manusia harus terus mengawasi dan menekan tombol; program berhenti pada `input()` sehingga tidak ada pemrosesan lain selama menunggu. Selain itu, `finally` hanya menutup port serial tanpa mengirim `'0'`. Jika program ditutup paksa atau kabel USB tercabut, firmware akan mempertahankan perintah terakhir dan robot dapat terus bergerak. Perbaikan yang disarankan: kirim `'0'` di blok `finally`, tangani `KeyboardInterrupt`, dan tambahkan *watchdog* di firmware (mis. berhenti jika tidak ada byte masuk selama 500 ms).

5. **Bagaimana kecepatan reaksi sistem?** Pada kendali keyboard, waktu reaksi terutama ditentukan oleh kecepatan manusia menekan tombol dan latensi serial USB. Firmware langsung mengeksekusi perintah pada iterasi `loop()` berikutnya, sehingga tidak ada penundaan pemrosesan citra seperti pada kendali berbasis kamera. Namun, karena tidak ada umpan balik (ACK) dari robot ke laptop, operator tidak dapat memastikan perintah diterima selain dari pengamatan visual.

## 9. Kendala dan Solusi

| Kendala | Penyebab | Solusi yang dilakukan/diusulkan |
|---|---|---|
| `ModuleNotFoundError: No module named 'keyboard'` | Library `keyboard` belum terpasang, padahal diimpor pada versi awal `robot_keyboard.py` | Pasang dengan `pip install keyboard`, atau hapus baris `import keyboard` yang tidak terpakai |
| `SerialException: could not open port 'COM3': PermissionError(13, 'Access is denied.')` | Port COM sedang dipakai Serial Monitor Arduino IDE atau program lain | Tutup Serial Monitor/program lain, cabut dan sambungkan ulang USB, lalu jalankan skrip kembali |
| Nomor port COM dapat berubah | Penomoran COM bergantung pada port USB dan driver yang terpasang | Sesuaikan variabel `port` atau buat deteksi port otomatis |
| Robot terus berputar setelah perintah `2`/`3` | `delay(200)` tidak menghentikan motor; motor tetap diberi sinyal belok | Kirim `'0'` setelah durasi belok yang diinginkan, atau ubah firmware agar berhenti otomatis |
| Firmware gagal dikompilasi pada Arduino-ESP32 core 3.x | `ledcSetup()`/`ledcAttachPin()` sudah dihapus pada core 3.x | Gunakan core 2.0.x (seperti pada praktik UTS) atau migrasikan ke API `ledcAttach()` |

## 10. Kesimpulan

Kendali robot Bela Negara BNU 4.0 Generasi II dengan keyboard berhasil diimplementasikan. Perintah keyboard `1`, `2`, `3`, `4`, dan `0` berhasil dikirim melalui serial 115200 baud dan dijalankan oleh firmware: robot maju, mundur, berputar kiri, berputar kanan, dan berhenti. Setelah port COM yang benar dipilih dan Serial Monitor ditutup, seluruh perintah terkirim tanpa gagal.

Sistem masih memiliki keterbatasan: perintah belok berlangsung terus sampai dihentikan, kecepatan kedua motor tidak dapat diatur terpisah, tidak ada watchdog saat komunikasi terputus, dan skrip tidak mengirim `'0'` saat keluar. Perbaikan yang disarankan adalah menambahkan stop otomatis pada belok, dua channel PWM terpisah, watchdog serial, serta pengiriman `'0'` di blok `finally`.

## 11. Lampiran

- Kode kendali keyboard: [`robot_keyboard.py`](robot_keyboard.py)
- Firmware ESP32: [`Robot/Robot.ino`](Robot/Robot.ino)
- Video praktik keyboard: https://drive.google.com/file/d/1SXeWQQZF_488UW5DPxNNbZmgiUhnsMPq/view?usp=sharing
- Repositori: https://github.com/DPutra17/Robotika/tree/main/Robotika/UAS
