"""Экспорт активных организаций реестра аккредитаций в JSON без базы данных.

Читает уже скачанный XML (``backend/data/accreditation/raoo.xml``), при его
отсутствии распаковывает архив. Запуск из каталога ``backend``::

    .venv/bin/python Services/export_accreditations.py

Файл по умолчанию: ``<корень репозитория>/doc/Data/accreditations.json``.
Путь можно переопределить переменной ``ACCREDITATION_EXPORT_PATH``.
"""
import json
import logging
import os
import sys
from datetime import date
from pathlib import Path

# Поддержка запуска как файлом (python Services/export_accreditations.py), так и модулем.
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.accreditation_registry import (
    archive_path,
    extract,
    iter_organizations,
    xml_path,
)
from app.config import BASE_DIR

logger = logging.getLogger(__name__)
DEFAULT_PATH = BASE_DIR.parent / "doc" / "Data" / "accreditations.json"

def _newer(current: dict, candidate: dict) -> bool:
    """При дублях сертификатов оставляет запись с более поздней датой выдачи."""
    current_date = current.get("certificate_date") or date.min
    candidate_date = candidate.get("certificate_date") or date.min
    return candidate_date >= current_date

def export_xml(source: Path | str | None = None, target: Path | str | None = None) -> tuple[Path, int]:
    """Пишет активные организации из XML и возвращает (путь, количество)."""
    source = Path(source or xml_path())
    if not source.exists() and archive_path().exists():
        logger.info("XML не найден, распаковываю %s", archive_path())
        source = extract(archive_path(), source)
    if not source.exists():
        raise FileNotFoundError(
            f"Нет файла реестра: {source}. Сначала запустите "
            "`python -m app.maintenance accreditation` или скачайте архив."
        )
    target = Path(target or os.getenv("ACCREDITATION_EXPORT_PATH") or DEFAULT_PATH)
    best: dict[str, dict] = {}
    for row in iter_organizations(source):
        previous = best.get(row["id"])
        if previous is None or _newer(previous, row):
            best[row["id"]] = row
    rows = sorted(best.values(), key=lambda row: (row.get("title") or "", row.get("id") or ""))
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(target.suffix + ".tmp")
    try:
        temp.write_text(
            json.dumps(rows, ensure_ascii=False, indent=2, default=str),
            encoding="utf-8",
        )
        temp.replace(target)
    except Exception:
        temp.unlink(missing_ok=True)
        raise
    logger.info("Экспортировано %s активных организаций: %s", len(rows), target)
    return target, len(rows)

def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    target, count = export_xml()
    print(f"Экспортировано {count} активных организаций: {target}")

if __name__ == "__main__":
    main()
