"""Refresh the reference directory when the data publisher releases a new archive."""
import asyncio
import logging
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

import aiohttp

from .config import LOCAL_DNS_PROXY_SUBNET
from .import_directory import BUNDLED_DIRECTORY, SOURCES, load_organizations, read_snapshot, write_snapshot
from .public_http import PublicHTTP, SourceUnavailable, bounded_body

logger = logging.getLogger(__name__)
CURRENT = BUNDLED_DIRECTORY.with_name("education.current.json.gz")
PATTERNS = {
    "college": r"https://storage\.yandexcloud\.net/tochno-st-catalog/Minpros/[^\s<\x22]+/data_spo_monitoring_spo_\d+_v\d+_csv\.zip",
    "university": r"https://storage\.yandexcloud\.net/tochno-st-catalog/Minobr/[^\s<\x22]+/data_performance_\d+_v\d+_csv\.zip",
}


def snapshot_path() -> Path:
    return CURRENT if CURRENT.exists() else BUNDLED_DIRECTORY


async def refresh_education() -> dict[str, str]:
    path = snapshot_path()
    snapshot = read_snapshot(path) if path.exists() else {"releases": {}, "records": []}
    releases = snapshot["releases"]
    records = snapshot["records"]
    outcomes = {}

    async with PublicHTTP(proxy_subnet=LOCAL_DNS_PROXY_SUBNET) as client:
        for kind, landing in SOURCES.items():
            try:
                async with client.stream(
                    landing, {"tochno.st", "www.tochno.st"}, https_only=True, subdomains=False,
                ) as response:
                    response.raise_for_status()
                    body = await bounded_body(response, 4_000_000)
                urls = re.findall(PATTERNS[kind], body.decode("utf-8").replace(r"\u002F", "/"))
                if not urls:
                    raise ValueError(f"No data archive for {kind}")
                url = max(urls, key=lambda value: value.split("/")[-2])
                filename = Path(urlsplit(url).path).name
                if filename == releases.get(kind):
                    outcomes[kind] = "current"
                    continue

                with TemporaryDirectory(prefix="tnav-education-") as directory:
                    archive = Path(directory) / filename
                    async with client.stream(
                        url, {"storage.yandexcloud.net"}, https_only=True, subdomains=False, timeout=180,
                    ) as response:
                        response.raise_for_status()
                        size = 0
                        with archive.open("wb") as file:
                            async for chunk in response.content.iter_chunked(65_536):
                                size += len(chunk)
                                if size > 600_000_000:
                                    raise ValueError("Archive exceeds the import limit")
                                file.write(chunk)
                    updated = await asyncio.to_thread(load_organizations, archive, kind)

                previous = [entry for entry in records if entry["kind"] == kind]
                if previous and (updated[0]["year"] < previous[0]["year"] or len(updated) < len(previous) * .75):
                    raise ValueError(f"Possible incomplete or outdated {kind} release")
                records = [entry for entry in records if entry["kind"] != kind] + updated
                releases[kind] = filename
                outcomes[kind] = "updated"
            except (aiohttp.ClientError, SourceUnavailable, TimeoutError) as error:
                outcomes[kind] = "unavailable"
                logger.warning("Education source unavailable for %s (%s)", kind, type(error).__name__)
            except Exception:
                outcomes[kind] = "unavailable"
                logger.warning("Education directory refresh failed for %s", kind, exc_info=True)
    if "updated" in outcomes.values():
        write_snapshot(CURRENT, records, releases)
    return outcomes
