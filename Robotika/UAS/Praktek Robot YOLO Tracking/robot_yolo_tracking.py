#!/usr/bin/env python3
"""
YOLO + ByteTrack: Smart Object Inventory & Counting
==================================================

Program ini mendeteksi objek dengan YOLOv8, melacak setiap objek dengan
ByteTrack, lalu:

- mode inventory : menghitung objek unik per kelas (cocok untuk objek diam),
- mode line      : menghitung objek yang melewati garis virtual,
- mode both      : menjalankan keduanya.

Semua 80 kelas COCO dipakai secara default. Filter kelas dapat diberikan
lewat --classes, misalnya: --classes person,"cell phone",bottle

Contoh:
    python robot_yolo_tracking.py --source 0 --mode both --csv logs/hasil.csv
    python robot_yolo_tracking.py --source video.mp4 --classes person,bottle
    python robot_yolo_tracking.py --source 0 --label-id --show-trail --snapshots
    python robot_yolo_tracking.py --self-test
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
import time
from collections import defaultdict, deque
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

try:
    import cv2
except ImportError:  # pragma: no cover - hanya untuk lingkungan tanpa OpenCV
    cv2 = None

from labels_id import LABELS_ID

WINDOW_NAME = "YOLO + ByteTrack | Smart Inventory"
CSV_FIELDS = [
    "timestamp",
    "frame",
    "event",
    "track_id",
    "class_id",
    "class_name",
    "label",
    "confidence",
    "direction",
    "x1",
    "y1",
    "x2",
    "y2",
    "active_total",
    "unique_total",
    "class_active",
    "class_unique",
]

PALETTE = [
    (56, 56, 255),
    (0, 165, 255),
    (0, 255, 0),
    (255, 0, 0),
    (255, 0, 255),
    (0, 255, 255),
    (128, 0, 255),
    (255, 128, 0),
    (0, 128, 255),
    (128, 255, 0),
]


# ---------------------------------------------------------------------------
# Model data
# ---------------------------------------------------------------------------
@dataclass
class Detection:
    track_id: int
    class_id: int
    class_name: str
    label: str
    confidence: float
    x1: float
    y1: float
    x2: float
    y2: float

    @property
    def center(self) -> tuple[float, float]:
        return ((self.x1 + self.x2) / 2.0, (self.y1 + self.y2) / 2.0)

    @property
    def height(self) -> float:
        return max(0.0, self.y2 - self.y1)


@dataclass
class TrackState:
    track_id: int
    class_id: int
    class_name: str
    label: str
    confidence: float
    first_frame: int
    last_frame: int
    x1: float
    y1: float
    x2: float
    y2: float
    frames_seen: int = 1
    confirmed: bool = False
    line_side: int = 0
    last_cross_frame: int = -9999
    snapshot_saved: bool = False
    trail: deque[tuple[float, float]] = field(
        default_factory=lambda: deque(maxlen=30)
    )

    @property
    def center(self) -> tuple[float, float]:
        return ((self.x1 + self.x2) / 2.0, (self.y1 + self.y2) / 2.0)

    @property
    def height(self) -> float:
        return max(0.0, self.y2 - self.y1)

    def update(self, det: Detection, frame_idx: int) -> None:
        # Kelas dan label dipertahankan dari deteksi pertama agar label tidak
        # berkedip ketika classifier berubah di tengah track.
        self.confidence = max(self.confidence, det.confidence)
        self.x1, self.y1, self.x2, self.y2 = det.x1, det.y1, det.x2, det.y2
        self.last_frame = frame_idx
        self.frames_seen += 1
        self.trail.append(self.center)


# ---------------------------------------------------------------------------
# Inventory counter
# ---------------------------------------------------------------------------
class InventoryCounter:
    def __init__(self, min_hits: int = 3, max_age: int = 30) -> None:
        self.min_hits = max(1, int(min_hits))
        self.max_age = max(1, int(max_age))
        self.active: dict[int, TrackState] = {}
        self.unique_ids: set[int] = set()
        self.unique_by_class: dict[str, set[int]] = defaultdict(set)

    def update(
        self, detections: list[Detection], frame_idx: int
    ) -> tuple[list[TrackState], list[TrackState]]:
        """Perbarui track. Return (objek_baru_confirmed, objek_yang_keluar)."""
        new_objects: list[TrackState] = []
        seen_now: set[int] = set()

        for det in detections:
            if det.track_id < 0:
                continue
            seen_now.add(det.track_id)
            state = self.active.get(det.track_id)
            if state is None:
                state = TrackState(
                    track_id=det.track_id,
                    class_id=det.class_id,
                    class_name=det.class_name,
                    label=det.label,
                    confidence=det.confidence,
                    first_frame=frame_idx,
                    last_frame=frame_idx,
                    x1=det.x1,
                    y1=det.y1,
                    x2=det.x2,
                    y2=det.y2,
                )
                state.trail.append(state.center)
                self.active[det.track_id] = state
            else:
                state.update(det, frame_idx)

            if not state.confirmed and state.frames_seen >= self.min_hits:
                state.confirmed = True
                self.unique_ids.add(state.track_id)
                self.unique_by_class[state.class_name].add(state.track_id)
                new_objects.append(state)

        removed: list[TrackState] = []
        for track_id, state in list(self.active.items()):
            if track_id not in seen_now and frame_idx - state.last_frame > self.max_age:
                removed.append(state)
                del self.active[track_id]

        return new_objects, removed

    def active_counts(self, frame_idx: int | None = None) -> dict[str, int]:
        counts: dict[str, int] = defaultdict(int)
        for state in self.active.values():
            if not state.confirmed:
                continue
            if frame_idx is not None and state.last_frame < frame_idx - 1:
                continue
            counts[state.class_name] += 1
        return dict(counts)

    def unique_counts(self) -> dict[str, int]:
        return {name: len(ids) for name, ids in self.unique_by_class.items()}

    def active_total(self, frame_idx: int | None = None) -> int:
        return sum(self.active_counts(frame_idx).values())

    @property
    def unique_total(self) -> int:
        return len(self.unique_ids)

    def current_tracks(self, frame_idx: int) -> list[TrackState]:
        return [
            state
            for state in self.active.values()
            if state.last_frame == frame_idx
        ]

    def reset_counts(self) -> None:
        """Reset hitungan, lalu hitung objek yang masih aktif sebagai awal baru."""
        self.unique_ids.clear()
        self.unique_by_class.clear()
        for state in self.active.values():
            if state.confirmed:
                self.unique_ids.add(state.track_id)
                self.unique_by_class[state.class_name].add(state.track_id)


# ---------------------------------------------------------------------------
# Line counter
# ---------------------------------------------------------------------------
class LineCounter:
    def __init__(
        self, orientation: str = "horizontal", position: float = 0.6, margin: float = 0.02
    ) -> None:
        self.orientation = orientation
        self.position = position
        self.margin = margin
        self.counts: dict[str, dict[str, int]] = defaultdict(
            lambda: defaultdict(int)
        )
        self.totals: dict[str, int] = defaultdict(int)

    def _direction(self, new_side: int) -> str:
        if self.orientation == "horizontal":
            return "down" if new_side > 0 else "up"
        return "right" if new_side > 0 else "left"

    def update(
        self,
        tracks: Iterable[TrackState],
        frame_w: int,
        frame_h: int,
        frame_idx: int,
        timestamp: str,
    ) -> list[dict[str, object]]:
        events: list[dict[str, object]] = []
        if frame_w <= 0 or frame_h <= 0:
            return events

        for state in tracks:
            if not state.confirmed or state.last_frame != frame_idx:
                continue
            cx, cy = state.center
            value = (cy / frame_h) if self.orientation == "horizontal" else (cx / frame_w)

            if value > self.position + self.margin:
                new_side = 1
            elif value < self.position - self.margin:
                new_side = -1
            else:
                new_side = 0

            if new_side == 0:
                continue

            old_side = state.line_side
            if old_side == 0:
                state.line_side = new_side
                continue

            if new_side != old_side and frame_idx - state.last_cross_frame >= 2:
                direction = self._direction(new_side)
                self.counts[state.class_name][direction] += 1
                self.totals[direction] += 1
                state.last_cross_frame = frame_idx
                events.append(
                    {
                        "track": state,
                        "direction": direction,
                        "timestamp": timestamp,
                    }
                )

            state.line_side = new_side

        return events

    def reset_counts(self) -> None:
        self.counts.clear()
        self.totals.clear()

    def reset_sides(self, tracks: Iterable[TrackState]) -> None:
        for state in tracks:
            state.line_side = 0
            state.last_cross_frame = -9999


# ---------------------------------------------------------------------------
# CSV logger
# ---------------------------------------------------------------------------
class CsvLogger:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._file = self.path.open("w", newline="", encoding="utf-8-sig")
        self._writer = csv.DictWriter(self._file, fieldnames=CSV_FIELDS)
        self._writer.writeheader()

    def log(self, row: dict[str, object]) -> None:
        self._writer.writerow({field_name: row.get(field_name, "") for field_name in CSV_FIELDS})
        self._file.flush()

    def close(self) -> None:
        self._file.close()


# ---------------------------------------------------------------------------
# Serial + safety
# ---------------------------------------------------------------------------
class SerialLink:
    def __init__(self, port: str, baudrate: int = 115200) -> None:
        import serial  # impor lokal agar program tetap jalan tanpa pyserial

        self._serial = serial.Serial(port, baudrate, timeout=1)
        print(f"[serial] Terhubung ke {port} pada {baudrate} baud.")
        print("[serial] Menunggu ESP32 siap (2 detik)...")
        time.sleep(2.0)

    def send_stop(self) -> None:
        self._send(b"0")

    def send_clear(self) -> None:
        self._send(b"1")

    def _send(self, data: bytes) -> None:
        try:
            self._serial.write(data)
        except Exception as exc:  # pragma: no cover - bergantung perangkat
            print(f"[serial] Gagal mengirim data: {exc}")

    def close(self) -> None:
        try:
            self._serial.close()
        except Exception:
            pass


class SafetyMonitor:
    def __init__(
        self,
        link: SerialLink,
        zone: tuple[float, float, float, float],
        danger_height: float = 0.35,
        danger_frames: int = 5,
        clear_frames: int = 10,
        resume: bool = False,
        drive: bool = False,
    ) -> None:
        self.link = link
        self.zone = zone
        self.danger_height = danger_height
        self.danger_frames = max(1, danger_frames)
        self.clear_frames = max(1, clear_frames)
        self.resume = resume
        self.drive = drive
        self.stopped = False
        self.started = False
        self.danger_now = False
        self._danger_streak = 0
        self._clear_streak = 0

    def update(
        self, tracks: Iterable[TrackState], frame_idx: int, frame_w: int, frame_h: int
    ) -> list[dict[str, str]]:
        events: list[dict[str, str]] = []
        danger_now = False
        x1n, y1n, x2n, y2n = self.zone

        for state in tracks:
            if not state.confirmed or state.last_frame != frame_idx:
                continue
            cx, cy = state.center
            inside = (
                x1n * frame_w <= cx <= x2n * frame_w
                and y1n * frame_h <= cy <= y2n * frame_h
            )
            if inside and state.height / max(1, frame_h) >= self.danger_height:
                danger_now = True
                break

        self.danger_now = danger_now
        if danger_now:
            self._clear_streak = 0
            self._danger_streak += 1
            if not self.stopped and self._danger_streak >= self.danger_frames:
                self.link.send_stop()
                self.stopped = True
                events.append({"event": "safety_stop"})
        else:
            self._danger_streak = 0
            self._clear_streak += 1

            # --drive: maju saat aman, termasuk saat program baru mulai.
            # --resume: hanya melanjutkan setelah pernah berhenti karena bahaya.
            start_drive = self.drive and (not self.started or self.stopped)
            resume_after_stop = self.resume and not self.drive and self.stopped
            if (start_drive or resume_after_stop) and self._clear_streak >= self.clear_frames:
                self.link.send_clear()
                self.stopped = False
                self.started = True
                events.append({"event": "safety_clear"})

        return events


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def parse_zone(text: str) -> tuple[float, float, float, float]:
    try:
        parts = [float(part.strip()) for part in text.split(",")]
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            "Format zona: x1,y1,x2,y2 dengan angka 0-1"
        ) from exc
    if len(parts) != 4:
        raise argparse.ArgumentTypeError(
            "Format zona: x1,y1,x2,y2 dengan angka 0-1"
        )
    x1, y1, x2, y2 = parts
    if not (0.0 <= x1 < x2 <= 1.0 and 0.0 <= y1 < y2 <= 1.0):
        raise argparse.ArgumentTypeError(
            "Zona harus memenuhi 0 <= x1 < x2 <= 1 dan 0 <= y1 < y2 <= 1"
        )
    return x1, y1, x2, y2


def resolve_source(value: str) -> int | str:
    text = str(value).strip()
    if Path(text).exists():
        return text
    if text.isdigit():
        return int(text)
    return text


def normalize_names(model_names: object) -> list[tuple[int, str]]:
    if isinstance(model_names, dict):
        return sorted((int(key), str(value)) for key, value in model_names.items())
    return [(index, str(value)) for index, value in enumerate(model_names)]  # type: ignore[arg-type]


def resolve_classes(
    model_names: object, specification: str
) -> list[int] | None:
    if not specification or specification.strip().lower() == "all":
        return None

    name_items = normalize_names(model_names)
    valid_ids = {class_id for class_id, _ in name_items}
    lookup: dict[str, int] = {}
    for class_id, name in name_items:
        lookup[name.lower()] = class_id
        if class_id in LABELS_ID:
            lookup[LABELS_ID[class_id].lower()] = class_id

    resolved: list[int] = []
    unknown: list[str] = []
    for token in specification.split(","):
        token = token.strip()
        if not token:
            continue
        if token.isdigit():
            class_id = int(token)
            if class_id in valid_ids:
                resolved.append(class_id)
            else:
                unknown.append(token)
            continue
        class_id = lookup.get(token.lower())
        if class_id is None:
            unknown.append(token)
        else:
            resolved.append(class_id)

    if unknown:
        examples = ", ".join(name for _, name in name_items[:8])
        raise ValueError(
            f"Kelas tidak dikenal: {', '.join(unknown)}. "
            f"Contoh nama yang valid: {examples} (atau gunakan ID angka)."
        )
    return sorted(set(resolved)) if resolved else None


def detections_from_result(
    result: object, label_map: dict[str, str]
) -> list[Detection]:
    boxes = getattr(result, "boxes", None)
    if boxes is None or len(boxes) == 0:
        return []

    xyxy = boxes.xyxy.detach().cpu().numpy()
    confs = boxes.conf.detach().cpu().numpy()
    classes = boxes.cls.detach().cpu().numpy().astype(int)
    ids_tensor = boxes.id
    ids = (
        ids_tensor.detach().cpu().numpy().astype(int)
        if ids_tensor is not None
        else None
    )

    detections: list[Detection] = []
    for index in range(len(xyxy)):
        class_id = int(classes[index])
        names = result.names  # type: ignore[union-attr]
        if isinstance(names, dict):
            class_name = str(names.get(class_id, class_id))
        elif 0 <= class_id < len(names):  # type: ignore[arg-type]
            class_name = str(names[class_id])  # type: ignore[index]
        else:
            class_name = str(class_id)
        track_id = int(ids[index]) if ids is not None else -1
        x1, y1, x2, y2 = (float(value) for value in xyxy[index][:4])
        detections.append(
            Detection(
                track_id=track_id,
                class_id=class_id,
                class_name=class_name,
                label=label_map.get(class_name, class_name),
                confidence=float(confs[index]),
                x1=x1,
                y1=y1,
                x2=x2,
                y2=y2,
            )
        )
    return detections


def make_row(
    timestamp: str,
    frame_idx: int,
    event: str,
    inventory: InventoryCounter,
    state: TrackState | None = None,
    direction: str = "",
    class_name: str = "",
    label: str = "",
    active_total: int | None = None,
    unique_total: int | None = None,
    class_active: int | None = None,
    class_unique: int | None = None,
) -> dict[str, object]:
    row: dict[str, object] = {field_name: "" for field_name in CSV_FIELDS}
    row.update(
        timestamp=timestamp,
        frame=frame_idx,
        event=event,
        direction=direction,
        active_total=(
            inventory.active_total(frame_idx)
            if active_total is None
            else active_total
        ),
        unique_total=(
            inventory.unique_total if unique_total is None else unique_total
        ),
    )
    if state is not None:
        class_counts = inventory.active_counts(frame_idx)
        unique_counts = inventory.unique_counts()
        row.update(
            track_id=state.track_id,
            class_id=state.class_id,
            class_name=state.class_name,
            label=state.label,
            confidence=f"{state.confidence:.4f}",
            x1=f"{state.x1:.1f}",
            y1=f"{state.y1:.1f}",
            x2=f"{state.x2:.1f}",
            y2=f"{state.y2:.1f}",
            class_active=class_counts.get(state.class_name, 0),
            class_unique=unique_counts.get(state.class_name, 0),
        )
    else:
        row.update(class_name=class_name, label=label)
        if class_active is not None:
            row["class_active"] = class_active
        if class_unique is not None:
            row["class_unique"] = class_unique
    return row


def safe_filename(text: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", text).strip("_")
    return cleaned or "objek"


def save_snapshot(frame: object, state: TrackState, directory: Path) -> Path | None:
    height, width = frame.shape[:2]  # type: ignore[union-attr]
    x1 = max(0, min(width - 1, int(state.x1)))
    y1 = max(0, min(height - 1, int(state.y1)))
    x2 = max(0, min(width, int(state.x2)))
    y2 = max(0, min(height, int(state.y2)))
    if x2 <= x1 or y2 <= y1:
        return None

    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
    filename = f"{safe_filename(state.label)}_{state.track_id}_{stamp}.jpg"
    path = directory / filename
    crop = frame[y1:y2, x1:x2]  # type: ignore[index]
    if crop.size == 0:
        return None
    if cv2.imwrite(str(path), crop):
        return path
    return None


def save_screenshot(frame: object, directory: Path) -> Path | None:
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
    path = directory / f"screenshot_{stamp}.jpg"
    if cv2.imwrite(str(path), frame):
        return path
    return None


# ---------------------------------------------------------------------------
# Drawing
# ---------------------------------------------------------------------------
def draw_tracks(
    frame: object,
    tracks: list[TrackState],
    show_trail: bool,
) -> None:
    for state in tracks:
        color = PALETTE[state.class_id % len(PALETTE)]
        if not state.confirmed:
            color = (150, 150, 150)

        x1, y1, x2, y2 = (
            int(state.x1),
            int(state.y1),
            int(state.x2),
            int(state.y2),
        )
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)

        label = f"#{state.track_id} {state.label} {state.confidence:.2f}"
        if not state.confirmed:
            label += " ..."

        (text_w, text_h), baseline = cv2.getTextSize(
            label, cv2.FONT_HERSHEY_SIMPLEX, 0.52, 1
        )
        text_y = max(text_h + 4, y1 - 6)
        cv2.rectangle(
            frame,
            (x1, text_y - text_h - 4),
            (x1 + text_w + 4, text_y + baseline - 2),
            color,
            -1,
        )
        cv2.putText(
            frame,
            label,
            (x1 + 2, text_y - 2),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.52,
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )

        if show_trail and state.confirmed and len(state.trail) > 1:
            points = [(int(px), int(py)) for px, py in state.trail]
            for start, end in zip(points, points[1:]):
                cv2.line(frame, start, end, color, 2, cv2.LINE_AA)


def draw_line(
    frame: object, line_counter: LineCounter, frame_w: int, frame_h: int
) -> None:
    color = (0, 255, 255)
    if line_counter.orientation == "horizontal":
        y = int(line_counter.position * frame_h)
        y_low = int((line_counter.position - line_counter.margin) * frame_h)
        y_high = int((line_counter.position + line_counter.margin) * frame_h)
        cv2.line(frame, (0, y_low), (frame_w, y_low), (80, 80, 0), 1)
        cv2.line(frame, (0, y_high), (frame_w, y_high), (80, 80, 0), 1)
        cv2.line(frame, (0, y), (frame_w, y), color, 2)
        cv2.putText(
            frame,
            f"GARIS {line_counter.position:.0%}",
            (10, max(20, y - 8)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            color,
            1,
            cv2.LINE_AA,
        )
    else:
        x = int(line_counter.position * frame_w)
        x_low = int((line_counter.position - line_counter.margin) * frame_w)
        x_high = int((line_counter.position + line_counter.margin) * frame_w)
        cv2.line(frame, (x_low, 0), (x_low, frame_h), (80, 80, 0), 1)
        cv2.line(frame, (x_high, 0), (x_high, frame_h), (80, 80, 0), 1)
        cv2.line(frame, (x, 0), (x, frame_h), color, 2)
        cv2.putText(
            frame,
            "GARIS",
            (max(10, x + 6), 24),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            color,
            1,
            cv2.LINE_AA,
        )


def draw_safety_zone(
    frame: object,
    safety: SafetyMonitor,
    frame_w: int,
    frame_h: int,
) -> None:
    x1n, y1n, x2n, y2n = safety.zone
    x1, y1 = int(x1n * frame_w), int(y1n * frame_h)
    x2, y2 = int(x2n * frame_w), int(y2n * frame_h)
    if safety.danger_now:
        color = (0, 0, 255)
        text = "ZONA BAHAYA"
    else:
        color = (0, 200, 0)
        text = "ZONA AMAN"
    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
    cv2.putText(
        frame,
        text,
        (x1 + 6, max(20, y1 - 8)),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        color,
        1,
        cv2.LINE_AA,
    )


def draw_panel(
    frame: object,
    inventory: InventoryCounter,
    line_counter: LineCounter | None,
    safety: SafetyMonitor | None,
    label_map: dict[str, str],
    frame_idx: int,
    fps: float,
    args: argparse.Namespace,
) -> None:
    frame_h, frame_w = frame.shape[:2]  # type: ignore[union-attr]
    active = inventory.active_counts(frame_idx)
    unique = inventory.unique_counts()
    names = sorted(
        set(active) | set(unique),
        key=lambda name: (-unique.get(name, 0), -active.get(name, 0), name),
    )

    lines: list[tuple[str, tuple[int, int, int]]] = [
        (f"Mode: {args.mode}  |  FPS: {fps:.1f}", (255, 255, 255)),
        (
            f"Aktif: {sum(active.values())}  |  Unik: {inventory.unique_total}",
            (0, 255, 0),
        ),
    ]

    for name in names[: args.panel_classes]:
        label = label_map.get(name, name)
        lines.append(
            (
                f"{label}: {active.get(name, 0)} aktif / {unique.get(name, 0)} unik",
                (220, 220, 220),
            )
        )
    if len(names) > args.panel_classes:
        lines.append(
            (
                f"... +{len(names) - args.panel_classes} kelas lain",
                (170, 170, 170),
            )
        )

    if line_counter is not None:
        totals = line_counter.totals
        if line_counter.orientation == "horizontal":
            line_text = f"Garis: turun {totals.get('down', 0)} | naik {totals.get('up', 0)}"
        else:
            line_text = f"Garis: kanan {totals.get('right', 0)} | kiri {totals.get('left', 0)}"
        lines.append((line_text, (0, 255, 255)))

    if safety is not None:
        if safety.stopped:
            safety_text = "STOP"
            safety_color = (0, 0, 255)
        elif safety.started:
            safety_text = "JALAN"
            safety_color = (0, 255, 0)
        else:
            safety_text = "AMAN"
            safety_color = (0, 200, 0)
        lines.append((f"Safety: {safety_text}", safety_color))

    lines.append(("q keluar | s screenshot | r reset", (170, 170, 170)))

    panel_w = min(frame_w - 20, 470)
    line_h = 24
    max_lines = max(3, int((frame_h * 0.50) // line_h))
    if len(lines) > max_lines:
        lines = lines[:max_lines]
    panel_h = 14 + len(lines) * line_h
    overlay = frame.copy()
    cv2.rectangle(overlay, (10, 10), (10 + panel_w, 10 + panel_h), (20, 20, 20), -1)
    cv2.addWeighted(overlay, 0.68, frame, 0.32, 0, frame)

    font_scale = 0.52 if frame_w >= 640 else 0.44
    for index, (text, color) in enumerate(lines):
        cv2.putText(
            frame,
            text,
            (20, 34 + index * line_h),
            cv2.FONT_HERSHEY_SIMPLEX,
            font_scale,
            color,
            1,
            cv2.LINE_AA,
        )


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
def print_and_log_summary(
    inventory: InventoryCounter,
    line_counter: LineCounter | None,
    safety: SafetyMonitor | None,
    label_map: dict[str, str],
    csv_logger: CsvLogger | None,
    frame_idx: int,
    start_time: float,
    csv_path: str | Path | None,
) -> None:
    duration = max(1e-6, time.time() - start_time)
    active = inventory.active_counts()
    unique = inventory.unique_counts()

    print("\n=== RINGKASAN ===")
    print(f"Frame diproses : {frame_idx}")
    print(f"Durasi         : {duration:.1f} detik")
    print(f"FPS rata-rata  : {frame_idx / duration:.1f}")
    print(f"Objek aktif    : {sum(active.values())}")
    print(f"Objek unik     : {inventory.unique_total}")

    if unique:
        print(f"\n{'Kelas':<24} {'Aktif':>7} {'Unik':>7}")
        print("-" * 40)
        for name in sorted(unique, key=lambda item: (-unique[item], item)):
            label = label_map.get(name, name)
            print(f"{label:<24} {active.get(name, 0):>7} {unique[name]:>7}")

    if line_counter is not None:
        totals = line_counter.totals
        print("\nHitungan garis:")
        if line_counter.orientation == "horizontal":
            print(f"  Turun : {totals.get('down', 0)}")
            print(f"  Naik  : {totals.get('up', 0)}")
        else:
            print(f"  Kanan : {totals.get('right', 0)}")
            print(f"  Kiri  : {totals.get('left', 0)}")
        for name, directions in sorted(line_counter.counts.items()):
            detail = ", ".join(f"{key}={value}" for key, value in sorted(directions.items()))
            print(f"  {label_map.get(name, name)}: {detail}")

    if safety is not None:
        if safety.stopped:
            status = "STOP"
        elif safety.started:
            status = "JALAN"
        else:
            status = "AMAN"
        print(f"\nSafety monitor : {status}")

    if csv_logger is not None:
        print(f"\nCSV            : {csv_path}")
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        for name in sorted(unique):
            csv_logger.log(
                make_row(
                    timestamp=timestamp,
                    frame_idx=frame_idx,
                    event="summary",
                    inventory=inventory,
                    class_name=name,
                    label=label_map.get(name, name),
                    active_total=sum(active.values()),
                    unique_total=inventory.unique_total,
                    class_active=active.get(name, 0),
                    class_unique=unique[name],
                )
            )


# ---------------------------------------------------------------------------
# Main run
# ---------------------------------------------------------------------------
def run(args: argparse.Namespace) -> int:
    if cv2 is None:
        print(
            "OpenCV belum terpasang. Jalankan: pip install opencv-python",
            file=sys.stderr,
        )
        return 1

    try:
        from ultralytics import YOLO
    except ImportError:
        print(
            "Ultralytics belum terpasang. Jalankan: pip install ultralytics",
            file=sys.stderr,
        )
        return 1

    source = resolve_source(args.source)
    print(f"[info] Memuat model {args.model} ...")
    model = YOLO(args.model)
    try:
        class_ids = resolve_classes(model.names, args.classes)
    except ValueError as exc:
        print(f"[error] {exc}", file=sys.stderr)
        return 1

    name_items = normalize_names(model.names)
    label_map = {
        name: (LABELS_ID.get(class_id, name) if args.label_id else name)
        for class_id, name in name_items
    }

    capture = cv2.VideoCapture(source)
    if not capture.isOpened():
        print(
            f"[error] Tidak bisa membuka sumber: {source}. "
            "Cek indeks kamera atau path video.",
            file=sys.stderr,
        )
        capture.release()
        return 1

    if isinstance(source, int):
        capture.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    inventory = InventoryCounter(min_hits=args.min_hits, max_age=args.max_age)
    line_counter = (
        LineCounter(
            orientation=args.line_orientation,
            position=args.line_pos,
            margin=args.line_margin,
        )
        if args.mode in ("line", "both")
        else None
    )

    csv_logger: CsvLogger | None = None
    if not args.no_csv:
        csv_path = args.csv
        if not csv_path:
            csv_path = str(
                Path("logs") / f"session_{datetime.now():%Y%m%d_%H%M%S}.csv"
            )
        try:
            csv_logger = CsvLogger(csv_path)
            print(f"[info] CSV: {csv_path}")
        except OSError as exc:
            print(f"[warning] CSV tidak bisa dibuat: {exc}", file=sys.stderr)
            csv_path = None
    else:
        csv_path = None

    serial_link: SerialLink | None = None
    safety: SafetyMonitor | None = None
    if args.serial_port:
        try:
            serial_link = SerialLink(args.serial_port)
            safety = SafetyMonitor(
                link=serial_link,
                zone=args.danger_zone,
                danger_height=args.danger_height,
                danger_frames=args.danger_frames,
                clear_frames=args.clear_frames,
                resume=args.resume,
                drive=args.drive,
            )
        except Exception as exc:
            print(f"[warning] Serial tidak aktif: {exc}", file=sys.stderr)
            if serial_link is not None:
                serial_link.close()
            serial_link = None

    snapshot_dir = Path("snapshots")
    fps_history: deque[float] = deque(maxlen=30)
    previous_time = time.perf_counter()
    start_time = time.time()
    frame_idx = 0

    print(f"[info] Sumber: {source} | Mode: {args.mode} | Tracker: {args.tracker}")
    if args.no_display:
        print("[info] Mode tanpa tampilan. Tekan Ctrl+C untuk berhenti.")
    else:
        print("[info] Tekan q/ESC untuk keluar, s untuk screenshot, r untuk reset.")

    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            frame_idx += 1
            frame_h, frame_w = frame.shape[:2]
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]

            track_kwargs: dict[str, object] = {
                "persist": True,
                "tracker": args.tracker,
                "conf": args.conf,
                "iou": args.iou,
                "imgsz": args.imgsz,
                "classes": class_ids,
                "verbose": False,
            }
            if args.device:
                track_kwargs["device"] = args.device
            results = model.track(frame, **track_kwargs)
            detections = (
                detections_from_result(results[0], label_map)
                if results
                else []
            )
            new_objects, removed = inventory.update(detections, frame_idx)

            line_events = (
                line_counter.update(
                    inventory.current_tracks(frame_idx),
                    frame_w,
                    frame_h,
                    frame_idx,
                    timestamp,
                )
                if line_counter is not None
                else []
            )

            if csv_logger is not None:
                for state in new_objects:
                    csv_logger.log(
                        make_row(
                            timestamp=timestamp,
                            frame_idx=frame_idx,
                            event="new_object",
                            inventory=inventory,
                            state=state,
                        )
                    )
                for state in removed:
                    csv_logger.log(
                        make_row(
                            timestamp=timestamp,
                            frame_idx=frame_idx,
                            event="exit",
                            inventory=inventory,
                            state=state,
                        )
                    )
                for event in line_events:
                    state = event["track"]
                    csv_logger.log(
                        make_row(
                            timestamp=str(event["timestamp"]),
                            frame_idx=frame_idx,
                            event="line_cross",
                            inventory=inventory,
                            state=state,  # type: ignore[arg-type]
                            direction=str(event["direction"]),
                        )
                    )

            if args.snapshots:
                for state in new_objects:
                    if not state.snapshot_saved:
                        saved = save_snapshot(frame, state, snapshot_dir)
                        if saved is not None:
                            state.snapshot_saved = True
                            print(f"[snapshot] {saved}")

            if safety is not None:
                safety_events = safety.update(
                    inventory.current_tracks(frame_idx),
                    frame_idx,
                    frame_w,
                    frame_h,
                )
                for event in safety_events:
                    print(f"[safety] {event['event']}")
                    if csv_logger is not None:
                        csv_logger.log(
                            make_row(
                                timestamp=timestamp,
                                frame_idx=frame_idx,
                                event=event["event"],
                                inventory=inventory,
                                direction="stop"
                                if event["event"] == "safety_stop"
                                else "clear",
                            )
                        )

            current_time = time.perf_counter()
            delta = current_time - previous_time
            previous_time = current_time
            if delta > 0:
                fps_history.append(1.0 / delta)
            fps = sum(fps_history) / len(fps_history) if fps_history else 0.0

            if not args.no_display:
                if line_counter is not None:
                    draw_line(frame, line_counter, frame_w, frame_h)
                if safety is not None:
                    draw_safety_zone(frame, safety, frame_w, frame_h)
                draw_tracks(
                    frame,
                    inventory.current_tracks(frame_idx),
                    show_trail=args.show_trail,
                )
                draw_panel(
                    frame,
                    inventory,
                    line_counter,
                    safety,
                    label_map,
                    frame_idx,
                    fps,
                    args,
                )
                cv2.imshow(WINDOW_NAME, frame)
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), 27):
                    print("[info] Keluar dari program.")
                    break
                if key == ord("s"):
                    saved = save_screenshot(frame, snapshot_dir)
                    if saved is not None:
                        print(f"[screenshot] {saved}")
                elif key == ord("r"):
                    inventory.reset_counts()
                    if line_counter is not None:
                        line_counter.reset_counts()
                        line_counter.reset_sides(inventory.active.values())
                    print("[info] Hitungan direset.")

            if args.max_frames and frame_idx >= args.max_frames:
                print(f"[info] Batas {args.max_frames} frame tercapai.")
                break

    except KeyboardInterrupt:
        print("\n[info] Dihentikan pengguna.")
    finally:
        # Hentikan robot lebih dulu, lalu tulis ringkasan dan tutup file.
        capture.release()
        if serial_link is not None:
            serial_link.send_stop()
            serial_link.close()
            if safety is not None:
                safety.stopped = True
        if not args.no_display:
            cv2.destroyAllWindows()
        if inventory is not None:
            try:
                print_and_log_summary(
                    inventory,
                    line_counter,
                    safety,
                    label_map,
                    csv_logger,
                    frame_idx,
                    start_time,
                    csv_path,
                )
            except Exception as exc:  # pragma: no cover - mis. disk penuh
                print(f"[warning] Gagal menulis ringkasan: {exc}", file=sys.stderr)
        if csv_logger is not None:
            csv_logger.close()

    return 0


# ---------------------------------------------------------------------------
# Self test
# ---------------------------------------------------------------------------
def self_test() -> int:
    def make_det(
        track_id: int,
        class_id: int,
        class_name: str,
        confidence: float,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
    ) -> Detection:
        return Detection(
            track_id=track_id,
            class_id=class_id,
            class_name=class_name,
            label=class_name,
            confidence=confidence,
            x1=x1,
            y1=y1,
            x2=x2,
            y2=y2,
        )

    def check(condition: bool, message: str) -> None:
        if not condition:
            raise AssertionError(message)

    try:
        # 1. Satu track yang sama, muncul 5 frame -> satu objek unik.
        inventory = InventoryCounter(min_hits=1, max_age=10)
        for frame in range(1, 6):
            inventory.update(
                [make_det(1, 0, "person", 0.9, 0, 0, 10, 20)], frame
            )
        check(inventory.unique_total == 1, "Satu track seharusnya unik=1")
        check(inventory.active_total() == 1, "Satu track seharusnya aktif=1")

        # 2. Dua track berbeda dengan kelas yang sama -> dua objek unik.
        inventory = InventoryCounter(min_hits=1, max_age=10)
        inventory.update(
            [
                make_det(1, 0, "person", 0.9, 0, 0, 10, 20),
                make_det(2, 0, "person", 0.8, 20, 0, 30, 20),
            ],
            1,
        )
        check(inventory.unique_total == 2, "Dua track seharusnya unik=2")

        # 3. min_hits=3: dua frame belum dihitung, frame ketiga baru dihitung.
        inventory = InventoryCounter(min_hits=3, max_age=10)
        for frame in (1, 2):
            new_objects, _ = inventory.update(
                [make_det(1, 67, "cell phone", 0.6, 0, 0, 10, 20)], frame
            )
            check(not new_objects, "min_hits=3 belum boleh confirmed di frame awal")
        new_objects, _ = inventory.update(
            [make_det(1, 67, "cell phone", 0.6, 0, 0, 10, 20)], 3
        )
        check(len(new_objects) == 1, "Frame ketiga seharusnya confirmed")
        check(inventory.unique_total == 1, "Setelah confirmed unik=1")

        # 4. Line crossing: atas -> bawah -> atas, dengan hysteresis.
        inventory = InventoryCounter(min_hits=1, max_age=10)
        line = LineCounter("horizontal", position=0.5, margin=0.02)

        def feed(frame: int, center_y: float) -> list[dict[str, object]]:
            inventory.update(
                [
                    make_det(
                        1,
                        0,
                        "person",
                        0.9,
                        40,
                        center_y - 5,
                        60,
                        center_y + 5,
                    )
                ],
                frame,
            )
            return line.update(
                inventory.active.values(), 100, 100, frame, "test"
            )

        feed(1, 30)  # sisi atas
        feed(2, 70)  # menyeberang ke bawah
        feed(3, 51)  # masih di dalam margin, tidak dihitung
        feed(4, 70)  # tetap di bawah, tidak dihitung
        feed(5, 30)  # menyeberang ke atas

        check(line.totals.get("down", 0) == 1, "Hitungan turun seharusnya 1")
        check(line.totals.get("up", 0) == 1, "Hitungan naik seharusnya 1")

        # 5. Reset hitungan mempertahankan objek yang masih aktif.
        inventory = InventoryCounter(min_hits=1, max_age=10)
        inventory.update(
            [
                make_det(1, 0, "person", 0.9, 0, 0, 10, 20),
                make_det(2, 39, "bottle", 0.8, 20, 0, 30, 20),
            ],
            1,
        )
        inventory.reset_counts()
        check(inventory.unique_total == 2, "Reset harus mempertahankan objek aktif")

        # 6. Safety monitor: stop setelah danger_frames, clear setelah clear_frames.
        class FakeLink:
            def __init__(self) -> None:
                self.sent: list[str] = []

            def send_stop(self) -> None:
                self.sent.append("0")

            def send_clear(self) -> None:
                self.sent.append("1")

        state = TrackState(
            track_id=1,
            class_id=0,
            class_name="person",
            label="person",
            confidence=0.9,
            first_frame=1,
            last_frame=1,
            x1=40,
            y1=40,
            x2=60,
            y2=90,
        )
        state.confirmed = True
        link = FakeLink()
        monitor = SafetyMonitor(
            link,
            zone=(0.0, 0.0, 1.0, 1.0),
            danger_height=0.1,
            danger_frames=2,
            clear_frames=2,
            resume=True,
        )
        for frame in (1, 2):
            state.last_frame = frame
            monitor.update([state], frame, 100, 100)
        check(monitor.stopped, "Safety harus STOP setelah danger_frames")
        for frame in (3, 4):
            monitor.update([], frame, 100, 100)
        check(not monitor.stopped, "Safety harus clear setelah clear_frames")
        check(link.sent == ["0", "1"], "Safety harus mengirim 0 lalu 1")

        # 7. Drive mode: langsung maju saat aman, stop saat bahaya, maju lagi.
        link = FakeLink()
        monitor = SafetyMonitor(
            link,
            zone=(0.0, 0.0, 1.0, 1.0),
            danger_height=0.1,
            danger_frames=2,
            clear_frames=2,
            drive=True,
        )
        for frame in (1, 2):
            monitor.update([], frame, 100, 100)
        check(monitor.started, "Drive harus mulai setelah clear_frames")
        check(link.sent == ["1"], "Drive harus mengirim 1 saat aman")
        for frame in (3, 4):
            state.last_frame = frame
            monitor.update([state], frame, 100, 100)
        check(monitor.stopped, "Drive harus STOP saat bahaya")
        for frame in (5, 6):
            monitor.update([], frame, 100, 100)
        check(not monitor.stopped, "Drive harus maju lagi setelah aman")
        check(link.sent == ["1", "0", "1"], "Drive harus mengirim 1, 0, 1")

        print("Self-test logika tracking/counting: LULUS")
        return 0
    except AssertionError as exc:
        print(f"Self-test GAGAL: {exc}", file=sys.stderr)
        return 1


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "YOLO + ByteTrack untuk inventory dan penghitungan objek. "
            "Semua kelas COCO dipakai secara default."
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--source", default="0", help="0 untuk webcam atau path video")
    parser.add_argument("--model", default="yolov8n.pt", help="Model YOLO")
    parser.add_argument("--tracker", default="bytetrack.yaml", help="Konfigurasi tracker")
    parser.add_argument(
        "--mode",
        choices=("inventory", "line", "both"),
        default="both",
        help="Mode penghitungan",
    )
    parser.add_argument(
        "--classes",
        default="all",
        help='Filter kelas, mis. person,bottle,67 atau "cell phone" (default semua)',
    )
    parser.add_argument("--conf", type=float, default=0.35, help="Ambang confidence")
    parser.add_argument("--iou", type=float, default=0.5, help="Ambang IoU NMS")
    parser.add_argument("--imgsz", type=int, default=640, help="Ukuran inferensi")
    parser.add_argument(
        "--device",
        default=None,
        help="Device Ultralytics, mis. cpu atau 0 (default otomatis)",
    )
    parser.add_argument(
        "--line-orientation",
        choices=("horizontal", "vertical"),
        default="horizontal",
        help="Orientasi garis hitung",
    )
    parser.add_argument(
        "--line-pos",
        type=float,
        default=0.6,
        help="Posisi garis (0-1 dari tinggi/lebar frame)",
    )
    parser.add_argument(
        "--line-margin",
        type=float,
        default=0.02,
        help="Margin hysteresis di sekitar garis (0-1)",
    )
    parser.add_argument(
        "--min-hits", type=int, default=3, help="Frame minimum sebelum objek dihitung"
    )
    parser.add_argument(
        "--max-age",
        type=int,
        default=30,
        help="Frame maksimum objek hilang sebelum dianggap keluar",
    )
    parser.add_argument(
        "--label-id", action="store_true", help="Tampilkan label Bahasa Indonesia"
    )
    parser.add_argument(
        "--show-trail", action="store_true", help="Tampilkan jejak pergerakan objek"
    )
    parser.add_argument(
        "--snapshots", action="store_true", help="Simpan crop objek baru"
    )
    parser.add_argument(
        "--panel-classes",
        type=int,
        default=5,
        help="Jumlah kelas yang ditampilkan di panel",
    )
    parser.add_argument("--csv", default=None, help="Path CSV (default logs/session_*.csv)")
    parser.add_argument(
        "--no-csv", action="store_true", help="Nonaktifkan pencatatan CSV"
    )
    parser.add_argument(
        "--no-display", action="store_true", help="Jalankan tanpa jendela OpenCV"
    )
    parser.add_argument(
        "--max-frames",
        type=int,
        default=0,
        help="Berhenti setelah N frame (0 = tanpa batas)",
    )
    parser.add_argument(
        "--serial-port",
        default=None,
        help="Port serial ESP32 untuk safety stop, mis. COM3 atau COM11",
    )
    parser.add_argument(
        "--drive",
        action="store_true",
        help="Maju otomatis: kirim '1' saat zona aman dan '0' saat bahaya (hati-hati: robot bergerak)",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Kirim '1' hanya setelah pernah berhenti karena bahaya (hati-hati: robot bergerak)",
    )
    parser.add_argument(
        "--danger-zone",
        type=parse_zone,
        default=(0.25, 0.55, 0.75, 1.0),
        help="Zona bahaya x1,y1,x2,y2 (0-1)",
    )
    parser.add_argument(
        "--danger-height",
        type=float,
        default=0.35,
        help="Tinggi bbox minimum relatif frame untuk dianggap bahaya",
    )
    parser.add_argument(
        "--danger-frames",
        type=int,
        default=5,
        help="Frame berturut-turut sebelum stop dikirim",
    )
    parser.add_argument(
        "--clear-frames",
        type=int,
        default=10,
        help="Frame aman berturut-turut sebelum maju/resume",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Uji logika inventory/line tanpa model dan tanpa kamera",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if not 0.05 <= args.line_pos <= 0.95:
        parser.error("--line-pos harus berada di antara 0.05 dan 0.95")
    if not 0.0 <= args.line_margin <= 0.2:
        parser.error("--line-margin harus berada di antara 0 dan 0.2")
    if not 0.0 < args.danger_height <= 1.0:
        parser.error("--danger-height harus berada di antara 0 dan 1")
    if args.panel_classes < 0:
        parser.error("--panel-classes tidak boleh negatif")
    if args.drive and not args.serial_port:
        parser.error("--drive membutuhkan --serial-port")
    if args.resume and not args.serial_port:
        parser.error("--resume membutuhkan --serial-port")

    if args.self_test:
        return self_test()

    try:
        return run(args)
    except Exception as exc:  # pragma: no cover - jaring pengaman terakhir
        print(f"[error] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
