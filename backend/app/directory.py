"""Public directory and synchronization of live internship listings."""
import asyncio
import json
import logging
import re
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import aiohttp
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, load_only

from .admission_parser import PROGRAM, matches_education_level, program_code
from .database import get_db
from .import_directory import SOURCES, public_url, read_snapshot
from .education_sync import snapshot_path
from .models import DirectoryEntry, DirectorySync, MetroSourceCheck, MetroSourceIssue, Program, ProgramSourceCheck
from .metro_sources import METROS, OFFICIAL_SITE_BY_ID, REGION_CODES, host_key, source_directory
from .accreditation_registry import registry_catalog_rows

from .config import TRUDVSEM_PROXY_URL
from .public_http import PublicHTTP, SourceUnavailable, source_host

router = APIRouter(prefix="/api/catalog")
logger = logging.getLogger(__name__)
INTERNSHIPS = "https://opendata.trudvsem.ru/api/v1/vacancies"
WORK_PORTAL = "https://trudvsem.ru"
WORK_HOST = "opendata.trudvsem.ru"
WORK_LINK_HOSTS = {"trudvsem.ru", "www.trudvsem.ru"}
WORK_SYNC = "trudvsem"
QUERIES = ("стажировка", "стажер", "стажёр", "стажёрка")
DEMO_SLUGS = {"college-moscow-commercial", "vuz-commercial-partner"}


def catalog_education_rows(db) -> list[dict]:
    """Справочник «Если быть точным» плюс импортированный реестр аккредитаций."""
    rows = list(education_rows())
    host_counts: dict[str, int] = {}
    for row in rows:
        host = host_key(row.get("website") or "")
        if host:
            host_counts[host] = host_counts.get(host, 0) + 1
    # Общий портал (bus.gov.ru) не доказывает, что организация уже есть в справочнике.
    reference_hosts = {host for host, count in host_counts.items() if count == 1}
    seen = {f"{normalize(row['title'])}|{row['region']}" for row in rows}
    for row in registry_catalog_rows(db):
        # Организация с тем же сайтом или названием уже есть в справочнике.
        # Сайты-порталы (bus.gov.ru) не должны склеивать разные колледжи между собой.
        host = host_key(row.get("website") or "")
        key = f"{normalize(row['title'])}|{row['region']}"
        if (host and host in reference_hosts) or key in seen:
            continue
        seen.add(key)
        rows.append(row)
    return rows

def metro_region(value: str) -> str:
    compact = value.casefold().replace("‑", "-").replace("–", "-").strip()
    if compact in ("москва", "г. москва", "город москва"):
        return "Москва"
    if compact in ("санкт-петербург", "г. санкт-петербург", "город санкт-петербург"):
        return "Санкт-Петербург"
    return value


def normalize(value: str) -> str:
    return value.casefold().replace("ё", "е")


@lru_cache(maxsize=2)
def _load_education(path: Path, modified: int) -> list:
    return [
        {**row, "website": row["website"] or OFFICIAL_SITE_BY_ID.get(row["id"])}
        for row in read_snapshot(path)["records"]
    ]


def education_rows():
    path = snapshot_path()
    return _load_education(path, path.stat().st_mtime_ns) if path.exists() else []


def _entry(raw: dict) -> dict | None:
    vacancy = raw.get("vacancy") if isinstance(raw, dict) else None
    if not isinstance(vacancy, dict):
        return None
    title = vacancy.get("job-name", "")
    employment = vacancy.get("employment", "")
    if not isinstance(title, str) or not re.search(
        r"\bстаж[её]р\w*|\bстажировк\w*", f"{title} {employment}", flags=re.IGNORECASE,
    ):
        return None
    key = str(vacancy.get("id") or "")
    url = public_url(str(vacancy.get("vac_url") or ""))
    if not key or not url or source_host(url) not in WORK_LINK_HOSTS:
        return None
    url = urlunsplit(urlsplit(url)._replace(scheme="https"))
    return {
        "id": f"trudvsem:{key}", "kind": "internship", "title": title.strip(),
        "region": metro_region((vacancy.get("region") or {}).get("name") or ""),
        "institution": (vacancy.get("company") or {}).get("name") or "",
        "city": "", "source_url": url,
        "published_at": vacancy.get("creation-date"),
        "modified_at": vacancy.get("date_modify") or vacancy.get("modify-date") or vacancy.get("modified-date"),
        "salary": vacancy.get("salary"),
        "format": vacancy.get("schedule"),
    }


class IncompleteVacancyFeed(Exception):
    def __init__(self, entries):
        self.entries = entries
        super().__init__(f"Получена часть выдачи ({len(entries)} записей)")


def _complete_vacancies(content: bytearray):
    text = content.decode("utf-8", "ignore")
    start = re.search(r'"vacancies"\s*:\s*\[', text)
    if not start:
        return
    decoder = json.JSONDecoder()
    cursor = start.end()
    while cursor < len(text):
        while cursor < len(text) and (text[cursor].isspace() or text[cursor] == ","):
            cursor += 1
        try:
            row, cursor = decoder.raw_decode(text, cursor)
        except ValueError:
            return
        if not isinstance(row, dict):
            return
        yield row


async def _vacancy_page(client, slots, query, url, page_size, offset):
    params = {"limit": page_size, "text": query, "offset": offset}
    partial = {}
    for attempt in range(2):
        content = bytearray()
        try:
            async with slots, client.stream(
                url, {WORK_HOST}, params=params, https_only=True, subdomains=False, timeout=40,
            ) as response:
                response.raise_for_status()
                async for chunk in response.content.iter_chunked(65_536):
                    if len(content) + len(chunk) > 5_000_000:
                        raise SourceUnavailable("Слишком большой ответ", "size")
                    content.extend(chunk)
            payload = json.loads(content)
            break
        except (aiohttp.ClientConnectionError, aiohttp.ClientPayloadError, aiohttp.ClientResponseError,
                TimeoutError, json.JSONDecodeError) as error:
            for row in _complete_vacancies(content):
                if entry := _entry(row):
                    partial[entry["id"]] = entry
            if attempt or isinstance(error, aiohttp.ClientResponseError) and error.status not in {429, 500, 502, 503, 504}:
                if partial:
                    raise IncompleteVacancyFeed(list(partial.values())) from error
                raise
            await asyncio.sleep(1)

    if payload.get("status") not in (200, "200"):
        raise ValueError("Работа России: неожиданный статус API")
    total = int(payload["meta"]["total"])
    rows = (payload.get("results") or {}).get("vacancies")
    if rows is None and total == 0:
        rows = []
    if not isinstance(rows, list) or not rows and offset * page_size < total:
        raise ValueError("Работа России: пустая страница до конца выдачи")
    return total, [_entry(row) for row in rows]


async def _search_internships(client: PublicHTTP, query: str, url=INTERNSHIPS, slots=None) -> list:
    slots = slots or asyncio.Semaphore(4)
    page_size = 100
    total, rows = await _vacancy_page(client, slots, query, url, page_size, 0)
    entries = [row for row in rows if row]
    page_count = (total + page_size - 1) // page_size
    incomplete = page_count > 100
    for start in range(1, min(page_count, 100), 4):
        results = await asyncio.gather(*(
            _vacancy_page(client, slots, query, url, page_size, offset)
            for offset in range(start, min(start + 4, page_count, 100))
        ), return_exceptions=True)
        for result in results:
            if isinstance(result, asyncio.CancelledError):
                raise result
            if isinstance(result, Exception):
                logger.info("Internship page failed for %s: %s", query, type(result).__name__)
                if isinstance(result, IncompleteVacancyFeed):
                    entries.extend(result.entries)
                incomplete = True
            else:
                entries.extend(row for row in result[1] if row)
    if incomplete:
        raise IncompleteVacancyFeed(entries)
    return entries


def seed_internship_cache(db: Session) -> None:
    if db.get(DirectorySync, WORK_SYNC):
        return
    path = Path(__file__).resolve().parents[1] / "data" / "internships.json"
    if not path.exists():
        return
    snapshot = json.loads(path.read_text(encoding="utf-8"))
    db.add(DirectorySync(
        id=WORK_SYNC, status="partial",
        succeeded_at=datetime.fromisoformat(snapshot["synced_at"]).replace(tzinfo=None),
    ))
    db.add_all(DirectoryEntry(id=row["id"], payload=row) for row in snapshot["items"])
    db.commit()


async def sync_internships(db: Session) -> None:
    await _sync_internship_scope(db)


async def sync_metro_internships():
    from .database import SessionLocal

    # Preserve the city feeds independently of interruptions in the national feed.
    for region, code in REGION_CODES.items():
        with SessionLocal() as db:
            await _sync_internship_scope(db, region, code)


async def _sync_internship_scope(db, region=None, region_code=None):
    key = f"{WORK_SYNC}:{region_code}" if region_code else WORK_SYNC
    url = f"{INTERNSHIPS}/region/{region_code}" if region_code else INTERNSHIPS
    slots = asyncio.Semaphore(4)
    async with PublicHTTP(proxy=TRUDVSEM_PROXY_URL, proxy_hosts={WORK_HOST}, read_timeout=28) as client:
        results = await asyncio.gather(
            *(_search_internships(client, query, url, slots) for query in QUERIES), return_exceptions=True,
        )
    state = db.get(DirectorySync, key)
    if not state:
        state = DirectorySync(id=key)
        db.add(state)
    now = datetime.now()
    by_id = {}
    succeeded = 0
    for query, result in zip(QUERIES, results):
        if isinstance(result, asyncio.CancelledError):
            raise result
        if isinstance(result, IncompleteVacancyFeed):
            rows = result.entries
        elif isinstance(result, Exception):
            logger.info("Internship query %s unavailable: %r", query, result)
            continue
        else:
            succeeded += 1
            rows = result
        for entry in rows:
            if not region or entry["region"] == region:
                by_id[entry["id"]] = {**entry, "source_feed": url, "last_checked_at": now.isoformat()}
    if not succeeded and not by_id:
        state.status = "unavailable"
    else:
        existing = {
            row.id: row for row in db.query(DirectoryEntry)
            if not region or metro_region(row.payload["region"]) == region
        }
        for entry in by_id.values():
            old = existing.pop(entry["id"], None)
            if old:
                old.payload = entry
            else:
                db.add(DirectoryEntry(id=entry["id"], payload=entry))
        if succeeded == len(QUERIES):
            for old in existing.values():
                old_region = metro_region(old.payload["region"])
                if region or old_region not in REGION_CODES or not db.get(DirectorySync, f"{WORK_SYNC}:{REGION_CODES[old_region]}"):
                    db.delete(old)
            state.status = "updated"
            state.succeeded_at = now
        else:
            state.status = "partial"
            if by_id:
                state.succeeded_at = now
    state.attempted_at = now
    db.commit()


def _timestamp(value):
    return value.isoformat(timespec="seconds") + "Z" if value else None


def _monitor_summary(check, has_site=True):
    return {
        "state": check.state if check else "queued" if has_site else "no_site",
        "attempted_at": _timestamp(check.attempted_at) if check else None,
        "observed_at": _timestamp(check.observed_at) if check else None,
        "change_at": check.changes[0]["detected_at"] if check and check.changes else None,
    }


def _source_card(source, check):
    return {
        "id": source.id, "title": source.title, "url": source.first_page or source.recovered_url or source.url,
        "regions": source.regions, "monitor": _monitor_summary(check),
    }


def _summary_checks(db, ids):
    return db.query(MetroSourceCheck).options(load_only(
        MetroSourceCheck.source_id, MetroSourceCheck.state, MetroSourceCheck.attempted_at,
        MetroSourceCheck.observed_at, MetroSourceCheck.changes,
    )).filter(MetroSourceCheck.source_id.in_(ids))


@router.get("/source/{source_id}")
def source_conditions(source_id: str, db: Session = Depends(get_db)):
    source = source_directory(catalog_education_rows(db), all_regions=True).get(source_id)
    if not source:
        raise HTTPException(404, "Официальный сайт в справочнике недоступен")
    check = db.get(MetroSourceCheck, source_id)
    issue = db.get(MetroSourceIssue, source_id)
    sources_seen = []
    facts, documents, programs_by_title, pages = {}, {}, {}, {}
    for page in check.pages if check else []:
        if page.get("reference"):
            sources_seen.append({"url": page["url"], "checked_at": page["checked_at"]})
            continue
        if not matches_education_level(source.kind, page["url"], page["title"]):
            continue
        if page["relevant"]:
            pages.setdefault(page["url"], {
                "url": page["url"], "title": page["title"], "year": page["year"], "checked_at": page["checked_at"],
            })
        for row in page["facts"]:
            facts.setdefault((row["kind"], row["text"], row["year"]), row)
        for row in page["programs"]:
            if not program_code(row["code"]):
                continue
            fields = [
                field for field in row.get("attributes", [])
                if not PROGRAM.search(field["value"])
            ]
            attrs = tuple(sorted((normalize(field["label"]), normalize(field["value"])) for field in fields))
            key = (row["code"], normalize(row["title"]), row["year"])
            variants = programs_by_title.setdefault(key, {})
            old = variants.get(attrs)
            if not old or (old["title"].isupper() and not row["title"].isupper()):
                variants[attrs] = {**row, "attributes": fields}
        if page["kind"] == "document":
            documents[page["url"]] = pages[page["url"]]
        for link in page["links"]:
            if link["document"] and matches_education_level(source.kind, link["url"], link["label"]):
                documents.setdefault(link["url"], {
                    "url": link["url"], "title": link["label"], "year": None, "checked_at": None,
                })
    programs = [
        row for variants in programs_by_title.values()
        for attrs, row in variants.items() if attrs or len(variants) == 1
    ]
    return {
        **_source_card(source, check), "facts": list(facts.values())[:150],
        "programs": sorted(programs, key=lambda row: (row["code"], normalize(row["title"]))),
        "documents": list(documents.values())[:100], "pages": list(pages.values())[:12],
        "changes": [
            change for change in (check.changes if check else [])
            if matches_education_level(source.kind, change["url"], change["title"])
        ],
        "references": sources_seen, "issues": issue.details if issue else [],
    }


@router.get("/coverage")
def coverage(region: str = Query("", max_length=160), db: Session = Depends(get_db)):
    education = catalog_education_rows(db)
    sources = source_directory(education, all_regions=True)
    keys = [key for key, source in sources.items() if not region or region in source.regions]
    checks = {row.source_id: row for row in _summary_checks(db, keys)}
    groups = []
    for city in METROS:
        if region and city != region:
            continue
        education_ids = [r["id"] for r in education if r["region"] == city]
        education_checks = [checks[k] for k in education_ids if k in checks]
        municipal = [_source_card(s, checks.get(k)) for k, s in sources.items() if s.kind == "portal" and city in s.regions]
        career = [_source_card(s, checks.get(k)) for k, s in sources.items() if s.kind == "career" and city in s.regions]
        groups.append({
            "region": city,
            "education_count": len(education_ids),
            "sites_count": sum(key in sources for key in education_ids),
            "checked_count": sum(row.attempted_at is not None for row in education_checks),
            "observed_count": sum(row.observed_at is not None for row in education_checks),
            "reference_count": sum(row.state == "reference_only" for row in education_checks),
            "unavailable_count": sum(row.state == "unavailable" for row in education_checks),
            "portals": municipal, "career": career,
        })
    return {"cities": groups}


def _career_vacancies(db, region):
    if region and region not in METROS:
        return []
    sources = {
        key: item for key, item in source_directory([]).items()
        if item.kind == "career" and (not region or region in item.regions)
    }
    listings = {}
    today = date.today().isoformat()
    for check in db.query(MetroSourceCheck).filter(MetroSourceCheck.source_id.in_(sources)):
        employer = sources[check.source_id]
        for page in check.pages:
            checked_at = datetime.fromisoformat(page["checked_at"])
            if checked_at.tzinfo is None:
                checked_at = checked_at.replace(tzinfo=timezone.utc)
            if checked_at < datetime.now(timezone.utc) - timedelta(days=3):
                continue
            for posting in page.get("postings") or []:
                if posting.get("program_scope") and check.state not in ("conditions", "partial"):
                    continue
                for city in {metro_region(city) for city in posting["cities"]}:
                    if city not in employer.regions or (region and city != region):
                        continue
                    deadline = posting["valid_until"]
                    if deadline and deadline < today:
                        continue
                    program_scope = bool(posting.get("program_scope"))
                    url = posting["url"]
                    if program_scope:
                        url = urlsplit(url)._replace(query="", fragment="").geturl().rstrip("/")
                    item_key = (posting["title"], url, city)
                    if program_scope and item_key in listings and posting["url"] != url:
                        continue
                    id_ = sha256("|".join(item_key).encode()).hexdigest()[:20]
                    listings[item_key] = {
                        "id": f"job:{id_}", "kind": "internship", "title": posting["title"],
                        "city": "", "region": city, "institution": posting.get("company") or employer.title,
                        "eligibility": posting.get("eligibility"), "publisher": employer.title,
                        "source_url": url, "published_at": posting["date_posted"],
                        "valid_until": deadline, "from_employer": True, "monitor": _monitor_summary(check),
                        "program_scope": program_scope,
                    }
    return list(listings.values())


@router.get("/search")
def search(
    kind: str = Query("university", pattern="^(university|college|internship|program)$"),
    q: str = Query("", max_length=160),
    region: str = Query("", max_length=160),
    page: int = Query(1, ge=1, le=10000),
    db: Session = Depends(get_db),
):
    sync = (db.get(DirectorySync, f"{WORK_SYNC}:{REGION_CODES[region]}")
            if region in REGION_CODES else None) or db.get(DirectorySync, WORK_SYNC)
    if kind == "internship":
        items = [{**row.payload, "region": metro_region(row.payload["region"])} for row in db.query(DirectoryEntry)]
        items.extend(_career_vacancies(db, region))
        source, url = "Работа России и официальные сайты работодателей", WORK_PORTAL
    elif kind == "program":
        checks = {row.program_id: row for row in db.query(ProgramSourceCheck).all()}
        items = []
        for program in db.query(Program).filter(Program.status == "active", Program.is_synthetic.is_(False)):
            if program.slug in DEMO_SLUGS:
                continue
            check = checks.get(program.id)
            items.append({
                "id": f"program:{program.id}", "kind": kind, "type": program.type,
                "title": program.title, "institution": program.institution,
                "city": program.city, "region": "", "source_url": program.source_url,
                "source_state": check.status if check else "unverified",
                "last_checked_at": check.rules_verified_at.isoformat() if check and check.rules_verified_at else None,
            })
        source, url = "Сайты учебных заведений и организаторов", None
    else:
        items = [row for row in (catalog_education_rows(db) if kind == "college" else education_rows()) if row["kind"] == kind]
        source = "Мониторинг Минпросвещения · Если быть точным" if kind == "college" else "Мониторинг Минобрнауки · Если быть точным"
        url = SOURCES[kind]

    words = normalize(q).split()
    regions = sorted(
        {item["region"] for item in items if item["region"]} | (set(METROS) if kind != "program" else set()),
        key=lambda name: (name not in METROS, normalize(name)),
    )
    code_matches = {}
    if kind in ("university", "college") and re.search(r"\b\d{2}\.\d{2}", q):
        ids = [row["id"] for row in items if row["region"] in METROS and (not region or row["region"] == region)]
        for check in db.query(MetroSourceCheck).filter(MetroSourceCheck.source_id.in_(ids)):
            code_matches[check.source_id] = " ".join(
                f"{prog['code']} {prog['title']}" for page in check.pages
                if matches_education_level(kind, page["url"], page["title"])
                for prog in page["programs"]
            )
    matching = []
    for item in items:
        if region and item["region"] != region:
            continue
        searchable = normalize(" ".join(item.get(key) or "" for key in ("title", "institution", "city", "region")))
        if all(word in searchable + " " + normalize(code_matches.get(item["id"], "")) for word in words):
            matching.append(item)
    matching.sort(key=lambda item: (normalize(item["title"]), item["id"]))
    size = 25
    page_items = matching[(page - 1) * size : page * size]
    if kind in ("university", "college"):
        metro_sites = source_directory([item for item in page_items if item["region"] in METROS])
        ids = [item["id"] for item in page_items if item["region"] in METROS]
        checks = {row.source_id: row for row in _summary_checks(db, ids)}
        page_items = [
            {
                **item, "website": (metro_sites[item["id"]].first_page or metro_sites[item["id"]].recovered_url or item["website"])
                if item["id"] in metro_sites else item["website"],
                "monitor": _monitor_summary(checks.get(item["id"]), bool(item["website"])),
            } if item["id"] in ids else item for item in page_items
        ]
    return {
        "items": page_items, "total": len(matching),
        "regions": regions, "page_size": size, "source": source, "source_url": url,
        "year": max((row.get("year", 0) for row in items), default=0) or None,
        "sync_state": (sync.status if sync else "pending") if kind == "internship" else None,
        "synced_at": sync.succeeded_at.isoformat() if kind == "internship" and sync and sync.succeeded_at else None,
    }
