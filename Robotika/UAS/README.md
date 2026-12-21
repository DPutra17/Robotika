# Robotika — UAS

Praktik UAS menggunakan **Robot Bela Negara BNU 4.0 Generasi II** (ESP32 + driver motor + dua motor DC). Laporan praktik keyboard dan YOLO kini dipisah, ditambah laporan format paper untuk eksperimen YOLO Tracking.

| No | Praktik | Kode | Video | Laporan |
|---|---|---|---|---|
| 1 | Kendali robot lewat keyboard (serial) | `Praktek Robot keyboard/robot_keyboard.py` + `Robot/Robot.ino` | [Google Drive](https://drive.google.com/file/d/1SXeWQQZF_488UW5DPxNNbZmgiUhnsMPq/view?usp=sharing) | [`Laporan_UAS.md`](Praktek%20Robot%20keyboard/Laporan_UAS.md) |
| 2 | Kendali robot dengan YOLOv8 (per frame) | `Praktek Robot YOLO/robot_yolo.py` + `Robot/Robot.ino` | [Google Drive](https://drive.google.com/file/d/1wKdEM-h0YazkFMjDheav35tsQnilEIU-/view?usp=sharing) | [`Laporan_UAS.md`](Praktek%20Robot%20YOLO/Laporan_UAS.md) |
| 3 | Eksperimen YOLO Tracking (YOLOv8n + ByteTrack, inventory, line-crossing, safety/drive, CSV) | `Praktek Robot YOLO Tracking/robot_yolo_tracking.py` | [Google Drive](https://drive.google.com/file/d/1WxbMyCTK3Bvj-qztHoSXgnaOPCnRQx_P/view?usp=sharing) | [`Laporan_YOLO_Tracking.md`](Praktek%20Robot%20YOLO%20Tracking/Laporan_YOLO_Tracking.md) · [`Laporan_YOLO_Tracking_SANTIKA.docx`](Praktek%20Robot%20YOLO%20Tracking/Laporan_YOLO_Tracking_SANTIKA.docx) |

## Struktur folder

```
UAS/
├── README.md
├── laporan/gambar/                  # gambar laporan keyboard & YOLO
├── Praktek Robot keyboard/
│   ├── Laporan_UAS.md               # laporan kendali keyboard
│   ├── robot_keyboard.py
│   ├── Robot/Robot.ino
│   └── Link video praktek.txt
├── Praktek Robot YOLO/
│   ├── Laporan_UAS.md               # laporan kendali YOLO per frame
│   ├── robot_yolo.py
│   ├── Robot/Robot.ino
│   └── Link video praktek.txt
└── Praktek Robot YOLO Tracking/
    ├── Laporan_YOLO_Tracking.md     # laporan format paper
    ├── Laporan_YOLO_Tracking_SANTIKA.docx  # versi Word template SANTIKA 2024
    ├── template santika 2024.docx   # template
    ├── README.md
    ├── RENCANA_IMPLEMENTASI.md
    ├── robot_yolo_tracking.py
    ├── labels_id.py
    ├── requirements.txt
    ├── laporan/gambar/              # screenshot & snapshot
    ├── laporan/data/                # CSV hasil demonstrasi
    ├── logs/                        # output runtime (diabaikan git)
    └── snapshots/                   # output runtime (diabaikan git)
```

## Catatan teknis

- Firmware memakai API LEDC lama (`ledcSetup`/`ledcAttachPin`), sehingga perlu **Arduino-ESP32 core 2.x**. Pada core 3.x fungsi tersebut sudah dihapus.
- Port serial pada praktik keyboard `COM3`; praktik YOLO lama memakai `COM11`; port yang terdeteksi saat eksperimen tracking adalah `COM3` (CP210x). Sesuaikan dengan port yang muncul di komputer.
- Tutup Serial Monitor Arduino IDE sebelum menjalankan skrip Python, karena port COM tidak bisa dipakai dua program sekaligus.
- `yolov8n.pt` adalah model pretrained COCO (80 kelas), bukan model latih khusus seperti pada artikel referensi.
- Program YOLO lama tidak menampilkan confidence dan tidak menyimpan log; hal ini dicatat di laporan YOLO. Program tracking menambahkan track ID, CSV, snapshot, FPS, dan zona bahaya.
- Untuk program tracking, gunakan Python 3.11/3.12 dan virtual environment; `requirements.txt` memakai `lapx` untuk modul `lap` yang dibutuhkan ByteTrack.
- Tanpa `--drive`, program tracking hanya mengirim `'0'` (safety stop) dan roda tidak berputar. Tambahkan `--drive` agar robot maju saat zona aman.

## Checklist sebelum dikumpulkan

- [ ] Cek kembali nama/NIM, kelompok, tanggal, dan tautan video.
- [ ] Ekspor laporan ke PDF/DOCX bila format pengumpulan meminta file dokumen.
- [ ] Jangan `git add` file `.mp4` berukuran besar; video sudah diwakili link Google Drive.
