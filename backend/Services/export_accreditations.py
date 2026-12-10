"""Экспорт активных организаций реестра аккредитаций в JSON без базы данных.

Читает уже скачанный XML (``backend/data/accreditation/raoo.xml``), при его
отсутствии распаковывает архив. Во время разбора показывает прогресс и ETA.
Запуск из каталога ``backend``::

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
from time import monotonic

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
BAR_WIDTH = 28

def _duration(seconds: float) -> str:
    seconds = max(0, int(seconds))
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes:02d}:{secs:02d}"

class _ProgressReader:
    """Считает прочитанные байты, чтобы показывать прогресс разбора XML."""

    def __init__(self, raw, total: int):
        self.raw = raw
        self.total = total
        self.position = 0
        self.started = monotonic()
        self.last = self.started
        self.next_log = 10
        self.tty = sys.stderr.isatty()

    def read(self, size: int = -1):
        chunk = self.raw.read(size)
        self.position += len(chunk)
        now = monotonic()
        if now - self.last < 0.25:
            return chunk
        self.last = now
        percent = self.position * 100 / self.total if self.total else 0
        elapsed = now - self.started
        speed = self.position / elapsed if elapsed else 0
        left = (self.total - self.position) / speed if speed and self.total else 0
        if self.tty:
            filled = min(BAR_WIDTH, int(percent * BAR_WIDTH / 100))
            bar = "#" * filled + "-" * (BAR_WIDTH - filled)
            line = (
                f"\rРазбор XML [{bar}] {percent:5.1f}% | "
                f"{self.position / 1_000_000:.0f}/{self.total / 1_000_000:.0f} МБ | "
                f"{_duration(elapsed)} | осталось ~{_duration(left)}"
            )
            sys.stderr.write(line)
            sys.stderr.flush()
        elif percent >= self.next_log:
            self.next_log = int(percent // 10) * 10 + 10
            logger.info(
                "Разбор XML: %.0f%% (%.0f/%.0f МБ), прошло %s, осталось ~%s",
                percent, self.position / 1_000_000, self.total / 1_000_000,
                _duration(elapsed), _duration(left),
            )
        return chunk

    def finish(self, parsed: int) -> None:
        elapsed = monotonic() - self.started
        message = f"Разбор XML завершён: {parsed} организаций за {_duration(elapsed)}"
        if self.tty:
            sys.stderr.write("\r" + " " * 140 + "\r")
        sys.stderr.write(message + "\n")
        sys.stderr.flush()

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
    with source.open("rb") as raw:
        reader = _ProgressReader(raw, source.stat().st_size)
        for row in iter_organizations(reader):
            previous = best.get(row["id"])
            if previous is None or _newer(previous, row):
                best[row["id"]] = row
        reader.finish(len(best))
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
