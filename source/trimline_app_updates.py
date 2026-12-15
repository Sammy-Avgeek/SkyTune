"""Manual release checks against SkyTune's public Flightsim.to listing."""
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

import msfs_tweaker as sim
from trimline_workspace import read_json, write_json

LISTING_ID = "117307"
RELEASE_PAGE = "https://flightsim.to/addon/117307/sky-tune"
RELEASE_API = "https://flightsim.to/backend/search/fetch-addons?q=SkyTune&per_page=20"


def version_parts(value):
    if not isinstance(value, str) or not re.fullmatch(r"[vV]?\d{1,3}(?:\.\d{1,3}){0,2}", value.strip()):
        raise ValueError("The release version could not be verified.")
    parts = [int(part) for part in value.strip().lstrip("vV").split(".")]
    return tuple((parts + [0, 0])[:3])


def published_version(payload):
    rows = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        raise ValueError("The release response could not be verified.")
    matches = [row for row in rows if isinstance(row, dict) and str(row.get("id")) == LISTING_ID]
    if len(matches) != 1:
        raise ValueError("The SkyTune release could not be identified.")
    value = matches[0].get("version")
    version_parts(value)
    return value.strip().lstrip("vV")


def comparison(latest):
    installed, published = version_parts(sim.VERSION), version_parts(latest)
    state = "available" if published > installed else "ahead" if published < installed else "current"
    return {"status": state, "message": {
        "available": f"SkyTune {latest} is available. Open the release page to review and download it.",
        "ahead": f"This app is newer than the published release ({latest}).",
        "current": f"You’re using the current published release, SkyTune {latest}.",
    }[state]}


class AppUpdates:
    def __init__(self):
        self.file = Path(sim.skytune_data_dir()) / "app-updates.json"

    def status(self):
        result = read_json(self.file, {}, 16384)
        if isinstance(result, dict) and result.get("status") in ("current", "available", "ahead"):
            try:
                result.update(comparison(result["latest_version"]))
            except (ValueError, KeyError):
                result = {}
        if not isinstance(result, dict) or result.get("status") not in ("current", "available", "ahead", "unavailable"):
            result = {"status": "not_checked", "message": "Check the published SkyTune release when you’re ready."}
        return {**result, "installed_version": sim.VERSION, "release_page": RELEASE_PAGE}

    def check(self):
        previous = self.status()
        last_success = previous.get("last_success")
        if previous.get("status") in ("current", "available", "ahead") and previous.get("latest_version"):
            last_success = {"version": previous["latest_version"], "checked_at": previous.get("checked_at", "")}
        result = {"checked_at": datetime.now(timezone.utc).isoformat(), "latest_version": ""}
        if isinstance(last_success, dict):
            result["last_success"] = last_success
        try:
            request = Request(RELEASE_API, headers={"Accept": "application/json", "User-Agent": "SkyTune/" + sim.VERSION})
            with urlopen(request, timeout=10) as response:
                body = response.read(262145)
                if len(body) > 262144:
                    raise ValueError("The release response was too large.")
                latest = published_version(json.loads(body.decode("utf-8-sig")))
            result.update(latest_version=latest, **comparison(latest))
            result["last_success"] = {"version": latest, "checked_at": result["checked_at"]}
        except HTTPError as error:
            result.update(status="unavailable", failure="rate_limit" if error.code == 429 else "service",
                          message="The release service is busy or unavailable. Try again later, or use either official release page.")
        except (URLError, TimeoutError, ConnectionError):
            result.update(status="unavailable", failure="connection", message="Couldn’t reach the release service. Check your connection and retry, or open an official release page.")
        except (OSError, ValueError, TypeError, RecursionError):
            result.update(status="unavailable", failure="verification", message="Couldn’t verify the release response. SkyTune has not marked this app as up to date. Retry or review an official release page.")
        write_json(self.file, result)
        return self.status()
