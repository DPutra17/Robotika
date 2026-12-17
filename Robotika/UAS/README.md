# Robotika — UAS

Praktik UAS menggunakan **Robot Bela Negara BNU 4.0 Generasi II** (ESP32 + driver motor + dua motor DC). Ada dua praktik: kendali robot lewat keyboard dan kendali berbasis deteksi objek YOLOv8.

| No | Praktik | Kode | Video | Laporan |
|---|---|---|---|---|
| 1 | Kendali robot lewat keyboard (serial) | `Praktek Robot keyboard/robot_keyboard.py` + `Robot/Robot.ino` | [Google Drive](https://drive.google.com/file/d/1SXeWQQZF_488UW5DPxNNbZmgiUhnsMPq/view?usp=sharing) | [`Laporan_UAS.md`](Laporan_UAS.md) |
| 2 | Kendali robot dengan YOLOv8 | `Praktek Robot YOLO/robot_yolo.py` + `Robot/Robot.ino` | [Google Drive](https://drive.google.com/file/d/1wKdEM-h0YazkFMjDheav35tsQnilEIU-/view?usp=sharing) | [`Laporan_UAS.md`](Laporan_UAS.md) |

Laporan lengkap: [`Laporan_UAS.md`](Laporan_UAS.md)

## Struktur folder

```
UAS/
├── Laporan_UAS.md
├── README.md
├── laporan/gambar/            # gambar untuk laporan
├── Praktek Robot keyboard/
│   ├── robot_keyboard.py
│   ├── Robot/Robot.ino
│   └── Link video praktek.txt
├── Praktek Robot YOLO/
│   ├── robot_yolo.py
│   ├── Robot/Robot.ino
│   └── Link video praktek.txt
├── Artikel+Azka+Avicenna+Rasjid.pdf
└── *.mp4                      # video mentah (tidak perlu di-commit)
```

## Checklist sebelum dikumpulkan

- [ ] Buka `Laporan_UAS.md`, sesuaikan nama/NIM, kelompok, dan tanggal bila berbeda.
- [ ] Isi tabel pengujian YOLO pada bagian 7.2 (objek, confidence, jarak, respons robot) dari pengamatan video.
- [ ] Ganti `laporan/gambar/04_yolo_deteksi.png` dengan screenshot jendela `Webcam` yang menampilkan bounding box.
- [ ] Cek kembali link video dan link GitHub.
- [ ] Ekspor laporan ke PDF/DOCX bila format pengumpulan meminta file dokumen.
- [ ] Jangan `git add` file `.mp4` berukuran besar; video sudah diwakili link Google Drive.

## Catatan teknis

- Firmware memakai API LEDC lama (`ledcSetup`/`ledcAttachPin`), sehingga perlu **Arduino-ESP32 core 2.x**. Pada core 3.x fungsi tersebut sudah dihapus.
- Port serial berbeda antar praktik: `COM3` untuk keyboard dan `COM11` untuk YOLO. Sesuaikan dengan port yang muncul di komputer.
- Tutup Serial Monitor Arduino IDE sebelum menjalankan skrip Python, karena port COM tidak bisa dipakai dua program sekaligus.
- `yolov8n.pt` adalah model pretrained COCO (80 kelas), bukan model latih khusus seperti pada artikel referensi.
- Nilai confidence belum ditampilkan di jendela kamera; lihat bagian 7.2 laporan untuk cara menambahkannya.
