# Runtime-профілі та підготовлені dataset runs

[English version](runtime-runs.md)

DataSetsManager Client володіє версіонованим контрактом hardware-профілю,
конфігурації реалізації та dataset suite. VINS-NEO володіє launch/runtime
поведінкою. Dataset Server залишається джерелом immutable version, size і
SHA-256 артефакту.

## Підготовка `iv.dev.4.ff.1`

```bash
export DSM_SERVER_URL=https://datasetsmanager.drone-age.org
export DSM_SERVER_TOKEN='значення-з-погодженого-сховища-секретів'
dsm-client prepare-run iv.dev.4.ff.1 \
  --implementation vins-neo \
  --suite smoke \
  --format rosbag2 > run-manifest.json
```

Профіль береться з server dataset manifest. Необов'язковий `--profile` не
перевизначає його. Команда повертає FAIL за відсутнього профілю/config, suite
mismatch, небезпечного шляху, помилки автентифікації, checksum mismatch,
невалідного bag або спроби передати credential через не-loopback HTTP.

Шляхи артефактів content-addressed. Перед повторним використанням кешу SHA-256
обчислюється заново. Конвертація ROS1 зафіксована на `rosbags==0.11.3`; manifest
містить окремі source і converted digests. Test-only параметр
`--allow-test-fixture` існує лише для локального Server contract test і не може
використовуватись VINS runner або release job.

Для Raspberry Pi без токена підготуйте й перевірте artifact та manifest на
довіреному host через HTTPS, передайте artifact, config і manifest одним
пакетом із integrity check та запустіть VINS gate без `DSM_SERVER_TOKEN` на Pi.
AMD64 evidence є development-only; release evidence потребує повторного
нативного запуску на Debian 13 ARM64.
