"""
Управляемый «Синтетический вуз» (Университет «Сириус-Тех») для живой демонстрации
автообновления правил и двусторонней перестройки плана на защите перед Т-Банком.
Отдаёт настоящую HTML-страницу приёмной комиссии (/synthetic-vuz),
которую парсит наш ИИ-агент мониторинга.
"""
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from .models import DemoState, Program, RuleSnapshot

SYNTHETIC_VERSIONS = {
    "v1": {
        "version": "v1",
        "label": "Версия 1 — Базовые правила приёма 2027",
        "updated_at": "2026-12-09",
        "deadline_date": "2027-07-20",
        "min_exam_score": 235,
        "annual_cost_rub": 0,
        "allowed_fgos": ["09.02.07", "09.02.06", "10.02.05"],
        "required_topics": [
            {"slug": "algorithms", "title": "Алгоритмы и структуры данных", "hours": 12, "is_mandatory": True},
            {"slug": "python_basics", "title": "Практика программирования на Python", "hours": 8, "is_mandatory": True},
            {"slug": "math_vi", "title": "Прикладная математика (ВИ)", "hours": 10, "is_mandatory": True},
            {"slug": "git_workflow", "title": "Git, GitHub и командная разработка", "hours": 4, "is_mandatory": False},
        ],
        "announcement": "Приём выпускников ИТ-колледжей по внутренним вступительным испытаниям (ВИ) без ЕГЭ. Базовый комплект: Python, Алгоритмы и Прикладная математика.",
        "bonus_note": "Приём по ВИ для профильных ФГОС (09.02.07, 09.02.06, 10.02.05) без ЕГЭ.",
    },
    "v2": {
        "version": "v2",
        "label": "Версия 2 — Добавлен обязательный модуль SQL и сдвинут дедлайн",
        "updated_at": "2026-12-12",
        "deadline_date": "2027-07-10",
        "min_exam_score": 235,
        "annual_cost_rub": 0,
        "allowed_fgos": ["09.02.07", "09.02.06", "10.02.05"],
        "required_topics": [
            {"slug": "algorithms", "title": "Алгоритмы и структуры данных", "hours": 12, "is_mandatory": True},
            {"slug": "python_basics", "title": "Практика программирования на Python", "hours": 8, "is_mandatory": True},
            {"slug": "math_vi", "title": "Прикладная математика (ВИ)", "hours": 10, "is_mandatory": True},
            {"slug": "sql_db", "title": "Базы данных и SQL (НОВОЕ ОБЯЗАТЕЛЬНОЕ ТРЕБОВАНИЕ)", "hours": 10, "is_mandatory": True},
            {"slug": "git_workflow", "title": "Git, GitHub и командная разработка", "hours": 4, "is_mandatory": False},
        ],
        "announcement": "ВНИМАНИЕ! С приёмной кампании 2027 введено новое обязательное вступительное испытание — практический кейс по Базам данных и SQL. Срок подачи предзаявок перенесён на 10 июля 2027 года, ориентир проходного балла повышен до 235.",
        "bonus_note": "ОБНОВЛЕНО: добавлен обязательный кейс по SQL/БД; дедлайн сдвинут на 10.07.2027; проходной балл 235.",
    },
    "v3": {
        "version": "v3",
        "label": "Версия 3 — Порог 260 и льгота за достижение",
        "updated_at": "2026-12-12",
        "deadline_date": "2027-07-10",
        "min_exam_score": 260,
        "annual_cost_rub": 0,
        "allowed_fgos": ["09.02.07", "09.02.06", "10.02.05"],
        "required_topics": [
            {"slug": "algorithms", "title": "Алгоритмы и структуры данных", "hours": 12, "is_mandatory": True},
            {"slug": "python_basics", "title": "Практика программирования на Python", "hours": 8, "is_mandatory": True},
            {"slug": "math_vi", "title": "Прикладная математика (ВИ)", "hours": 10, "is_mandatory": True},
            {"slug": "sql_db", "title": "Базы данных и SQL", "hours": 10, "is_mandatory": True},
            {"slug": "github_portfolio", "title": "Подтверждённый GitHub-проект (+10 баллов)", "hours": 6, "is_mandatory": False},
        ],
        "announcement": "ОБНОВЛЕНИЕ ПРАВИЛ: Проходной ориентир повышен до 260. Подтверждённый проект на GitHub или диплом перечневой олимпиады даёт 10 дополнительных баллов в сценарии стенда.",
        "bonus_note": "ОБНОВЛЕНО: проходной ориентир 260, до 10 дополнительных баллов за подтверждённое достижение.",
    },
}

def get_synthetic_version(db: Session) -> str:
    state = db.get(DemoState, "synthetic_version")
    if state:
        return state.value
    snapshot = (db.query(RuleSnapshot).join(Program).filter(Program.is_synthetic.is_(True))
                .order_by(RuleSnapshot.id.desc()).first())
    version = snapshot.extracted_json.get("synthetic_version") if snapshot else None
    return version if version in SYNTHETIC_VERSIONS else "v1"


def set_synthetic_version(db: Session, version: str) -> dict:
    state = db.get(DemoState, "synthetic_version")
    if state:
        state.value = version
    else:
        db.add(DemoState(key="synthetic_version", value=version))
    return SYNTHETIC_VERSIONS[version]


def render_synthetic_html(version: str) -> str:
    spec = SYNTHETIC_VERSIONS[version]
    topics_li = "\n".join(
        f'<li data-topic="{t["slug"]}" data-hours="{t["hours"]}" data-mandatory="{str(t["is_mandatory"]).lower()}">'
        f'<strong>{t["title"]}</strong> — {"Обязательно" if t["is_mandatory"] else "Рекомендуется"} ({t["hours"]} ч подготовки)</li>'
        for t in spec["required_topics"]
    )
    fgos_str = ", ".join(spec["allowed_fgos"])
    return f"""<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Университет Сириус-Тех — Правила приёма 2027 (СПО → Вуз)</title>
  <style>
    body {{ font-family: -apple-system, Arial, sans-serif; max-width: 820px; margin: 40px auto; padding: 0 20px; color: #161618; line-height: 1.5; }}
    .badge {{ display: inline-block; background: #ffda18; padding: 4px 12px; border-radius: 999px; font-weight: 700; font-size: 14px; }}
    .alert {{ background: #fff5ce; border-left: 4px solid #ffda18; padding: 14px 18px; border-radius: 10px; margin: 18px 0; }}
    .meta {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin: 20px 0; }}
    .card {{ border: 1px solid #d9dce1; border-radius: 12px; padding: 14px; }}
    @media (max-width: 550px) {{ .meta {{ grid-template-columns: 1fr; }} }}
    .muted {{ color: #666; font-size: 13px; }}
  </style>
</head>
<body data-version="{spec['version']}" data-deadline="{spec['deadline_date']}" data-min-score="{spec['min_exam_score']}" data-cost="{spec['annual_cost_rub']}" data-fgos="{fgos_str}">
  <main>
  <span class="badge">Учебный стенд «Синтетический вуз» ({spec['version'].upper()})</span>
  <h1>Университет «Сириус-Тех» — 09.03.04 Программная инженерия (СПО → Вуз)</h1>
  <p class="muted">Последнее обновление правил на сайте вуза: {spec['updated_at']} · сгенерировано {datetime.now(UTC).strftime('%H:%M:%S UTC')}</p>

  <div class="alert">
    <strong>Объявление приёмной комиссии:</strong> {spec['announcement']}
  </div>

  <div class="meta">
    <div class="card"><div class="muted">Дедлайн предзаявки</div><strong id="deadline">{spec['deadline_date']}</strong></div>
    <div class="card"><div class="muted">Проходной балл (ориентир)</div><strong id="min-score">{spec['min_exam_score']}</strong></div>
    <div class="card"><div class="muted">Стоимость (бюджет)</div><strong id="cost">{spec['annual_cost_rub']} ₽/год</strong></div>
  </div>

  <h2>Профильные специальности СПО (право поступления по ВИ без ЕГЭ)</h2>
  <p id="fgos-list">Допускаются выпускники колледжей по кодам ФГОС: <strong>{fgos_str}</strong>.</p>

  <h2>Обязательные и рекомендуемые модули вступительных испытаний</h2>
  <ul id="requirements-list">
    {topics_li}
  </ul>

  <p class="muted">Примечание: {spec['bonus_note']}</p>
  </main>
</body>
</html>"""
