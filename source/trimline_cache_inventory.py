"""Read-only inventory using the same protected-path rules as cache deletion."""
import heapq
import os
import stat

import msfs_tweaker as sim


def inventory(path):
    result = {"path": path, "size": 0, "files": 0, "unreadable": 0, "protected": 0, "examples": []}
    largest = []

    def count(key):
        def increment(_path):
            result[key] += 1
        return increment

    for file, directory in sim._cache_entries(path, count("protected"), count("unreadable")):
        if directory:
            continue
        try:
            info = os.lstat(file)
            if not stat.S_ISREG(info.st_mode):
                continue
            result["size"] += info.st_size
            result["files"] += 1
            name = os.path.basename(file) if os.path.isfile(path) else os.path.relpath(file, path)
            heapq.heappush(largest, (info.st_size, name))
            if len(largest) > 5:
                heapq.heappop(largest)
        except OSError:
            result["unreadable"] += 1
    result["examples"] = [{"name": name, "size": size} for size, name in sorted(largest, reverse=True)]
    return result
