# iVINS MAV Dataset Registry

This repository is a registry for evaluating multiple visual-inertial navigation
systems (VINS) against public and iVINS MAV recordings. Dataset recordings are
**not stored in this repository**. Manifests point to the authoritative download
locations, ground truth, and implementation-specific YAML configurations.

## Supported Datasets

| Dataset | Profile/Sequence | Download | Ground Truth | OpenVINS Config | VINS-Mono Config | VINS-Fusion Config | VINS-NEO Config |
|---|---|---|---|---|---|---|---|
| [EuRoC MAV](https://projects.asl.ethz.ch/datasets/doku.php?id=kmavvisualinertialdatasets) | See [`datasets/euroc/manifest.yaml`](datasets/euroc/manifest.yaml) | Dataset page | Included with dataset | [`configurations/euroc/OpenVINS`](configurations/euroc/OpenVINS) | [`configurations/euroc/VINS-Mono`](configurations/euroc/VINS-Mono) | [`configurations/euroc/VINS-Fusion`](configurations/euroc/VINS-Fusion) | [`configurations/euroc/VINS-NEO`](configurations/euroc/VINS-NEO) |
| [TUM-VI](https://cvg.cit.tum.de/data/datasets/visual-inertial-dataset) | See [`datasets/tum-vi/manifest.yaml`](datasets/tum-vi/manifest.yaml) | Dataset page | Included where published | [`configurations/tum-vi/OpenVINS`](configurations/tum-vi/OpenVINS) | [`configurations/tum-vi/VINS-Mono`](configurations/tum-vi/VINS-Mono) | [`configurations/tum-vi/VINS-Fusion`](configurations/tum-vi/VINS-Fusion) | [`configurations/tum-vi/VINS-NEO`](configurations/tum-vi/VINS-NEO) |
| iVINS | `dev_0` | See [`manifest.yaml`](datasets/ivins/dev_0/manifest.yaml) | Declared in manifest when available | [`dev_0`](configurations/ivins/OpenVINS/dev_0) | [`dev_0`](configurations/ivins/VINS-Mono/dev_0) | [`dev_0`](configurations/ivins/VINS-Fusion/dev_0) | [`dev_0`](configurations/ivins/VINS-NEO/dev_0) |
| iVINS | `dev_2`, `dev_3`, `prod`, `future-products` | See [iVINS manifests](datasets/ivins) | Declared per profile | [OpenVINS](configurations/ivins/OpenVINS) | [VINS-Mono](configurations/ivins/VINS-Mono) | [VINS-Fusion](configurations/ivins/VINS-Fusion) | [VINS-NEO](configurations/ivins/VINS-NEO) |

## Repository conventions

- Every dataset manifest follows [`docs/manifest-schema.md`](docs/manifest-schema.md).
- Every VINS implementation/profile has its own directory of YAML configuration
  files. Do not assume calibration or estimator settings are interchangeable.
- Placeholder directories contain `.gitkeep` until reviewed configuration files
  are contributed.
- The OpenVINS `dev_0` YAML files are templates only. Replace every required
  placeholder with measured calibration and reviewed estimator settings before use.
- Generated Kalibr artifacts for the iVINS `dev4` profile belong in
  [`configurations/ivins/kalibr/dev4`](configurations/ivins/kalibr/dev4); only
  commit outputs from an actual, traceable Kalibr run. The Kalibr path keeps the
  explicitly reserved name `dev4`; implementation configurations use `dev_4` to
  follow the established `dev_0`, `dev_2`, and `dev_3` convention.
- `locks/` records reproducible dataset/configuration revisions; `test-suites/`
  groups repeatable evaluation scenarios.

## Generated artifacts and large files

Keep dataset recordings, ROS bags, and other raw sensor captures outside this
repository and retrieve them through manifest links. Small, reviewable generated
calibration reports may be committed with their run metadata. Before adding any
large binary artifact, define and review a Git LFS tracking rule in
`.gitattributes`; do not commit large binaries first and migrate them later.

Run `python scripts/validate_registry.py` to check manifest YAML and expected
registry structure. The validator requires PyYAML (`python -m pip install pyyaml`).

## Adding a dataset or profile

1. Add a manifest containing authoritative recording and ground-truth links.
2. Add one configuration directory per supported VINS implementation.
3. Replace placeholders only with traceable, reviewed settings.
4. Add or update a test suite and validate the registry.
