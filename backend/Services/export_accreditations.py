"""Экспорт активных организаций реестра аккредитаций в JSON.

Запуск из каталога ``backend``::

    .venv/bin/python -m Services.export_accreditations

Файл по умолчанию: ``<корень репозитория>/doc/Data/accreditations.json``.
Путь можно переопределить переменной ``ACCREDITATION_EXPORT_PATH``.
"""
import json
import logging
import os
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any

# Поддержка запуска как файлом (python Services/export_accreditations.py), так и модулем.
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy.orm import Session

from app.config import BASE_DIR
from app.database import SessionLocal
from app.models import AccreditationOrganization

logger = logging.getLogger(__name__)
DEFAULT_PATH = BASE_DIR.parent / "doc" / "Data" / "accreditations.json"

def _value(value: Any) -> Any:
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value

def export_json(db: Session, target: Path | str | None = None) -> tuple[Path, int]:
    """Пишет только активные организации и возвращает (путь, количество)."""
    target = Path(target or os.getenv("ACCREDITATION_EXPORT_PATH") or DEFAULT_PATH)
    rows = (
        db.query(AccreditationOrganization)
        .filter(AccreditationOrganization.actual.is_(True))
        .order_by(AccreditationOrganization.title)
        .all()
    )
    payload = [
        {column.name: _value(getattr(row, column.name)) for column in row.__table__.columns}
        for row in rows
    ]
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(target.suffix + ".tmp")
    try:
        temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(target)
    except Exception:
        temp.unlink(missing_ok=True)
        raise
    return target, len(payload)

def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    with SessionLocal() as db:
        target, count = export_json(db)
    print(f"Экспортировано {count} активных организаций: {target}")

if __name__ == "__main__":
    main()
