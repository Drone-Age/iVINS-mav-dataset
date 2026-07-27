# Local raw-data catalog

[Back to the repository catalog](../README.md) ·
[Manifest schema](manifest-schema.md) ·
[iVINS configuration profiles](../configurations/ivins/profiles/)

Externally downloaded dataset recordings stay outside Git. The raw catalog is
reserved exclusively for artifacts fetched from verified direct external URLs
in the registry. Locally produced or manually added files do not belong in this
catalog. The raw catalog defaults to the repository
sibling `../iVINS-mav-dataset-raw`; override it with `--raw-root PATH` or the
`IVINS_RAW_ROOT` environment variable.

The user request mentioned `.dag`; this tool interprets that as ROS `.bag`
because the registry and surrounding request refer to ROS Bag data. ROS Bag2
artifacts use `.db3`.

## Commands

```text
python scripts/raw_catalog.py init
python scripts/raw_catalog.py fetch e.1.1.e --format rosbag
python scripts/raw_catalog.py fetch ID --format rosbag2
python scripts/raw_catalog.py import-local ID --format rosbag --path PATH_TO_FILE.bag
python scripts/raw_catalog.py resolve e.1.1.e --format rosbag
python scripts/raw_catalog.py sources e.1.1.e --format rosbag
python scripts/raw_catalog.py resolve-source ID --format rosbag
python scripts/raw_catalog.py list
```

`fetch` accepts only registry links whose status is `verified`. Catalog-only,
not-published, and unavailable entries return a clear error and source page.
Downloads stream to a temporary file and are published atomically; an existing
artifact is never overwritten. HTML landing pages are rejected.

There is one explicit format fallback: a `rosbag2` request can be derived from
the same recording's ROS1 `rosbag`. The catalog uses an existing local ROS1
artifact; if it is absent, it may first fetch it only when its registry status
already permits direct fetch. `local-import`, catalog-only, provenance-only,
not-published, and unavailable sources are never fetched by the fallback.
Make those sources local through their documented workflow first.

ROS1-to-ROS2 conversion uses the pure-Python, non-ROS-runtime converter
`rosbags==0.11.3`:

```text
python -m pip install rosbags==0.11.3
```

The converter writes a complete sqlite3 rosbag2 directory in a temporary
sibling directory. The catalog requires both `metadata.yaml` and at least one
`.db3` file, computes a deterministic directory hash, and atomically renames
the result into place only after successful validation. It never changes or
removes the source and refuses to overwrite an output. If the dependency is
absent, the request fails with the exact installation command instead of
pretending a conversion exists.

Each verified format has one canonical registry URL and may have verified
`mirrors`. Missing mirrors means an empty list. Source selection is always
automatic; there is no user preference or manual override. `sources` shows the
registered candidates and recent, non-authoritative probe state.

For one to four candidates, `fetch` concurrently probes every source using a
64 KiB HTTP range request with a five-second timeout, then downloads from the
fastest viable response. HTML and invalid or empty responses are rejected. For
more than four candidates, a disposable 24-hour performance cache prioritizes
recent successful sources. A cold start probes the canonical URL and first
mirrors in batches of at most four. Further batches are probed only when the
current batch cannot complete a download. A runtime download failure triggers
failover within the batch and then to the next batch.

The cache is stored only in `performance-cache.json` under the raw root. It may
be deleted at any time and never changes authoritative registry metadata.

Only `verified` canonical URLs and mirrors are downloadable. Catalog-only,
not-published, not-available, and provenance-only records return an explicit
non-downloadable error before any network request. Keep locally captured,
generated, or hand-added artifacts outside this raw root until a separate local
artifact area and policy are defined.

`import-local` is a separate copy-only path for records explicitly marked
`local-import`. It accepts any existing readable local path, but only a regular
`.bag` file with `--format rosbag`. The tool checks free space, streams to a
temporary file, computes SHA-256, publishes atomically, refuses overwrite, and
records the original path and `import_mode: copied` in `index.json`. It never
moves or deletes the source. A local import does not make provenance URLs
externally fetchable.

## OneDrive folder shares

A OneDrive folder is resolver metadata, not a binary download URL. Its manifest
entry uses `resolver.kind: onedrive-folder`, preserves the original
`share_url`, and requires an explicit relative `selector` such as
`ROS1/data.bag`. Resolution uses the supported
[Microsoft Graph shares API](https://learn.microsoft.com/en-us/graph/api/shares-get?view=graph-rest-1.0)
and Microsoft’s documented unpadded base64url `u!` sharing-token encoding.
Set a delegated or application bearer token with the required Files permission
in `IVINS_ONEDRIVE_TOKEN`; the tool never stores the token.

`resolve-source` lists and validates the selected file without downloading it
or writing raw-catalog state. Microsoft Graph requires authentication for this
API, including public sharing links. A source remains `catalog-only` until its
selector and metadata are verified. After review, maintainers may change it to
`resolvable`; `fetch` then resolves the short-lived download URL at runtime,
probes it, validates the filename and byte size, and downloads atomically.
`index.json` records the original share, selector, source kind, and a redacted
resolved host rather than the preauthenticated URL. Microsoft documents these
[preauthenticated download URLs](https://learn.microsoft.com/en-us/graph/api/resources/driveitem?view=graph-rest-1.0)
as short-lived and unsuitable for caching.

A OneDrive file share uses `kind: onedrive-file` and `share_url`, without a
selector. The Graph API must identify the shared item as a file, return a
positive size and `.bag` filename, and provide a short-lived download URL.
Browser/share-page redirects and `download=1` hints are not accepted as proof
that a URL is a binary download.

## Google Drive folder shares

A Google Drive resolver uses `kind: google-drive-folder`, the original
`share_url`, and one mandatory exact relative `selector`. Standard
`drive.google.com/drive/folders/FOLDER_ID` and `open?id=FOLDER_ID` URLs are
supported. The resolver uses the official
[Google Drive files API](https://developers.google.com/drive/api/reference/rest/v3/files/list)
to traverse each selector segment by exact name and the
[`files.get` media endpoint](https://developers.google.com/drive/api/reference/rest/v3/files/get)
for runtime download.

For public metadata listing, set `IVINS_GOOGLE_DRIVE_API_KEY` locally. For
private or access-controlled files, set an OAuth bearer token with read access
in `IVINS_GOOGLE_DRIVE_TOKEN`. If both are set, OAuth is used for authorization
and the API key may still identify the calling project. Never put either value
in a manifest, command example, raw index, issue, log, or chat message.

The resolver rejects absent credentials, missing or duplicate path segments,
folders selected as files, non-`.bag` targets, and missing/non-positive sizes.
Google Drive confirmation, quota, login, and virus-scan interstitials are HTML;
the existing probe and downloader reject HTML content types and HTML bodies
instead of publishing them as artifacts. Auth headers and API keys are omitted
from index metadata, and resolved URLs are stored only in redacted form.

`resolve` emits one JSON object and exits `0` when the artifact exists or `3`
when it is missing. Test runners can parse `path` directly. `list` (alias
`status`) emits JSON for every registered ID and format.

## Layout and provenance

```text
iVINS-mav-dataset-raw/
  README.md
  index.json
  performance-cache.json
  datasets/
    euroc/
      e.1.1.e/
        rosbag/
          data.bag
```

ROS Bag2 conversion uses `rosbag2/data/metadata.yaml` and
`rosbag2/data/data.db3` (or multiple `.db3` files). `index.json` records dataset
family, original technical ID, standard ID, relative path, timestamps, byte
size, and SHA-256. Converted artifacts additionally record the source standard
ID, format, catalog-relative path and hash; source and target registry statuses;
converter name, version, safe command template; conversion time; and a
deterministic directory hash. Versioned manifests never contain local paths.

Other programs should call `resolve` rather than reconstructing paths. This
keeps integrations independent of raw-root overrides.

Run the offline test with:

```text
python -m unittest discover -s tests -p "test_*.py" -v
```
