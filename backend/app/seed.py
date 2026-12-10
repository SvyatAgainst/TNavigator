"""
Наполнение БД пилотным датасетом «Т-Навигация»:
- 18 канонических тем (Topic)
- 24 конкретных практических шага и курса Т-Образования (ActionTemplate)
- 16 пилотных программ (ИТ-колледжи, реальные госвузы, Синтетический вуз, стажировки Т-Банка, олимпиады + Педагогика)
- 3 демо-пользователя и пресеты «See it work»
"""
import hashlib
import json
from datetime import date
from sqlalchemy.orm import Session
from .models import (
    User, Profile, Topic, Program, ProgramRequirement,
    ActionTemplate, RuleSnapshot, Achievement, ProgramSourceCheck, utc_now
)
from .config import DEMO_ENABLED


def compute_rules_hash(payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


PILOT_LINKS = {
    "college-sirius-isp": (
        "https://siriuscollege.ru/applicants", "https://siriusuniversity.ru/admission/collegesirius/",
    ),
    "college-moscow-ksipt": (
        "https://www.ks54.ru/abiturientam", "https://www.ks54.ru/приемная-комиссия/",
    ),
    "college-kazan-ktits": (
        "https://mck-ktits.ru/abiturientu", "https://priem.mck-ktits.ru/",
    ),
    "tbank-intern-python": (
        "https://education.tbank.ru/start/", "https://education.tbank.ru/start/python/",
    ),
    "olymp-technocup": (
        "https://technocup.mail.ru/", "https://techno-cup.ru/",
    ),
    "t-edu-informatics-school": (
        "https://education.tbank.ru/school/algorithms-and-data-structures/", "https://education.tbank.ru/school/",
    ),
}



def seed_database(db: Session) -> None:
    if db.query(Topic).count() > 0:
        for program in db.query(Program).filter(Program.slug.in_(PILOT_LINKS)):
            previous, current = PILOT_LINKS[program.slug]
            if program.source_url == previous:
                program.source_url = current
                check = db.get(ProgramSourceCheck, program.id)
                if check:
                    db.delete(check)
        for user in db.query(User).filter(User.email.in_(("spo@tnavigation.ru", "school@tnavigation.ru", "parent@tnavigation.ru"))):
            if user.password_hash:
                user.password_hash = ""
        db.commit()
        return

    # 1. Канонический словарь тем (Topic Graph)
    topics_spec = [
        ("python_basics", "Python: основы и структуры данных", "ИТ и связь", 8, "Синтаксис Python, коллекции, функции, работа с файлами и JSON."),
        ("oop_arch", "ООП и чистая архитектура кода", "ИТ и связь", 8, "Классы, модульность, обработка ошибок, типовые паттерны."),
        ("algorithms", "Алгоритмы и структуры данных", "ИТ и связь", 12, "Сложность O(n), сортировки, бинарный поиск, графы и динамическое программирование."),
        ("sql_db", "Базы данных и SQL", "ИТ и связь", 10, "Реляционные модели, JOIN, индексы, транзакции и проектирование схем."),
        ("web_html_css_js", "Веб-разработка: HTML, CSS, JavaScript", "ИТ и связь", 10, "Адаптивная вёрстка, DOM, события, асинхронный fetch API."),
        ("react_frontend", "Frontend на React и TypeScript", "ИТ и связь", 10, "Компоненты, хуки, состояние, типизация и работа с REST API."),
        ("git_workflow", "Git, GitHub и командная разработка", "ИТ и связь", 4, "Ветки, Pull Request, оформление README и публикация пет-проектов."),
        ("qa_testing", "Тестирование ПО и автоматизация (QA)", "ИТ и связь", 6, "Чек-листы, баг-репорты, unit-тесты на pytest и тестирование API."),
        ("math_vi", "Прикладная математика для ВИ и ЕГЭ", "ИТ и связь", 10, "Дискретная математика, логика, комбинаторика и основы анализа."),
        ("informatics_oge_ege", "Информатика: логика, системы счисления и программирование", "ИТ и связь", 10, "Алгебра логики, системы счисления, рекурсия и обработка файлов."),
        ("russian_exam", "Русский язык (ВИ / ЕГЭ)", "Общее", 6, "Нормы речи, структура сочинения и тестовая часть."),
        ("gpa_audit", "Средний балл аттестата и документы в приёмную", "Организация", 3, "Расчёт среднего балла, план исправления 2–3 профильных предметов и чек-лист документов."),
        ("github_portfolio", "Упаковка портфолио и pet-проекта", "Карьера", 6, "Сборка 1–2 показательных проектов с демо, документацией и тегами навыков."),
        ("interview_prep", "Резюме и тренировка технического собеседования", "Карьера", 5, "Структура резюме стажёра, разбор типовых задач и лайвкодинга."),
        ("olymp_practice", "Решение олимпиадных задач прошлых лет", "ИТ и связь", 10, "Тайм-менеджмент на туре, разбор отборочных и заключительных этапов."),
        ("pedagogy_methods", "Методика преподавания и проектирование урока", "Педагогика", 8, "Структура занятия, вовлечение учеников и оценка результатов."),
        ("child_psychology", "Возрастная психология и коммуникация", "Педагогика", 6, "Особенности развития детей и мягкое разрешение конфликтных ситуаций."),
        ("public_speaking", "Публичная речь и презентация проектов", "Общее", 4, "Уверенное объяснение сложных идей и ответы на вопросы комиссии."),
    ]

    topic_map: dict[str, Topic] = {}
    for slug, title, cat, hours, desc in topics_spec:
        t = Topic(slug=slug, title=title, category=cat, base_hours=hours, description=desc)
        db.add(t)
        db.flush()
        topic_map[slug] = t

    # 2. Конкретные практические задания и курсы Т-Образования (ActionTemplate)
    # Решает UX-дефект photo_2: никаких абстрактных «сделай какой-нибудь проект»!
    actions_spec = [
        ("python_basics", "Собери консольного Telegram/CLI-бота на Python (API + JSON)", "mini_project", 8,
         "Репозиторий на GitHub с рабочим ботом расчёта расписания/аттестата и README — засчитывается в портфолио ИТ-колледжей и Т-Образования.",
         "https://education.tbank.ru/", True),
        ("oop_arch", "Спроектируй мини-сервис трекера задач на классах Python + тесты", "mini_project", 8,
         "Модульный проект из 3–4 классов с обработкой ошибок — напрямую закрывает практическую часть ВИ в ИТ-вузах.",
         "https://education.tbank.ru/academy/", True),
        ("algorithms", "Курс Т-Образования «Алгоритмы и структуры данных» (базовый блок)", "t_edu_course", 12,
         "Решённые 20 базовых задач на сортировки, бинарный поиск и графы — единая база для ВИ вузов и отбора на стажировку Т-Банка.",
         "https://education.tbank.ru/school/informatics/", True),
        ("sql_db", "Практикум SQL: спроектируй схему БД «Приёмная комиссия» и 10 запросов", "mini_project", 10,
         "SQL-скрипт с таблицами, JOIN, GROUP BY и индексами (SQLite/PostgreSQL) — типовой кейс внутренних испытаний и бэкенд-стажировок.",
         "https://education.tbank.ru/academy/backend/", True),
        ("web_html_css_js", "Сверстай адаптивный калькулятор среднего балла аттестата (HTML/CSS/JS)", "mini_project", 10,
         "Живая страница на GitHub Pages с мобильной версией и расчётом балла в реальном времени.",
         "https://developer.mozilla.org/ru/", False),
        ("react_frontend", "Собери SPA-витрину ИТ-программ на React + TypeScript с фильтрами", "mini_project", 10,
         "Рабочий проект с типизацией и fetch к JSON API — сильный кейс для отклика на Frontend-стажировку.",
         "https://education.tbank.ru/academy/frontend/", True),
        ("git_workflow", "Настрой Git-репозиторий: ветки, Pull Request, .gitignore и README", "practice", 4,
         "Аккуратный публичный профиль GitHub с описанием стека и скриншотами — проверяется рекрутерами и нашим ИБ-контуром.",
         "https://github.com/", False),
        ("qa_testing", "Напиши 8 автотестов API на pytest и оформи 3 баг-репорта", "mini_project", 6,
         "Набор зелёных тестов в репозитории — готовое портфолио для старта в QA-инженерии.",
         "https://education.tbank.ru/academy/qa/", True),
        ("math_vi", "Разбор 5 вариантов вступительного испытания по прикладной математике", "practice", 10,
         "Конспект формул комбинаторики/логики и 5 прорешанных демо-вариантов ВИ с разбором ошибок.",
         "https://education.tbank.ru/school/", True),
        ("informatics_oge_ege", "Тренажёр Т-Образования «Информатика решает» (ОГЭ/ЕГЭ-блок)", "t_edu_course", 10,
         "Закрыты ключевые типы заданий на программирование и логику — буст баллов в колледж и вуз.",
         "https://education.tbank.ru/school/informatics/", True),
        ("russian_exam", "Прорешай 3 демо-варианта ВИ/ЕГЭ по русскому языку + шаблон сочинения", "practice", 6,
         "Готовый чек-лист аргументов и проверенная тестовая часть без потери лёгких баллов.",
         "https://fipi.ru/", False),
        ("gpa_audit", "Посчитай средний балл аттестата и наметь 3 предмета для улучшения", "admin_step", 3,
         "Зафиксирован целевой средний балл и перечень документов (аттестат, медсправка 086/у, СНИЛС, фото).",
         "https://www.gosuslugi.ru/", False),
        ("github_portfolio", "Оформи 2 ключевых проекта на GitHub с демо-ссылкой и тегами навыков", "mini_project", 6,
         "Две проверенные карточки проектов в портфолио — дают +10% к конверсии откликов и дополнительные баллы в части вузов.",
         "https://github.com/", False),
        ("interview_prep", "Собери резюме стажёра на 1 страницу и пройди 2 пробных лайвкодинга", "practice", 5,
         "Готовое PDF-резюме + отработанные ответы о своих проектах и сложности алгоритмов.",
         "https://www.tbank.ru/career/it/education/", True),
        ("olymp_practice", "Реши архив отборочного тура «Технокубка» / ВсОШ за последние 2 года", "practice", 10,
         "Понимание формата задач и критериев проверки для выхода на диплом с льготой при поступлении.",
         "https://olimpiada.ru/", False),
        ("pedagogy_methods", "Спроектируй конспект мини-урока на 15 минут с интерактивом", "mini_project", 8,
         "Готовый план занятия с целью, 3 заданиями и критериями оценки — полезно на творческом собеседовании в педколледж.",
         "https://education.tbank.ru/", False),
        ("child_psychology", "Разбери 5 педагогических кейсов по адаптации и мотивации учеников", "practice", 6,
         "Короткие структурированные разборы кейсов для вступительного собеседования.",
         "https://postupi.online/", False),
        ("public_speaking", "Подготовь 3-минутную презентацию своего учебного проекта", "practice", 4,
         "Отрепетированный питч проекта для защиты перед комиссией или на хакатоне.",
         "https://siriuscollege.ru/", False),
    ]

    for slug, title, atype, hours, deliverable, url, is_tb in actions_spec:
        db.add(ActionTemplate(
            topic_id=topic_map[slug].id,
            title=title,
            action_type=atype,
            hours=hours,
            deliverable=deliverable,
            url=url,
            is_tbank_eco=is_tb,
        ))
    db.flush()

    # 3. Каталог 16 программ (Колледжи + Госвузы + Синтетический вуз + Т-Банк Стажировки/Курсы + Олимпиады + Педагогика)
    # Дедлайны подобраны относительно текущей даты 9 декабря 2026:
    # - Весенний отбор/этап (март–апрель 2027) и летняя приёмная кампания (июль–август 2027)
    programs_spec = [
        # --- ИТ-КОЛЛЕДЖИ (Школа -> СПО) ---
        {
            "slug": "college-sirius-isp",
            "type": "college",
            "title": "09.02.07 Информационные системы и программирование",
            "institution": "ИТ-Колледж «Сириус»",
            "industry": "ИТ и связь",
            "city": "Сириус (Сочи)",
            "format": "Очно",
            "allowed_roles": ["school"],
            "allowed_fgos": [],
            "min_grade": 7, "max_grade": 9,
            "min_gpa": 4.6, "min_exam_score": None,
            "annual_cost_rub": 0, "living_cost_10m_rub": 180000,
            "budget_places": 125,
            "deadline_date": date(2027, 8, 15),
            "benefit_note": "Бюджетные места + проектная практика с партнёрами (Т-Банк, ВК, Росатом). Поступление по конкурсу аттестатов.",
            "summary": "Флагманский ИТ-колледж в Сириусе с упором на Python, алгоритмы и реальные кейсы уже со 2 курса.",
            "source_url": PILOT_LINKS["college-sirius-isp"][1],
            "is_tbank_eco": True,
            "reqs": [
                ("gpa_audit", True, 3, "Средний балл аттестата от 4.6"),
                ("python_basics", True, 8, "Базовая подготовка по программированию"),
                ("informatics_oge_ege", True, 10, "ОГЭ по информатике на «5»"),
                ("git_workflow", False, 4, "Плюс на собеседовании и в проектной школе"),
            ],
        },
        {
            "slug": "college-moscow-ksipt",
            "type": "college",
            "title": "09.02.07 Информационные системы и программирование (бюджет)",
            "institution": "Колледж связи №54 / КСИПТ (Москва)",
            "industry": "ИТ и связь",
            "city": "Москва",
            "format": "Очно",
            "allowed_roles": ["school"],
            "allowed_fgos": [],
            "min_grade": 7, "max_grade": 9,
            "min_gpa": 4.45, "min_exam_score": None,
            "annual_cost_rub": 0, "living_cost_10m_rub": 95000,
            "budget_places": 150,
            "deadline_date": date(2027, 8, 15),
            "benefit_note": "Бюджет по среднему баллу аттестата после 9 класса; профильный код ФГОС 09.02.07 открывает ВИ в вузах.",
            "summary": "Сильная база веб-разработки и программирования с высокой долей бюджетных мест в Москве.",
            "source_url": PILOT_LINKS["college-moscow-ksipt"][1],
            "reqs": [
                ("gpa_audit", True, 3, "Конкурс аттестатов (ориентир 4.45+)"),
                ("informatics_oge_ege", True, 10, "Уверенный ОГЭ по информатике"),
                ("web_html_css_js", True, 10, "База веб-вёрстки и JS"),
            ],
        },
        {
            "slug": "college-kazan-ktits",
            "type": "college",
            "title": "09.02.07 Программирование и веб-технологии",
            "institution": "МЦК-КТИТС (Казань)",
            "industry": "ИТ и связь",
            "city": "Казань",
            "format": "Очно",
            "allowed_roles": ["school"],
            "allowed_fgos": [],
            "min_grade": 7, "max_grade": 9,
            "min_gpa": 4.35, "min_exam_score": None,
            "annual_cost_rub": 0, "living_cost_10m_rub": 120000,
            "budget_places": 100,
            "deadline_date": date(2027, 8, 15),
            "benefit_note": "Бюджетные места + лаборатории WorldSkills/Профессионалы; общежитие для иногородних.",
            "summary": "Один из лучших региональных ИТ-техникумов Поволжья с сильной практикой.",
            "source_url": PILOT_LINKS["college-kazan-ktits"][1],
            "reqs": [
                ("gpa_audit", True, 3, "Средний балл аттестата от 4.35"),
                ("python_basics", True, 8, "Стартовый проект на Python"),
                ("web_html_css_js", False, 10, "Основы фронтенда"),
            ],
        },
        {
            "slug": "college-moscow-commercial",
            "type": "college",
            "title": "09.02.07 Разработка ПО (договорная группа, партнёр)",
            "institution": "Колледж цифровых технологий (Москва)",
            "industry": "ИТ и связь",
            "city": "Москва",
            "format": "Очно",
            "allowed_roles": ["school"],
            "allowed_fgos": [],
            "min_grade": 7, "max_grade": 11,
            "min_gpa": 3.7, "min_exam_score": None,
            "annual_cost_rub": 195000, "living_cost_10m_rub": 95000,
            "budget_places": 0,
            "deadline_date": date(2027, 8, 25),
            "benefit_note": "Запасной платный вариант при среднем балле от 3.7. Партнёрское предложение (не занижает бюджетные варианты).",
            "summary": "Коммерческая программа с гарантированным зачислением по договору и практикой в ИТ-компаниях.",
            "source_url": "https://example.org/digital-college-rules",
            "is_partner": True,
            "reqs": [
                ("gpa_audit", True, 3, "Аттестат от 3.7"),
                ("python_basics", True, 8, "Вводный трек Python"),
                ("git_workflow", False, 4, "Публикация учебных работ"),
            ],
        },

        # --- СИНТЕТИЧЕСКИЙ ВУЗ (Главный стенд для живой защиты перед Т-Банком!) ---
        {
            "slug": "synthetic-sirius-tech",
            "type": "vuz_vi",
            "title": "09.03.04 Программная инженерия (СПО → Вуз по ВИ)",
            "institution": "Университет «Сириус-Тех» [Синтетический источник]",
            "industry": "ИТ и связь",
            "city": "Сириус (Сочи)",
            "format": "Очно / Гибрид",
            "allowed_roles": ["spo"],
            "allowed_fgos": ["09.02.07", "09.02.06", "10.02.05"],
            "min_grade": None, "max_grade": None,
            "min_gpa": 4.0, "min_exam_score": 235,
            "annual_cost_rub": 0, "living_cost_10m_rub": 190000,
            "budget_places": 45,
            "deadline_date": date(2027, 7, 20),
            "benefit_note": "Управляемый тестовый источник для живого демо: приём по ВИ для профильных ФГОС (09.02.07, 09.02.06, 10.02.05) без ЕГЭ.",
            "summary": "Стенд для проверки ИИ-агента: изменяем правила приёма прямо на защите и видим автоперестройку маршрута без потери прогресса.",
            "source_url": "/synthetic-vuz",
            "is_synthetic": True,
            "reqs": [
                ("algorithms", True, 12, "ВИ №1: Алгоритмы и структуры данных"),
                ("python_basics", True, 8, "ВИ №1: Практика программирования на Python"),
                ("math_vi", True, 10, "ВИ №2: Прикладная математика"),
                ("git_workflow", False, 4, "Портфолио для собеседования"),
            ],
        },

        # --- РЕАЛЬНЫЕ ГОСВУЗЫ (СПО -> Вуз по ВИ и по ЕГЭ) ---
        {
            "slug": "vuz-mirea-vi",
            "type": "vuz_vi",
            "title": "09.03.04 Программная инженерия (внутренние испытания СПО)",
            "institution": "РТУ МИРЭА (Москва)",
            "industry": "ИТ и связь",
            "city": "Москва",
            "format": "Очно",
            "allowed_roles": ["spo"],
            "allowed_fgos": ["09.02.07", "09.02.06", "10.02.05"],
            "min_grade": None, "max_grade": None,
            "min_gpa": 4.1, "min_exam_score": 252,
            "annual_cost_rub": 0, "living_cost_10m_rub": 140000,
            "budget_places": 90,
            "deadline_date": date(2027, 7, 15),
            "benefit_note": "Для профильных специальностей ИТ-СПО действуют внутренние вступительные испытания (математика в ИТ + информационные технологии + русский).",
            "summary": "Крупнейший бюджетный набор по программной инженерии с понятной программой ВИ для выпускников колледжей.",
            "source_url": "https://priem.mirea.ru/guide",
            "reqs": [
                ("algorithms", True, 12, "Общая тема: алгоритмы и структуры данных"),
                ("math_vi", True, 10, "ВИ: Прикладная математика в ИТ"),
                ("oop_arch", True, 8, "ВИ: Основы проектирования ПО"),
                ("russian_exam", True, 6, "ВИ: Русский язык"),
            ],
        },
        {
            "slug": "vuz-itmo-ege",
            "type": "vuz_ege",
            "title": "09.03.02 Информационные системы и технологии (ЕГЭ / БВИ)",
            "institution": "Университет ИТМО (Санкт-Петербург)",
            "industry": "ИТ и связь",
            "city": "Санкт-Петербург",
            "format": "Очно",
            "allowed_roles": ["school", "spo"],
            "allowed_fgos": ["09.02.07", "09.02.06", "10.02.05", "38.02.01", "54.02.01"],
            "min_grade": 9, "max_grade": 11,
            "min_gpa": 4.5, "min_exam_score": 284,
            "annual_cost_rub": 0, "living_cost_10m_rub": 175000,
            "budget_places": 110,
            "deadline_date": date(2027, 7, 25),
            "benefit_note": "Запасной/топовый путь через ЕГЭ или олимпиаду БВИ (Технокубок, ВсОШ). Подходит даже при непрофильном коде СПО.",
            "summary": "Один из сильнейших ИТ-вузов РФ; поступление через ЕГЭ (информатика + профильная математика + русский) или олимпиадную льготу.",
            "source_url": "https://abit.itmo.ru/bachelor",
            "reqs": [
                ("informatics_oge_ege", True, 10, "ЕГЭ Информатика (цель 90+)"),
                ("math_vi", True, 10, "ЕГЭ Профильная математика"),
                ("algorithms", True, 12, "Олимпиадная и алгоритмическая база"),
                ("russian_exam", True, 6, "ЕГЭ Русский язык"),
            ],
        },
        {
            "slug": "vuz-kfu-vi",
            "type": "vuz_vi",
            "title": "09.03.03 Прикладная информатика (СПО → Вуз по ВИ)",
            "institution": "Казанский федеральный университет (КФУ)",
            "industry": "ИТ и связь",
            "city": "Казань",
            "format": "Очно",
            "allowed_roles": ["spo"],
            "allowed_fgos": ["09.02.07", "09.02.06", "10.02.05"],
            "min_grade": None, "max_grade": None,
            "min_gpa": 4.0, "min_exam_score": 238,
            "annual_cost_rub": 0, "living_cost_10m_rub": 125000,
            "budget_places": 60,
            "deadline_date": date(2027, 7, 15),
            "benefit_note": "Бюджетный трек для выпускников ИТ-колледжей Поволжья + общежитие в Деревне Универсиады.",
            "summary": "Сбалансированная программа по разработке и базам данных с доступными внутренними испытаниями.",
            "source_url": "https://admissions.kpfu.ru/",
            "reqs": [
                ("python_basics", True, 8, "ВИ: Основы алгоритмизации и Python"),
                ("sql_db", True, 10, "ВИ: Основы баз данных и SQL"),
                ("math_vi", True, 10, "ВИ: Прикладная математика"),
                ("russian_exam", True, 6, "ВИ: Русский язык"),
            ],
        },
        {
            "slug": "vuz-commercial-partner",
            "type": "vuz_vi",
            "title": "09.03.04 Разработка цифровых продуктов (договор, партнёр)",
            "institution": "Центральный университет / Партнёрский ИТ-вуз (Москва)",
            "industry": "ИТ и связь",
            "city": "Москва",
            "format": "Очно",
            "allowed_roles": ["school", "spo"],
            "allowed_fgos": ["09.02.07", "09.02.06", "10.02.05", "54.02.01"],
            "min_grade": 10, "max_grade": 11,
            "min_gpa": 4.0, "min_exam_score": 210,
            "annual_cost_rub": 420000, "living_cost_10m_rub": 160000,
            "budget_places": 0,
            "deadline_date": date(2027, 8, 10),
            "benefit_note": "Гранты до 100% за олимпиады и портфолио; образовательный кредит с господдержкой. Маркировка: коммерческий партнёр.",
            "summary": "Современная прикладная программа с менторами из индустрии и возможностью гранта за портфолио.",
            "source_url": "https://centraluniversity.ru/",
            "is_partner": True,
            "is_tbank_eco": True,
            "reqs": [
                ("algorithms", True, 12, "Вступительный трек по алгоритмам"),
                ("github_portfolio", True, 6, "Портфолио на грантовый конкурс"),
                ("math_vi", True, 10, "Математическая логика"),
            ],
        },

        # --- СТАЖИРОВКИ И КУРСЫ Т-ОБРАЗОВАНИЯ ---
        {
            "slug": "tbank-intern-python",
            "type": "internship",
            "title": "Т-Банк Старт: оплачиваемая стажировка Python Backend",
            "institution": "Т-Банк (Т-Образование)",
            "industry": "ИТ и связь",
            "city": "Москва",
            "format": "Удалённо / Гибрид",
            "allowed_roles": ["spo"],
            "allowed_fgos": ["09.02.07", "09.02.06", "10.02.05"],
            "min_grade": None, "max_grade": None,
            "min_gpa": None, "min_exam_score": None,
            "annual_cost_rub": 0, "living_cost_10m_rub": 0,
            "budget_places": 80,
            "deadline_date": date(2027, 3, 20),  # Весенняя волна — в связке с Сириус-Тех идеальный тест на общие темы!
            "benefit_note": "Бесплатный отбор + оплата стажировки + гибкий график от 20 ч/нед. Общие темы с ВИ вузов: Алгоритмы, Python, SQL.",
            "summary": "Реальные продуктовые задачи в командах Т-Банка с ментором и возможностью перехода в штат.",
            "source_url": PILOT_LINKS["tbank-intern-python"][1],
            "is_tbank_eco": True,
            "reqs": [
                ("algorithms", True, 12, "Онлайн-контест на алгоритмы (общая тема с вузами!)"),
                ("python_basics", True, 8, "Уверенный Python 3 (общая тема с вузами!)"),
                ("oop_arch", True, 8, "Архитектура сервисов и ООП"),
                ("github_portfolio", True, 6, "1–2 pet-проекта на GitHub"),
                ("interview_prep", False, 5, "Подготовка к техническому интервью"),
            ],
        },
        {
            "slug": "tbank-intern-frontend",
            "type": "internship",
            "title": "Т-Банк Старт: стажировка Frontend (React + TypeScript)",
            "institution": "Т-Банк (Т-Образование)",
            "industry": "ИТ и связь",
            "city": "Москва",
            "format": "Удалённо / Гибрид",
            "allowed_roles": ["spo"],
            "allowed_fgos": ["09.02.07", "54.02.01"],
            "min_grade": None, "max_grade": None,
            "min_gpa": None, "min_exam_score": None,
            "annual_cost_rub": 0, "living_cost_10m_rub": 0,
            "budget_places": 50,
            "deadline_date": date(2027, 4, 15),
            "benefit_note": "Оплачиваемая стажировка с ментором для студентов СПО и вузов; удалённый формат доступен из любого города.",
            "summary": "Разработка интерфейсов экосистемы Т-Банка на React/TypeScript.",
            "source_url": "https://education.tbank.ru/start/frontend/",
            "is_tbank_eco": True,
            "reqs": [
                ("web_html_css_js", True, 10, "HTML5, CSS, современный JS"),
                ("react_frontend", True, 10, "React + TypeScript"),
                ("git_workflow", True, 4, "Git и Code Review"),
                ("github_portfolio", True, 6, "Демо-проект на GitHub"),
            ],
        },
        {
            "slug": "t-edu-informatics-school",
            "type": "course",
            "title": "Бесплатный курс «Алгоритмы и Python для школьников»",
            "institution": "Т-Образование",
            "industry": "ИТ и связь",
            "city": "Онлайн (вся РФ)",
            "format": "Удалённо",
            "allowed_roles": ["school", "spo"],
            "allowed_fgos": [],
            "min_grade": 7, "max_grade": 11,
            "min_gpa": None, "min_exam_score": None,
            "annual_cost_rub": 0, "living_cost_10m_rub": 0,
            "budget_places": 500,
            "deadline_date": date(2027, 5, 1),
            "benefit_note": "100% бесплатно; органично закрывает темы Python и Алгоритмы для колледжа, олимпиад и будущего вуза.",
            "summary": "Системная бесплатная подготовка от преподавателей Т-Образования с автоматической проверкой задач.",
            "source_url": "https://education.tbank.ru/school/",
            "is_tbank_eco": True,
            "reqs": [
                ("python_basics", True, 8, "Входной уровень Python"),
                ("algorithms", True, 12, "Базовые алгоритмы"),
            ],
        },
        {
            "slug": "yandex-intern-backend",
            "type": "internship",
            "title": "Яндекс Стажировка: Backend-разработка (весна/лето 2027)",
            "institution": "Яндекс Образование",
            "industry": "ИТ и связь",
            "city": "Москва",
            "format": "Гибрид / Офис",
            "allowed_roles": ["spo"],
            "allowed_fgos": ["09.02.07", "09.02.06"],
            "min_grade": None, "max_grade": None,
            "min_gpa": None, "min_exam_score": None,
            "annual_cost_rub": 0, "living_cost_10m_rub": 0,
            "budget_places": 60,
            "deadline_date": date(2027, 4, 30),
            "benefit_note": "Оплачиваемая стажировка; сильный акцент на алгоритмическую секцию и SQL.",
            "summary": "Высоконагруженные бэкенд-сервисы и строгий алгоритмический отбор.",
            "source_url": "https://yandex.ru/yaintern/",
            "reqs": [
                ("algorithms", True, 12, "Обязательный алгоритмический контест"),
                ("sql_db", True, 10, "Работа с реляционными БД"),
                ("python_basics", True, 8, "Чистый код на Python/C++"),
                ("interview_prep", True, 5, "Алгоритмическая секция"),
            ],
        },

        # --- ОЛИМПИАДЫ ---
        {
            "slug": "olymp-technocup",
            "type": "olympiad",
            "title": "Олимпиада «Технокубок» по программированию (Перечень РСОШ, I уровень)",
            "institution": "МГТУ им. Баумана / МФТИ / VK",
            "industry": "ИТ и связь",
            "city": "Онлайн (вся РФ)",
            "format": "Удалённо / Очный финал",
            "allowed_roles": ["school"],
            "allowed_fgos": [],
            "min_grade": 8, "max_grade": 11,
            "min_gpa": None, "min_exam_score": None,
            "annual_cost_rub": 0, "living_cost_10m_rub": 0,
            "budget_places": 300,
            "deadline_date": date(2027, 2, 20),
            "benefit_note": "Реальная льгота БВИ или 100 баллов ЕГЭ по информатике в топовых вузах (ИТМО, МФТИ, МИРЭА) при подтверждении диплома в реестре РСОШ.",
            "summary": "Перечневая олимпиада I уровня — лучший ускоритель поступления для сильных школьников.",
            "source_url": "https://techno-cup.ru/",
            "reqs": [
                ("python_basics", True, 8, "Быстрая реализация на Python/C++"),
                ("algorithms", True, 12, "Олимпиадные алгоритмы"),
                ("olymp_practice", True, 10, "Прорешивание прошлых раундов"),
            ],
        },

        # --- ПЕДАГОГИКА (2-я ветка для доказательства мультиотраслевого масштаба, как в Figma!) ---
        {
            "slug": "college-pedagogy-moscow",
            "type": "college",
            "title": "44.02.02 Преподавание в начальных классах (бюджет)",
            "institution": "Московский педагогический колледж (МПК)",
            "industry": "Педагогика",
            "city": "Москва",
            "format": "Очно",
            "allowed_roles": ["school"],
            "allowed_fgos": [],
            "min_grade": 7, "max_grade": 9,
            "min_gpa": 4.3, "min_exam_score": None,
            "annual_cost_rub": 0, "living_cost_10m_rub": 95000,
            "budget_places": 140,
            "deadline_date": date(2027, 8, 15),
            "benefit_note": "Бюджет после 9 класса по аттестату; код ФГОС 44.02.02 даёт право на ВИ в педвузах.",
            "summary": "Практико-ориентированный колледж с педагогической практикой в школах со 2 курса.",
            "source_url": "https://mpk.mskobr.ru/",
            "reqs": [
                ("gpa_audit", True, 3, "Средний балл аттестата от 4.3"),
                ("pedagogy_methods", True, 8, "Пробный мини-урок и методика"),
                ("child_psychology", True, 6, "Возрастная психология"),
            ],
        },
        {
            "slug": "vuz-mpgu-pedagogy-vi",
            "type": "vuz_vi",
            "title": "44.03.01 Педагогическое образование (СПО → Вуз по ВИ)",
            "institution": "МПГУ (Москва)",
            "industry": "Педагогика",
            "city": "Москва",
            "format": "Очно",
            "allowed_roles": ["spo"],
            "allowed_fgos": ["44.02.02", "44.02.01"],
            "min_grade": None, "max_grade": None,
            "min_gpa": 4.0, "min_exam_score": 215,
            "annual_cost_rub": 0, "living_cost_10m_rub": 130000,
            "budget_places": 75,
            "deadline_date": date(2027, 7, 15),
            "benefit_note": "Профильные ВИ для выпускников педколледжей (44.02.02 / 44.02.01) без сдачи ЕГЭ.",
            "summary": "Ведущий педагогический вуз с бюджетными местами и внутренними испытаниями после СПО.",
            "source_url": "https://mpgu.su/postuplenie/",
            "reqs": [
                ("pedagogy_methods", True, 8, "ВИ: Основы педагогики"),
                ("child_psychology", True, 6, "ВИ: Психология обучения"),
                ("russian_exam", True, 6, "ВИ: Русский язык"),
                ("public_speaking", False, 4, "Уверенная защита проектов"),
            ],
        },
    ]

    for p in programs_spec:
        if not DEMO_ENABLED and (p.get("is_synthetic") or p["slug"] in {"college-moscow-commercial", "vuz-commercial-partner"}):
            continue
        reqs = p.pop("reqs")
        rules_payload = {
            "deadline_date": p["deadline_date"].isoformat(),
            "min_gpa": p["min_gpa"],
            "min_exam_score": p["min_exam_score"],
            "annual_cost_rub": p["annual_cost_rub"],
            "allowed_fgos": p["allowed_fgos"],
            "topics": [r[0] for r in reqs],
        }
        r_hash = compute_rules_hash(rules_payload)
        prog = Program(
            **p,
            last_checked_at=utc_now(),
            rules_hash=r_hash,
        )
        db.add(prog)
        db.flush()

        for topic_slug, mandatory, hours, note in reqs:
            db.add(ProgramRequirement(
                program_id=prog.id,
                topic_id=topic_map[topic_slug].id,
                is_mandatory=mandatory,
                required_hours=hours,
                note=note,
            ))

        db.add(RuleSnapshot(
            program_id=prog.id,
            checked_at=utc_now(),
            rules_hash=r_hash,
            extracted_json=rules_payload,
            diff_summary="Первичная верификация официального источника",
            parser_mode="seed",
        ))

    if not DEMO_ENABLED:
        db.commit()
        return

    # 4. Демо-аккаунты (для быстрого входа и пресетов «See it work»)
    demo_spo = User(
        email="spo@tnavigation.ru",
        password_hash="",
        display_name="Артём (СПО)",
        role="spo",
    )
    demo_school = User(
        email="school@tnavigation.ru",
        password_hash="",
        display_name="Александра (9 класс)",
        role="school",
    )
    demo_parent = User(
        email="parent@tnavigation.ru",
        password_hash="",
        display_name="Елена (Родитель)",
        role="parent",
    )
    db.add_all([demo_spo, demo_school, demo_parent])
    db.flush()

    p_spo = Profile(
        user_id=demo_spo.id,
        label="Артём · 3 курс ИТ-колледжа (09.02.07)",
        role="spo",
        grade=None,
        fgos_code="09.02.07",
        fgos_name="Информационные системы и программирование",
        industry="ИТ и связь",
        target_profession="Python-разработчик",
        goal_mode="combo",
        city="Москва",
        format_pref="Любой",
        gpa=4.4,
        budget_rub=0,
        hours_per_week=5,
        target_year=2027,
        interests=["Технический", "Аналитический"],
        skills=["Python базовый", "HTML/CSS"],
    )
    p_school = Profile(
        user_id=demo_school.id,
        parent_user_id=demo_parent.id,
        label="Александра · 9 класс (ИТ-колледж)",
        role="school",
        grade=9,
        industry="ИТ и связь",
        target_profession="Веб-разработчик",
        goal_mode="college",
        city="Москва",
        format_pref="Очно",
        gpa=4.55,
        budget_rub=0,
        hours_per_week=5,
        target_year=2027,
        interests=["Технический"],
        skills=["Начинаю с нуля"],
    )
    p_sibling = Profile(
        user_id=None,
        parent_user_id=demo_parent.id,
        label="Максим · 10 класс (Вуз / Педагогика или ИТ)",
        role="school",
        grade=10,
        industry="Педагогика",
        target_profession="Учитель-предметник",
        goal_mode="vuz",
        city="Москва",
        format_pref="Очно",
        gpa=4.35,
        budget_rub=250000,
        hours_per_week=4,
        target_year=2028,
        interests=["Социальный"],
        skills=[],
    )
    db.add_all([p_spo, p_school, p_sibling])
    db.flush()

    # Предзаполним 1 демо-достижение у студента СПО (GitHub verified)
    db.add(Achievement(
        profile_id=p_spo.id,
        title="Учебный GitHub-репозиторий (Python CLI + Git)",
        kind="github",
        proof_url_or_code="https://github.com/tiangolo/fastapi",
        verification_status="verified",
        verification_details="Подтверждено через GitHub API (публичный репозиторий, активный стек Python).",
        covered_topic_slugs=["git_workflow"],
        bonus_points=5,
    ))

    db.commit()
