"""Public admissions and career sources for Moscow and Saint Petersburg."""
import json
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

MOSCOW = "Москва"
PETERSBURG = "Санкт-Петербург"
METROS = (MOSCOW, PETERSBURG)
REGION_CODES = {MOSCOW: "7700000000000", PETERSBURG: "7800000000000"}

# Independently verified official sites for records with an empty website in the release.
OFFICIAL_SITE_BY_ID = {
    "college:666671175": "https://balletcollege.ru/",
    "university:110229": "https://imtp.ru/entrant/",
    "university:120266": "https://iotgn.ru/",
    "university:5618": "https://szu.ru/",
    "university:666669100": "https://ppds.ru/",
}

RECOVERED_URLS = json.loads(
    (Path(__file__).resolve().parents[1] / "data" / "recovered-education-urls.json").read_text(encoding="utf-8")
)
ADMISSIONS_BY_ID = {
    "college:10006973": "https://www.fa.ru/spb/incoming/pk/docs/",
    "college:100256": "https://unecon.ru/priem/",
    "college:109963": "https://petrocollege.ru/",
}

# Some institutions publish their admission campaign on a separate official site.
ADMISSIONS_BY_HOST = {
    "msu.ru": (MOSCOW, "https://cpk.msu.ru/"),
    "hse.ru": (MOSCOW, "https://ba.hse.ru/"),
    "spb.hse.ru": (PETERSBURG, "https://spb.hse.ru/ba/"),
    "bmstu.ru": (MOSCOW, "https://priem.bmstu.ru/"),
    "mirea.ru": (MOSCOW, "https://priem.mirea.ru/"),
    "ks54.ru": (MOSCOW, "https://www.ks54.ru/приемная-комиссия/"),
    "spbu.ru": (PETERSBURG, "https://abiturient.spbu.ru/"),
    "itmo.ru": (PETERSBURG, "https://abit.itmo.ru/bachelor"),
    "ifmo.ru": (PETERSBURG, "https://abit.itmo.ru/bachelor"),
    "spbstu.ru": (PETERSBURG, "https://www.spbstu.ru/abit/bachelor/"),
    "fmkspb.ru": (PETERSBURG, "https://www.fmkspb.ru/ru/forabiturients/"),
    "petrocollege.ru": (PETERSBURG, "https://petrocollege.ru/"),
    "unecon.ru": (PETERSBURG, "https://unecon.ru/priem/"),
    "apt-academy.knvsh.gov.spb.ru": (PETERSBURG, "https://apt-academy.knvsh.gov.spb.ru/sveden/abiturients"),
}

# Secondary city-wide portals. These are useful sources, even when individual sites are down.
CITY_PORTALS = [
    ("mos-spo", MOSCOW, "Правила приёма в колледжи Москвы", "https://www.mos.ru/upload/documents/files/3931/PRIKAZDLYaPYBLIKACIIPr-17.pdf"),
    ("mos-seats", MOSCOW, "Распределение бюджетных мест СПО", "https://www.mos.ru/upload/documents/files/7888/PRIKAZDLYaPYBLIKACIIPr-132.pdf"),
    ("spb-spo", PETERSBURG, "Колледжи и техникумы Санкт-Петербурга", "https://esir.gov.spb.ru/category/12/"),
    ("spb-edu", PETERSBURG, "Учреждения Комитета по образованию", "https://www.gov.spb.ru/gov/otrasl/educ/staff/educational_institutions/"),
    ("spb-science", PETERSBURG, "Учреждения Комитета по науке и высшей школе", "https://www.gov.spb.ru/gov/otrasl/c_science/information/podvedomstvennye-uchrezhdeniya/"),
    ("mos-atlas", MOSCOW, "Атлас профессий колледжей Москвы", "https://colleges.shkolamoskva.ru/"),
    ("mos-pobg", MOSCOW, "Городской перечень профессиональных программ", "https://pobg.mcrpo.ru/"),
    ("spb-seats", PETERSBURG, "Контрольные цифры приёма в колледжи на 2026/27", "https://ta.spb.ru/docs/rasp_ko_1449_%D1%80_ot_19_12_2025.pdf"),
    ("federal-spo", MOSCOW, "Федеральные объёмы приёма СПО на 2027/28", "https://docs.edu.gov.ru/document/15f01c45926b966ed44575347736eee3/download/8478/"),
]

# These are career programmes and official pages, not an assertion that hiring is open.
EMPLOYERS = [
    ("yandex", METROS, "Яндекс", "https://yandex.ru/yaintern/internship"),
    ("yandex-b2b", METROS, "Яндекс B2B Tech", "https://yandex.ru/jobs/services/b2btech/internship"),
    ("sber", METROS, "Сбер", "https://student.sber.ru/internship"),
    ("vtb", METROS, "ВТБ", "https://rabota.vtb.ru/internship/"),
    ("t-start", METROS, "Т-Банк · Т-Старт", "https://education.tbank.ru/start/"),
    ("t-python", METROS, "Т-Банк · Python", "https://education.tbank.ru/start/python/"),
    ("t-frontend", METROS, "Т-Банк · Frontend", "https://education.tbank.ru/start/frontend/"),
    ("ozon", (MOSCOW,), "Ozon Camp", "https://career.ozon.ru/internships"),
    ("mos-trans", (MOSCOW,), "МосТрансПроект", "https://mtp.mos.ru/jobs/internship"),
    ("spb-polytech", (PETERSBURG,), "Политех · стажировки для студентов", "https://dep.spbstu.ru/stazghirovki/"),
    ("selectel", (PETERSBURG,), "Selectel", "https://selectel.ru/careers/internships/"),
    ("selectel-wave", (PETERSBURG,), "Selectel Career Wave", "https://careers.selectel.ru/careerwave/"),
    ("croc", (MOSCOW,), "КРОК", "https://internship.croc.ru/"),
    ("rostelecom", METROS, "Ростелеком · Твоя первая", "https://first.rt.ru/"),
    ("mts", METROS, "МТС Старт", "https://job.mts.ru/programs/start"),
    ("gazprom-neft", (PETERSBURG,), "Газпром нефть · старт карьеры", "https://career.gazprom-neft.ru/graduates/"),
    ("cbr", METROS, "Банк России", "https://www.cbr.ru/about_br/career/internship/"),
    ("cbr-2027", METROS, "Банк России · весенний набор 2027", "https://cbr.ru/press/event?id=33040"),
    ("mosmol", (MOSCOW,), "Молодёжь Москвы · стажировки", "https://www.mosmolodezh.ru/career/internships/"),
    ("mos-talent", (MOSCOW,), "Правительство Москвы · стажировки", "https://talent.mos.ru/internships/"),
    ("spb-hr", (PETERSBURG,), "Администрация Петербурга · практика и стажировки", "https://hr.gov.spb.ru/praktika-i-stazhirovki/"),
    ("spb-smolny", (PETERSBURG,), "Открытый Смольный", "https://hr.gov.spb.ru/praktika-i-stazhirovki/otkrytyj-smolnyj/"),
    ("alfa", METROS, "Альфа-Банк · стажировки", "https://alfabank.ru/alfafuture/ichoosealfa/vacancies/"),
    ("hh-team", (MOSCOW,), "HeadHunter · стажировки в команде", "https://start.hh.ru/"),
    ("spb-morethanwork", (PETERSBURG,), "Петербург · Больше, чем работа", "https://www.r21.spb.ru/empl/about/services/employer/morethanwork.htm"),
    ("habr-career", METROS, "Хабр Карьера · стажёры", "https://career.habr.com/vacancies/stazher"),
    ("yandex-jobs", METROS, "Яндекс · вакансии стажёров", "https://yandex.ru/jobs/vacancies?pro_levels=intern"),
    ("yandex-jobs-msk", (MOSCOW,), "Яндекс · вакансии стажёров в Москве", "https://yandex.ru/jobs/vacancies/city_moscow?pro_levels=intern"),
    ("yandex-profi", METROS, "Олимпиада «Я — профессионал» · каталог карьерных предложений", "https://yandex.ru/profi/career"),
    ("yandex-jobs-spb", (PETERSBURG,), "Яндекс · вакансии стажёров в Петербурге", "https://yandex.ru/jobs/vacancies/city_saint-petersburg?pro_levels=intern"),
    ("kaspersky", (MOSCOW,), "Лаборатория Касперского · вакансии стажёров", "https://careers.kaspersky.ru/vacancies?category=32628&page=0"),
    ("kaspersky-safeboard", (MOSCOW,), "Лаборатория Касперского · SafeBoard", "https://safeboard.kaspersky.ru/"),
    ("spb-career-forum", (PETERSBURG,), "Петербург · Карьерная среда", "https://xn--80aaaeneb0b3ayebcne0o4b.xn--p1ai/"),
    ("biocad", (PETERSBURG,), "BIOCAD · стажировки", "https://career.biocad.ru/internships?alias=school"),
    ("hse-practice", (MOSCOW,), "ВШЭ · предложения центра практик", "https://cs.hse.ru/cppr/company_internships"),
]


def host_key(url: str) -> str:
    try:
        return (urlsplit(url).hostname or "").lower().removeprefix("www.")
    except ValueError:
        return ""


@dataclass(frozen=True)
class MetroSource:
    id: str
    kind: str
    title: str
    regions: tuple[str, ...]
    url: str
    first_page: str | None = None
    recovered_url: str | None = None
    reference_url: str | None = None


def source_directory(education_rows: list[dict], *, all_regions: bool = False) -> dict[str, MetroSource]:
    """Официальные сайты для мониторинга; all_regions нужен для реестра Рособрнадзора."""
    result = {}
    for entry in education_rows:
        city, website = entry["region"], entry.get("website") or OFFICIAL_SITE_BY_ID.get(entry["id"])
        if not website or not host_key(website) or (city not in METROS and not (all_regions and entry.get("registry"))):
            continue
        host = host_key(website)
        hint = ADMISSIONS_BY_HOST.get(host)
        if not hint and city == PETERSBURG and host == "hse.ru":
            hint = ADMISSIONS_BY_HOST["spb.hse.ru"]
        result[entry["id"]] = MetroSource(
            entry["id"], entry["kind"], entry["title"], (city,), website,
            ADMISSIONS_BY_ID.get(entry["id"]) or (hint[1] if hint and hint[0] == city else OFFICIAL_SITE_BY_ID.get(entry["id"])),
            RECOVERED_URLS.get(entry["id"]),
            entry.get("source_url"),
        )
    for key, city, title, url in CITY_PORTALS:
        id_ = f"portal:{key}"
        result[id_] = MetroSource(id_, "portal", title, (city,), url, url)
    for key, cities, title, url in EMPLOYERS:
        id_ = f"career:{key}"
        result[id_] = MetroSource(id_, "career", title, cities, url, url)
    return result
