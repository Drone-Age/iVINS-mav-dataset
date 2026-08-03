# Client architecture

[Українська версія](architecture.uk.md)

## System context

```mermaid
flowchart LR
  Maintainer["Dataset maintainer"] --> Client["DataSetsManager Client"]
  User["VINS evaluator"] --> Client
  Client --> Server["DataSetsManager Server /v1"]
  Client --> External["Verified external dataset sources"]
  Client --> VINS["OpenVINS, VINS-Mono, VINS-Fusion, VINS-NEO"]
```

## Components

```mermaid
flowchart TB
  CLI["dsm-client CLI"] --> Validate["Catalog and profile validator"]
  CLI --> Sync["Deterministic catalog importer"]
  CLI --> Raw["Fetch, conversion and publish workflows"]
  CLI --> Prepare["Runtime profile and prepare-run"]
  Manifests["Dataset and configuration manifests"] --> Validate
  Aliases["Profile alias manifest"] --> Validate
  Families["Family profile manifest"] --> Validate
  Sync --> Generated["Bilingual generated catalog"]
  Raw --> Artifacts["Ignored local artifact hierarchy"]
  Prepare --> Artifacts
```

## Catalog and artifact data flow

```mermaid
sequenceDiagram
  participant Server
  participant Sync as dsm-client sync
  participant Git as Versioned catalog
  participant Fetch as dsm-client fetch
  participant Local as Ignored local artifacts
  Sync->>Server: GET authenticated /v1/catalog or fixture
  Server-->>Sync: Stable published snapshot
  Sync->>Sync: Validate schema, ordering and safe URLs
  Sync->>Git: Atomic EN/UK generated catalog
  Fetch->>Server: Resolve immutable artifact metadata
  Fetch->>Local: Stage, size/SHA-256 verify and publish locally
```

## Deployment view

```mermaid
flowchart LR
  Repo["Public client repository"] --> Python["Python 3.12 environment"]
  Python --> CLI["Installed dsm-client"]
  CLI --> Checkout["Versioned manifests and configs"]
  CLI --> Local["datasets/*/artifacts ignored by Git"]
  CLI -->|"HTTPS /v1 with environment-only token"| Server["Server runtime"]
```

## Repository interactions

```mermaid
flowchart LR
  Central["DataSetsManager policies and compatibility"] --> Client
  Community[".github contribution defaults"] --> Client
  Client -->|"configuration and publish/fetch contract"| Server
  Server -->|"sole published-state snapshot"| Client
  Dev["agent-software-development"] -->|"authorized draft PR only"| Client
  Desk["agent-service-desk"] -->|"classified user requests"| Client
```

The server is the sole source of published state. This repository owns CLI
workflows, dataset/configuration source manifests, and a deterministic
bilingual generated catalog. Raw artifacts and API tokens remain outside Git.
