"""Public vacancy cards from listing pages that explicitly allow the crawler."""
import re
from urllib.parse import urljoin, urlsplit

from .metro_sources import METROS

INTERN = re.compile(r"стаж[её]р|стажир|\bintern(?:ship)?\b", re.I)


def _text(node):
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


def _cities(text):
    patterns = (r"(?<![а-яё])москв[ауыое](?![а-яё])", r"санкт[-‑– ]петербург|\bспб\b")
    return [city for city, pattern in zip(METROS, patterns) if re.search(pattern, text, re.I)]


def _posting(title, url, cities, *, company=None, published=None, eligibility=None):
    if not cities or not 3 <= len(title) <= 200:
        return None
    return {
        "title": title, "url": url, "cities": cities,
        "company": company, "date_posted": published, "valid_until": None, "eligibility": eligibility,
    }


def _habr(soup, url):
    for card in soup.select(".vacancy-card"):
        role = card.select_one("a.vacancy-card__title-link[href]")
        if not role or not re.fullmatch(r"/vacancies/\d+", role["href"]):
            continue
        meta = card.select_one(".vacancy-meta")
        title = _text(role)
        if not (INTERN.search(title) or INTERN.search(_text(meta))):
            continue
        cities = _cities(_text(meta))
        published = card.select_one("time[datetime]")
        yield _posting(
            title, urljoin(url, role["href"]), cities,
            company=_text(card.select_one(".vacancy-card__company a[href^='/companies/']")),
            published=published["datetime"] if published else None,
        )


def _yandex_jobs(soup, url):
    for card in soup.select("article[class*='VacancySnippet']"):
        heading = card.select_one("h2")
        if not heading:
            continue
        title = _text(heading)
        role = next((
            a for a in card.select("a[href]")
            if re.fullmatch(r"/jobs/vacancies/[\w-]+-\d+", a["href"]) and _text(a) == title
        ), None)
        if not INTERN.search(title) or not role:
            continue
        cities = _cities(" ".join(
            _text(link) for link in card.select("a[href*='/jobs/vacancies/city_']")
        ))
        yield _posting(title, urljoin(url, role["href"]), cities, company="Яндекс")


def _profi(soup, url):
    for card in soup.select("a[class*='Vacancy_article'][href]"):
        target = urljoin(url, card["href"])
        dest = urlsplit(target)
        if dest.hostname != "yandex.ru" or not dest.path.startswith("/profi/hr/vacancies/"):
            continue
        label = card.select_one("[class*='Vacancy_title'], [class*='Vacancy_scope']")
        city = card.select_one("[class*='Vacancy_city'], [class*='Vacancy_cities'], [class*='Vacancy_location'], [class*='Vacancy_place']")
        company = card.select_one("[class*='Vacancy_company']")
        tags = [_text(tag).casefold() for tag in card.select("[class*='Vacancy_tag'], [class*='Vacancy_type']")]
        title = _text(label)
        if not label or not city or not (INTERN.search(title) or any(t in ("#стажировка", "стажировка") for t in tags)):
            continue
        yield _posting(
            title, target, _cities(_text(city)), company=_text(company),
            eligibility="Для участников олимпиады «Я — профессионал»",
        )


def _kaspersky(soup, url):
    for role in soup.select('a[data-testid="goto-vacancy-link"][href]'):
        if not re.fullmatch(r"/vacancy/\d+", role["href"]):
            continue
        card = role.find_parent(attrs={"data-testid": re.compile(r"^vacancy-\d+$")})
        if not card or not card.select_one('[data-testid="vacancy-tag-category-32628"]'):
            continue
        cities = _cities(" ".join(_text(city) for city in card.select('[data-testid^="vacancy-tag-city-"]')))
        yield _posting(_text(role), urljoin(url, role["href"]), cities, company="Лаборатория Касперского")


def listings_from_page(soup, url):
    parts = urlsplit(url)
    if parts.hostname == "career.habr.com" and parts.path.rstrip("/") == "/vacancies/stazher":
        postings = _habr(soup, url)
    elif parts.hostname == "yandex.ru" and parts.path.startswith("/jobs/vacancies"):
        postings = _yandex_jobs(soup, url)
    elif parts.hostname == "yandex.ru" and parts.path.rstrip("/") == "/profi/career":
        postings = _profi(soup, url)
    elif parts.hostname == "careers.kaspersky.ru" and parts.path.rstrip("/") == "/vacancies":
        postings = _kaspersky(soup, url)
    else:
        return []
    return [entry for entry in postings if entry]
