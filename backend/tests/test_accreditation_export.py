import json

from Services.export_accreditations import export_xml

XML = """<?xml version="1.0" encoding="utf-8"?>
<OpenData><Certificates>
  <Certificate>
    <Id>cert-old</Id><StatusName>Действующее</StatusName><IssueDate>2020-01-05 00:00:00+03</IssueDate>
    <ActualEducationOrganization>
      <Id>org-1</Id><FullName>Старое название</FullName><ShortName>Старое</ShortName>
      <RegionName>Свердловская область</RegionName><WebSite>https://one.example/</WebSite>
      <OGRN>1026600000000</OGRN><INN>6600000000</INN>
    </ActualEducationOrganization>
    <Supplements><Supplement><EducationalProgram>
      <EduLevelName>Среднее профессиональное образование</EduLevelName>
      <ProgrammName>Программирование</ProgrammName><ProgrammCode>09.02.07</ProgrammCode>
    </EducationalProgram></Supplement></Supplements>
  </Certificate>
  <Certificate>
    <Id>cert-new</Id><StatusName>Действующее</StatusName><IssueDate>2023-11-10 00:00:00+03</IssueDate>
    <ActualEducationOrganization>
      <Id>org-1</Id><FullName>Новое название</FullName><ShortName>Новое</ShortName>
      <RegionName>Свердловская область</RegionName><WebSite>https://one.example/</WebSite>
    </ActualEducationOrganization>
    <Supplements><Supplement><EducationalProgram>
      <EduLevelName>Среднее профессиональное образование</EduLevelName>
      <ProgrammName>Программирование</ProgrammName><ProgrammCode>09.02.07</ProgrammCode>
    </EducationalProgram></Supplement></Supplements>
  </Certificate>
  <Certificate>
    <Id>cert-closed</Id><StatusName>Недействующее</StatusName><IssueDate>2019-01-01 00:00:00+03</IssueDate>
    <ActualEducationOrganization>
      <Id>org-2</Id><FullName>Закрытый колледж</FullName>
      <RegionName>Москва</RegionName><WebSite>https://closed.example/</WebSite>
    </ActualEducationOrganization>
  </Certificate>
</Certificates></OpenData>
"""

def test_export_reads_xml_without_database(tmp_path):
    source = tmp_path / "raoo.xml"
    source.write_text(XML, encoding="utf-8")
    target = tmp_path / "Data" / "accreditations.json"
    path, count = export_xml(source, target)

    assert path == target and count == 1
    rows = json.loads(target.read_text(encoding="utf-8"))
    assert len(rows) == 1
    row = rows[0]
    assert row["id"] == "org-1"
    assert row["title"] == "Новое название"
    assert row["certificate_date"] == "2023-11-10"
    assert row["programs"][0]["code"] == "09.02.07"
    assert {"ogrn", "inn", "region", "website", "address", "phone"} <= row.keys()
