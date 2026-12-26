"""YOLO26 instance segmentation + ByteTrack for the video privacy project.

Processes the already extracted PNG frames in chronological order and saves:
- one combined binary privacy mask per frame (white = detected person)
- one binary mask per detected person instance
- annotated preview images for selected frames
- an annotated MP4 preview
- per-frame and per-detection CSV summaries
- a text file recording parameters and run statistics

This is an implementation-stage project script, not a certified security system.
"""

from __future__ import annotations

import csv
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from ultralytics import YOLO


# -----------------------------------------------------------------------------
# 1. PROJECT PATHS AND SETTINGS
# -----------------------------------------------------------------------------
PROJECT_FOLDER = Path(
    r"D:\Users\acer\Documents\MATLAB\VideoEncryptionProject"
)
FRAME_FOLDER = PROJECT_FOLDER / "extracted_frames"
OUTPUT_FOLDER = PROJECT_FOLDER / "yolo_segmentation_results"
COMBINED_MASK_FOLDER = OUTPUT_FOLDER / "privacy_masks"
INSTANCE_MASK_FOLDER = OUTPUT_FOLDER / "instance_masks"
PREVIEW_FOLDER = OUTPUT_FOLDER / "previews"

MODEL_NAME = "yolo26n-seg.pt"
TRACKER_CONFIG = "bytetrack.yaml"
IMAGE_SIZE = 640
CONFIDENCE_THRESHOLD = 0.25
PERSON_CLASS_ID = 0  # COCO class 0 = person
DEVICE = "cpu"
VIDEO_FPS = 24.0  # Original video's measured frame rate

# Save annotated preview images for first, middle, and last frames.


# -----------------------------------------------------------------------------
# 2. HELPER FUNCTIONS
# -----------------------------------------------------------------------------
def get_frame_number(frame_path: Path) -> int:
    """Read the numeric suffix from names such as frame_0001.png."""
    try:
        return int(frame_path.stem.split("_")[-1])
    except (ValueError, IndexError) as exc:
        raise ValueError(f"Unexpected frame filename: {frame_path.name}") from exc


def ensure_mask_size(mask: np.ndarray, height: int, width: int) -> np.ndarray:
    """Convert a model mask to the original frame's dimensions if required."""
    if mask.shape != (height, width):
        mask = cv2.resize(
            mask.astype(np.uint8),
            (width, height),
            interpolation=cv2.INTER_NEAREST,
        )
    return mask


def safe_track_ids(result: Any, number_of_masks: int) -> list[int | None]:
    """Return tracking IDs aligned with the segmentation masks when available."""
    ids: list[int | None] = [None] * number_of_masks

    if result.boxes is not None and result.boxes.is_track and result.boxes.id is not None:
        raw_ids = result.boxes.id.int().cpu().tolist()
        ids = [int(value) for value in raw_ids[:number_of_masks]]
        ids.extend([None] * (number_of_masks - len(ids)))

    return ids


# -----------------------------------------------------------------------------
# 3. CHECK INPUTS AND CREATE OUTPUT FOLDERS
# -----------------------------------------------------------------------------
if not PROJECT_FOLDER.is_dir():
    raise FileNotFoundError(f"Project folder not found: {PROJECT_FOLDER}")

if not FRAME_FOLDER.is_dir():
    raise FileNotFoundError(
        f"Extracted frame folder not found: {FRAME_FOLDER}\n"
        "Run extract_frames.m first."
    )

frame_files = sorted(
    FRAME_FOLDER.glob("frame_*.png"),
    key=get_frame_number,
)

if not frame_files:
    raise FileNotFoundError(f"No frame_*.png files found in: {FRAME_FOLDER}")

for folder in (
    OUTPUT_FOLDER,
    COMBINED_MASK_FOLDER,
    INSTANCE_MASK_FOLDER,
    PREVIEW_FOLDER,
):
    folder.mkdir(parents=True, exist_ok=True)

frame_count = len(frame_files)
preview_numbers = {1, max(1, (frame_count + 1) // 2), frame_count}

print("=" * 58)
print("YOLO26 PERSON INSTANCE SEGMENTATION + BYTETRACK")
print("=" * 58)
print(f"Frames found: {frame_count}")
print(f"Model: {MODEL_NAME}")
print(f"Tracker: {TRACKER_CONFIG}")
print(f"Device: {DEVICE}")
print("Loading model...")


# -----------------------------------------------------------------------------
# 4. LOAD MODEL AND PREPARE OUTPUT VIDEO
# -----------------------------------------------------------------------------
model = YOLO(MODEL_NAME)

first_image = cv2.imread(str(frame_files[0]), cv2.IMREAD_COLOR)
if first_image is None:
    raise RuntimeError(f"Could not read first frame: {frame_files[0]}")

frame_height, frame_width = first_image.shape[:2]

annotated_video_path = OUTPUT_FOLDER / "annotated_person_tracking.mp4"
video_writer = cv2.VideoWriter(
    str(annotated_video_path),
    cv2.VideoWriter_fourcc(*"mp4v"),
    VIDEO_FPS,
    (frame_width, frame_height),
)

if not video_writer.isOpened():
    raise RuntimeError(
        "Could not create the annotated preview video. "
        "Check that OpenCV's MP4 writer is available."
    )


# -----------------------------------------------------------------------------
# 5. PROCESS FRAMES IN ORDER, KEEPING TRACKER STATE
# -----------------------------------------------------------------------------
frame_rows: list[dict[str, Any]] = []
detection_rows: list[dict[str, Any]] = []
all_track_ids: set[int] = set()
total_detections = 0
total_inference_seconds = 0.0

try:
    for index, frame_path in enumerate(frame_files, start=1):
        frame = cv2.imread(str(frame_path), cv2.IMREAD_COLOR)
        if frame is None:
            raise RuntimeError(f"Could not read frame: {frame_path}")

        current_height, current_width = frame.shape[:2]
        if (current_height, current_width) != (frame_height, frame_width):
            raise ValueError(
                f"Frame dimensions changed at {frame_path.name}: "
                f"{current_width}x{current_height}; expected "
                f"{frame_width}x{frame_height}."
            )

        start_time = time.perf_counter()

        # persist=True retains ByteTrack state across consecutive frames.
        results = model.track(
            source=frame,
            persist=True,
            tracker=TRACKER_CONFIG,
            imgsz=IMAGE_SIZE,
            conf=CONFIDENCE_THRESHOLD,
            classes=[PERSON_CLASS_ID],
            device=DEVICE,
            retina_masks=True,
            verbose=False,
        )

        inference_seconds = time.perf_counter() - start_time
        total_inference_seconds += inference_seconds

        result = results[0]
        combined_mask = np.zeros((frame_height, frame_width), dtype=np.uint8)
        frame_detection_count = 0
        frame_track_ids: list[str] = []
        frame_confidences: list[float] = []

        if result.masks is not None and result.boxes is not None:
            mask_data = result.masks.data.cpu().numpy()
            confidences = result.boxes.conf.cpu().numpy().tolist()
            track_ids = safe_track_ids(result, len(mask_data))

            for detection_index, raw_mask in enumerate(mask_data):
                mask = ensure_mask_size(raw_mask, frame_height, frame_width)
                binary_mask = (mask > 0.5).astype(np.uint8) * 255
                pixel_count = int(np.count_nonzero(binary_mask))

                # Ignore empty masks; these cannot protect any pixels.
                if pixel_count == 0:
                    continue

                combined_mask = np.maximum(combined_mask, binary_mask)
                frame_detection_count += 1
                total_detections += 1

                confidence = float(confidences[detection_index])
                track_id = track_ids[detection_index]
                track_label = str(track_id) if track_id is not None else "unassigned"

                if track_id is not None:
                    all_track_ids.add(track_id)
                    frame_track_ids.append(str(track_id))

                frame_confidences.append(confidence)
                instance_filename = (
                    f"frame_{index:04d}_person_{detection_index + 1:02d}_"
                    f"track_{track_label}.png"
                )
                cv2.imwrite(
                    str(INSTANCE_MASK_FOLDER / instance_filename),
                    binary_mask,
                )

                detection_rows.append(
                    {
                        "frame_number": index,
                        "frame_filename": frame_path.name,
                        "detection_number": detection_index + 1,
                        "track_id": track_label,
                        "confidence": confidence,
                        "mask_pixels": pixel_count,
                        "mask_coverage_percent": 100.0 * pixel_count / binary_mask.size,
                    }
                )

        # White (255) = protected pixels; black (0) = background.
        combined_mask_path = COMBINED_MASK_FOLDER / f"mask_{index:04d}.png"
        cv2.imwrite(str(combined_mask_path), combined_mask)

        combined_pixels = int(np.count_nonzero(combined_mask))
        coverage_percent = 100.0 * combined_pixels / combined_mask.size
        average_confidence = (
            float(np.mean(frame_confidences)) if frame_confidences else 0.0
        )

        frame_rows.append(
            {
                "frame_number": index,
                "frame_filename": frame_path.name,
                "detected_person_instances": frame_detection_count,
                "track_ids": ";".join(frame_track_ids),
                "average_confidence": average_confidence,
                "combined_mask_pixels": combined_pixels,
                "combined_mask_coverage_percent": coverage_percent,
                "inference_time_seconds": inference_seconds,
            }
        )

        # Save annotated video for visual inspection only.
        annotated_frame = result.plot()
        video_writer.write(annotated_frame)

        if index in preview_numbers:
            preview_path = PREVIEW_FOLDER / f"annotated_frame_{index:04d}.jpg"
            cv2.imwrite(str(preview_path), annotated_frame)

            preview_mask_path = PREVIEW_FOLDER / f"combined_mask_{index:04d}.png"
            cv2.imwrite(str(preview_mask_path), combined_mask)

        if index == 1 or index % 25 == 0 or index == frame_count:
            print(
                f"Processed frame {index} of {frame_count} | "
                f"people: {frame_detection_count} | "
                f"mask coverage: {coverage_percent:.2f}% | "
                f"time: {inference_seconds:.3f}s"
            )

finally:
    video_writer.release()


# -----------------------------------------------------------------------------
# 6. SAVE CSV REPORTS
# -----------------------------------------------------------------------------
frame_csv_path = OUTPUT_FOLDER / "frame_segmentation_summary.csv"
with frame_csv_path.open("w", newline="", encoding="utf-8") as csv_file:
    fieldnames = list(frame_rows[0].keys())
    writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(frame_rows)

instance_csv_path = OUTPUT_FOLDER / "instance_segmentation_details.csv"
with instance_csv_path.open("w", newline="", encoding="utf-8") as csv_file:
    fieldnames = [
        "frame_number",
        "frame_filename",
        "detection_number",
        "track_id",
        "confidence",
        "mask_pixels",
        "mask_coverage_percent",
    ]
    writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(detection_rows)


# -----------------------------------------------------------------------------
# 7. SAVE RUN PARAMETERS AND SUMMARY
# -----------------------------------------------------------------------------
average_inference_seconds = total_inference_seconds / frame_count
average_fps = (
    1.0 / average_inference_seconds if average_inference_seconds > 0 else 0.0
)
frames_with_person = sum(
    1 for row in frame_rows if row["detected_person_instances"] > 0
)

parameters_path = OUTPUT_FOLDER / "segmentation_parameters_and_summary.txt"
with parameters_path.open("w", encoding="utf-8") as text_file:
    text_file.write("YOLO26 PERSON INSTANCE SEGMENTATION + BYTETRACK\n")
    text_file.write("=" * 58 + "\n")
    text_file.write(f"Model: {MODEL_NAME}\n")
    text_file.write(f"Tracker: {TRACKER_CONFIG}\n")
    text_file.write(f"Input frame folder: {FRAME_FOLDER}\n")
    text_file.write(f"Total input frames: {frame_count}\n")
    text_file.write(f"Frame resolution: {frame_width} x {frame_height}\n")
    text_file.write(f"Input video FPS used for preview: {VIDEO_FPS}\n")
    text_file.write(f"Image size: {IMAGE_SIZE}\n")
    text_file.write(f"Confidence threshold: {CONFIDENCE_THRESHOLD}\n")
    text_file.write(f"Person class ID: {PERSON_CLASS_ID}\n")
    text_file.write(f"Inference device: {DEVICE}\n")
    text_file.write(f"Frames containing at least one detected person: {frames_with_person}\n")
    text_file.write(f"Total person detections across frames: {total_detections}\n")
    text_file.write(f"Unique non-null track IDs: {len(all_track_ids)}\n")
    text_file.write(f"Track IDs: {sorted(all_track_ids)}\n")
    text_file.write(f"Total model inference time: {total_inference_seconds:.6f} seconds\n")
    text_file.write(f"Average inference time per frame: {average_inference_seconds:.6f} seconds\n")
    text_file.write(f"Approximate inference FPS: {average_fps:.4f}\n")
    text_file.write("\nMask convention: 255 = person/privacy pixels; 0 = background.\n")
    text_file.write(
        "Note: ByteTrack supplies object IDs across frames; it does not itself "
        "guarantee anatomically perfect masks or fill every missed detection.\n"
    )
    text_file.write(
        "Note: COCO pretrained person segmentation masks the visible person, "
        "not the face as a separate class.\n"
    )


# -----------------------------------------------------------------------------
# 8. PRINT FINAL SUMMARY
# -----------------------------------------------------------------------------
print("\n" + "=" * 58)
print("YOLO26 SEGMENTATION AND TRACKING COMPLETED")
print("=" * 58)
print(f"Frames processed: {frame_count}")
print(f"Frame resolution: {frame_width} x {frame_height}")
print(f"Frames with at least one person: {frames_with_person}")
print(f"Total person detections: {total_detections}")
print(f"Unique track IDs: {len(all_track_ids)}")
print(f"Total model inference time: {total_inference_seconds:.3f} seconds")
print(f"Average inference time per frame: {average_inference_seconds:.3f} seconds")
print(f"Approximate inference speed: {average_fps:.2f} FPS")
print(f"\nResults saved in: {OUTPUT_FOLDER}")
print("1. privacy_masks/                  - combined binary mask per frame")
print("2. instance_masks/                 - separate mask per detected person")
print("3. previews/                       - annotated and binary preview images")
print("4. annotated_person_tracking.mp4   - annotated review video")
print("5. frame_segmentation_summary.csv  - one row per input frame")
print("6. instance_segmentation_details.csv - one row per detected instance")
print("7. segmentation_parameters_and_summary.txt")
print("=" * 58)
