# Client architecture

[Українська версія](architecture.uk.md)

```mermaid
flowchart LR
  Manifests["Dataset/config manifests"] --> Validate["dsm-client validate"]
  Server["DataSetsManager/server /v1"] --> Sync["dsm-client sync"]
  Sync --> Generated["Generated catalog"]
  Raw["External/local ROS artifacts"] --> CLI["dsm-client fetch/publish"]
  CLI --> Server
  Aliases["Profile alias manifest"] --> Validate
  Families["Family profile manifest"] --> Validate
```

The server is the sole source of published state. This repository owns CLI
workflows, dataset/configuration source manifests and a deterministic generated
catalog. Raw artifacts remain outside Git.
