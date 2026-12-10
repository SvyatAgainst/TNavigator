import json
from datetime import date

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from Services.export_accreditations import export_json
from app.database import Base
from app.models import AccreditationOrganization

def test_export_only_active_with_all_fields(tmp_path):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(AccreditationOrganization(
            id="active-1", title="Активный техникум", short_title="АТ", region="Свердловская область",
            address="ул. Ленина, 1", website="https://active.example/", email="a@example.ru",
            phone="+7 343 000-00-00", ogrn="1026600000000", inn="6600000000", kpp="660001001",
            is_branch=False, head_org_id=None,
            programs=[{"name": "Программирование", "code": "09.02.07", "level": "СПО"}],
            certificate_id="cert-1", certificate_date=date(2023, 11, 10), actual=True,
        ))
        db.add(AccreditationOrganization(id="inactive-1", title="Закрытый колледж", website="https://closed.example/", actual=False))
        db.commit()
        target = tmp_path / "Data" / "accreditations.json"
        path, count = export_json(db, target)

    assert path == target and count == 1
    rows = json.loads(target.read_text(encoding="utf-8"))
    assert len(rows) == 1
    row = rows[0]
    assert row["id"] == "active-1"
    assert row["certificate_date"] == "2023-11-10"
    assert row["programs"][0]["code"] == "09.02.07"
    assert {"ogrn", "inn", "kpp", "email", "phone", "address", "actual"} <= row.keys()
