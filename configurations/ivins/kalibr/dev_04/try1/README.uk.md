# Результати Kalibr для iVINS dev_04 — try1

[English version](README.md)

Цей каталог містить calibration artifacts, створені для профілю iVINS
`dev_04` через [ethz-asl/kalibr](https://github.com/ethz-asl/kalibr).

Типові outputs: `camchain.yaml` для camera intrinsics, distortion і chain;
`imu.yaml` для IMU noise; `imucam.yaml` для camera-to-IMU calibration та time
alignment; `report.pdf` і журнали provenance запуску.

Додавайте лише реальні результати фактичного Kalibr run для відповідного
обладнання та recording `dev_04`. Не вигадуйте, не оцінюйте й не копіюйте
калібрування з іншого пристрою або профілю. Зберігайте inputs, command,
diagnostics і result, достатні для перевірки кожного артефакту.
