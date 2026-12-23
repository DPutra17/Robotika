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

