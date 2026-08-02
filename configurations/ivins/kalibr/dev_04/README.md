# Kalibr outputs for iVINS dev_04

[Українська версія](README.uk.md)

This directory is reserved for calibration artifacts generated for the iVINS
`dev_04` profile by [ethz-asl/kalibr](https://github.com/ethz-asl/kalibr).

Typical outputs may include:

- `camchain.yaml` for calibrated camera intrinsics, distortion, and camera chain;
- `imu.yaml` for calibrated IMU noise parameters;
- `imucam.yaml` for camera-to-IMU calibration and time alignment;
- `report.pdf` containing the generated calibration report;
- calibration logs needed to trace the command, inputs, diagnostics, and run result.

Only add real outputs from an actual Kalibr run against the corresponding `dev_04`
hardware and calibration recordings. Do not fabricate, estimate, or copy
calibration values from a different device or profile. Preserve enough run
metadata to make every artifact traceable and reviewable.

Kalibr artifacts retain the explicitly reserved path name `dev_04`. VINS
implementation configurations use `dev_04` to match the established `dev_01`,
`dev_02`, and `dev_03` profile naming convention.
