# Архітектура клієнта

[English version](architecture.md)

```mermaid
flowchart LR
  Manifests["Маніфести datasets/config"] --> Validate["dsm-client validate"]
  Server["DataSetsManager/server /v1"] --> Sync["dsm-client sync"]
  Sync --> Generated["Згенерований каталог"]
  Raw["Зовнішні/локальні ROS artifacts"] --> CLI["dsm-client fetch/publish"]
  CLI --> Server
  Aliases["Маніфест aliases"] --> Validate
  Families["Маніфест family profiles"] --> Validate
```

Сервер є єдиним джерелом опублікованого стану. Репозиторій клієнта містить CLI,
вихідні dataset/configuration manifests і детермінований generated catalog.
Raw artifacts до Git не входять.
