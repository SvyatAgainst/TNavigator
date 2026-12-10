"""Build the compact directory from the two published monitoring archives."""
import argparse
import csv
import gzip
import json
import re
from io import TextIOWrapper
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZipFile

BUNDLED_DIRECTORY = Path(__file__).resolve().parents[1] / "data" / "education.json.gz"
SOURCES = {
    "college": "https://tochno.st/datasets/monitoring_spo",
    "university": "https://tochno.st/datasets/performance",
}


def public_url(value):
    value = value.strip()
    if not value:
        return None
    if "://" not in value:
        value = f"https://{value}"
    try:
        parts = urlsplit(value)
        if parts.scheme in ("https", "http") and parts.hostname and "." in parts.hostname and not parts.username:
            return value
    except ValueError:
        pass
    return None


def load_organizations(path: Path, kind: str) -> list:
    year = 0
    organizations = {}
    with ZipFile(path) as archive:
        files = [
            name for name in archive.namelist()
            if name.endswith(".csv") and not name.startswith("__MACOSX/")
            and ("_orgs_info_" in name if kind == "college" else "data_performance_" in name)
        ]
        if len(files) != 1:
            raise ValueError(f"Не удалось найти таблицу организаций {kind}")
        member_info = archive.getinfo(files[0])
        if member_info.file_size > 1_000_000_000:
            raise ValueError(f"Слишком большая таблица организаций {kind}")
        with archive.open(member_info) as member:
            for row in csv.DictReader(TextIOWrapper(member, encoding="utf-8-sig"), delimiter=";"):
                row_year = int(row["year"])
                if row_year < year:
                    continue
                if row_year > year:
                    organizations.clear()
                    year = row_year
                region = (row["region_name"] if kind == "college" else row["region"]).strip()
                title = " ".join(row["name"].split())
                if not region or not title or not row["id"]:
                    continue
                if re.search(r"зарубеж|за пределами|иностранн", region.casefold()):
                    continue
                org_id = row["id"].strip()
                if org_id in organizations:
                    continue
                city = row["city"].strip() if kind == "college" else ""
                source = public_url(row["link"]) if kind == "college" else None
                site = row["site"] if kind == "college" else row["web_site"]
                if not source and org_id.isdigit():
                    source = f"https://monitoring.miccedu.ru/iam/{year}/_vpo/inst.php?id={org_id}"
                organizations[org_id] = {
                    "id": f"{kind}:{org_id}", "kind": kind, "title": title,
                    "region": region, "city": city, "year": year,
                    "source_url": source or SOURCES[kind], "website": public_url(site),
                }
    if not organizations:
        raise ValueError(f"Таблица {kind} оказалась пустой")
    return sorted(organizations.values(), key=lambda row: row["id"])


def read_snapshot(path: Path) -> dict:
    with gzip.open(path, "rt", encoding="utf-8") as file:
        return json.load(file)


def write_snapshot(path: Path, records: list, releases: dict) -> None:
    from tempfile import NamedTemporaryFile

    path.parent.mkdir(exist_ok=True, parents=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as file:
        temporary = Path(file.name)
        try:
            with gzip.GzipFile(fileobj=file, mode="wb", mtime=0, filename="") as stream:
                stream.write(json.dumps(
                    {"releases": releases, "records": records}, ensure_ascii=False, separators=(",", ":"),
                ).encode())
            file.flush()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spo_zip", type=Path)
    parser.add_argument("university_zip", type=Path)
    parser.add_argument("--output", type=Path, default=BUNDLED_DIRECTORY)
    args = parser.parse_args()
    colleges = load_organizations(args.spo_zip, "college")
    universities = load_organizations(args.university_zip, "university")
    write_snapshot(args.output, colleges + universities, {
        "college": args.spo_zip.name, "university": args.university_zip.name,
    })
    print(f"СПО: {len(colleges)}. ВО: {len(universities)}.")


if __name__ == "__main__":
    main()
