"""Detect public admission facts and documents with their original context."""
import hashlib
import json
import re
from datetime import date
from io import BytesIO
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree import ElementTree
from zipfile import ZipFile

from bs4 import BeautifulSoup
from pypdf import PdfReader
from openpyxl import load_workbook

from .career_listings import listings_from_page

PARSER_REVISION = 8
YEAR = re.compile(r"\b20(?:2[0-9]|3[0-9])\b")
PROGRAM = re.compile(r"\b\d{2}\.\d{2}\.\d{2}\b")
CURRENCY = re.compile(r"\d[\d \u00a0]*(?:₽|руб\b|рубл)", re.I)
DAY = re.compile(
    r"\b(?:[0-3]?\d\s+(?:январ[яь]|феврал[яь]|март[а]?|апрел[яь]|ма[йя]|июн[яь]|июл[яь]|"
    r"август[а]?|сентябр[яь]|октябр[яь]|ноябр[яь]|декабр[яь])|[0-3]?\d[./][01]?\d[./]20\d\d)\b",
    re.I,
)
CONTEXT = re.compile(r"при[её]м|поступлен|абитуриент|заявк|подач|зачислен|стажир|вступитель|комплектован", re.I)
CAMPAIGN = re.compile(
    r"при[её]м|набор|поступлен|учебн|учеб\s*\.|кампани|бакалавриат|специалитет|стажир|"
    r"среднее профессиональное образование",
    re.I,
)
SKIP = re.compile(
    r"списк[аи] (?:поступ|рекоменд|зачис|абитур)|приказ[ыа]? о зачислен|рейтингов|поим[её]н|"
    r"конкурсн[а-я]+ спис|личн[а-я]+ кабинет|персональн[а-я]+ данн|пользовательск[а-я]+ соглаш|"
    r"order.to.enroll|spiski|/login|/register|/auth|zachislenie/prikaz", re.I,
)
TAGS = (
    ("deadline", re.compile(r"срок|дедлайн|до\s|заверша|начало|подач|заявк|принима|при[её]м документов|не позднее", re.I)),
    ("cost", re.compile(r"стоимост|договор|обучен|оплат|зарплат|оклад|выплат|вознаграж", re.I)),
    ("places", re.compile(r"бюджетн[а-я]+ мест|количество мест|контрольн[а-я]+ цифр|\bКЦП\b|план при[её]ма", re.I)),
    ("exams", re.compile(r"вступительн[а-я]+ испытан|вступительн[а-я]+ экзамен|минимальн[а-я]+ балл|(?:^|\W)ЕГЭ(?:\W|$)|(?:^|\W)ОГЭ(?:\W|$)|этап[ыа]? отбор|собеседован", re.I)),
    ("requirements", re.compile(r"требован|документ[а-я]* для|перечень документ|на базе [0-9]+ класс|подать заявлен|студент[а-я]* [до0-9]|ч(?:ас[а-я]*)?\s*(?:в неделю|/нед)|возраст", re.I)),
    ("status", re.compile(r"набор (?:открыт|закрыт|заверш[её]н)|при[её]м заявок заверш[её]н|заявки принимаются|набор ид[её]т", re.I)),
)
DOC = re.compile(
    r"правила.?при[её]ма|порядок.?при[её]ма|условия.?при[её]ма|сроки.?(?:при[её]ма|подачи)|"
    r"контрольные.?цифры|план.?при[её]ма|стоимост|вступительн[а-я]+.?испытан|"
    r"минимальн[а-я]+.?балл|kcp|pravila|stoimost|priem.{0,12}20\d\d",
    re.I,
)
EXAM_MATERIAL = re.compile(r"демоверс|демонстрационн|тренировочн|методическ|образц[ыа]? задан|ответы к|критерии оценивания", re.I)
TABLE_FIELDS = (
    ("cost", "Стоимость", re.compile(r"стоимост|оплат[аы]|цена|сумма.*руб", re.I)),
    ("places", "Места", re.compile(r"\bкцп\b|(?:бюджетн.*мест|количество.*мест|контрольн.*цифр|всего.*мест)", re.I)),
    ("exams", "Испытания", re.compile(r"вступительн|предмет[ыа]? |минимальн.*балл|ЕГЭ", re.I)),
    ("requirements", "База приёма", re.compile(r"на базе|предшествующ.*образован|основан.*при[её]ма", re.I)),
    ("format", "Форма", re.compile(r"форм[аы] обучен|форм[аы] при[её]ма", re.I)),
    ("duration", "Срок обучения", re.compile(r"срок (?:освоения|обучения)|продолжительность", re.I)),
)
SECTION = re.compile(
    r"абитуриент|при[её]мн[а-я]+ комисс|поступлен|бакалавриат|специалитет|образовательные программы|"
    r"стажир|стаж[её]р|/vacanc|/abitur|/admission|/admissions|/entrant|/priem|/abit(?:/|$)|/sveden/(?:education|paid_edu)|internship",
    re.I,
)
COLLEGE_LEVEL = re.compile(r"\b(?:spo|спо)\b|средн\w+ профессиональн\w+ образован", re.I)
UNIVERSITY_LEVEL = re.compile(
    r"\b(?:bachelor|bakalavriat|specialitet|magistratura|aspirantura|assis)\b|"
    r"бакалавриат|специалитет|магистратур|аспирантур|ассистентур",
    re.I,
)


def matches_education_level(kind, url, title=""):
    if kind not in {"college", "university"}:
        return True
    for label in (unquote(urlsplit(url).path).replace("_", " "), title):
        college = bool(COLLEGE_LEVEL.search(label))
        university = bool(UNIVERSITY_LEVEL.search(label))
        if college or university:
            return college if kind == "college" else university
    return True


def clean(text):
    return " ".join(text.replace("\xad", "").split())


def fingerprint(data) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def evidence_date(text: str, kind: str):
    for tag, pattern in TAGS:
        if not pattern.search(text):
            continue
        if tag == "deadline" and (not DAY.search(text) or not CONTEXT.search(text)):
            continue
        if tag == "cost" and not CURRENCY.search(text):
            continue
        if tag == "requirements" and re.search(r"\bвозраст\w*\b", text, re.I) is None and not (
            CONTEXT.search(text) or re.search(r"документ|обучени|студент|час[а-я]* в неделю|/нед|на базе", text, re.I)
        ):
            continue
        if tag == "places" and not re.search(r"\d", text):
            continue
        if tag == "exams" and kind == "career" and "отбор" not in text.lower() and "собеседован" not in text.lower():
            continue
        return tag
    return None


def extract_facts(blocks, url, year, kind, limit=36):
    items = {}
    for line in blocks:
        if not 14 <= len(line) <= 460 or SKIP.search(line):
            continue
        tag = evidence_date(line, kind)
        if tag and sum(x["kind"] == tag for x in items.values()) < 8:
            items.setdefault(line, {"kind": tag, "text": line, "year": (_campaign_year(line) if not year else year), "url": url})
        if len(items) >= limit:
            break
    return list(items.values())


def _campaign_year(text):
    # A range (2026/27 or 2026–2027) denotes the intake beginning in the first year.
    years = YEAR.findall(text) if CAMPAIGN.search(text) or re.search(r"\bcareer wave\b", text, re.I) else []
    return int(years[0]) if years and (len(set(years)) == 1 or re.search(r"20\d\d\s*[/–—-]\s*(?:20)?\d\d", text)) else None


def program_code(code):
    return not code.endswith(".00") and not code[3:5] == "00"


def _program(value, url, year, attributes=None):
    match = PROGRAM.search(value)
    if not match or not program_code(match.group()):
        return None
    title = value[match.end():].strip(" .:-—–|").split(" | ")[0].strip()
    if not re.search(r"[а-яёa-z]{3}", title, re.I) or len(title) > 160 or SKIP.search(title):
        return None
    return {"code": match.group(), "title": title, "year": year, "url": url, "attributes": attributes or []}


def _table_records(inside, url, year, kind, relevant):
    blocks = []
    programs = {}
    for table in inside.find_all("table"):
        headers = []
        for row in table.find_all("tr"):
            cells = row.find_all(["td", "th"], recursive=False)
            values = [clean(cell.get_text(" ", strip=True)) for cell in cells]
            line = " | ".join(x for x in values if x)
            blocks.append(line)
            if not relevant or kind == "career" or not line:
                continue
            if not PROGRAM.search(line) and (any(cell.name == "th" for cell in cells) or
                (not headers and re.search(r"код|наименование|специальност", line, re.I))):
                headers = values
                continue
            attributes = []
            columns = zip(headers, values) if len(headers) == len(values) else ()
            for header, value in columns:
                if not 1 <= len(value) <= 235 or value in ("—", "-") or SKIP.search(value) or PROGRAM.search(value):
                    continue
                tag = next(((key, label) for key, label, pattern in TABLE_FIELDS if pattern.search(header)), None)
                if tag:
                    attributes.append({"kind": tag[0], "label": clean(header)[:90] or tag[1], "value": value})
            if item := _program(line, url, year, attributes):
                signature = tuple((entry["label"], entry["value"]) for entry in attributes)
                programs.setdefault((item["code"], item["title"], signature), item)
    return blocks, programs


def _links(soup, url, kind):
    ranked = {}
    for tag in soup.select("a[href]"):
        target = urljoin(url, tag["href"]).split("#")[0]
        if target == url or urlsplit(target).scheme not in ("https", "http"):
            continue
        description = clean(tag.get_text(" ", strip=True))
        label = f"{description} {target}"
        if (
            len(label) > 800 or SKIP.search(label) or EXAM_MATERIAL.search(label)
            or not matches_education_level(kind, target, description)
        ):
            continue
        path = urlsplit(target).path.lower()
        document = bool(re.search(r"\.(pdf|docx?|xlsx?)$", path) or "/mirror/pubs/share/" in path)
        score = 0
        if DOC.search(label) and kind != "career":
            score = 6 if document else 4
        elif SECTION.search(label) and not document:
            score = 3 if kind == "career" and re.search(r"стажир|intern", label, re.I) else 2
        if score:
            ranked[target] = {"url": target, "label": description[:150], "score": score, "document": document}
    return sorted(ranked.values(), key=lambda row: (-row["score"], row["url"]))


def _career_postings(soup, url):
    postings = {}
    for script in soup.select("script[type='application/ld+json']"):
        try:
            root = json.loads(script.string or "")
        except (TypeError, ValueError):
            continue
        nodes = root if isinstance(root, list) else root.get("@graph", [root]) if isinstance(root, dict) else []
        if not isinstance(nodes, list):
            continue
        for item in nodes:
            if not isinstance(item, dict):
                continue
            types = item.get("@type", [])
            types = [types] if isinstance(types, str) else types
            if not isinstance(types, list) or "JobPosting" not in types:
                continue
            title = clean(item.get("title")) if isinstance(item.get("title"), str) else ""
            if not re.search(r"стаж[её]р|стажир|\bintern(?:ship)?\b", title, re.I):
                continue
            address = item.get("jobLocation") or []
            address = [address] if isinstance(address, dict) else address
            if not isinstance(address, list):
                continue
            cities = set()
            for place in address:
                if isinstance(place, dict) and isinstance(place.get("address"), dict):
                    for key in ("addressLocality", "addressRegion"):
                        value = place["address"].get(key)
                        if isinstance(value, str):
                            cities.add(clean(value))
            valid_until = item.get("validThrough")
            try:
                valid = date.fromisoformat(valid_until[:10]) if isinstance(valid_until, str) else None
            except ValueError:
                valid = None
            if not cities or (valid and valid < date.today()):
                continue
            link = urljoin(url, item.get("url")) if isinstance(item.get("url"), str) else url
            if urlsplit(link).hostname != urlsplit(url).hostname:
                link = url
            postings[(title, link)] = {
                "title": title[:200], "url": link, "cities": sorted(cities),
                "date_posted": item.get("datePosted") if isinstance(item.get("datePosted"), str) else None,
                "valid_until": valid.isoformat() if valid else None,
            }
    return list(postings.values())


def _yandex_tracks(inside, url):
    parts = urlsplit(url)
    if parts.hostname not in ("yandex.ru", "www.yandex.ru") or parts.path.rstrip("/") != "/yaintern/internship":
        return []
    text = clean(inside.get_text(" ", strip=True))
    names = [name for name in ("Москва", "Санкт-Петербург") if re.search(
        r"Москв[аеу]|Москва" if name == "Москва" else r"Санкт[-‑–]Петербург", text, re.I,
    )]
    if not names:
        return []
    tracks = {}
    for card in inside.select(".card-wrapper"):
        heading = card.find("h4")
        if not heading or not card.find(string=lambda value: value and clean(value).casefold() == "набор открыт"):
            continue
        title = clean(heading.get_text(" ", strip=True))
        if not 2 <= len(title) <= 120:
            continue
        tracks[title] = {
            "title": f"Стажировка · {title}", "url": url, "cities": names,
            "date_posted": None, "valid_until": None, "program_scope": True,
        }
    return list(tracks.values())


def parse_html(body, url, kind, explicit=False):
    soup = BeautifulSoup(body, "html.parser")
    links = _links(soup, url, kind)
    postings = _career_postings(soup, url) if kind == "career" else []
    inside = soup.select_one("main, [role=main], #content, article") or soup.body or soup
    if kind == "career":
        postings.extend(_yandex_tracks(inside, url))
        postings.extend(listings_from_page(soup, url))
    title = clean(soup.title.get_text(" ", strip=True)) if soup.title else ""
    headings = [clean(h.get_text(" ", strip=True)) for h in inside.select("h1, h2, h3")][:30]
    relevant = explicit or bool(SECTION.search(url + " " + title + " " + " ".join(headings[:8])))
    year = _campaign_year(title) or next((y for h in headings if (y := _campaign_year(h))), None)
    for tag in inside.select("script, style, form, nav, header, footer, noscript"):
        tag.decompose()
    blocks, programs = _table_records(inside, url, year, kind, relevant)
    seen_codes = {(item["code"], item["title"]) for item in programs.values()}
    if relevant:
        if kind in {"college", "university"}:
            blocks.extend(clean(block.get_text(" ", strip=True)) for block in inside.select(".admission-date"))
        blocks.extend(clean(el.get_text(" ", strip=True)) for el in inside.select("p, li, dd, h2, h3, h4"))
        blocks.extend(clean(el.get_text(" ", strip=True)) for el in inside.select("div") if not el.select_one("div, p, ul, table"))
        if kind != "career":
            for block in blocks:
                if PROGRAM.search(block) and (program := _program(block, url, year)):
                    base = (program["code"], program["title"])
                    if base not in seen_codes:
                        programs.setdefault((*base, ()), program)
    facts = extract_facts(blocks, url, year, kind) if relevant else []
    return {
        "title": title[:200], "url": url, "year": year, "kind": "html", "relevant": relevant,
        "links": links[:65], "facts": facts, "programs": list(programs.values())[:800], "postings": postings,
        "hash": fingerprint([year, facts, list(programs), postings, [(l["url"], l["label"]) for l in links]]),
    }


def _office_content(body):
    with ZipFile(BytesIO(body)) as archive:
        entries = archive.infolist()
        if len(entries) > 400 or any(entry.file_size > 12_000_000 for entry in entries) or (
            sum(entry.file_size for entry in entries) > 30_000_000
        ):
            return [], []
        names = {entry.filename for entry in entries}
        if "word/document.xml" in names:
            tree = ElementTree.fromstring(archive.read("word/document.xml"))
            namespace = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
            return [clean(" ".join(el.text or "" for el in p.iter(namespace + "t"))) for p in tree.iter(namespace + "p")], []
        if "xl/workbook.xml" not in names:
            return [], []
    workbook = load_workbook(BytesIO(body), read_only=True, data_only=True)
    try:
        # Use the same column-aware rules as HTML without executing formulas or macros.
        from html import escape
        tables = []
        for sheet in workbook.worksheets[:20]:
            limit = min(sheet.max_row or 2500, 2500)
            rows = []
            for cells in sheet.iter_rows(max_row=limit, max_col=min(sheet.max_column or 35, 35), values_only=True):
                if any(value is not None for value in cells):
                    cells_html = "".join(f"<td>{escape(str(value)) if value is not None else ''}</td>" for value in cells)
                    rows.append(f"<tr>{cells_html}</tr>")
            tables.append(f"<table>{''.join(rows)}</table>")
        return [], tables
    finally:
        workbook.close()


def parse_document(body, url, kind, label):
    blocks = []
    programs = {}
    year = _campaign_year(label)
    if body.startswith(b"%PDF"):
        try:
            reader = PdfReader(BytesIO(body))
            for idx, page in enumerate(reader.pages):
                if idx >= 60 or len(blocks) > 7000:
                    break
                for text in (page.extract_text() or "").splitlines():
                    if line := clean(text):
                        blocks.append(line)
            year = year or next((y for h in blocks[:30] if (y := _campaign_year(h))), None)
        except Exception:
            # Image-only and malformed documents are still monitored by checksum.
            pass
    elif body.startswith(b"PK\x03\x04"):
        try:
            blocks, tables = _office_content(body)
            if tables:
                table_blocks, programs = _table_records(BeautifulSoup("".join(tables), "html.parser"), url, year, kind, True)
                blocks.extend(table_blocks)
        except Exception:
            pass
    if kind != "career":
        seen = {(item["code"], item["title"]) for item in programs.values()}
        for block in blocks:
            if PROGRAM.search(block) and (program := _program(block, url, year)):
                key = (program["code"], program["title"])
                if key not in seen:
                    programs.setdefault((*key, ()), program)
    return {
        "title": label or "Документ источника", "url": url, "year": year, "kind": "document", "relevant": True,
        "links": [], "facts": extract_facts(blocks, url, year, kind), "programs": list(programs.values())[:800],
        "hash": hashlib.sha256(body).hexdigest(),
    }
