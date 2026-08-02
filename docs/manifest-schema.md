# Dataset manifest schema

[Українська версія](manifest-schema.uk.md)

[Back to the repository catalog](../README.md) ·
[Raw-data catalog guide](raw-data-catalog.md)

Each `manifest.yaml` is a catalog record, not a recording container.

Required fields:

- `schema_version`: manifest format version; currently `1`.
- `dataset`: stable lowercase dataset identifier.
- `profile`: hardware profile or `null` for dataset-wide manifests.
- `status`: `placeholder`, `available`, or `deprecated`.
- `description`: concise human-readable scope.
- `recordings`: list of sequence records (an empty list is valid for placeholders).

Each recording may contain:

- `id`: stable sequence identifier.
- `standard_id`: required immutable human-readable catalog identifier. It uses
  lowercase alphanumeric dot-separated segments and must be globally unique.
- `download_url`: authoritative archive or landing-page URL.
- `ground_truth_url`: authoritative ground-truth URL, or `null`.
- `checksum`: object with `algorithm` and `value`, or `null` until published.
- `license_url`: link to the applicable license or terms.
- `notes`: limitations or capture details.

Optional top-level fields:

- `homepage`: authoritative dataset page.
- `source`: provenance mapping with a human-readable `title` and HTTPS `url`.
- `download_formats`: family-level defaults for `ros_bag` and `ros_bag2`.
  Each format contains a `status` (`verified`, `resolvable`, `local-import`, `catalog-only`,
  `not-published`, or `not-available`), canonical `url` or `null`, and optional
  `mirrors` list. Mirrors must be authoritative, verified, unique, and must not
  repeat the canonical URL. Missing `mirrors` is equivalent to an empty list.
  A `resolvable` source must include `resolver` with `kind:
  onedrive-folder`, `onedrive-file`, or `google-drive-folder`, plus the original
  HTTPS `share_url`. Folder resolvers require an explicit safe relative
  `selector`; file resolvers use the shared file name returned by the API.
  Share-page URLs are never treated as binary URLs.
  `local-import` identifies a ROS1 bag that may be copied from an explicitly
  supplied readable local path. It does not make any provenance URL fetchable.
  `catalog-only` may carry the same resolver metadata for resolution checks
  while remaining non-fetchable.
- `maintainer_notes`: curation notes that do not belong to one recording.

Optional recording fields include `openvins_config_url` for an authoritative
OpenVINS configuration, per-sequence `ros_bag` and `ros_bag2` overrides using
the same format mapping, and dataset-specific metadata such as `length_m`,
`length_km`, or `size_gb`. When an authoritative catalog publishes a numeric
measurement with an unreliable unit label, preserve it as `catalog_measurement`
with `catalog_measurement_unit: unspecified` instead of guessing a unit.

URLs must use HTTPS. Do not add guessed URLs, checksums, calibration values, or
credentials. Change `status` from `placeholder` only after links and metadata
have been reviewed.

## Standard identifier namespaces

- `e.<room>.<sequence>.<difficulty>`: EuRoC Vicon rooms, where difficulty is
  `e`, `m`, or `d`; Machine Hall uses `e.mh.<sequence>.<difficulty>`.
- `t.r.<sequence>`: TUM-VI room sequences.
- `ra.t.<sequence>`: RPNG AR Table.
- `ro.ar.<sequence>`, `ro.ah.<sequence>`, `ro.n.<sequence>`: RPNG OpenVINS
  ArUco room, ArUco hallway, and neighborhood sequences.
- `u.i.<sequence>` and `u.i45.<sequence>`: UZH-FPV indoor forward-facing and
  indoor 45-degree sequences.
- `ku.u.<sequence>`: KAIST Urban.
- `kv.<motion>[.<variant>]`: KAIST VIO, using `c`, `i`, `r`, or `s` for
  circle, infinite, rotation, or square and `f` or `h` for fast or head motion.
- `iv.<profile-kind>.<profile-number>.<scenario>.<sequence>`: iVINS recordings;
  `iv.dev.4.ff.1` identifies legacy profile `dev_04`, `flight_field`, sequence
  `01`. The `ff` token is reserved for `flight_field`.

Once assigned, a `standard_id` must not be renamed or reused. The source
dataset's technical `id` remains unchanged for compatibility.

