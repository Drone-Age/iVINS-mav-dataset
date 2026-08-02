# Схема маніфесту Dataset

[English version](manifest-schema.md)

[До каталогу репозиторію](../README.uk.md) ·
[Посібник raw-data catalog](raw-data-catalog.uk.md)

Кожний `manifest.yaml` є записом каталогу, а не контейнером запису.

Обов'язкові поля:

- `schema_version`: версія формату маніфесту; зараз `1`.
- `dataset`: стабільний ідентифікатор Dataset у нижньому регістрі.
- `profile`: профіль обладнання або `null` для маніфестів усього Dataset.
- `status`: `placeholder`, `available` або `deprecated`.
- `description`: стислий зрозумілий опис області.
- `recordings`: список послідовностей; порожній список дозволений для placeholder.

Кожний recording може містити:

- `id`: стабільний ідентифікатор послідовності.
- `standard_id`: обов'язковий незмінний зрозумілий ідентифікатор каталогу;
  складається з глобально унікальних алфавітно-цифрових сегментів у нижньому
  регістрі, розділених крапками.
- `download_url`: авторитетний URL архіву або landing page.
- `ground_truth_url`: авторитетний URL ground truth або `null`.
- `checksum`: object із `algorithm` і `value` або `null` до публікації.
- `license_url`: посилання на відповідну ліцензію чи умови.
- `notes`: обмеження або подробиці запису.

Необов'язкові поля верхнього рівня:

- `homepage`: авторитетна сторінка Dataset.
- `source`: provenance mapping із читабельними `title` і HTTPS `url`.
- `download_formats`: defaults сімейства для `ros_bag` і `ros_bag2`. Кожний
  формат містить `status` (`verified`, `resolvable`, `local-import`,
  `catalog-only`, `not-published` або `not-available`), канонічний `url` чи
  `null` і необов'язковий список `mirrors`. Дзеркала мають бути авторитетними,
  перевіреними, унікальними й не дублювати канонічний URL; відсутність
  `mirrors` еквівалентна порожньому списку. Джерело `resolvable` має містити
  `resolver` із `kind: onedrive-folder`, `onedrive-file` або
  `google-drive-folder` та початковим HTTPS `share_url`. Folder resolvers
  потребують явного безпечного відносного `selector`; file resolvers
  використовують ім'я shared file з API. Share-page URLs не вважаються binary
  URLs. `local-import` позначає ROS1 bag, який можна скопіювати з явно заданого
  читабельного локального шляху, але не робить provenance URL завантажуваним.
  `catalog-only` може мати ті самі resolver metadata для перевірки, але
  залишається недоступним для fetch.
- `maintainer_notes`: примітки curation, що не належать окремому recording.

Необов'язкові поля recording включають `openvins_config_url`, per-sequence
overrides `ros_bag`/`ros_bag2` за тим самим форматом і специфічні metadata,
наприклад `length_m`, `length_km` або `size_gb`. Якщо авторитетний каталог
публікує число з ненадійною одиницею, зберігайте його як `catalog_measurement`
із `catalog_measurement_unit: unspecified`, не вгадуючи одиницю.

URL мають використовувати HTTPS. Не додавайте вигадані URL, checksums,
калібрування або credentials. Змінюйте `status` із `placeholder` лише після
перевірки посилань і metadata.

## Простори стандартних ідентифікаторів

- `e.<room>.<sequence>.<difficulty>`: EuRoC Vicon rooms, де difficulty — `e`,
  `m` або `d`; Machine Hall використовує `e.mh.<sequence>.<difficulty>`.
- `t.r.<sequence>`: TUM-VI room sequences.
- `ra.t.<sequence>`: RPNG AR Table.
- `ro.ar.<sequence>`, `ro.ah.<sequence>`, `ro.n.<sequence>`: RPNG OpenVINS
  ArUco room, ArUco hallway і neighborhood.
- `u.i.<sequence>` та `u.i45.<sequence>`: UZH-FPV indoor forward-facing й
  indoor 45-degree.
- `ku.u.<sequence>`: KAIST Urban.
- `kv.<motion>[.<variant>]`: KAIST VIO, де `c`, `i`, `r`, `s` — circle,
  infinite, rotation, square, а `f`, `h` — fast або head motion.
- `iv.<profile-kind>.<profile-number>.<scenario>.<sequence>`: записи iVINS;
  `iv.dev.4.ff.1` позначає legacy profile `dev_04`, `flight_field`, sequence
  `01`. Token `ff` зарезервовано для `flight_field`.

Після призначення `standard_id` не можна перейменовувати або повторно
використовувати. Технічний `id` джерела залишається незмінним для сумісності.
