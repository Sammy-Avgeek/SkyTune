"""Reviewed MSFS cache cleanup and reversible Community isolation."""
import datetime
import json
import os
from pathlib import Path
import re
from uuid import uuid4

import msfs_tweaker as sim
from trimline_cache_inventory import inventory


def identity(path):
    info = os.stat(path, follow_symlinks=False)
    return [info.st_dev, info.st_ino]


def direct_folder(path):
    return bool(path and os.path.isabs(path) and os.path.isdir(path) and not sim._redirected_cache_root(path))


def write_state(path, value):
    temporary = path + "." + uuid4().hex + ".tmp"
    try:
        with open(temporary, "x", encoding="utf-8") as file:
            json.dump(value, file)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)


def isolation(cfg_path, community):
    record = sim.undo_state(cfg_path)
    if not record:
        return None
    old = record.get("renamed_to")
    if (not isinstance(old, str) or not community or record.get("community") != community
            or os.path.dirname(old) != os.path.dirname(community)
            or not re.fullmatch(r"Community-old(?:-\d{8}-\d{4}(?:-\d+)?)?", os.path.basename(old))):
        raise ValueError("The saved Community folder location does not match this simulator. Restore the folder manually.")
    if not os.path.lexists(old):
        return None
    if not direct_folder(old) or (record.get("identity") and record["identity"] != identity(old)):
        raise ValueError("Community-old has been replaced or redirected. Check the folders manually before continuing.")
    return record


class UpdateCleaner:
    def __init__(self):
        self.review = None
        self.restore_review = None

    def scan(self, cfg_path, config, edition):
        self.review = self.restore_review = None
        community = sim.community_path(config)
        if community and not os.path.isabs(community):
            community = None
        saved = isolation(cfg_path, community)
        error = ""
        if not community:
            error = "This settings file does not contain an absolute InstalledPackagesPath. Cache cleanup is still available."
        elif not direct_folder(community):
            error = "Community is missing or uses a link/junction. SkyTune can clear caches; move linked folders manually."
        elif saved:
            error = "Your add-ons are already in Community-old. Restore them when you are ready."
        elif os.path.lexists(os.path.join(os.path.dirname(community), "Community-old")):
            error = "Community-old already exists. Restore or move it yourself before isolating add-ons again."
        items = sim.update_cleanup_items(sim.resolve_cache_items(sim_version=edition, cfg_path=cfg_path))
        inventories = {item["id"]: inventory(item["path"]) for item in items}
        sizes = {key: row["size"] for key, row in inventories.items()}
        token = uuid4().hex
        old = os.path.join(os.path.dirname(community), "Community-old") if community else ""
        self.review = {"token": token, "path": cfg_path, "before": config.text(), "edition": edition,
                       "items": {item["id"]: item for item in items}, "sizes": sizes, "community": community,
                       "old": old, "identity": identity(community) if not error else None, "can_isolate": not error}
        return {"token": token, "items": [{**inventories[item["id"]], "id": item["id"], "title": item["title"],
                  "description": item["explain"], "size": sizes[item["id"]]} for item in items],
                "can_isolate": not error, "community": community or "", "rename_to": old,
                "community_note": error, "isolated": bool(saved), "restore_from": saved["renamed_to"] if saved else ""}

    def apply(self, token, ids, isolate, load_config, require_closed):
        review = self.review
        if not review or token != review["token"]:
            raise ValueError("Scan Update Cleaner again before continuing.")
        if type(isolate) is not bool or not isinstance(ids, list) or len(set(ids)) != len(ids):
            raise ValueError("Choose caches and the Community option from the current scan.")
        if not ids and not isolate:
            raise ValueError("Select a cache or choose to isolate Community add-ons.")
        if any(not review["sizes"].get(key) for key in ids):
            raise ValueError("Choose measured caches from the current scan.")
        current = load_config(review["path"])
        if current.text() != review["before"]:
            raise ValueError("Your simulator settings changed on disk. Scan Update Cleaner again.")
        require_closed()
        fresh = {item["id"]: item for item in sim.update_cleanup_items(
            sim.resolve_cache_items(sim_version=review["edition"], cfg_path=review["path"]))}
        if any(key not in fresh or fresh[key]["path"] != review["items"][key]["path"] for key in ids):
            raise ValueError("The cache locations changed. Scan Update Cleaner again.")
        community, old = review["community"], review["old"]
        if isolate:
            if (not review["can_isolate"] or not direct_folder(community) or identity(community) != review["identity"]
                    or os.path.lexists(old) or isolation(review["path"], community)):
                raise ValueError("The Community folder changed since the scan. Scan Update Cleaner again.")
            state_path = sim._state_path(review["path"])
            saved = {"community": community, "renamed_to": old, "identity": review["identity"],
                     "time": datetime.datetime.now(datetime.timezone.utc).isoformat(), "desktop": True}
            write_state(state_path, saved)
            renamed = created = False
            try:
                os.rename(community, old)
                renamed = True
                os.mkdir(community)
                created = True
            except OSError:
                if renamed and not os.path.lexists(community):
                    os.rename(old, community)
                if not renamed or not created:
                    if not os.path.lexists(old):
                        os.remove(state_path)
                raise
        self.review = None
        totals = {"freed": 0, "deleted": 0, "skipped": 0, "refused": 0, "isolated": isolate}
        for key in ids:
            result = sim.clear_item(fresh[key], fresh.values())
            for name in ("freed", "deleted"):
                totals[name] += result[name]
            for name in ("skipped", "refused"):
                totals[name] += len(result[name])
        return totals

    def preview_restore(self, cfg_path, config):
        self.restore_review = None
        community = sim.community_path(config)
        saved = isolation(cfg_path, community)
        if not saved:
            raise ValueError("No Community-old folder from Update Cleaner is available for this simulator.")
        if os.path.lexists(community) and (not direct_folder(community) or os.listdir(community)):
            raise ValueError("Community contains new add-ons or is redirected. Move those add-ons somewhere safe, then try Restore Community again. Community-old has been kept.")
        token = uuid4().hex
        self.restore_review = {"token": token, "path": cfg_path, "record": saved, "before": config.text(),
                               "identity": identity(saved["renamed_to"]),
                               "empty": identity(community) if os.path.isdir(community) else None}
        return {"token": token, "from": saved["renamed_to"], "to": community}

    def restore(self, token, load_config, require_closed):
        review = self.restore_review
        if not review or token != review["token"]:
            raise ValueError("Review Restore Community before continuing.")
        current = load_config(review["path"])
        if current.text() != review["before"]:
            raise ValueError("Your simulator settings changed on disk. Review Restore Community again.")
        saved = isolation(review["path"], sim.community_path(current))
        if not saved or saved != review["record"] or identity(saved["renamed_to"]) != review["identity"]:
            raise ValueError("Community-old changed since the preview. Review Restore Community again.")
        community, old = saved["community"], saved["renamed_to"]
        require_closed()
        if os.path.lexists(community):
            if not direct_folder(community) or identity(community) != review["empty"] or os.listdir(community):
                raise ValueError("Community changed since the preview. Keep the new add-ons safe before restoring Community-old.")
            os.rmdir(community)
        elif review["empty"] is not None:
            raise ValueError("Community changed since the preview. Review Restore Community again.")
        try:
            os.rename(old, community)
        except OSError:
            if not os.path.lexists(community):
                os.mkdir(community)
            raise
        self.restore_review = self.review = None
        # A stale journal is harmless: its old folder no longer exists. Removing it
        # must not turn a successful folder restoration into a reported failure.
        try:
            os.remove(sim._state_path(review["path"]))
        except OSError:
            pass
        return {"restored": True}
