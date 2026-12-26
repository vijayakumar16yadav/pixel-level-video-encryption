# Pixel-Level Video Encryption

This project processes sampled video frames, segments and tracks people, then encrypts the luminance pixels inside detected person masks. It also decrypts those frames using the generated per-track keys and reports image, timing, segmentation, and key-sensitivity metrics.

The supplied MATLAB scripts show a MATLAB-led workflow with YOLO26 instance segmentation and ByteTrack inference delegated to a Python bridge. The Python bridge itself was not among the supplied files, so the inference step cannot run from these files alone.

A separate full-frame, single-video workflow is also supplied; see the section below. The dataset workflow described first still requires its original Python bridge.

## What the project does

1. Reads MP4 files and creates a dataset inventory.
2. Samples frames at approximately six frames per second.
3. Runs YOLO26 segmentation and ByteTrack on the sampled frames.
4. Saves instance-label masks and detection metadata.
5. Applies a four-stage pixel transform to the Y (luminance) channel inside each detected instance mask.
6. Decrypts the transformed frames using the same generated keys, in reverse stage order.
7. Saves sampled encrypted and decrypted frames and videos, keys, per-frame measurements, summaries, and plots.

Pixels outside the union of the person masks are not transformed by the encryption routine. This is selective image transformation; the supplied files do not establish that it provides cryptographic security.

## Project files

The supplied files have `.m.txt` extensions because they were provided as text files. MATLAB scripts should normally use `.m` filenames. Rename them to the names below and put them under `scripts/matlab/` so their project-root calculation and expected paths work.

| Supplied file | Suggested MATLAB filename | Purpose |
| --- | --- | --- |
| `prepare_dataset_00.m.txt` | `step_00_prepare_dataset.m` | Finds MP4 files, reads their properties, counts decoded frames, calculates a sampling stride, and writes dataset inventory files. |
| `run_yolo26_bytetrack_01.m.txt` | `step_01_run_yolo26_bytetrack.m` | Calls the Python bridge for every video listed in the inventory. Expects a `detections.csv` per video. |
| `preview_tracking_results_02.m.txt` | `step_02_preview_tracking_results.m` | Checks inference outputs, makes a segmentation montage, and writes a segmentation summary CSV. |
| `make_masks_visible_02b.m.txt` | `step_02b_make_masks_visible.m` | Optional visualization script. Writes binary masks, coloured instance masks, one overlay preview per video, and a montage. |
| `encrypt_decrypt_all_03.m.txt` | `step_03_encrypt_decrypt_all.m` | Generates per-track keys, encrypts and decrypts sampled frames, writes videos and frames, and records per-frame measurements. |
| `build_tables_and_graphs_04.m.txt` | `step_04_build_tables_and_graphs.m` | Combines dataset, inference, and encryption measurements into a summary table and six graphs. |
| `yolo26n-seg.pt.zip` | Extract to provide `yolo26n-seg.pt` | Model archive. The inference script passes `yolo26n-seg.pt` to the Python bridge. The archive’s internal contents were not available for inspection here, so confirm the extracted filename and location. |

The inference script also expects this file, which was **not supplied**:

```text
scripts/python/yolo26_bytetrack_bridge.py
```

That bridge must accept the command-line arguments used by the MATLAB script and create the output files described below. Its required Python packages, exact API calls, and output schema cannot be confirmed from the supplied files.

## Requirements

### Confirmed by the scripts

- MATLAB with functions used by the scripts, including `VideoReader`, `VideoWriter`, `readtable`, `writetable`, `save`, `rgb2ycbcr`, `ycbcr2rgb`, `imread`, and `imwrite`.
- MATLAB graphics functions used for previews and graphs, including `figure`, `tiledlayout`, `imshow`, and `exportgraphics`.
- MP4 input videos supported by the local MATLAB installation.
- A Python executable and the missing YOLO/ByteTrack bridge for inference.
- A YOLO26 segmentation model file accessible to the bridge under the name `yolo26n-seg.pt`.

The tracking script prints that inference uses CPU, confidence `0.25`, and image size `640`.

### Not established by the supplied files

- MATLAB release or licensed toolbox requirements.
- Python version, package list, or package versions.
- The bridge’s exact command-line implementation and CSV schemas.
- The model archive’s internal path and whether it contains only the model weights.

The encryption script calls `ssim` when available and falls back to a local global SSIM calculation if that call is unavailable or errors. The scripts do not specify whether `ssim` is expected from a particular MATLAB toolbox.

## Inputs

### Video data

Place the source MP4 files here:

```text
data/converted_mp4/
```

The dataset script scans every `*.mp4` file in this folder. Although comments and messages refer to ten videos, the script processes however many MP4 files it finds.

For each video, it uses MATLAB `VideoReader` to record resolution, frame rate, duration, decoded frame count, and file size. It calculates:

```matlab
stride = max(1, round(fps/6));
```

and selects approximately every `stride`-th frame. The resulting sample rate is calculated as `fps/stride`; this is approximately six frames per second, not guaranteed to be exactly six.

### Model and Python bridge

The run script expects the model argument `yolo26n-seg.pt` and a bridge at:

```text
scripts/python/yolo26_bytetrack_bridge.py
```

It also contains a machine-specific Python path:

```text
D:\Users\acer\Documents\video_privacy_yolo_env\Scripts\python.exe
```

Edit `pythonExe` in `step_01_run_yolo26_bytetrack.m` to point to a Python executable that exists on your machine. The bridge and model must also be configured to work with that environment.

## How to run

The blocks below name script files, not Command Window commands. Open each file in MATLAB and use the Editor's Run button.

Arrange the project approximately like this:

```text
project_root/
├── data/
│   └── converted_mp4/
│       ├── video_1.mp4
│       └── ...
├── scripts/
│   ├── matlab/
│   │   ├── step_00_prepare_dataset.m
│   │   ├── step_01_run_yolo26_bytetrack.m
│   │   ├── step_02_preview_tracking_results.m
│   │   ├── step_02b_make_masks_visible.m
│   │   ├── step_03_encrypt_decrypt_all.m
│   │   └── step_04_build_tables_and_graphs.m
│   └── python/
│       └── yolo26_bytetrack_bridge.py
└── yolo26n-seg.pt
```

The MATLAB scripts derive the project root from their location under `scripts/matlab/`. Run each script from MATLAB after placing it at that expected path.

### 1. Prepare the dataset

Run:

```text
step_00_prepare_dataset.m
```

It scans `data/converted_mp4/` and writes:

```text
results/summary/dataset_inventory.csv
results/summary/dataset_inventory.mat
```

The CSV is used by later scripts. If no MP4 files are found, the script stops with an error.

### 2. Run segmentation and tracking

Before running this step, provide the missing Python bridge, update `pythonExe`, and make the model available to the bridge.

Run:

```text
step_01_run_yolo26_bytetrack.m
```

For each inventory entry, this script calls the bridge with the input MP4, output directory, model name, CPU device, confidence threshold, and image size. It expects at least:

```text
processing/yolo26_bytetrack/<video_name>/detections.csv
```

The MATLAB script checks for this file after each bridge run. The bridge must also create the sampled frames, label masks, and run summary used by later scripts; their generation cannot be verified without the bridge source.

### 3. Preview tracking outputs

Run:

```text
step_02_preview_tracking_results.m
```

This script expects, for each video:

```text
processing/yolo26_bytetrack/<video_name>/
├── detections.csv
├── run_summary.csv
├── sample_frames/
│   └── frame_*.png
└── label_masks/
    └── frame_*.png
```

It creates:

```text
results/summary/segmentation_tracking_montage.png
results/summary/segmentation_summary.csv
```

The summary includes sampled-frame count, detection-row count, unique track IDs, fallback-track rows, mean protected-pixel percentage, and mean inference time. These values are computed by the script; they are not supplied results.

### 4. Optionally make masks visible

Run:

```text
step_02b_make_masks_visible.m
```

This is a visualization helper. It expects the same `sample_frames` and `label_masks` folders and writes:

```text
processing/yolo26_bytetrack/<video_name>/label_masks_visible/
processing/yolo26_bytetrack/<video_name>/label_masks_colored/
processing/yolo26_bytetrack/<video_name>/mask_overlay_preview.png
results/summary/mask_visibility_montage.png
```

It creates a binary mask where nonzero instance labels are white, a coloured image assigning colours to instance labels, and an overlay preview. The encryption script uses the original `label_masks` images, not these visualization outputs.

### 5. Encrypt and decrypt sampled frames

Run:

```text
step_03_encrypt_decrypt_all.m
```

For each video, this script reads `detections.csv`, sampled RGB frames, and corresponding label masks. It expects detection columns including `sample_index`, `local_label`, and `track_id`. It also uses `source_frame_index` when recording the source-frame index in the metrics.

For each unique track ID in a video, the script generates four sets of five odd values in the range 1–255. It applies four transform stages to the Y channel at the labelled pixels. Each stage calculates a coordinate-dependent key mask from the stage’s five values, then updates pixel values modulo 256. Decryption applies the stages in reverse order using the same in-memory keys.

The script writes outputs under:

```text
outputs/
├── encrypted_frames/<video_name>/
├── decrypted_frames/<video_name>/
├── reference_maps/<video_name>/
└── videos/<video_name>/
    ├── <video_name>_encrypted_sampled.mp4
    └── <video_name>_decrypted_sampled.mp4

private_keys/<video_name>_private_keys.mat
results/per_sequence/<video_name>/
├── per_frame_metrics.csv
└── per_frame_metrics.mat
```

The exported MP4 files contain the sampled frames at the calculated effective sample rate. The script does not reconstruct the original full-frame-rate video.

The keys are randomly generated with MATLAB’s `rng('shuffle')`, saved after processing, and used immediately in memory for decryption. The supplied script does not load saved keys for a later decryption-only run. Keep `private_keys/` private; the script explicitly warns against publishing it or the original videos.

### 6. Build summaries and graphs

After encryption/decryption has created per-sequence metrics, run:

```text
step_04_build_tables_and_graphs.m
```

It reads the inventory, each video’s `per_frame_metrics.csv`, and each inference `run_summary.csv`. It writes:

```text
results/summary/paper_style_summary.csv
results/summary/paper_style_summary.mat
results/summary/fig1_roi_psnr.png
results/summary/fig2_roi_ssim.png
results/summary/fig3_protected_pixel_percentage.png
results/summary/fig4_processing_time.png
results/summary/fig5_key_sensitivity.png
results/summary/fig6_exact_y_recovery.png
```

Missing per-video metric or inference summary files produce warnings and leave the corresponding values unavailable or at their initialized values.

## Metrics

The encryption script records the following per sampled frame:

- **PersonCount**: number of detection rows selected for that sample. This is a detection-row count; it should not automatically be interpreted as a count of distinct people.
- **ProtectedPercent**: percentage of image pixels in the union of the instance masks used for that frame.
- **EncROI_PSNR_dB**: RGB PSNR between the original and encrypted images, evaluated inside the union mask.
- **EncROI_SSIM**: SSIM-style comparison of original and encrypted Y-channel pixels inside the union mask. If MATLAB `ssim` is unavailable or errors, the script uses a global calculation over the ROI values.
- **DecROI_PSNR_dB**: RGB PSNR between original and decrypted images inside the union mask.
- **DecROI_SSIM**: SSIM-style comparison of original and decrypted Y-channel pixels inside the union mask.
- **DecFull_PSNR_dB**: RGB PSNR between the original and decrypted full frame.
- **DecFull_SSIM**: global SSIM-style comparison of the original and decrypted Y-channel values.
- **EncryptTime_s** and **DecryptTime_s**: elapsed time around the mask transform loops. They do not include all surrounding work such as file reading, colour conversion, or video writing.
- **ExactYRecoveryPercent**: percentage of original Y-channel pixels inside the union mask that exactly match after decryption.
- **NPCR_OneBit_percent** and **UACI_OneBit_percent**: change measurements between two encrypted versions of the first protected instance on the first sampled frame, where one key value is perturbed with a one-bit XOR operation. The script records these values only once per video; other rows contain `NaN`.

The summary script takes the mean of available per-frame values for each video. Since NPCR and UACI are recorded only on the first sample, the per-video summary is based on that one available measurement, not an average over every frame.

The segmentation summary also reports the bridge-provided mean inference time and track-related counts. Their precise definitions depend partly on the missing bridge implementation.

No measured results are included in this README. Run the scripts to generate values for the actual videos and environment.

## Limitations and interpretation

- **The Python bridge is missing.** The supplied MATLAB code cannot perform YOLO/ByteTrack inference without it. Its output files and dependencies must be checked before the full pipeline can run.
- **The scripts are environment-specific.** The Python executable path is hard-coded and must be changed. Model loading and Python package setup are not specified by the supplied files.
- **Sampling skips frames.** Encryption and exported videos operate on sampled frames, not every original frame. The workflow does not interpolate or restore omitted frames.
- **Protection depends on segmentation and tracking.** Missed people, inaccurate masks, or inconsistent track IDs can affect which pixels are transformed and which per-track key is selected.
- **Only person masks represented in the label images are transformed.** Pixels outside those masks are left unchanged by the Y-channel operation. This may leave identifying information visible outside a mask or in other image channels.
- **This is not established as secure encryption.** The code implements a custom reversible pixel transform, but the supplied files do not provide a cryptographic security analysis, authenticated encryption, or secure key exchange. Do not treat the generated videos as securely protected solely based on these scripts.
- **Keys are sensitive and randomly regenerated.** Keep the private key files secure. Since the script does not reload keys for a later decrypt-only run, preserve the exact key file and adapt the code if separate-session decryption is required.
- **Metric values have implementation-specific meanings.** The encryption and decryption SSIM calculations may use MATLAB `ssim` maps when available or a global fallback. Timing excludes parts of the full pipeline. NPCR/UACI are one-bit sensitivity checks on only one instance and one sampled frame per video.
- **Paper comparisons are limited.** The summary script itself states that these are adapted experimental results, not an exact reproduction of codec-controlled HEVC/H.264 experiments, and warns against direct numerical comparison to those paper results.
- **Input count is not enforced.** Comments mention a ten-video study, but the scripts process the MP4 files found in the input folder; they do not verify that there are exactly ten.

## Troubleshooting

- **“Dataset inventory was not found”**: Run `step_00_prepare_dataset.m` first and confirm that `data/converted_mp4/` contains MP4 files.
- **Python executable not found**: Change `pythonExe` in `step_01_run_yolo26_bytetrack.m` to a valid local executable path.
- **Python bridge not found**: Add `scripts/python/yolo26_bytetrack_bridge.py`; it was not part of the supplied files.
- **`detections.csv` missing**: Check the bridge output and ensure it writes a file to the per-video output directory expected by MATLAB.
- **Encryption errors about missing fields or masks**: Confirm that the bridge’s detection columns and generated label-mask files match the names and fields expected by `step_03_encrypt_decrypt_all.m`.
- **Missing files in the summary step**: Run the inference and encryption steps first, and verify `run_summary.csv` and `per_frame_metrics.csv` exist for each video.


## Separate Full-Frame Video Workflow

The files below describe a second workflow for processing one video at its full decoded frame rate. It starts from `input_video.mp4`, extracts PNG frames, segments people with YOLO26 and ByteTrack, then encrypts and decrypts the masked luminance pixels. It is separate from the earlier dataset workflow, which reads MP4 files from `data/converted_mp4/`, samples frames at approximately six frames per second, and expects a MATLAB-to-Python bridge.

Keep the two workflows’ inputs, output folders, and results distinct. The scripts described here do not replace or directly plug into the earlier dataset scripts.

### Files in this workflow

| File | Purpose |
| --- | --- |
| `extract_frames.m.txt` | Reads `input_video.mp4` from MATLAB’s current folder and saves every readable frame as `extracted_frames/frame_0001.png`, and so on. |
| `yolo_person_segmentation_tracking.py` | Processes the extracted frames in numeric order using Ultralytics YOLO tracking, ByteTrack, CPU inference, image size 640, confidence threshold 0.25, and person class 0. It writes combined privacy masks, per-person instance masks, annotated previews and video, CSV summaries, and a parameters summary under `yolo_segmentation_results/`. |
| `preprocessing_baseline.m.txt` | Reports video metadata, visualizes YCbCr channels, measures RGB-to-YCbCr-to-RGB round-trip differences, calculates full-video luminance statistics, and demonstrates a grayscale threshold mask. The script explicitly says the threshold mask is not a valid person/privacy mask and performs no encryption. |
| `frame_variation_analysis.m.txt` | Calculates grayscale mean absolute difference between consecutive frames of `input_video.mp4`; saves data and a plot under `preprocessing_results/`. This is a standalone analysis script. |
| `feature_extraction.m.txt` | Processes the extracted frames and calculates Y, Cb, Cr, Sobel gradient magnitude, 5-by-5 local standard deviation, and absolute frame-to-frame Y difference. It saves per-frame statistics and sample visualizations, but does not save all full-resolution feature maps or use them in encryption. |
| `full_video_encryption.m.txt` | V1 encryption. Applies a four-stage modular transform to Y-channel pixels inside the combined privacy mask. Generates four groups of five odd-valued key parameters per frame and saves encrypted PNG frames and a V1 private-key MAT file. |
| `full_video_decryption.m.txt` | V1 decryptor for the V1 encrypted PNGs and V1 key file. It reverses the transform within the mask and reports recovery measurements. Its RGB-to-YCbCr conversion path can introduce integer rounding differences. |
| `full_video_encryption_v2.m.txt` | V2 encryption. Uses the same per-frame four-stage Y-channel transformation, and additionally saves each exact encrypted Y plane and the source Cb/Cr planes as sidecars. It writes to a separate V2 output folder and saves a separate V2 key file. |
| `full_video_decryption_v2.m.txt` | V2 decryptor. Uses the V2 keys and exact encrypted-Y and Cb/Cr sidecars to decrypt the PNG sequence and measure recovery. |
| `video_reconstruction.m.txt` | Reconstructs original, encrypted, and decrypted MP4s from the V2 PNG sequences. It sets output frame rate to 24 FPS and VideoWriter quality to 95. The script notes that MP4 is lossy and this step does not establish exact decryption after MP4 compression. |
| `decrypted_frame_video_reconstruction.m.txt` | Separate short reconstruction script expecting `full_video_decryption_authorized_results/decrypted_frames/`. That folder is not produced by the included V1 or V2 decryptors, so the intended upstream workflow is unclear from the supplied files. |
| `compression_test_q95_first24.m.txt` | Encodes the first 24 V2 encrypted PNG frames to an MPEG-4 MP4 at 24 FPS and VideoWriter quality 95, decodes it back to PNG frames, and measures compression differences. |
| `compression_test_q75_first24.m.txt` | Same pilot structure at VideoWriter quality 75, with separate output names and folders. |
| `post_compression_decryption_q95_first24.m.txt` | Decrypts the first 24 frames decoded from the Q95 MP4 using V2 keys and masks. It uses the decoded MP4 RGB frames as input and does not use the lossless Y/chroma sidecars. |
| `post_compression_decryption_q75_first24.m.txt` | Matching post-compression decryption test for the Q75 pilot; also uses decoded MP4 frames and not the lossless sidecars. |
| `performance_evaluation.m.txt` | Combines segmentation, V2 encryption/decryption, key-sensitivity, reconstruction, and MP4 measurements into performance outputs. It expects the V2 outputs and summary CSVs and requires MATLAB’s `ssim` function. |

The files are supplied with `.m.txt` suffixes. Save or rename MATLAB scripts as `.m` files before running them in MATLAB. Keep the Python script as `.py`.

### Workflow and data flow

The main full-frame route is:

1. Provide `input_video.mp4` in the MATLAB current folder/project folder.
2. Run `extract_frames.m.txt` to create `extracted_frames/`.
3. Run `yolo_person_segmentation_tracking.py` in a configured Python environment. It creates combined masks in `yolo_segmentation_results/privacy_masks/`.
4. Run either the V1 encryption/decryption pair or the V2 encryption/decryption pair. V2 also creates exact component sidecars and is the version expected by the reconstruction, compression-pilot, and performance scripts.
5. Optionally run `video_reconstruction.m.txt` to create playback MP4s from the V2 PNG sequences.
6. Optionally run one compression test, then its matching post-compression decryption test.
7. Run `performance_evaluation.m.txt` after its required V2, segmentation, and reconstruction outputs exist.

`preprocessing_baseline.m.txt`, `frame_variation_analysis.m.txt`, and `feature_extraction.m.txt` are separate analysis scripts. Their outputs are not inputs to encryption or decryption.

### Dependencies and setup assumptions

The Python segmentation script imports `cv2`, `numpy`, and `ultralytics`. It loads `yolo26n-seg.pt` and specifies `bytetrack.yaml`. The supplied files do not state Python or package versions and do not include a requirements file. OpenCV must support the MP4 writer used for the annotated preview.

The MATLAB scripts use `VideoReader`, `VideoWriter`, frame and image I/O, RGB/YCbCr conversion, tables, plots, and graphics export. Feature extraction also uses `imgradient` and `stdfilt`. `performance_evaluation.m.txt` stops with an error if `ssim` is unavailable. The supplied files do not specify a MATLAB release or complete toolbox requirements.

Several scripts assume a particular folder layout. The Python file hard-codes `D:\Users\acer\Documents\MATLAB\VideoEncryptionProject` as its project folder and sets the preview FPS to 24. The short authorized-video reconstruction script also hard-codes that project path. The MATLAB V1/V2 scripts generally derive the project folder from their script location, so they need to be placed consistently with their expected data folders.

### Important mismatches and limitations

- **This is not the earlier dataset workflow.** The earlier workflow samples multiple MP4 files from `data/converted_mp4/`, expects `sample_frames/`, `label_masks/`, `detections.csv`, and `run_summary.csv`, and uses a Python bridge path. The new Python script instead reads `extracted_frames/` and writes `privacy_masks/`, `instance_masks/`, and differently named CSVs. It is not a drop-in replacement for that bridge.
- **The keying strategy differs.** The earlier encryption script assigns keys by ByteTrack ID. The new V1/V2 scripts generate key parameters per frame and use a combined binary mask; they do not retain one key per tracked person across frames.
- **V1 and V2 outputs and keys are separate.** V1 uses `full_video_encryption_results/` and `video_encryption_keys.mat`. V2 uses `full_video_encryption_v2_results/`, component sidecars, and `video_encryption_keys_v2.mat`. Use each version with its matching decryptor; do not mix their files.
- **V2 decryption depends on sidecars.** The V2 decryptor requires exact encrypted-Y PNGs and Cb/Cr MAT files. The post-compression tests intentionally omit these sidecars and decrypt lossy-decoded RGB frames, so their measurements are not the same as the V2 lossless-component recovery measurements.
- **The compression tests are 24-frame pilots.** Both use the first 24 frames at a hard-coded 24 FPS. Their quality values are MATLAB VideoWriter settings, not H.264 QP values.
- **The frame rate is not consistently derived from the input.** Frame extraction writes all frames, but the Python preview FPS and MATLAB reconstruction/compression FPS are set to 24. Confirm the source rate before interpreting playback duration or timing.
- **Masks determine coverage.** Only Y-channel pixels where the combined mask is nonzero are transformed; chroma is retained and RGB pixels outside the mask are copied unchanged by the encryption code. Missed detections or incomplete masks therefore leave those areas untransformed.
- **The code does not establish production-grade cryptographic security.** The scripts describe the transform as an academic implementation and state that it does not implement ABE access control or establish security against cryptanalytic attacks. Keys are generated with MATLAB `rng('shuffle')`; the files do not establish a cryptographically secure key-generation process, authentication, or secure key exchange. Keep private key files out of public repositories.
- **Outputs may be stale after reruns.** Scripts create output folders but generally do not clear old files. Verify matching frame counts and filenames before running later stages or interpreting measurements.
- **No measured results are included here.** These scripts define calculations and output files, but no generated results are part of this file set. Report metrics only after running the relevant workflow and inspecting its output files.
