import zipfile
from datetime import UTC, datetime

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import accreditation_registry as registry
from app.database import Base
from app.models import AccreditationOrganization


def certificate(**overrides):
    fields = {
        "StatusName": "Действующее",
        "Id": "cert-1",
        "IssueDate": "2024-01-01 00:00:00+03",
        "EduOrgFullName": "ГБПОУ «Технический колледж»",
        "ActualEducationOrganization": {
            "Id": "org-1", "FullName": "ГБПОУ «Технический колледж»",
            "ShortName": "ТК", "RegionName": "Свердловская область",
            "WebSite": "https://college.example/", "OGRN": "1026600000000",
            "INN": "6600000000", "KPP": "660000000", "IsBranch": "false",
            "PostAddress": "Екатеринбург",
        },
        "Programs": [("Среднее профессиональное образование", "09.02.07", "Информационные системы")],
    }
    fields.update(overrides)
    return fields


def build_xml(certificates):
    from xml.etree.ElementTree import Element, SubElement, tostring

    root = Element("OpenData")
    certificates_node = SubElement(root, "Certificates")
    for data in certificates:
        cert = SubElement(certificates_node, "Certificate")
        for key, value in data.items():
            if key in ("ActualEducationOrganization", "Programs"):
                continue
            SubElement(cert, key).text = value
        org = SubElement(cert, "ActualEducationOrganization")
        for key, value in data["ActualEducationOrganization"].items():
            SubElement(org, key).text = value
        supplements = SubElement(cert, "Supplements")
        supplement = SubElement(supplements, "Supplement")
        programs = SubElement(supplement, "EducationalPrograms")
        for level, code, name in data["Programs"]:
            program = SubElement(programs, "EducationalProgram")
            SubElement(program, "EduLevelName").text = level
            SubElement(program, "ProgrammCode").text = code
            SubElement(program, "ProgrammName").text = name
    return tostring(root)


def write_archive(path, member="data-20261210-structure-20160713.xml", content=None):
    content = content if content is not None else b"<?xml version='1.0'?><OpenData><Certificates/></OpenData>"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(member, content)


def parse(data):
    from xml.etree.ElementTree import fromstring

    return fromstring(build_xml([data])).find("Certificates/Certificate")


def test_organization_keeps_only_spo_with_site():
    row = registry.organization(parse(certificate()))
    assert row["id"] == "org-1"
    assert row["website"] == "https://college.example/"
    assert row["programs"] == [{
        "code": "09.02.07", "name": "Информационные системы",
        "level": "Среднее профессиональное образование", "qualification": "",
    }]

    inactive = certificate(StatusName="Недействующее")
    assert registry.organization(parse(inactive)) is None
    no_site = certificate(ActualEducationOrganization={**certificate()["ActualEducationOrganization"], "WebSite": ""})
    assert registry.organization(parse(no_site)) is None
    no_spo = certificate(Programs=[("Высшее образование - бакалавриат", "01.03.02", "Прикладная математика")])
    assert registry.organization(parse(no_spo)) is None


def test_staleness_uses_release_date(tmp_path, monkeypatch):
    monkeypatch.setattr(registry, "DIRECTORY", tmp_path)
    write_archive(registry.archive_path())
    registry.xml_path().write_text("<OpenData/>", encoding="utf-8")
    now = datetime(2026, 12, 12, tzinfo=UTC)
    assert registry.is_fresh(now=now)
    assert not registry.is_fresh(now=datetime(2027, 1, 1, tzinfo=UTC))


def test_missing_or_broken_archive_is_not_fresh(tmp_path, monkeypatch):
    monkeypatch.setattr(registry, "DIRECTORY", tmp_path)
    assert not registry.is_fresh()
    registry.xml_path().write_text("<OpenData/>", encoding="utf-8")
    assert not registry.is_fresh()
    write_archive(registry.archive_path(), member="payload.xml")
    assert not registry.is_fresh()


def test_extract_streams_xml(tmp_path, monkeypatch):
    monkeypatch.setattr(registry, "DIRECTORY", tmp_path)
    write_archive(registry.archive_path())
    target = registry.extract()
    assert target == registry.xml_path()
    assert target.read_bytes().startswith(b"<?xml")
    assert registry.archive_release() == "20261210"


def test_extract_rejects_archive_without_registry(tmp_path, monkeypatch):
    monkeypatch.setattr(registry, "DIRECTORY", tmp_path)
    write_archive(registry.archive_path(), member="other.xml")
    try:
        registry.extract()
    except ValueError:
        pass
    else:
        raise AssertionError("Архив без выгрузки должен отклоняться")


def test_import_and_deactivate(tmp_path, monkeypatch):
    local = create_engine(f"sqlite:///{tmp_path / 'registry.db'}")
    Base.metadata.create_all(local)
    TestSession = sessionmaker(bind=local)
    monkeypatch.setattr(registry, "SessionLocal", TestSession)
    monkeypatch.setattr(registry, "DIRECTORY", tmp_path)
    for org_id, title in (("org-1", "Колледж 1"), ("org-2", "Колледж 2")):
        with TestSession() as db:
            db.add(AccreditationOrganization(
                id=org_id, title=title, region="Москва", address="", website=f"https://{org_id}.example/",
                programs=[{"code": "09.02.07", "name": "ИС", "level": registry.SPO, "qualification": ""}],
            ))
            db.commit()
    xml = registry.DIRECTORY / "test.xml"
    old = certificate(IssueDate="2022-01-01 00:00:00+03", EduOrgFullName="Старое название")
    xml.write_bytes(build_xml([old, certificate()]))
    assert registry.import_file(xml) == 1
    with TestSession() as db:
        rows = registry.registry_catalog_rows(db)
        assert [row["id"] for row in rows] == ["accreditation:org-1"]
        assert rows[0]["title"] == "ГБПОУ «Технический колледж»"  # побеждает свежий сертификат
        assert db.get(AccreditationOrganization, "org-2").actual is False
        db.query(AccreditationOrganization).delete()
        db.commit()

