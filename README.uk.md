# Клієнт DataSetsManager

[English](README.md) | **Українська**

Поточна версія Client: **1.1.0**. Канонічний CLI — `dsm-client`; сервер є
єдиним джерелом опублікованого стану, а цей репозиторій містить manifests,
configs і детермінований generated catalog.

```powershell
python -m pip install -e .
dsm-client sync
dsm-client fetch iv.dev.4.ff.1 --format rosbag
dsm-client prepare-run iv.dev.4.ff.1 `
  --implementation vins-neo --suite smoke --format rosbag2
dsm-client publish ID --format rosbag --version 1 --path FILE --metadata META.json
dsm-client validate
```

## Runtime-профілі та dataset runs

`prepare-run` визначає hardware-профіль з immutable manifest Dataset Server.
Параметр `--profile` є лише assertion і завершується помилкою при розбіжності.
Перший валідований runtime-профіль — `dev_04`; `dev_4` залишається alias. Для
інших профілів повертається явне `runtime profile unavailable`, доки їхні
sensor/config contracts не пройдуть валідацію.

Команда бере ключ лише з `DSM_SERVER_TOKEN`, відмовляється передавати його через
HTTP (крім loopback test-server), перевіряє SHA-256 при кожному використанні
кешу й повертає стабільний JSON із dataset/profile, artifact version/SHA/path,
SHA конфігурації VINS, topics, launch arguments і smoke acceptance settings.
ROS1 bag конвертується зафіксованим `rosbags==0.11.3`; SHA source і converted
artifact зберігаються окремо. Малі або невалідні fixtures не можуть пройти
реальний gate. Див. [контракт runtime run](docs/runtime-runs.uk.md).

Канонічні змінні: `DSM_SERVER_URL`, `DSM_SERVER_TOKEN`, `DSM_RAW_ROOT`.
Старі `IVINS_*` приймаються до Client 2.0 з попередженням; `DSM_*` має вищий
пріоритет.

Цей репозиторій є реєстром для оцінювання кількох систем візуально-інерціальної
навігації (VINS) на публічних записах та записах iVINS MAV. Самі записи наборів
даних **не зберігаються в цьому репозиторії**. Маніфести містять посилання на
авторитетні джерела завантаження, еталонні траєкторії та окремі YAML-конфігурації
для кожної реалізації. Записи отримуються із зовнішніх каталогів за наведеними
посиланнями. Метадані зовнішнього каталогу ґрунтуються на офіційній сторінці
[OpenVINS Supported Datasets](https://docs.openvins.com/gs-datasets.html).

Корисні посилання: [каталог необроблених даних](docs/raw-data-catalog.md),
[схема маніфестів](docs/manifest-schema.md), [профілі конфігурацій iVINS](configurations/ivins/profiles/)
та [звіти калібрування iVINS](calibration-reports/ivins/).

## Підтримувані набори даних

### EuRoC MAV

| ID | Назва набору даних | Довжина (м) | ROS Bag | ROS Bag2 | Еталонна траєкторія | Конфігурація OpenVINS |
|---|---|---:|---|---|---|---|
| `e.1.1.e` | V1_01_easy | 58 | [ROS Bag](http://robotics.ethz.ch/~asl-datasets/ijrr_euroc_mav_dataset/vicon_room1/V1_01_easy/V1_01_easy.bag) | [ROS Bag2](https://drive.google.com/file/d/1LFrdiMU6UBjtFfXPHzjJ4L7iDIXcdhvh/view?usp=drive_link) | [Trajectory](https://github.com/rpng/open_vins/tree/master/ov_data/euroc_mav) | [euroc_mav](https://github.com/rpng/open_vins/tree/master/config/euroc_mav) |
| `e.1.2.m` | V1_02_medium | 76 | [ROS Bag](http://robotics.ethz.ch/~asl-datasets/ijrr_euroc_mav_dataset/vicon_room1/V1_02_medium/V1_02_medium.bag) | [ROS Bag2](https://drive.google.com/file/d/1rlGSy7h38ucm8jr8ssH-sJPX84JfkBtX/view?usp=drive_link) | [Trajectory](https://github.com/rpng/open_vins/tree/master/ov_data/euroc_mav) | [euroc_mav](https://github.com/rpng/open_vins/tree/master/config/euroc_mav) |
| `e.1.3.d` | V1_03_difficult | 79 | [ROS Bag](http://robotics.ethz.ch/~asl-datasets/ijrr_euroc_mav_dataset/vicon_room1/V1_03_difficult/V1_03_difficult.bag) | [ROS Bag2](https://drive.google.com/file/d/1Gy1zc4LaMlwsLpXBqOIci6Y3cV_5r-0k/view?usp=drive_link) | [Trajectory](https://github.com/rpng/open_vins/tree/master/ov_data/euroc_mav) | [euroc_mav](https://github.com/rpng/open_vins/tree/master/config/euroc_mav) |
| `e.2.1.e` | V2_01_easy | 37 | [ROS Bag](http://robotics.ethz.ch/~asl-datasets/ijrr_euroc_mav_dataset/vicon_room2/V2_01_easy/V2_01_easy.bag) | [ROS Bag2](https://drive.google.com/file/d/1KAkE8Ptq3eSQlXMozJgzNIAVUBH3h0FP/view?usp=drive_link) | [Trajectory](https://github.com/rpng/open_vins/tree/master/ov_data/euroc_mav) | [euroc_mav](https://github.com/rpng/open_vins/tree/master/config/euroc_mav) |
| `e.2.2.m` | V2_02_medium | 83 | [ROS Bag](http://robotics.ethz.ch/~asl-datasets/ijrr_euroc_mav_dataset/vicon_room2/V2_02_medium/V2_02_medium.bag) | [ROS Bag2](https://drive.google.com/file/d/1Gj4psmvcAwYwCp4T4CQH-d2ZVJ09d3x2/view?usp=drive_link) | [Trajectory](https://github.com/rpng/open_vins/tree/master/ov_data/euroc_mav) | [euroc_mav](https://github.com/rpng/open_vins/tree/master/config/euroc_mav) |
| `e.2.3.d` | V2_03_difficult | 86 | [ROS Bag](http://robotics.ethz.ch/~asl-datasets/ijrr_euroc_mav_dataset/vicon_room2/V2_03_difficult/V2_03_difficult.bag) | [ROS Bag2](https://drive.google.com/file/d/1ohWd0JqDvVhTqjOS5MqHafit5MPdlbff/view?usp=drive_link) | [Trajectory](https://github.com/rpng/open_vins/tree/master/ov_data/euroc_mav) | [euroc_mav](https://github.com/rpng/open_vins/tree/master/config/euroc_mav) |
| `e.mh.1.e` | MH_01_easy | 80 | [ROS Bag](http://robotics.ethz.ch/~asl-datasets/ijrr_euroc_mav_dataset/machine_hall/MH_01_easy/MH_01_easy.bag) | [ROS Bag2](https://drive.google.com/file/d/1UP4nkuSEOQECZTswwh9BPgfMl-dnDstA/view?usp=drive_link) | [Trajectory](https://github.com/rpng/open_vins/tree/master/ov_data/euroc_mav) | [euroc_mav](https://github.com/rpng/open_vins/tree/master/config/euroc_mav) |
| `e.mh.2.e` | MH_02_easy | 73 | [ROS Bag](http://robotics.ethz.ch/~asl-datasets/ijrr_euroc_mav_dataset/machine_hall/MH_02_easy/MH_02_easy.bag) | [ROS Bag2](https://drive.google.com/file/d/1wWZgZCqYz6zzzTXS0iqvQCP-cWfFuGLK/view?usp=drive_link) | [Trajectory](https://github.com/rpng/open_vins/tree/master/ov_data/euroc_mav) | [euroc_mav](https://github.com/rpng/open_vins/tree/master/config/euroc_mav) |
| `e.mh.3.m` | MH_03_medium | 131 | [ROS Bag](http://robotics.ethz.ch/~asl-datasets/ijrr_euroc_mav_dataset/machine_hall/MH_03_medium/MH_03_medium.bag) | [ROS Bag2](https://drive.google.com/file/d/1er07gZ8rso8R3Su00hJMm_GZ4z1n9Rpq/view?usp=drive_link) | [Trajectory](https://github.com/rpng/open_vins/tree/master/ov_data/euroc_mav) | [euroc_mav](https://github.com/rpng/open_vins/tree/master/config/euroc_mav) |
| `e.mh.4.d` | MH_04_difficult | 92 | [ROS Bag](http://robotics.ethz.ch/~asl-datasets/ijrr_euroc_mav_dataset/machine_hall/MH_04_difficult/MH_04_difficult.bag) | [ROS Bag2](https://drive.google.com/file/d/1eC8joRXo1rh0wzOpq3e-B4dQ8-w6wZYz/view?usp=drive_link) | [Trajectory](https://github.com/rpng/open_vins/tree/master/ov_data/euroc_mav) | [euroc_mav](https://github.com/rpng/open_vins/tree/master/config/euroc_mav) |
| `e.mh.5.d` | MH_05_difficult | 98 | [ROS Bag](http://robotics.ethz.ch/~asl-datasets/ijrr_euroc_mav_dataset/machine_hall/MH_05_difficult/MH_05_difficult.bag) | [ROS Bag2](https://drive.google.com/file/d/1zoN94K1Afrp7HXSduRLkJBiEjPKdk1UA/view?usp=drive_link) | [Trajectory](https://github.com/rpng/open_vins/tree/master/ov_data/euroc_mav) | [euroc_mav](https://github.com/rpng/open_vins/tree/master/config/euroc_mav) |

Метадані каталогу: [`datasets/euroc/manifest.yaml`](datasets/euroc/manifest.yaml).

### TUM-VI

| ID | Назва набору даних | Довжина (м) | ROS Bag | ROS Bag2 | Еталонна траєкторія | Конфігурація OpenVINS |
|---|---|---:|---|---|---|---|
| `t.r.1` | room1 | 147 | [ROS Bag](http://vision.in.tum.de/tumvi/calibrated/512_16/dataset-room1_512_16.bag) | Not published | [Trajectory](https://github.com/rpng/open_vins/tree/master/ov_data/tum_vi) | [tum_vi](https://github.com/rpng/open_vins/tree/master/config/tum_vi) |
| `t.r.2` | room2 | 142 | [ROS Bag](http://vision.in.tum.de/tumvi/calibrated/512_16/dataset-room2_512_16.bag) | Not published | [Trajectory](https://github.com/rpng/open_vins/tree/master/ov_data/tum_vi) | [tum_vi](https://github.com/rpng/open_vins/tree/master/config/tum_vi) |
| `t.r.3` | room3 | 136 | [ROS Bag](http://vision.in.tum.de/tumvi/calibrated/512_16/dataset-room3_512_16.bag) | Not published | [Trajectory](https://github.com/rpng/open_vins/tree/master/ov_data/tum_vi) | [tum_vi](https://github.com/rpng/open_vins/tree/master/config/tum_vi) |
| `t.r.4` | room4 | 69 | [ROS Bag](http://vision.in.tum.de/tumvi/calibrated/512_16/dataset-room4_512_16.bag) | Not published | [Trajectory](https://github.com/rpng/open_vins/tree/master/ov_data/tum_vi) | [tum_vi](https://github.com/rpng/open_vins/tree/master/config/tum_vi) |
| `t.r.5` | room5 | 132 | [ROS Bag](http://vision.in.tum.de/tumvi/calibrated/512_16/dataset-room5_512_16.bag) | Not published | [Trajectory](https://github.com/rpng/open_vins/tree/master/ov_data/tum_vi) | [tum_vi](https://github.com/rpng/open_vins/tree/master/config/tum_vi) |
| `t.r.6` | room6 | 67 | [ROS Bag](http://vision.in.tum.de/tumvi/calibrated/512_16/dataset-room6_512_16.bag) | Not published | [Trajectory](https://github.com/rpng/open_vins/tree/master/ov_data/tum_vi) | [tum_vi](https://github.com/rpng/open_vins/tree/master/config/tum_vi) |

Метадані каталогу: [`datasets/tum-vi/manifest.yaml`](datasets/tum-vi/manifest.yaml).

### RPNG AR Table

| ID | Назва набору даних | Розмір (ГБ) | ROS Bag | ROS Bag2 | Еталонна траєкторія | Конфігурація OpenVINS |
|---|---|---:|---|---|---|---|
| `ra.t.1`–`ra.t.8` | table1–table8 | 4.77–16.01 | [Catalog links](https://docs.openvins.com/gs-datasets.html) | Not published | [Trajectories](https://github.com/rpng/open_vins/tree/master/ov_data/rpng_plane) | [rpng_plane](https://github.com/rpng/open_vins/tree/master/config/rpng_plane) |

Метадані послідовностей та їхні окремі розміри: [`datasets/rpng-ar-table/manifest.yaml`](datasets/rpng-ar-table/manifest.yaml).

### RPNG OpenVINS

| ID | Назва набору даних | Довжина (м) | ROS Bag | ROS Bag2 | Еталонна траєкторія | Конфігурація OpenVINS |
|---|---|---:|---|---|---|---|
| `ro.ar.1`/`ro.ar.2`; `ro.ah.1`/`ro.ah.2` | ArUco Room 01/02; Hallway 01/02 | 27–190 | [Catalog links](https://docs.openvins.com/gs-datasets.html) | Not published | Not available | [rpng_aruco](https://github.com/rpng/open_vins/tree/master/config/rpng_aruco) |
| `ro.n.1`/`ro.n.2` | Neighborhood 01/02 | 2300–7400 | [Catalog links](https://docs.openvins.com/gs-datasets.html) | Not published | Not available; GPS messages may be present | [rpng_ironsides](https://github.com/rpng/open_vins/tree/master/config/rpng_ironsides) |

Метадані послідовностей: [`datasets/rpng-openvins/manifest.yaml`](datasets/rpng-openvins/manifest.yaml).

### UZH-FPV Drone Racing

| ID | Назва набору даних | Довжина (м) | ROS Bag | ROS Bag2 | Еталонна траєкторія | Конфігурація OpenVINS |
|---|---|---:|---|---|---|---|
| `u.i.5`, `u.i.6`, `u.i.7`, `u.i.9`, `u.i.10` | Indoor 5/6/7/9/10 | 129–314 | [Catalog links](https://docs.openvins.com/gs-datasets.html) | Not published | [Catalog links](https://docs.openvins.com/gs-datasets.html) | [uzhfpv_indoor](https://github.com/rpng/open_vins/tree/master/config/uzhfpv_indoor) |
| `u.i45.2`, `u.i45.4`, `u.i45.12`, `u.i45.13`, `u.i45.14` | Indoor 45deg 2/4/12/13/14 | 112–211 | [Catalog links](https://docs.openvins.com/gs-datasets.html) | Not published | [Catalog links](https://docs.openvins.com/gs-datasets.html) | [uzhfpv_indoor_45](https://github.com/rpng/open_vins/tree/master/config/uzhfpv_indoor_45) |

Метадані послідовностей: [`datasets/uzh-fpv/manifest.yaml`](datasets/uzh-fpv/manifest.yaml).

### KAIST Urban

| ID | Назва набору даних | Довжина (км) | ROS Bag | ROS Bag2 | Еталонна траєкторія | Конфігурація OpenVINS |
|---|---|---:|---|---|---|---|
| `ku.u.28`, `ku.u.32`, `ku.u.38`, `ku.u.39` | Urban 28/32/38/39 | 7.30–11.47 | Not available; [source format](https://sites.google.com/view/complex-urban-dataset) | Not available | [Baseline trajectories](https://github.com/rpng/open_vins/tree/master/ov_data/kaist) | [kaist](https://github.com/rpng/open_vins/tree/master/config/kaist) |

Метадані послідовностей: [`datasets/kaist-urban/manifest.yaml`](datasets/kaist-urban/manifest.yaml).

### KAIST VIO

Офіційний каталог OpenVINS публікує числові вимірювання, але позначає відповідний
стовпець у кілометрах, що не узгоджується із задокументованим невеликим
приміщенням запису. Нижче значення наведено без твердження про одиницю вимірювання.
Офіційний проєкт KAIST публікує 11 послідовностей; для чистого обертання немає
варіанта `rotation_head`.

| ID | Назва набору даних | Вимірювання каталогу (одиницю не вказано) | ROS Bag | ROS Bag2 | Еталонна траєкторія | Конфігурація / запуск OpenVINS |
|---|---|---:|---|---|---|---|
| `kv.c` | circle | 29.99 | [ROS Bag](https://urserver.kaist.ac.kr/publicdata/KAIST_VIO_Dataset/circle/circle.bag) | Not published | [Trajectory](https://github.com/rpng/open_vins/tree/master/ov_data/kaist_vio) | [Config](https://github.com/rpng/open_vins/tree/master/config/kaist_vio) / [ROS1 launch](https://github.com/rpng/open_vins/blob/master/ov_msckf/launch/subscribe.launch) |
| `kv.c.f` | circle_fast | 64.15 | [ROS Bag](https://urserver.kaist.ac.kr/publicdata/KAIST_VIO_Dataset/circle/circle_fast.bag) | Not published | [Trajectory](https://github.com/rpng/open_vins/tree/master/ov_data/kaist_vio) | [Config](https://github.com/rpng/open_vins/tree/master/config/kaist_vio) / [ROS1 launch](https://github.com/rpng/open_vins/blob/master/ov_msckf/launch/subscribe.launch) |
| `kv.c.h` | circle_head | 35.05 | [ROS Bag](https://urserver.kaist.ac.kr/publicdata/KAIST_VIO_Dataset/circle/circle_head.bag) | Not published | [Trajectory](https://github.com/rpng/open_vins/tree/master/ov_data/kaist_vio) | [Config](https://github.com/rpng/open_vins/tree/master/config/kaist_vio) / [ROS1 launch](https://github.com/rpng/open_vins/blob/master/ov_msckf/launch/subscribe.launch) |
| `kv.i` | infinite | 29.35 | [ROS Bag](https://urserver.kaist.ac.kr/publicdata/KAIST_VIO_Dataset/infinite/infinite.bag) | Not published | [Trajectory](https://github.com/rpng/open_vins/tree/master/ov_data/kaist_vio) | [Config](https://github.com/rpng/open_vins/tree/master/config/kaist_vio) / [ROS1 launch](https://github.com/rpng/open_vins/blob/master/ov_msckf/launch/subscribe.launch) |
| `kv.i.f` | infinite_fast | 54.24 | [ROS Bag](https://urserver.kaist.ac.kr/publicdata/KAIST_VIO_Dataset/infinite/infinite_fast.bag) | Not published | [Trajectory](https://github.com/rpng/open_vins/tree/master/ov_data/kaist_vio) | [Config](https://github.com/rpng/open_vins/tree/master/config/kaist_vio) / [ROS1 launch](https://github.com/rpng/open_vins/blob/master/ov_msckf/launch/subscribe.launch) |
| `kv.i.h` | infinite_head | 37.45 | [ROS Bag](https://urserver.kaist.ac.kr/publicdata/KAIST_VIO_Dataset/infinite/infinite_head.bag) | Not published | [Trajectory](https://github.com/rpng/open_vins/tree/master/ov_data/kaist_vio) | [Config](https://github.com/rpng/open_vins/tree/master/config/kaist_vio) / [ROS1 launch](https://github.com/rpng/open_vins/blob/master/ov_msckf/launch/subscribe.launch) |
| `kv.r` | rotation | 7.82 | [ROS Bag](https://urserver.kaist.ac.kr/publicdata/KAIST_VIO_Dataset/rotation/rotation.bag) | Not published | [Trajectory](https://github.com/rpng/open_vins/tree/master/ov_data/kaist_vio) | [Config](https://github.com/rpng/open_vins/tree/master/config/kaist_vio) / [ROS1 launch](https://github.com/rpng/open_vins/blob/master/ov_msckf/launch/subscribe.launch) |
| `kv.r.f` | rotation_fast | 14.55 | [ROS Bag](https://urserver.kaist.ac.kr/publicdata/KAIST_VIO_Dataset/rotation/rotation_fast.bag) | Not published | [Trajectory](https://github.com/rpng/open_vins/tree/master/ov_data/kaist_vio) | [Config](https://github.com/rpng/open_vins/tree/master/config/kaist_vio) / [ROS1 launch](https://github.com/rpng/open_vins/blob/master/ov_msckf/launch/subscribe.launch) |
| `kv.s` | square | 41.94 | [ROS Bag](https://urserver.kaist.ac.kr/publicdata/KAIST_VIO_Dataset/square/square.bag) | Not published | [Trajectory](https://github.com/rpng/open_vins/tree/master/ov_data/kaist_vio) | [Config](https://github.com/rpng/open_vins/tree/master/config/kaist_vio) / [ROS1 launch](https://github.com/rpng/open_vins/blob/master/ov_msckf/launch/subscribe.launch) |
| `kv.s.f` | square_fast | 44.07 | [ROS Bag](https://urserver.kaist.ac.kr/publicdata/KAIST_VIO_Dataset/square/square_fast.bag) | Not published | [Trajectory](https://github.com/rpng/open_vins/tree/master/ov_data/kaist_vio) | [Config](https://github.com/rpng/open_vins/tree/master/config/kaist_vio) / [ROS1 launch](https://github.com/rpng/open_vins/blob/master/ov_msckf/launch/subscribe.launch) |
| `kv.s.h` | square_head | 50.00 | [ROS Bag](https://urserver.kaist.ac.kr/publicdata/KAIST_VIO_Dataset/square/square_head.bag) | Not published | [Trajectory](https://github.com/rpng/open_vins/tree/master/ov_data/kaist_vio) | [Config](https://github.com/rpng/open_vins/tree/master/config/kaist_vio) / [ROS1 launch](https://github.com/rpng/open_vins/blob/master/ov_msckf/launch/subscribe.launch) |

Метадані послідовностей: [`datasets/kaist-vio/manifest.yaml`](datasets/kaist-vio/manifest.yaml).

### iVINS

Наведена таблиця є локальним каталогом артефактів профілів репозиторію, а не
підтвердженням перевіреної сумісності під час виконання.

| Профіль | Набір конфігурацій | Звіти калібрування | Конфігурація обладнання | Конфігурації VINS |
|---|---|---|---|---|
| `dev_01` | [Configuration catalog](configurations/ivins/profiles/dev_01/README.md) | [Calibration catalog](calibration-reports/ivins/dev_01/README.md) | [Equipment template](configurations/ivins/profiles/dev_01/equipment-configuration.md) | [Implementation index](configurations/ivins/profiles/dev_01/vins-configurations.md) |
| `dev_02` | [Configuration catalog](configurations/ivins/profiles/dev_02/README.md) | [Calibration catalog](calibration-reports/ivins/dev_02/README.md) | [Equipment template](configurations/ivins/profiles/dev_02/equipment-configuration.md) | [Implementation index](configurations/ivins/profiles/dev_02/vins-configurations.md) |
| `dev_03` | [Configuration catalog](configurations/ivins/profiles/dev_03/README.md) | [Calibration catalog](calibration-reports/ivins/dev_03/README.md) | [Equipment template](configurations/ivins/profiles/dev_03/equipment-configuration.md) | [Implementation index](configurations/ivins/profiles/dev_03/vins-configurations.md) |
| `dev_04` | [Configuration catalog](configurations/ivins/profiles/dev_04/README.md) | [Calibration catalog](calibration-reports/ivins/dev_04/README.md) | [Equipment template](configurations/ivins/profiles/dev_04/equipment-configuration.md) | [Implementation index](configurations/ivins/profiles/dev_04/vins-configurations.md) |

| ID | Назва набору даних | Розмір | ROS Bag | ROS Bag2 | Еталонна траєкторія | Конфігурації |
|---|---|---:|---|---|---|---|
| Не призначено | `dev_01` | Ще не зареєстровано | Ще не зареєстровано | Ще не зареєстровано | Буде оголошено в [`manifest.yaml`](datasets/ivins/dev_01/manifest.yaml), коли стане доступним | [OpenVINS](configurations/ivins/OpenVINS/dev_01), [VINS-Mono](configurations/ivins/VINS-Mono/dev_01), [VINS-Fusion](configurations/ivins/VINS-Fusion/dev_01), [VINS-NEO](configurations/ivins/VINS-NEO/dev_01) |
| Не призначено | `dev_02`, `dev_03`, `prod`, `future-products` | Ще не зареєстровано | Ще не зареєстровано | Ще не зареєстровано | Оголошується у [маніфесті профілю](datasets/ivins) | [OpenVINS](configurations/ivins/OpenVINS), [VINS-Mono](configurations/ivins/VINS-Mono), [VINS-Fusion](configurations/ivins/VINS-Fusion), [VINS-NEO](configurations/ivins/VINS-NEO) |
| `iv.dev.4.ff.1` | `dev_4_flight_field_01` | Невідомо | Каталог: локальне імпортування, не публічне завантаження. Артефакт доступний на автентифікованому LAN-сервері за цим стандартним ID. [Спільний файл OneDrive](https://1drv.ms/u/c/43b02ab6ed7aabf6/IQDBuTo3UtHXSof4k6cDPAWiAaR3vkQkJit8j5QlpO7ZRP0?e=7Xa9pH) вказує лише походження; див. [інструкцію raw catalog](docs/raw-data-catalog.uk.md) | Каталог: не опубліковано. На автентифікованому LAN-сервері є локально отриманий конвертуванням артефакт | Не надано | [Каталог профілю dev_04](configurations/ivins/profiles/dev_04/README.uk.md) (канонічний профіль; застарілі псевдоніми оголошені в `config/profile-aliases.yaml`) |

### iCU

| ID | Назва набору даних | Розмір | ROS Bag | ROS Bag2 | Еталонна траєкторія | Конфігурація OpenVINS |
|---|---|---:|---|---|---|---|
| Не призначено | Заготовка — маніфест не зареєстровано | Ще не зареєстровано | Ще не зареєстровано | Ще не зареєстровано | Ще не зареєстровано | Ще не зареєстровано |

## Стандартні ідентифікатори наборів даних

Кожна зареєстрована послідовність зберігає початковий технічний `id` і також
отримує компактний `standard_id` у нижньому регістрі. Сегменти розділено крапками;
вони кодують належність до сімейства без зміни початкових назв або шляхів:

- `e`: EuRoC (`e.<room>.<sequence>.<e|m|d>` or `e.mh.<sequence>.<e|m|d>`);
- `t`: TUM-VI (`t.r.<sequence>`);
- `ra`: RPNG AR Table (`ra.t.<sequence>`);
- `ro`: RPNG OpenVINS (`ro.ar`, `ro.ah`, and `ro.n`);
- `u`: UZH-FPV (`u.i` and `u.i45`);
- `ku`: KAIST Urban (`ku.u.<sequence>`);
- `kv`: KAIST VIO motion and optional variant (`c`, `i`, `r`, `s`; `f`, `h`).

Стандартні ID незмінні й глобально унікальні. Після публікації ID не можна
перейменовувати або повторно використовувати для іншого запису. Профілі-заготовки
не отримують ID, доки запис не буде зареєстровано.

## Правила репозиторію

- Кожен маніфест набору даних відповідає
  [`docs/manifest-schema.md`](docs/manifest-schema.md).
- Кожна реалізація або профіль VINS має власний каталог YAML-конфігурацій.
  Не вважайте налаштування калібрування чи оцінювача взаємозамінними.
- Каталоги-заготовки містять `.gitkeep`, доки не буде додано перевірені конфігурації.
- YAML-файли OpenVINS `dev_01` є лише шаблонами. Перед використанням замініть усі
  обов’язкові заготовки виміряними калібруваннями та перевіреними налаштуваннями.
- Згенеровані артефакти Kalibr для профілю iVINS `dev_04` належать до
  [`configurations/ivins/kalibr/dev_04`](configurations/ivins/kalibr/dev_04);
  додавайте лише результати фактичного відстежуваного запуску Kalibr. Шлях Kalibr
  зберігає явно зарезервовану назву `dev_04`, а конфігурації реалізацій використовують
  `dev_04` відповідно до усталених назв `dev_01`, `dev_02` і `dev_03`.
- `locks/` фіксує відтворювані версії наборів даних і конфігурацій, а
  `test-suites/` групує повторювані сценарії оцінювання.

## Згенеровані артефакти та великі файли

Зберігайте записи наборів даних, ROS bags та інші необроблені сенсорні записи
поза цим репозиторієм і отримуйте їх за посиланнями з маніфестів. Невеликі
перевірювані звіти калібрування можна додавати разом із метаданими запуску.
Перед додаванням великого двійкового артефакту визначте й перевірте правило Git LFS
у `.gitattributes`; не додавайте великі файли до звичайної історії Git.

Запустіть `python scripts/validate_catalog.py` або `dsm-client validate`, щоб
перевірити YAML-маніфести й очікувану структуру каталогу. Валідатор потребує
PyYAML (`python -m pip install pyyaml`). Старий entrypoint
`validate_registry.py` залишається deprecated wrapper протягом Client 1.x.

Використовуйте [`scripts/raw_catalog.py`](scripts/raw_catalog.py) для ініціалізації,
отримання, визначення шляхів і перевірки зовнішніх даних ROS у сусідньому каталозі
`datasets/<family>/artifacts/` у межах цього репозиторію. Команди та інтеграцію із засобами тестування описано
в [інструкції локального raw catalog](docs/raw-data-catalog.md). Якщо існують
перевірені дзеркала, інструмент автоматично перевіряє обмежену їх кількість і
завантажує з найшвидшого придатного джерела; ручний вибір джерела не підтримується.
Сусідній raw-каталог призначений лише для зовнішніх артефактів із перевіреними
прямими URL каталогу; локально створені або додані вручну файли зберігаються окремо.
Підтримувані записи папок OneDrive використовують явний селектор файла та
Microsoft Graph під час виконання; посилання на папку не вважається посиланням на
bag-файл. Записи папок Google Drive дотримуються того самого правила і
розв’язуються через офіційний Drive API з локально наданими обліковими даними.

## Додавання набору даних або профілю

1. Додайте маніфест з авторитетними посиланнями на запис та еталонну траєкторію.
2. Додайте окремий каталог конфігурації для кожної підтримуваної реалізації VINS.
3. Замінюйте заготовки лише відстежуваними та перевіреними налаштуваннями.
4. Додайте або оновіть набір тестів і перевірте реєстр.
