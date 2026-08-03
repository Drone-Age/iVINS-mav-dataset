# Архітектура Client

[English version](architecture.md)

## Контекст системи

```mermaid
flowchart LR
  Maintainer["Maintainer наборів даних"] --> Client["DataSetsManager Client"]
  User["Користувач VINS evaluation"] --> Client
  Client --> Server["DataSetsManager Server /v1"]
  Client --> External["Перевірені зовнішні джерела datasets"]
  Client --> VINS["OpenVINS, VINS-Mono, VINS-Fusion, VINS-NEO"]
```

## Компоненти

```mermaid
flowchart TB
  CLI["CLI dsm-client"] --> Validate["Validator catalog і profiles"]
  CLI --> Sync["Детермінований catalog importer"]
  CLI --> Raw["Fetch, conversion і publish workflows"]
  CLI --> Prepare["Runtime profile і prepare-run"]
  Manifests["Маніфести datasets і configurations"] --> Validate
  Aliases["Маніфест profile aliases"] --> Validate
  Families["Маніфест family profiles"] --> Validate
  Sync --> Generated["Двомовний generated catalog"]
  Raw --> Artifacts["Ігнорована локальна hierarchy artifacts"]
  Prepare --> Artifacts
```

## Потік catalog і artifact data

```mermaid
sequenceDiagram
  participant Server
  participant Sync as dsm-client sync
  participant Git as Версіонований каталог
  participant Fetch as dsm-client fetch
  participant Local as Ігноровані local artifacts
  Sync->>Server: GET authenticated /v1/catalog або fixture
  Server-->>Sync: Стабільний published snapshot
  Sync->>Sync: Schema, ordering і safe URL validation
  Sync->>Git: Atomic EN/UK generated catalog
  Fetch->>Server: Resolve immutable artifact metadata
  Fetch->>Local: Stage, size/SHA-256 verification і local publish
```

## Схема розгортання

```mermaid
flowchart LR
  Repo["Публічний client repository"] --> Python["Python 3.12 environment"]
  Python --> CLI["Встановлений dsm-client"]
  CLI --> Checkout["Версіоновані manifests і configs"]
  CLI --> Local["datasets/*/artifacts, ігноровані Git"]
  CLI -->|"HTTPS /v1 з environment-only token"| Server["Runtime сервера"]
```

## Взаємодія репозиторіїв

```mermaid
flowchart LR
  Central["Політики й compatibility DataSetsManager"] --> Client
  Community["Contribution defaults .github"] --> Client
  Client -->|"configuration і publish/fetch contract"| Server
  Server -->|"єдиний published-state snapshot"| Client
  Dev["agent-software-development"] -->|"лише authorized draft PR"| Client
  Desk["agent-service-desk"] -->|"класифіковані user requests"| Client
```

Сервер є єдиним джерелом опублікованого стану. Репозиторій володіє CLI
workflows, source manifests datasets/configurations і детермінованим двомовним
generated catalog. Raw artifacts та API tokens залишаються поза Git.
