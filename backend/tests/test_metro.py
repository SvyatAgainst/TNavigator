import asyncio
from datetime import datetime, timedelta
from io import BytesIO

from pypdf import PdfWriter

from app.admission_parser import parse_document, parse_html
from app.metro_monitor import Scan, record_scan
from app.metro_sources import METROS, MetroSource, source_directory
from app.models import MetroSourceCheck
from app.directory import education_rows


def test_each_mvp_organization_has_an_official_source():
    education = education_rows()
    sources = source_directory(education)
    for city, count in zip(METROS, (310, 174)):
        rows = [r for r in education if r["region"] == city]
        assert len(rows) >= count
        assert all(r["id"] in sources and r["website"] for r in rows)


def test_conditions_from_html_preserve_source_year_and_program_variant():
    url = "https://example.org/admission/"
    html = """
    <title>Приёмная кампания 2027</title>
    <main>
      <h1>Поступление в бакалавриат</h1>
      <p>Приём заявлений завершается 20 июля 2027 года.</p>
      <p>Вступительные испытания: математика и русский язык.</p>
      <table>
       <tr><th>Код</th><th>Направление</th><th>Форма обучения</th><th>Стоимость, руб.</th><th>Количество мест</th></tr>
       <tr><td>09.03.04</td><td>Программная инженерия</td><td>Очно</td><td>190 000</td><td>20</td></tr>
       <tr><td>09.03.04</td><td>Программная инженерия</td><td>Заочно</td><td>85 000</td><td>10</td></tr>
      </table>
      <a href="/rules.pdf">Правила приёма 2027</a>
      <a href="/spiski.pdf">Списки абитуриентов</a>
      <a href="/test-answer.pdf">Ответы к демоверсии вступительных испытаний</a>
    </main>
    """
    parsed = parse_html(html, url, "university")
    assert parsed["year"] == 2027
    assert {fact["kind"] for fact in parsed["facts"]} >= {"deadline", "exams"}
    assert len(parsed["programs"]) == 2
    assert {field["value"] for p in parsed["programs"] for field in p["attributes"] if field["kind"] == "cost"} == {"190 000", "85 000"}
    assert [row["url"] for row in parsed["links"]] == ["https://example.org/rules.pdf"]
    assert parsed["programs"][0]["url"] == url


def test_pdf_change_is_detected_even_without_text_layer():
    def pdf(width):
        writer = PdfWriter()
        writer.add_blank_page(width=width, height=800)
        buffer = BytesIO()
        writer.write(buffer)
        return buffer.getvalue()

    url = "https://example.org/rules.pdf"
    before = parse_document(pdf(700), url, "college", "Правила приёма 2027")
    after = parse_document(pdf(710), url, "college", "Правила приёма 2027")
    now = datetime(2026, 12, 9)
    row = MetroSourceCheck(pages=[{**before, "requested": url}], changes=[])
    record_scan(row, ("conditions", [{**after, "requested": url}], True), now)
    assert row.pages[0]["year"] == 2027
    assert row.changes[0]["url"] == url
    assert row.changes[0]["kind"] == "document"
    assert row.next_check_at > now
    record_scan(row, ("unavailable", row.pages, False), now + timedelta(hours=3))
    assert row.observed_at == now and row.changes[0]["url"] == url


def test_previous_evidence_remains_visible_if_admissions_site_fails():
    url = "https://example.org/admission/"
    source = MetroSource("college:fixture", "college", "Колледж", ("Москва",), url)
    page = {
        **parse_html("<h1>Приёмная кампания 2027</h1><p>Приём заявлений завершается 20 июля.</p>", url, "college"),
        "requested": url,
        "checked_at": "2026-12-09T00:00:00Z",
    }
    scan = Scan(None, source, [page])
    scan.failures.add(url)
    assert scan.result() == ("unavailable", [page], False)


def test_job_posting_requires_real_city_and_removes_expired_listings():
    url = "https://example.org/internship/"
    html = """
    <script type="application/ld+json">
    [
      {"@type":"JobPosting","title":"Стажёр аналитик","validThrough":"2099-12-31","jobLocation":
        {"address":{"addressLocality":"Москва"}}},
      {"@type":"JobPosting","title":"Стажёр Python","validThrough":"2020-01-01","jobLocation":
        {"address":{"addressLocality":"Санкт-Петербург"}}},
      {"@type":"JobPosting","title":"Стажёр бухгалтер"},
      {"@type":"JobPosting","title":"Главный специалист","jobLocation":{"address":{"addressLocality":"Москва"}}}
    ]
    </script><h1>Стажировки</h1>"""
    result = parse_html(html, url, "career")
    assert result["postings"] == [{
        "title": "Стажёр аналитик", "url": url, "cities": ["Москва"],
        "date_posted": None, "valid_until": "2099-12-31",
    }]


def test_xlsx_admission_table_keeps_cost_and_places_per_program():
    from openpyxl import Workbook

    sheet = Workbook()
    sheet.active.append(["Код", "Направление", "Стоимость, руб.", "Количество мест"])
    sheet.active.append(["09.02.07", "Информационные системы", 150000, 30])
    file = BytesIO()
    sheet.save(file)
    data = parse_document(file.getvalue(), "https://example.org/admission.xlsx", "college", "Приём 2027")
    assert len(data["programs"]) == 1
    assert {field["kind"]: field["value"] for field in data["programs"][0]["attributes"]} == {
        "cost": "150000", "places": "30",
    }


def test_yandex_tracks_preserve_open_intake_and_do_not_guarantee_a_city():
    result = parse_html("""
    <main>
      <p>Офисы находятся в Москве и Санкт-Петербурге.</p>
      <div class="card-wrapper"><span>Набор открыт</span><h4>Бэкенд</h4></div>
      <div class="card-wrapper"><span>Набор закрыт</span><h4>Тестирование</h4></div>
    </main>
    """, "https://yandex.ru/yaintern/internship", "career")
    assert result["postings"] == [{
        "title": "Стажировка · Бэкенд", "url": "https://yandex.ru/yaintern/internship",
        "cities": ["Москва", "Санкт-Петербург"], "date_posted": None,
        "valid_until": None, "program_scope": True,
    }]


def test_registry_fallback_is_distinct_from_confirmed_admission_conditions():
    url = "https://example.org/admission/"
    registry = "https://monitoring.example.org/inst.php?id=1"
    scan = Scan(None, MetroSource("college:fixture","college","Колледж",("Москва",),url,reference_url=registry), [])
    scan.current[registry] = {
        **parse_html("<h1>Сведения об организации</h1>", registry, "college"),
        "reference": True, "requested": registry, "checked_at": "2026-12-10T00:00:00Z",
    }
    scan.successes.add(registry)
    assert scan.result() == ("reference_only", [scan.current[registry]], False)


def test_paid_section_from_official_home_and_no_shared_campus_fallback():
    class Reader:
        async def allowed_url(self, url, domains):
            return True

        async def get(self, url, domains, **kwargs):
            body = "<p>Стоимость обучения 150000 руб. в год.</p>" if "paid_edu" in url else "<h1>Колледж</h1>"
            return 200, url, body.encode(), {"content-type": "text/html", "encoding": "utf-8"}

    main = "https://example.org/"
    branch = "https://example.org/branch/"
    for url in (main, branch):
        scan = Scan(Reader(), MetroSource("college:fixture", "college", "Колледж", ("Москва",), url), [])
        asyncio.run(scan.run())
        assert (main + "sveden/paid_edu/" in scan.current) == (url == main)


def test_kaspersky_vacancy_keeps_explicit_city_and_category():
    result = parse_html("""
    <div data-testid="vacancy-42">
      <a data-testid="goto-vacancy-link" href="/vacancy/42">Стажёр аналитик</a>
      <span data-testid="vacancy-tag-category-32628">Стажировка</span>
      <span data-testid="vacancy-tag-city-25373">Москва</span>
    </div>
    <div data-testid="vacancy-43">
      <a data-testid="goto-vacancy-link" href="/vacancy/43">Инженер</a>
      <span data-testid="vacancy-tag-city-25373">Москва</span>
    </div>
    """, "https://careers.kaspersky.ru/vacancies?category=32628", "career")
    assert [row["url"] for row in result["postings"]] == ["https://careers.kaspersky.ru/vacancy/42"]


def test_robots_parser_uses_the_most_specific_rule():
    from protego import Protego

    robots = Protego.parse("User-agent: *\nDisallow: /\nAllow: /admission/\nDisallow: /admission/private/")
    assert robots.can_fetch("https://example.org/admission/index.html", "TNavigationCatalog")
    assert not robots.can_fetch("https://example.org/admission/private/index.html", "TNavigationCatalog")
    assert not robots.can_fetch("https://example.org/other.html", "TNavigationCatalog")


def test_habr_uses_city_and_publisher_from_public_card():
    url = "https://career.habr.com/vacancies/stazher"
    data = parse_html("""
    <div class="vacancy-card">
      <a class="vacancy-card__title-link" href="/vacancies/123">Стажёр аналитик</a>
      <div class="vacancy-card__company"><a href="/companies/example">Работодатель</a></div>
      <div class="vacancy-meta">Intern Санкт-Петербург</div>
      <time datetime="2026-12-10T09:00:00+03:00"></time>
    </div>
    <div class="vacancy-card">
      <a class="vacancy-card__title-link" href="/vacancies/456">Стажёр аналитик</a>
      <div class="vacancy-meta">Intern Московская область</div>
    </div>""", url, "career")
    assert len(data["postings"]) == 1
    assert data["postings"][0]["cities"] == ["Санкт-Петербург"]
    assert data["postings"][0]["company"] == "Работодатель"
    assert data["postings"][0]["url"] == "https://career.habr.com/vacancies/123"
