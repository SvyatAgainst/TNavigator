import os
import pytest
from fastapi.testclient import TestClient

# Use isolated in-memory/temp DB for unit tests
os.environ["APP_ENV"] = "test"
os.environ["DEMO_ENABLED"] = "true"
os.environ["DEMO_ADMIN_SECRET"] = "test-demo-admin-key"
DEMO_ADMIN = {"X-Demo-Key": os.environ["DEMO_ADMIN_SECRET"]}
os.environ["MONITOR_INTERVAL_SECONDS"] = "0"
os.environ["LLM_ENABLED"] = "false"
os.environ["DATABASE_URL"] = "sqlite:///./test_tnavigation.db"

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    if os.path.exists("test_tnavigation.db"):
        os.remove("test_tnavigation.db")
    with TestClient(app) as c:
        yield c
    if os.path.exists("test_tnavigation.db"):
        os.remove("test_tnavigation.db")


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_metrics_benchmark_100_percent(client):
    r = client.post("/api/metrics/benchmark", headers=DEMO_ADMIN)
    assert r.status_code == 200
    data = r.json()
    assert data["profiles_tested"] == 25
    assert data["constraint_violations"] == 0
    assert data["feasible_recommendations_pct"] == 100.0
    assert data["recalculation_success_pct"] == 100.0
    assert data["progress_preservation_pct"] == 100.0


def test_spo_hours_recalc_preserves_progress(client):
    preset = client.post("/api/presets/spo_combo").json()
    headers = {"Authorization": f"Bearer {preset['token']}"}
    plan = preset["plan"]
    assert plan["done_count"] == 2
    assert len(plan["shared_topics"]) >= 2
    assert plan["saved_hours"] > 0

    r2 = client.patch(f"/api/plans/{plan['id']}/hours", json={"hours_per_week": 2}, headers=headers).json()
    assert r2["plan"]["done_count"] == 2
    assert r2["plan"]["status"] == "overload"
    assert len(r2["plan"]["overload_options"]) >= 2

    # Restore 5h
    r3 = client.patch(f"/api/plans/{plan['id']}/hours", json={"hours_per_week": 5}, headers=headers).json()
    assert r3["plan"]["done_count"] == 2
    assert r3["plan"]["status"] == "ok"


def test_synthetic_vuz_agent_updates_plan(client):
    preset = client.post("/api/presets/spo_combo").json()
    headers = {"Authorization": f"Bearer {preset['token']}"}
    prof_id = preset["active_profile"]["id"]

    # Switch Synthetic Vuz to v2 (adds mandatory SQL + earlier deadline)
    assert client.post("/api/demo/synthetic-vuz", headers=DEMO_ADMIN, json={"version": "v2"}).status_code == 200
    agent = client.post("/api/agent/check", headers=DEMO_ADMIN, json={"use_llm": False}).json()
    assert agent["recalculated_plans"] >= 1
    synth_event = [e for e in agent["events"] if "Сириус-Тех" in e["institution"]][0]
    assert synth_event["changed"] is True
    assert any("SQL" in t for t in synth_event["added_topics"])

    bundle = client.get(f"/api/profiles/{prof_id}", headers=headers).json()
    assert bundle["plan"]["done_count"] == 2
    assert "Сириус-Тех" in (bundle["plan"]["alert_title"] or "")
    assert any(st["added_by_rule_change"] for st in bundle["plan"]["steps"])


def test_non_profile_fgos_rejects_vi_and_offers_ege(client):
    r = client.post("/api/programs/evaluate", json={
        "role": "spo",
        "fgos_code": "38.02.01",
        "industry": "ИТ и связь",
        "goal_mode": "vuz",
        "city": "Санкт-Петербург",
        "gpa": 4.6,
        "budget_rub": 0,
        "hours_per_week": 6,
    })
    assert r.status_code == 200
    data = r.json()
    # Non-profile 38.02.01 must NOT get IT VI programs as feasible, MUST get EGE backup (ITMO)
    assert all(p["type"] != "vuz_vi" for p in data["recommended"])
    assert any(p["type"] == "vuz_ege" for p in data["recommended"])
    assert any("38.02.01" in " ".join(p["rejection_reasons"]) for p in data["rejected"])


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_catalog_search_filters_and_paging(client):
    universities = client.get("/api/catalog/search?kind=university").json()
    colleges = client.get("/api/catalog/search?kind=college").json()
    assert universities["total"] > 1000 and universities["year"] >= 2025
    assert colleges["total"] > 4000 and colleges["year"] >= 2025
    second = client.get("/api/catalog/search?kind=university&page=2").json()
    assert {i["id"] for i in universities["items"]}.isdisjoint(i["id"] for i in second["items"])
    filtered = client.get("/api/catalog/search", params={
        "kind": "college", "region": "Республика Татарстан", "q": "Казан",
    }).json()
    assert filtered["total"] > 0
    assert all(r["region"] == "Республика Татарстан" for r in filtered["items"])
    programs = client.get("/api/catalog/search?kind=program").json()
    assert not any("Сириус-Тех" in row["institution"] for row in programs["items"])
    assert all(row["last_checked_at"] is None for row in programs["items"])
    assert client.get("/api/catalog/search?kind=bad").status_code == 422


def test_quiz_and_industry_are_driven_by_input(client):
    meta = client.get("/api/catalog/meta").json()
    assert len(meta["industries"]) == 24
    assert len(meta["quiz_questions"]) == 3
    for option in range(6):
        result = client.post("/api/quiz/evaluate", json={"answers": [option] * 3}).json()
        assert len(result["recommendations"]) == 3
        assert meta["quiz_questions"][0]["options"][option] in result["explanation"]
    assert client.post("/api/quiz/evaluate", json={"answers": [0, -1, 0]}).status_code == 422
    result = client.post("/api/programs/evaluate", json={"industry": "Медицина"}).json()
    assert result["recommended"] == []
    assert client.post("/api/programs/evaluate", json={"budget_rub": -1}).status_code == 422


def test_guest_progress_and_registration_preserve_ownership(client):
    profile = client.post("/api/profiles", json={"city": "Казань", "gpa": 4.7}).json()
    owner = auth(profile["token"])
    profile_id = profile["profile"]["id"]
    assert client.get(f"/api/profiles/{profile_id}").status_code == 401
    assert client.post("/api/plans/build", headers=owner, json={
        "profile_id": profile_id, "program_ids": [999999],
    }).status_code == 422

    program_id = profile["evaluation"]["recommended"][0]["id"]
    plan = client.post("/api/plans/build", headers=owner, json={
        "profile_id": profile_id, "program_ids": [program_id],
    }).json()["plan"]
    step = plan["steps"][0]
    endpoint = f"/api/plans/{plan['id']}/steps/{step['id']}"
    done = client.patch(endpoint, headers=owner, json={"status": "done"}).json()["plan"]
    assert done["done_count"] == 1
    assert any(st["id"] == step["id"] and st["status"] == "done" for st in done["steps"])
    assert client.patch(endpoint, json={"status": "todo"}).status_code == 401
    registered = client.post("/api/auth/register", headers=owner, json={
        "email": "qa@example.com", "password": "test-pass-123", "guest_profile_id": profile_id,
    })
    assert registered.status_code == 200
    relogin = client.post("/api/auth/login", json={"email": "qa@example.com", "password": "test-pass-123"})
    restored = client.get(f"/api/profiles/{profile_id}", headers=auth(relogin.json()["token"])).json()
    assert restored["plan"]["done_count"] == 1
    assert client.post("/api/auth/login", json={"email": "qa@example.com", "password": "wrong"}).status_code == 401


def test_parent_import_is_one_time_and_keeps_private_data_out(client):
    created = client.post("/api/profiles", json={"label": "Имя школьника", "gpa": 4.7, "city": "Казань"}).json()
    profile_id = created["profile"]["id"]
    code = client.post(f"/api/profiles/{profile_id}/share", headers=auth(created["token"])).json()["code"]
    imported = client.post("/api/profile-import", json={"code": code}).json()
    assert imported["profile"]["role"] == "parent"
    assert imported["profile"]["gpa"] is None and imported["profile"]["label"] == "Ребёнок"
    headers = auth(imported["token"])
    assert client.get(f"/api/profiles/{profile_id}", headers=headers).status_code == 404
    assert client.post("/api/profile-import", json={"code": code}).status_code == 404
    assert client.post("/api/profiles", headers=headers, json={"role": "parent", "label": "Другой"}).status_code == 200
    assert client.post("/api/profiles", headers=headers, json={"role": "parent", "label": "Третий"}).status_code == 400
    assert len(client.get("/api/session", headers=headers).json()["profiles"]) == 2


def test_results_on_each_demo_and_portfolio_verification(client):
    for name in ("school_it", "spo_combo", "parent_view"):
        preset = client.post(f"/api/presets/{name}").json()
        assert preset["plan"]["total_steps"] > 0
        assert client.get("/api/session", headers=auth(preset["token"])).json()["is_example"]

    demo = client.post("/api/presets/spo_combo").json()
    another = client.post("/api/presets/spo_combo").json()
    assert another["plan"]["id"] != demo["plan"]["id"]
    owner = auth(demo["token"])
    url = f"/api/profiles/{demo['active_profile']['id']}/achievements"
    fake_github = client.post(url, headers=owner, json={
        "title": "Проект", "kind": "github", "proof_url_or_code": "https://example.com/github.com/org/repo",
    }).json()
    assert fake_github["achievement"]["verification_status"] == "rejected"
    pending = client.post(url, headers=owner, json={
        "title": "Диплом", "kind": "olympiad", "proof_url_or_code": "RSOSH-2026-12345",
    }).json()["achievement"]
    assert pending["verification_status"] == "pending" and pending["bonus_points"] == 0
    verify = f"/api/achievements/{pending['id']}/demo-verify"
    assert client.post(verify, headers=auth(another["token"])).status_code == 404
    assert client.post(verify, headers=owner).json()["achievement"]["verification_status"] == "verified"


def test_external_source_does_not_fake_a_verified_date(client, monkeypatch):
    from app import agent
    from app.database import SessionLocal
    from app.models import Program, ProgramSourceCheck
    from bs4 import BeautifulSoup
    import json

    with SessionLocal() as db:
        program = db.query(Program).filter_by(slug="vuz-mirea-vi").one()
        program_id, url, title = program.id, program.source_url, program.title

    result = (None, None, None)

    async def fetch(_):
        return {url: result}

    monkeypatch.setattr(agent, "_fetch_sources", fetch)
    payload = {"program_ids": [program_id], "use_llm": False}
    assert client.post("/api/agent/check", headers=DEMO_ADMIN, json=payload).json()["events"][0]["parser_mode"] == "unavailable"
    result = ("a" * 64, "Public text", None)
    assert client.post("/api/agent/check", headers=DEMO_ADMIN, json=payload).json()["events"][0]["parser_mode"] == "source_only"
    with SessionLocal() as db:
        assert db.get(ProgramSourceCheck, program_id).rules_verified_at is None

    data = {"@type": "EducationalOccupationalProgram", "name": title, "applicationDeadline": "2027-07-11"}
    markup = BeautifulSoup(f'<script type="application/ld+json">{json.dumps(data)}</script>', "html.parser")
    result = ("b" * 64, "Updated public text", markup)
    event = client.post("/api/agent/check", headers=DEMO_ADMIN, json=payload).json()["events"][0]
    assert event["changed"] and event["parser_mode"] == "structured_source"
    with SessionLocal() as db:
        assert str(db.get(Program, program_id).deadline_date) == "2027-07-11"
        assert db.get(ProgramSourceCheck, program_id).rules_verified_at is not None


def test_internships_keep_last_successful_snapshot(client, monkeypatch):
    import asyncio
    import httpx
    from app import directory
    from app.database import SessionLocal

    entry = directory._entry({"vacancy": {
        "id": "test-vac", "job-name": "Стажёр аналитик", "employment": "Стажировка",
        "region": {"name": "Москва"}, "company": {"name": "Тест"},
        "vac_url": "https://trudvsem.ru/vacancy/test-vac",
    }})

    async def available(*_):
        return [entry]

    async def failed(*_):
        raise httpx.ReadTimeout("offline")

    monkeypatch.setattr(directory, "_search_internships", available)
    with SessionLocal() as db:
        asyncio.run(directory.sync_internships(db))
    updated = client.get("/api/catalog/search?kind=internship").json()
    assert updated["total"] == 1 and updated["sync_state"] == "updated"

    monkeypatch.setattr(directory, "_search_internships", failed)
    with SessionLocal() as db:
        asyncio.run(directory.sync_internships(db))
    cached = client.get("/api/catalog/search?kind=internship").json()
    assert cached["sync_state"] == "unavailable" and cached["items"] == updated["items"]
    assert cached["synced_at"] == updated["synced_at"]


def test_github_verification_uses_reported_languages(client, monkeypatch):
    import httpx
    from app import engine

    async_client = httpx.AsyncClient

    def upstream(request):
        if request.url.path.endswith("/languages"):
            return httpx.Response(200, json={"Python": 200, "TypeScript": 100})
        return httpx.Response(200, json={"size": 20, "language": "Python", "pushed_at": "2026-12-01T10:00:00Z"})

    monkeypatch.setattr(engine.httpx, "AsyncClient", lambda **_: async_client(transport=httpx.MockTransport(upstream)))
    profile = client.post("/api/profiles", json={}).json()
    program = profile["evaluation"]["recommended"][0]
    plan = client.post("/api/plans/build", headers=auth(profile["token"]), json={
        "profile_id": profile["profile"]["id"], "program_ids": [program["id"]],
    }).json()["plan"]
    response = client.post(
        f"/api/profiles/{profile['profile']['id']}/achievements",
        headers=auth(profile["token"]),
        json={"title": "Проект", "kind": "github", "proof_url_or_code": "https://github.com/user/repo",
              "covered_topic_slugs": ["math_vi"]},
    ).json()
    achievement = response["achievement"]
    assert achievement["verification_status"] == "verified"
    assert "python_basics" in achievement["covered_topic_slugs"]
    assert "web_html_css_js" in achievement["covered_topic_slugs"]
    assert "math_vi" not in achievement["covered_topic_slugs"]
    assert response["plan"]["id"] == plan["id"]


def test_truncated_vacancy_response_recovers_only_complete_rows():
    import json
    from app.directory import _complete_vacancies

    first = {"vacancy": {"id": "complete", "job-name": "Стажёр"}}
    payload = '{"results":{"vacancies":[' + json.dumps(first) + ',{"vacancy":'
    assert list(_complete_vacancies(bytearray(payload.encode()))) == [first]


def test_metro_public_catalog_and_conditions(client):
    coverage = client.get("/api/catalog/coverage", params={"region": "Москва"}).json()["cities"]
    assert len(coverage) == 1
    assert coverage[0]["education_count"] == coverage[0]["sites_count"] >= 310
    assert coverage[0]["career"]
    colleges = client.get("/api/catalog/search", params={"kind": "college", "region": "Санкт-Петербург"}).json()
    assert colleges["total"] >= 110
    assert all(row["region"] == "Санкт-Петербург" and row["monitor"] for row in colleges["items"])
    source = client.get("/api/catalog/source/" + colleges["items"][0]["id"]).json()
    assert source["monitor"]["state"] == "queued"
    assert source["documents"] == [] and source["facts"] == []
    assert client.get("/api/catalog/source/unknown").status_code == 404


def test_demo_administration_requires_separate_key(client):
    assert client.post("/api/demo/synthetic-vuz", json={"version": "v1"}).status_code == 403
    assert client.post("/api/agent/check", json={}).status_code == 403
    assert client.post("/api/metrics/benchmark").status_code == 403
    assert client.get("/api/demo/synthetic-vuz").status_code == 200
    assert client.get("/api/health").json() == {"status": "ok"}


def test_browser_session_is_cookie_only_and_can_be_revoked(client):
    headers = {"X-TN-Browser": "1"}
    profile = client.post("/api/profiles", headers=headers, json={"label": "Браузер"})
    assert profile.status_code == 200 and profile.json()["token"] is None
    cookie = profile.cookies["tn_session"]
    assert "HttpOnly" in profile.headers["set-cookie"]
    assert "SameSite=strict" in profile.headers["set-cookie"]
    profile_path = f"/api/profiles/{profile.json()['profile']['id']}"
    assert client.get(profile_path).status_code == 200
    assert client.post("/api/auth/logout", headers={**headers, "Origin": "https://another.example"}).status_code == 403
    assert client.post("/api/auth/logout", headers=headers).status_code == 200
    assert client.get(profile_path, headers=auth(cookie)).status_code == 401


def test_login_rate_limit_and_request_size(client):
    credentials = {"email": "rate-limit@example.org", "password": "invalid-password"}
    for _ in range(2):
        response = client.post("/api/auth/login", json=credentials)
        assert response.status_code == 401
    throttled = client.post("/api/auth/login", json=credentials)
    assert throttled.status_code == 429 and int(throttled.headers["Retry-After"]) > 0
    assert client.post("/api/profiles", json={"label": "a" * 70_000}).status_code == 413


def test_source_scope_and_vacancy_transport_are_restricted():
    from app.directory import _entry
    from app.public_http import PublicHTTP, source_host

    assert source_host("https://127.0.0.1") is None
    assert not PublicHTTP.allowed("https://other.example.org", {"publisher.example.org"})
    assert not PublicHTTP.allowed("http://publisher.example.org", {"publisher.example.org"}, https_only=True)
    entry = {"id": "test", "job-name": "Стажёр", "vac_url": "http://trudvsem.ru/vacancy/test"}
    assert _entry({"vacancy": entry})["source_url"] == "https://trudvsem.ru/vacancy/test"
    assert _entry({"vacancy": {**entry, "vac_url": "https://another.example/vacancy/test"}}) is None


def test_vacancy_api_accepts_a_successful_empty_result():
    import asyncio
    from contextlib import asynccontextmanager
    from app.directory import INTERNSHIPS, _vacancy_page

    class Response:
        def raise_for_status(self):
            pass

        @property
        def content(self):
            return self

        async def iter_chunked(self, _size):
            yield b'{"status":200,"meta":{"total":0},"results":{}}'

    class Client:
        @asynccontextmanager
        async def stream(self, url, domains, **options):
            assert url == INTERNSHIPS
            assert domains == {"opendata.trudvsem.ru"}
            assert options["https_only"] and not options["subdomains"]
            yield Response()

    async def lookup():
        return await _vacancy_page(Client(), asyncio.Semaphore(1), "стажёрка", INTERNSHIPS, 100, 0)

    assert asyncio.run(lookup()) == (0, [])


def test_quiz_ai_advice_is_opt_in_and_requires_an_account(client, monkeypatch):
    from app import main

    calls = []

    async def advice(**context):
        calls.append(context)
        return "Начни с небольшого самостоятельного задания."

    monkeypatch.setattr(main, "LLM_AVAILABLE", True)
    monkeypatch.setattr(main, "quiz_advice_cache", {})
    monkeypatch.setattr(main, "generate_soft_advice_llm", advice)
    answers = {"answers": [1, 0, 2], "role": "school"}
    assert "ai_tip" not in client.post("/api/quiz/evaluate", json=answers).json()
    request = {**answers, "use_llm": True}
    assert client.post("/api/quiz/evaluate", json=request).status_code == 401
    assert not calls

    user = client.post("/api/auth/register", json={
        "email": "quiz-ai@example.org", "password": "test-quiz-ai-2026", "role": "school",
    })
    assert user.status_code == 200
    headers = auth(user.json()["token"])
    for _ in range(2):
        response = client.post("/api/quiz/evaluate", json=request, headers=headers)
        assert response.status_code == 200
        assert response.json()["ai_tip"] == "Начни с небольшого самостоятельного задания."
    assert len(calls) == 1
    assert set(calls[0]) == {"role", "interests", "industry", "programs"}


def test_sqlite_connections_enforce_foreign_keys():
    from app.database import engine

    with engine.connect() as connection:
        assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1


def test_registry_org_reaches_catalog_and_source(client):
    from app import accreditation_registry as registry
    from app.database import SessionLocal
    from app.models import AccreditationOrganization

    with SessionLocal() as db:
        db.query(AccreditationOrganization).delete()
        db.add(AccreditationOrganization(
            id="test-registry-org", title="Аккредитационный техникум",
            region="Свердловская область", address="", website="https://registry-college.example/",
            programs=[{"code": "09.02.07", "name": "ИС", "level": registry.SPO, "qualification": ""}],
        ))
        db.commit()
    results = client.get("/api/catalog/search", params={"kind": "college", "q": "аккредитационный"}).json()
    assert [item["id"] for item in results["items"]] == ["accreditation:test-registry-org"]
    source = client.get("/api/catalog/source/accreditation:test-registry-org")
    assert source.status_code == 200
    assert source.json()["id"] == "accreditation:test-registry-org"
    with SessionLocal() as db:
        db.query(AccreditationOrganization).delete()
        db.commit()
