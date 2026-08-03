# Runtime profiles and prepared dataset runs

[Українська версія](runtime-runs.uk.md)

DataSetsManager Client owns the versioned hardware-profile, implementation
configuration and dataset-suite contract. VINS-NEO owns launch and runtime
behavior. The Dataset Server remains the source of immutable artifact version,
size and SHA-256.

## Prepare `iv.dev.4.ff.1`

```bash
export DSM_SERVER_URL=https://datasetsmanager.drone-age.org
export DSM_SERVER_TOKEN='value-from-an-approved-secret-store'
dsm-client prepare-run iv.dev.4.ff.1 \
  --implementation vins-neo \
  --suite smoke \
  --format rosbag2 > run-manifest.json
```

The profile comes from the server dataset manifest. An optional `--profile`
does not override it. The command fails on a missing profile/config, suite
mismatch, unsafe path, authentication error, checksum mismatch, invalid bag or
non-loopback HTTP credential transport.

Artifact paths are content-addressed. Cache reuse recalculates SHA-256 before
returning a run manifest. ROS1 conversion is pinned to `rosbags==0.11.3`; the
manifest records both source and converted digests. The test-only
`--allow-test-fixture` switch exists for the local Server contract test and must
never be passed by a VINS runner or release job.

For a tokenless Raspberry Pi run, prepare and verify the artifact plus manifest
on a trusted host through HTTPS, transfer the artifact, config and manifest as
one integrity-checked bundle, and run the VINS gate without exporting the DSM
token on the Pi. AMD64 evidence is development-only; release evidence requires
the native Debian 13 ARM64 rerun.
