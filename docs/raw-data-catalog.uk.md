# Клієнт каталогу DataSetsManager Server

[English version](raw-data-catalog.md)

DataSetsManager Server v1 є авторитетним джерелом публічних metadata, стану
публікації, незмінних версій, розмірів і SHA-256. Репозиторій зберігає
детермінований snapshot лише опублікованих записів і ніколи не додає payloads
або credentials.

## Імпорт

```bash
export DSM_SERVER_URL=http://127.0.0.1:8080
python scripts/catalog_admin.py import-catalog
python scripts/catalog_admin.py import-catalog --check
```

До запису importer перевіряє schema `1.0`, published state, checksums, стабільне
сортування та безпечні download URLs. Він створює повний результат у staging і
керує лише `catalog.json`, `CATALOG.md`, `CATALOG.uk.md` та `generated/`.
Check mode не змінює дані й повертає `3` для застарілого вмісту. Без URL
використовується fixture сервера з репозиторію.

## Fetch

```bash
python scripts/raw_catalog.py fetch iv.dev.4.ff.1 --format rosbag
python scripts/raw_catalog.py fetch iv.dev.4.ff.1 --format rosbag2
```

Шляхи за замовчуванням:

```text
datasets/<family>/artifacts/<stable-id>/rosbag/data.bag
datasets/<family>/artifacts/<stable-id>/rosbag2/data/
```

`datasets/**/artifacts/` і `.ivins-artifacts.json` ігноруються Git. Завантаження
відбуваються через staging, звіряються з розміром/SHA-256 сервера й ніколи не
перезаписують наявні дані. Для rosbag2 спочатку використовується локальний або
прямий ROS2, потім — завантаження та конвертація опублікованого ROS1 лише коли
це дозволяє `derivable_formats`. Draft/private/local-import записи не можуть
потрапити до публічного snapshot. `--raw-root PATH` або `IVINS_RAW_ROOT`
залишається експертним compatibility override для старої міграції каталогу.

## Publish

```bash
export DSM_SERVER_TOKEN=server-issued-secret
python scripts/raw_catalog.py publish ID --format rosbag --version 1 \
  --path data.bag --metadata public-metadata.json
```

Клієнт обчислює checksum, створює ідемпотентну upload session, передає payload і
запитує атомарну публікацію після перевірки. Каталоги rosbag2 передаються як ZIP.
Відсутні credentials блокують запит; tokens не записуються до output,
generated files або local state. Опубліковані версії незмінні. Після публікації
оновіть storefront командою `import-catalog`.
