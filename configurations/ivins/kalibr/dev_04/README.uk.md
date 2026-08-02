# Результати Kalibr для iVINS dev_04

[English version](README.md)

Цей каталог зарезервовано для calibration artifacts, створених для профілю
iVINS `dev_04` через [ethz-asl/kalibr](https://github.com/ethz-asl/kalibr).

Типові результати:

- `camchain.yaml` — camera intrinsics, distortion і camera chain;
- `imu.yaml` — параметри шуму відкаліброваного IMU;
- `imucam.yaml` — калібрування camera-to-IMU і time alignment;
- `report.pdf` — створений звіт калібрування;
- журнали для відстеження команди, inputs, diagnostics і результату запуску.

Додавайте лише справжні результати фактичного Kalibr run для відповідного
обладнання й записів `dev_04`. Не вигадуйте, не оцінюйте й не копіюйте значення
з іншого пристрою чи профілю. Зберігайте metadata, достатні для traceability і
review кожного артефакту.

Kalibr artifacts зберігають явно зарезервований шлях `dev_04`. Конфігурації VINS
використовують `dev_04` відповідно до convention `dev_01`, `dev_02`, `dev_03`.
