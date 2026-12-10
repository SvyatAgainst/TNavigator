# Реестр аккредитаций Рособрнадзора: как это работает

- Дата: 2026-12-10
- Ветка: `feature/accreditation-registry`
- Область: `backend/`, каталог (`/api/catalog/*`), мониторинг сайтов
- Вне области: изменения frontend (интерфейс уже умеет показывать колледжи из общего каталога)

## 1. Коротко

Раз в сутки worker проверяет локальный архив реестра аккредитованных организаций. Если файла нет, он старше `ACCREDITATION_MAX_AGE_DAYS` (7 дней) или архив битый — скачивает свежий ZIP (~354 МБ) с `isga.obrnadzor.gov.ru`, распаковывает XML (~1 ГБ) и импортирует в БД только действующие организации СПО, у которых есть сайт. Импортированные колледжи сразу появляются в поиске каталога, а их сайты попадают в обычный обход мониторинга: парсер извлекает условия приёма и программы тем же детерминированным алгоритмом, что и для остальных организаций.

Нейросеть не используется: формат XML машиночитаемый, фильтрация и разбор детерминированные.

## 2. Схема потока

```text
isga.obrnadzor.gov.ru
        │ ZIP ~354 МБ (поток, лимит 600 МБ, таймаут 1 ч)
        ▼
backend/data/accreditation/raoo.zip
        │ распаковка потоком (лимит XML 1.5 ГБ, проверка <OpenData>, CRC)
        ▼
backend/data/accreditation/raoo.xml
        │ iterparse по <Certificate>, без загрузки в память
        ▼
фильтры:
  StatusName = «Действующее»
  ActualEducationOrganization существует
  есть EducationalProgram/EduLevelName = «Среднее профессиональное образование»
  WebSite приводится к http(s) через import_directory.public_url
  дубли по Id организации → побеждает самый свежий IssueDate
        ▼
БД: accreditation_organizations (actual=true/false)
        │
        ├─► /api/catalog/search?kind=college  → вкладка «Колледжи»
        ├─► /api/catalog/source/{id}          → карточка источника
        └─► source_directory(..., all_regions=True) → metro_monitor
                 │
                 ▼
        MetroSourceCheck.pages → /api/catalog/source/{id}/… (условия, программы)
```

Отсутствующие в новой выгрузке организации не удаляются, а помечаются `actual=false`, поэтому история и ссылки не ломаются.

## 3. Где лежит код

| Файл | Роль |
|---|---|
| `backend/app/accreditation_registry.py` | скачивание, проверка свежести, распаковка, парсинг XML, импорт, выдача строк каталога |
| `backend/app/models.py` | `AccreditationOrganization`, `AccreditationSync` |
| `backend/migrations/versions/0004_accreditation_registry.py` | таблицы и индекс `actual` |
| `backend/app/maintenance.py` | `sync_accreditation_directory`, `refresh_accreditation_directory`, CLI `accreditation` |
| `backend/app/directory.py` | `catalog_education_rows`, слияние с `/api/catalog/search`, `/coverage`, `/source` |
| `backend/app/metro_sources.py` | `source_directory(..., all_regions=True)` для записей реестра |
| `backend/app/metro_monitor.py` | обход сайтов реестра вместе с остальными источниками |
| `backend/tests/test_accreditation.py` | парсинг, свежесть, распаковка, импорт/деактивация |
| `backend/tests/test_engine.py` | сквозной тест: реестр → поиск → карточка источника |

## 4. Проверка файла и замена

`is_fresh()` возвращает `true`, только если одновременно:

1. существует `raoo.xml`;
2. существует `raoo.zip` и в нём читается имя `data-ГГГГММДД-structure-20160713.xml`;
3. дата выпуска не старше `ACCREDITATION_MAX_AGE_DAYS` (по умолчанию 7, минимум 1).

Если база пуста, а архив формально свежий (например, БД пересоздали), XML импортируется заново без повторного скачивания.

Замена атомарная: скачивание идёт в `raoo.zip.part`, распаковка — в `raoo.xml.tmp`, затем `replace`. Битый ZIP (не сошлась CRC) удаляется и скачивается один раз повторно. При любой ошибке остаётся предыдущий рабочий файл и данные в БД.

## 5. Куда попадают данные и где их видно

### База

`accreditation_organizations`:

- `id` — Id организации из реестра (fallback: ОГРН, Id сертификата);
- `title`, `short_title`, `region`, `address`, `website`, `email`, `phone`;
- `ogrn`, `inn`, `kpp`, `is_branch`, `head_org_id`;
- `programs` — JSON-список программ СПО: код, название, уровень, квалификация;
- `certificate_id`, `certificate_date`;
- `actual` — участвует ли организация в текущей выгрузке;
- `updated_at`.

`accreditation_sync` — одна строка: статус (`running`/`ready`/`unavailable`), дата выпуска, число записей, время попытки и успеха.

### API

Поиск:

```http
GET /api/catalog/search?kind=college&q=политех&region=Свердловская%20область&page=1
```

Ответ — обычный формат каталога: `items`, `total`, `regions`, `page_size`, `source`, `sync_state`. У новых записей:

- `id = "accreditation:<id>"`;
- `kind = "college"`;
- `title`/`institution` — полное название;
- `city`/`region` — регион;
- `website` — нормализованный сайт;
- `source_url` — ссылка на выгрузку Рособрнадзора;
- `year` — год сертификата;
- `registry = true`.

Карточка источника и распарсенные данные:

```http
GET /api/catalog/source/accreditation:<id>
```

Возвращает `url`, `regions`, `monitor`, `facts`, `programs`, `documents`, `pages`, `changes`, `references`, `issues`. Программы и условия появляются после того, как `metro_monitor` обойдёт сайт, — это тот же путь, что и у остальных колледжей.

Покрытие регионов:

```http
GET /api/catalog/coverage
```

### Интерфейс

Frontend менять не пришлось: страница `/catalog`, вкладка «Колледжи» (`frontend/src/components/NationalCatalog.tsx:9`) вызывает `/api/catalog/search?kind=college`. Новые организации приходят в том же списке с названием, регионом и сайтом; карточка условий (`frontend/src/components/AdmissionConditions.tsx`) открывает `/api/catalog/source/{id}`.

### Мониторинг сайтов

`refresh_metro()` и CLI-обход вызывают `source_directory(education_rows() + registry_catalog_rows(), all_regions=True)`. Раньше в обход попадали только Москва и Санкт-Петербург; теперь — все регионы, но только для записей реестра. Дальше работает существующий конвейер: очередь `MetroSourceCheck`, скачивание через `public_http`, детерминированный парсер HTML/PDF/XLSX, сохранение страниц и изменений.

## 6. Запуск и логи

Автоматически: `worker` при старте **сразу** запускает проверку реестра, затем повторяет раз в сутки (при ошибке — через 15 минут). Проверка выполняется даже при `MONITOR_INTERVAL_SECONDS=0`; остальные фоновые задачи в этом случае выключены.

Что пишется в лог (уровень INFO, в консоль `start.sh`):

```text
Catalog worker starting: intervals monitor=21600 s, metro=21600 s
Catalog worker started: 5 jobs, accreditation registry check runs now
Accreditation registry check started: release=20261210, age=0 d, max=7 d, force=False
Accreditation registry is up to date: release=20261210, age=0 d

# если архив устарел или отсутствует:
Accreditation registry archive is missing or stale: starting download
Accreditation registry download started: https://isga.obrnadzor.gov.ru/...
Accreditation registry download: HTTP 200, 353.8 MB
Accreditation registry download: 18.4 MB (5.2%), 0.12 MB/s, осталось ~2810 с
Accreditation archive downloaded: 353.8 MB
Accreditation registry extraction started: data-20261210-structure-20160713.xml (1028.1 MB)
Accreditation registry extraction: 64.0 of 1028.1 MB (6.2%)
Accreditation registry import started: .../raoo.xml (1028.1 MB)
Accreditation registry import: 5000 certificates parsed, 4312 organizations matched
Accreditation registry import finished: 3453 organizations (parsed 120000 certificates, deactivated 12)
Accreditation registry refresh: {'status': 'updated', 'release': '20261210', 'records': 3453}
Accreditation registry next check in 86400 s
```

Скачивание логируется не чаще раза в 5 секунд: проценты, скорость и ETA. API при старте пишет `API starting` / `API ready`.

Вручную:

```bash
cd backend
.venv/bin/python -m app.maintenance prepare        # миграция 0004
.venv/bin/python -m app.maintenance accreditation  # проверка/скачивание/импорт
```

Проверка в Python:

```python
from app import accreditation_registry as r
print(r.is_fresh())                 # файл есть и не устарел
print(r.refresh_accreditation())    # async: обновить и импортировать
print(r.import_file())              # импорт уже скачанного XML
```

## 7. Настройки и ограничения

| Параметр | Значение |
|---|---|
| `ACCREDITATION_MAX_AGE_DAYS` | срок жизни архива, по умолчанию 7 дней |
| `MAX_ARCHIVE` | 600 МБ |
| `MAX_XML` | 1.5 ГБ |
| таймаут скачивания | 3600 с, чтение — 300 с |
| загрузка в память | отсутствует: поток и `iterparse` |
| блокировка | `database_lock("accreditation", 207)`, ключ Postgres/SQLite |

Что важно знать:

- В выгрузке ~5 тыс. сертификатов, из них ~1.8 тыс. действующих; после фильтра СПО + сайт и дедупликации импортируется ~3.4 тыс. организаций, в каталог добавляется ~1.8 тыс. новых (остальные уже есть в справочнике «Если быть точным»).
- Импорт полного XML занимает ~3 минуты на SQLite — выполняется в отдельном потоке (`asyncio.to_thread`), web-процесс не блокируется.
- `KindName`/`TypeName` в реестре пустые, поэтому тип организации определяется только по `EduLevelName` программ.
- Сайты-порталы (`bus.gov.ru`) считаются валидными, но не используются для дедупликации: иначе разные колледжи склеились бы в один.
- Архив и XML лежат в `backend/data/accreditation/` и намеренно не коммитятся (`.gitignore`).
- Проверку можно запустить принудительно: `refresh_accreditation(force=True)` — перекачает архив, даже если он свежий.

## 8. Экспорт активных организаций в JSON

Работает **без базы данных**: читает уже скачанный XML реестра и пишет JSON.

```bash
cd backend
.venv/bin/python Services/export_accreditations.py
```

- источник: `backend/data/accreditation/raoo.xml`; если XML нет, но есть ZIP — распакует его;
- только сертификаты со статусом «Действующее» и программами СПО с сайтом;
- дубли организаций схлопываются по `Id`, остаётся сертификат с более поздней датой;
- результат: `doc/Data/accreditations.json` (корень репозитория), массив объектов, даты ISO 8601, сортировка по названию, атомарная запись;
- поля: `id`, `title`, `short_title`, `region`, `address`, `website`, `email`, `phone`, `ogrn`, `inn`, `kpp`, `is_branch`, `head_org_id`, `programs`, `certificate_id`, `certificate_date`;
- ~3.4 тыс. организаций, ~13 МБ, разбор XML ~2 минуты;
- в терминале — живая строка прогресса с ETA:

```text
Разбор XML [######--------] 23.4% | 241/1028 МБ | 00:28 | осталось ~01:32
```

При перенаправлении вывода (не TTY) прогресс пишется в лог каждые 10%.

Путь переопределяется переменной `ACCREDITATION_EXPORT_PATH`. Файл не коммитится (в `.gitignore`).

## 9. Проверка

```bash
cd backend
.venv/bin/python -m pytest -q          # 44 passed
.venv/bin/ruff check app tests
.venv/bin/bandit -q -r app -ll
```

Сквозной сценарий: `test_registry_org_reaches_catalog_and_source` — запись реестра находится поиском и отдаётся карточкой источника. Остальные тесты покрывают фильтры, дубли сертификатов, свежесть, битый архив и деактивацию пропавших организаций.

## 10. Известные ограничения

- Полный цикл скачивания внутри модуля проверен частично: сеть отдавала ~90–150 КБ/с, поэтому архив был скачан curl, а распаковка, импорт и API проверены на реальных данных. Повторное скачивание модулем запускается штатно при устаревании.
- Поиск по каталогу каждый запрос сливает справочник и реестр; на текущих объёмах это ~0.5 с. При росте данных понадобится кэш или материализованное представление.
- Обход ~3.4 тыс. новых сайтов увеличит нагрузку на мониторинг; интервалы и лимиты остаются прежними (`METRO_CHECK_INTERVAL_SECONDS`).
- Реестр отражает аккредитацию, а не приёмную кампанию: сроки и специальности всё равно берутся с сайта организации.
