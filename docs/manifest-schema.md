# Dataset manifest schema

Each `manifest.yaml` is a registry record, not a recording container.

Required fields:

- `schema_version`: manifest format version; currently `1`.
- `dataset`: stable lowercase dataset identifier.
- `profile`: hardware profile or `null` for dataset-wide manifests.
- `status`: `placeholder`, `available`, or `deprecated`.
- `description`: concise human-readable scope.
- `recordings`: list of sequence records (an empty list is valid for placeholders).

Each recording may contain:

- `id`: stable sequence identifier.
- `download_url`: authoritative archive or landing-page URL.
- `ground_truth_url`: authoritative ground-truth URL, or `null`.
- `checksum`: object with `algorithm` and `value`, or `null` until published.
- `license_url`: link to the applicable license or terms.
- `notes`: limitations or capture details.

Optional top-level fields:

- `homepage`: authoritative dataset page.
- `maintainer_notes`: curation notes that do not belong to one recording.

URLs must use HTTPS. Do not add guessed URLs, checksums, calibration values, or
credentials. Change `status` from `placeholder` only after links and metadata
have been reviewed.

