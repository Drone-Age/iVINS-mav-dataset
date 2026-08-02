# Dataset Server catalog client

[Українська версія](raw-data-catalog.uk.md)

Dataset Server v1 is authoritative for public metadata, publication state,
immutable versions, sizes, and SHA-256 hashes. This repository commits a
deterministic published-only snapshot and never commits payloads or credentials.

## Import

```bash
export DSM_SERVER_URL=http://127.0.0.1:8080
python scripts/catalog_admin.py import-catalog
python scripts/catalog_admin.py import-catalog --check
```

The importer validates schema `1.0`, published state, checksums, stable ordering,
and safe download URLs before writes. It stages the complete result and manages
only `catalog.json`, `CATALOG.md`, `CATALOG.uk.md`, and `generated/`. Check mode
is read-only and exits `3` for stale content. Without a URL, it uses the
versioned repository fixture.

## Fetch

```bash
python scripts/raw_catalog.py fetch iv.dev.4.ff.1 --format rosbag
python scripts/raw_catalog.py fetch iv.dev.4.ff.1 --format rosbag2
```

Default paths are:

```text
datasets/<family>/artifacts/<stable-id>/rosbag/data.bag
datasets/<family>/artifacts/<stable-id>/rosbag2/data/
```

`datasets/**/artifacts/` and `.ivins-artifacts.json` are ignored. Downloads are
staged, checked against server size/SHA-256, and never overwrite existing data.
Rosbag2 resolves local/direct ROS2 first, then downloads and converts published
ROS1 only when `derivable_formats` permits it. Draft/private/local-import records
cannot enter the public snapshot. `--raw-root PATH` or `IVINS_RAW_ROOT` remains
an expert/test override for old catalog migration.

## Publish

```bash
export DSM_SERVER_TOKEN=server-issued-secret
python scripts/raw_catalog.py publish ID --format rosbag --version 1 \
  --path data.bag --metadata public-metadata.json
```

The client computes the checksum, creates an idempotent upload session, uploads
the payload, and requests atomic publication after verification. Rosbag2
directories are ZIP containers. Missing credentials fail before a request;
tokens are not written to output, generated files, or local state. Published
versions are immutable. Refresh the storefront afterward with `import-catalog`.
