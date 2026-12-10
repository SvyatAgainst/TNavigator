"""Файл реестра аккредитованных организаций Рособрнадзора и импорт колледжей СПО.

Реестр публикуется одним ZIP-архивом с XML-выгрузкой ``OpenData``. Архив большой
(сотни мегабайт), поэтому он скачивается потоком, атомарно заменяется и разбирается
через ``iterparse`` без загрузки всего XML в память. В каталог попадают только
действующие организации, у которых есть сайт и программа среднего профобразования.
"""
import asyncio
import logging
import os
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from time import monotonic
from zipfile import BadZipFile, ZipFile

from defusedxml import ElementTree as ET
from sqlalchemy.orm import load_only

from .config import BASE_DIR, LOCAL_DNS_PROXY_SUBNET
from .database import SessionLocal
from .import_directory import public_url
from .models import AccreditationOrganization, AccreditationSync, utc_now
from .public_http import PublicHTTP

logger = logging.getLogger(__name__)
URL = "https://isga.obrnadzor.gov.ru/api/spa/accredreestr/opendata/filezip"
HOSTS = {"isga.obrnadzor.gov.ru"}
DIRECTORY = BASE_DIR / "data" / "accreditation"
ARCHIVE = re.compile(r"^data-(\d{8})-structure-20160713\.(xml|sig)$")
MAX_ARCHIVE = 600_000_000
MAX_XML = 1_500_000_000
SPO = "Среднее профессиональное образование"
SYNC_ID = "accreditation"


def archive_path() -> Path:
    return DIRECTORY / "raoo.zip"


def xml_path() -> Path:
    return DIRECTORY / "raoo.xml"


def release_from_name(name: str) -> str:
    match = ARCHIVE.match(name)
    return match.group(1) if match and match.group(2) == "xml" else ""


def archive_release(path: Path | None = None) -> str:
    """Дата выпуска берётся из имени файла внутри ZIP — она же дата публикации."""
    path = path or archive_path()
    if not path.exists():
        return ""
    try:
        with ZipFile(path) as archive:
            for name in archive.namelist():
                release = release_from_name(name)
                if release:
                    return release
    except (BadZipFile, OSError):
        return ""
    return ""


def max_age() -> timedelta:
    try:
        days = max(1, int(os.getenv("ACCREDITATION_MAX_AGE_DAYS", "7")))
    except ValueError:
        days = 7
    return timedelta(days=days)


def archive_age_days() -> int | None:
    """Возраст выгрузки в днях; None, если дата выпуска неизвестна."""
    release = archive_release()
    if not release:
        return None
    try:
        parsed = release_date(release)
    except ValueError:
        return None
    return (datetime.now(UTC).date() - parsed).days if parsed else None

def release_date(release: str) -> date | None:
    try:
        return datetime.strptime(release, "%Y%m%d").date()
    except ValueError:
        return None


def is_fresh(path: Path | None = None, *, now: datetime | None = None) -> bool:
    path = path or xml_path()
    release = archive_release()
    issued = release_date(release)
    if not path.exists() or not archive_path().exists() or not issued:
        return False
    today = (now or datetime.now(UTC)).date()
    return today - issued <= max_age()


def registry_catalog_rows(db=None) -> list[dict]:
    """Строки каталога для уже импортированных организаций реестра."""
    owned = db is None
    session = db or SessionLocal()
    try:
        rows = session.query(AccreditationOrganization).options(
            load_only(
                AccreditationOrganization.id, AccreditationOrganization.title,
                AccreditationOrganization.region, AccreditationOrganization.website,
                AccreditationOrganization.certificate_date,
            ),
        ).filter(AccreditationOrganization.actual.is_(True)).all()
        return [{
            "id": f"accreditation:{row.id}",
            "kind": "college",
            "title": row.title,
            "institution": row.title,
            "city": row.region,
            "region": row.region,
            "website": row.website,
            "source_url": URL,
            "year": row.certificate_date.year if row.certificate_date else 0,
            "registry": True,
        } for row in rows]
    finally:
        if owned:
            session.close()


def _text(element, name: str) -> str:
    value = element.findtext(name) if element is not None else None
    return (value or "").strip()


def _region(value: str) -> str:
    value = " ".join(value.split())
    for prefix in ("г. ", "город "):
        if value.casefold().startswith(prefix):
            value = value[len(prefix):]
    return value.strip()


def _website(value: str) -> str | None:
    cleaned = re.sub(r"\\+", "/", value.strip())
    cleaned = re.sub(r"^(https?):/+", r"\1://", cleaned, flags=re.IGNORECASE)
    return public_url(cleaned)


def _programs(certificate) -> list[dict]:
    result = []
    for program in certificate.iter("EducationalProgram"):
        level = _text(program, "EduLevelName")
        if not level.startswith("Среднее профессиональное"):
            continue
        code = _text(program, "ProgrammCode")
        name = _text(program, "ProgrammName")
        if not name:
            continue
        result.append({
            "code": code, "name": name, "level": level,
            "qualification": _text(program, "Qualification"),
        })
    return result


def organization(certificate) -> dict | None:
    """Разбирает один ``Certificate``; возвращает None для неактуальных записей."""
    if _text(certificate, "StatusName") != "Действующее":
        return None
    org = certificate.find("ActualEducationOrganization")
    if org is None:
        return None
    programs = _programs(certificate)
    website = _website(_text(org, "WebSite"))
    if not programs or not website:
        return None
    title = _text(org, "FullName") or _text(certificate, "EduOrgFullName")
    if not title:
        return None
    issued = _text(certificate, "IssueDate")[:10]
    try:
        issued_date = date.fromisoformat(issued)
    except ValueError:
        issued_date = None
    org_id = _text(org, "Id") or _text(org, "OGRN") or _text(certificate, "Id")
    if not org_id:
        return None
    return {
        "id": org_id,
        "title": title,
        "short_title": _text(org, "ShortName"),
        "region": _region(_text(org, "RegionName") or _text(certificate, "RegionName")),
        "address": _text(org, "PostAddress"),
        "website": website,
        "email": _text(org, "Email") or None,
        "phone": _text(org, "Phone") or None,
        "ogrn": _text(org, "OGRN") or None,
        "inn": _text(org, "INN") or None,
        "kpp": _text(org, "KPP") or None,
        "is_branch": _text(org, "IsBranch").casefold() in ("true", "1", "да"),
        "head_org_id": _text(org, "HeadEduOrgId") or None,
        "programs": programs,
        "certificate_id": _text(certificate, "Id") or None,
        "certificate_date": issued_date,
    }


def iter_organizations(path: Path):
    """Потоково отдаёт организации из XML, очищая память на каждом Certificate."""
    for _event, element in ET.iterparse(path, events=("end",)):
        if element.tag != "Certificate":
            continue
        try:
            row = organization(element)
        except ET.ParseError:
            row = None
        if row:
            yield row
        element.clear()


def import_file(path: Path | None = None) -> int:
    """Импортирует XML в БД. Отсутствующие в новой выгрузке организации гасятся."""
    path = path or xml_path()
    seen: dict[str, date | None] = {}
    count = 0
    parsed = 0
    logger.info("Accreditation registry import started: %s (%.1f MB)", path, path.stat().st_size / 1_000_000)
    with SessionLocal() as db:
        existing = {row.id: row for row in db.query(AccreditationOrganization).all()}
        for row in iter_organizations(path):
            parsed += 1
            if parsed % 5_000 == 0:
                logger.info("Accreditation registry import: %s certificates parsed, %s organizations matched", parsed, len(seen))
            previous = seen.get(row["id"])
            if row["id"] in seen and (
                row["certificate_date"] is None
                or previous is not None and row["certificate_date"] <= previous
            ):
                continue
            seen[row["id"]] = row["certificate_date"]
            target = existing.get(row["id"])
            if target is None:
                target = AccreditationOrganization(id=row["id"])
                db.add(target)
                existing[row["id"]] = target
            for key, value in row.items():
                if key != "id":
                    setattr(target, key, value)
            target.actual = True
            target.updated_at = utc_now()
            if count % 500 == 0:
                db.commit()
        deactivated = 0
        for org_id, target in existing.items():
            if org_id not in seen:
                target.actual = False
                deactivated += 1
        db.commit()
    count = len(seen)
    logger.info(
        "Accreditation registry import finished: %s organizations (parsed %s certificates, deactivated %s)",
        count, parsed, deactivated,
    )
    return count


def extract(archive_file: Path | None = None, target: Path | None = None) -> Path:
    archive_file = archive_file or archive_path()
    target = target or xml_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(archive_file) as archive:
        names = [name for name in archive.namelist() if release_from_name(name)]
        if not names:
            raise ValueError("В архиве нет XML-выгрузки реестра")
        member = archive.getinfo(names[0])
        if member.file_size > MAX_XML:
            raise ValueError("XML-выгрузка реестра слишком большая")
        target.parent.mkdir(parents=True, exist_ok=True)
        logger.info(
            "Accreditation registry extraction started: %s (%.1f MB)",
            member.filename, member.file_size / 1_000_000,
        )
        temp = target.with_suffix(".tmp")
        try:
            with archive.open(member) as source, temp.open("wb") as sink:
                head = source.read(4096)
                if b"<OpenData" not in head:
                    raise ValueError("Неожиданное содержимое XML-выгрузки")
                sink.write(head)
                written = len(head)
                started = last_log = monotonic()
                while chunk := source.read(1 << 20):
                    sink.write(chunk)
                    written += len(chunk)
                    now = monotonic()
                    if now - last_log >= 5:
                        last_log = now
                        elapsed = now - started
                        speed = written / elapsed / 1_000_000 if elapsed else 0
                        left = (member.file_size - written) / (speed * 1_000_000) if speed else 0
                        logger.info(
                            "Accreditation registry extraction: %.1f of %.1f MB (%.1f%%), %.2f MB/s, осталось ~%.0f с",
                            written / 1_000_000, member.file_size / 1_000_000,
                            written * 100 / member.file_size if member.file_size else 0,
                            speed, max(left, 0),
                        )
            temp.replace(target)
        except Exception:
            temp.unlink(missing_ok=True)
            raise
    return target


async def download(target: Path | None = None) -> Path:
    target = target or archive_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.parent / f"{target.name}.part"
    size = 0
    started = last_log = monotonic()
    logger.info("Accreditation registry download started: %s", URL)
    async with PublicHTTP(proxy_subnet=LOCAL_DNS_PROXY_SUBNET, read_timeout=300) as client, client.stream(
        URL, HOSTS, https_only=True, timeout=3600,
    ) as response:
        response.raise_for_status()
        total = response.content_length or 0
        logger.info(
            "Accreditation registry download: HTTP %s, %s",
            response.status,
            f"{total / 1_000_000:.1f} MB" if total else "размер неизвестен",
        )
        with temp.open("wb") as sink:
            async for chunk in response.content.iter_chunked(1 << 20):
                size += len(chunk)
                if size > MAX_ARCHIVE:
                    raise ValueError("Архив реестра больше допустимого размера")
                sink.write(chunk)
                now = monotonic()
                if now - last_log >= 5:
                    last_log = now
                    elapsed = now - started
                    speed = size / elapsed / 1_000_000 if elapsed else 0
                    percent = f" ({size * 100 / total:.1f}%)" if total else ""
                    eta = f", осталось ~{max(total - size, 0) / (speed * 1_000_000):.0f} с" if total and speed else ""
                    logger.info(
                        "Accreditation registry download: %.1f MB%s, %.2f MB/s%s",
                        size / 1_000_000, percent, speed, eta,
                    )
    temp.replace(target)
    logger.info("Accreditation archive downloaded: %.1f MB", size / 1_000_000)
    return target


def _sync_row(db, status: str, release: str = "", records: int = 0):
    row = db.get(AccreditationSync, SYNC_ID) or AccreditationSync(id=SYNC_ID)
    row.status = status
    row.release = release or row.release
    row.records = records or row.records
    row.attempted_at = utc_now()
    db.add(row)
    db.commit()
    return row


async def refresh_accreditation(*, force: bool = False) -> dict:
    """Проверяет локальный XML, при необходимости скачивает и импортирует новый."""
    release = archive_release()
    age = archive_age_days()
    logger.info(
        "Accreditation registry check started: release=%s, age=%s d, max=%s d, force=%s",
        release or "нет", age if age is not None else "?", max_age().days, force,
    )
    if not force and is_fresh():
        with SessionLocal() as db:
            imported = db.query(AccreditationOrganization.id).first() is not None
        if imported:
            logger.info("Accreditation registry is up to date: release=%s, age=%s d", release, age)
            return {"status": "unchanged", "release": release}
        # Архив актуален, но база пуста (например, после пересоздания БД) — импортируем заново.
        logger.info("Accreditation archive is fresh, but the database is empty: importing %s", xml_path())
        records = await asyncio.to_thread(import_file, xml_path())
        with SessionLocal() as db:
            row = _sync_row(db, "ready", release, records)
            row.succeeded_at = utc_now()
            db.commit()
        return {"status": "updated", "release": release, "records": records}

    logger.info("Accreditation registry archive is missing or stale: starting download")
    with SessionLocal() as db:
        _sync_row(db, "running")
    try:
        xml = await _download_and_extract()
        release = archive_release()
        records = await asyncio.to_thread(import_file, xml)
        with SessionLocal() as db:
            row = _sync_row(db, "ready", release, records)
            row.succeeded_at = utc_now()
            db.commit()
        return {"status": "updated", "release": release, "records": records}
    except Exception as error:
        logger.exception("Accreditation registry refresh failed")
        with SessionLocal() as db:
            _sync_row(db, "unavailable")
        return {"status": "unavailable", "error": str(error)}


async def _download_and_extract() -> Path:
    """Скачивает архив и распаковывает XML; битый архив перекачивается один раз."""
    await download()
    try:
        return extract()
    except BadZipFile:
        logger.warning("Accreditation archive is corrupt, downloading again")
        archive_path().unlink(missing_ok=True)
        await download()
        return extract()


async def ensure_registry_file() -> dict:
    """Гарантирует актуальный XML без импорта: используется тестами и CLI."""
    if is_fresh():
        return {"status": "unchanged", "release": archive_release()}
    await _download_and_extract()
    return {"status": "updated", "release": archive_release()}
