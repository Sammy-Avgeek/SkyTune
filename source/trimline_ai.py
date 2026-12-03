"""Small offline intent model for Trimline's cache assistant.

The examples teach a multinomial Naive Bayes classifier which cleanup topic a
description fits. The engine still decides which measured cache IDs are eligible.
"""

from collections import Counter
from dataclasses import dataclass
from math import exp, log
import re
import unicodedata


STUTTERS = "Persistent stutters"
SCENERY = "Missing add-on scenery"
DISK = "Free disk space"
LOADING = "Slow right after loading"
OTHER = "Other performance problem"

EXAMPLES = {
    STUTTERS: (
        "stutters after a driver update", "persistent stutter throughout the flight", "shader hitching after updating NVIDIA",
        "micro stutters even when the airport has finished loading", "stale shader cache after a sim patch",
        "regular hitching in cruise following a graphics driver upgrade", "freezes every few seconds in flight",
        "frame time spikes since installing a new graphics driver", "AMD driver update caused choppy frames",
        "sim stutters after updating the video card driver", "judder persists after the scenery has settled",
        "plane keeps stuttering minutes after takeoff", "shader cache problems since the latest GPU update",
    ),
    SCENERY: (
        "missing add-on airport scenery after the sim update", "custom scenery disappeared", "airport buildings are missing",
        "the scenery is wrong after installing an airport", "sim won't show newly installed scenery packages",
        "default terminal appears instead of my add-on airport", "my airport add-on vanished after updating",
        "missing scenery objects at a third party airport", "index needs rebuilding after an add-on update",
        "custom scenery not showing up in the world", "latest scenery package unavailable in simulator",
        "scenery indexes are stale and airports disappear", "the custom airport reverted to stock scenery",
    ),
    DISK: (
        "running out of disk space", "rolling cache takes too much storage", "hard drive nearly full",
        "need to reclaim SSD space", "get back free space on my drive", "low disk storage due to downloaded scenery",
        "rolling cache too big", "trim a huge cache to free disk space", "no space left on my SSD",
        "what is taking up storage", "reduce the size of downloaded scenery cache", "free up more gigabytes",
        "my C drive is full because the rolling cache is large", "clear old crash reports to free space",
    ),
    LOADING: (
        "low FPS right after spawning", "stutters in the first minute then settles", "slow just after loading into a flight",
        "temporary frame drop at the gate as scenery loads", "lag when I spawn but it goes away",
        "low frame rate only while scenery streams at startup", "choppy for a few seconds then smooth",
        "initial hitching after spawning at the airport", "FPS drops during load in then recovers",
        "scenery loading takes a moment on the first flight", "runs slowly for a minute after loading into the cockpit",
        "right after the loading screen frames are slow and then are fine", "slow during initial load but normal in cruise",
    ),
    OTHER: (
        "flight simulator crashes straight to desktop", "consistently low fps without stutter", "frames are low at busy airports",
        "how do I make the graphics sharper", "the cockpit looks blurry", "settings for better performance",
        "what is the best driver", "simulator opens a black screen", "low framerate with the GPU at maximum",
        "where can I manage my controls", "how can I reduce CPU usage", "my frame rate is always low",
        "can't start the simulator after a crash", "how do I adjust resolution", "what does the app do",
        "low fps during cruise", "performance drops while cruising without stutters", "low GPU limited fps at altitude",
        "frame rate is low for the entire flight", "I want better textures and a sharper cockpit",
    ),
}

STOP = frozenset("a an and are as at be can do for have i in is it me my of on or the to up was what when with you".split())
ALIASES = {"stutters": "stutter", "stuttering": "stutter", "microstutters": "stutter", "microstutter": "stutter",
           "hitches": "hitching", "hitch": "hitching", "loaded": "loading", "load": "loading", "spawning": "spawn",
           "spawned": "spawn", "airports": "airport", "addons": "addon", "add-ons": "addon", "add-on": "addon",
           "crashed": "crash", "crashes": "crash", "updates": "update", "updated": "update", "updating": "update",
           "disappeared": "missing", "disappear": "missing", "vanished": "missing", "gigabytes": "storage",
           "cruising": "cruise", "framerate": "fps", "recovers": "recover", "settles": "recover"}


def features(text):
    words = re.findall(r"[a-z]+(?:-[a-z]+)?", unicodedata.normalize("NFKC", text).casefold())
    tokens = [ALIASES.get(word, word) for word in words if word not in STOP]
    return set(tokens) | {a + " " + b for a, b in zip(tokens, tokens[1:])}


COUNTS = {intent: Counter(token for example in examples for token in features(example)) for intent, examples in EXAMPLES.items()}
VOCAB = set().union(*(counts.keys() for counts in COUNTS.values()))
TOTAL = {intent: sum(counts.values()) + len(VOCAB) for intent, counts in COUNTS.items()}


@dataclass(frozen=True)
class Prediction:
    intent: str
    confidence: float


def predict(text):
    observed = features(text) & VOCAB
    if len(observed) < 2:
        return Prediction("", 0.0)
    scores = {intent: sum(log((counts[token] + 1) / TOTAL[intent]) for token in sorted(observed))
              for intent, counts in COUNTS.items()}
    best = max(scores, key=scores.get)
    probability = 1 / sum(exp(score - scores[best]) for score in scores.values())
    if best == LOADING and not ({"loading", "spawn", "startup", "initial", "recover", "first minute"} & observed):
        return Prediction("", probability)
    return Prediction(best if probability >= .63 else "", probability)


@dataclass(frozen=True)
class CleanupAdvice:
    intent: str
    explanation: str


# Only suggest changes automatically when the description contains evidence for the topic.
_DISK = re.compile(r"\b(?:disk|drive|ssd|storage|gigabytes?|rolling cache)\b")
_SPACE = re.compile(r"\b(?:space|full|storage|large|gb|gigabytes?|huge|too big)\b")
_SCENERY = re.compile(r"\b(?:scenery|airport|terminal|add[- ]?ons?|packages?)\b")
_MISSING = re.compile(r"\b(?:missing|vanished|disappeared|gone|stock|default|not (?:showing|appearing|loading))\b")
_STUTTER = re.compile(r"\b(?:micro[ -]?)?stutter(?:s|ing)?\b|\b(?:hitch(?:es|ing)?|choppy|judder|(?:frame[ -]?time|lag) spikes?)\b")
_NO_STUTTER = re.compile(r"\b(?:no|without|never)\s+(?:any\s+)?(?:micro[ -]?)?(?:stutters?|stuttering|hitches|hitching)\b")
_CACHE_TRIGGER = re.compile(r"\b(?:driver|shader|dxcache|graphics update|sim update|new gpu|cache)\b")
_PERSISTS = re.compile(r"\b(?:still (?:stutter\w*|hitch\w*|choppy)|keeps? (?:stutter\w*|hitch\w*)|persist\w*|throughout|in cruise|all flight|all the time|never (?:recovers?|settles)|even after)\b")
_EARLY = re.compile(r"\b(?:spawn\w*|load(?:ing|ed)? in|after (?:initial )?loading|first (?:flight|minute|few minutes|\d+ seconds)|at startup)\b")
_RECOVERY = re.compile(r"\b(?:then (?:it's |it is )?(?:fine|smooth|normal)|goes away|settles|recovers|back to normal|only)\b")
_CLEARED = re.compile(r"\b(?:cleared|reset|deleted|wiped|rebuilt)\s+(?:\w+\s+){0,4}(?:caches?|shaders?)\b|"
                      r"\b(?:caches?|shaders?)\s+(?:(?:was|were|has|have|been|already|just)\s+){1,4}(?:cleared|reset|deleted|wiped|rebuilt)\b|"
                      r"\b(?:after|since)\s+(?:\w+\s+){0,3}(?:clearing|resetting|deleting|rebuilding|emptying)\s+(?:\w+\s+){0,3}(?:caches?|shaders?|dxcache)\b")


def advise_cleanup(text):
    wording = unicodedata.normalize("NFKC", text).casefold().replace("’", "'")
    symptoms = _NO_STUTTER.sub("", wording)
    disk = bool(_DISK.search(wording) and _SPACE.search(wording))
    scenery = bool(_SCENERY.search(wording) and _MISSING.search(wording))
    stutters = bool(_STUTTER.search(symptoms) and (_CACHE_TRIGGER.search(symptoms) or _PERSISTS.search(symptoms)))
    loading = bool(_EARLY.search(wording) and _RECOVERY.search(wording) and not _PERSISTS.search(symptoms))
    prediction = predict(wording).intent
    if sum((disk, scenery, stutters and not loading)) > 1:
        return CleanupAdvice("", "You described more than one issue. Choose which one to address first.")
    if disk:
        return CleanupAdvice(DISK, "Your description points to drive space. The rolling cache stores downloaded scenery.")
    if scenery:
        return CleanupAdvice(SCENERY, "Missing scenery can follow an out-of-date index. Check the add-on is enabled too.")
    if loading or (prediction == LOADING and not _PERSISTS.search(symptoms)):
        return CleanupAdvice(LOADING, "Your description points to the initial load-in. Check if the next flight settles after scenery loads.")
    if _CLEARED.search(wording) and _STUTTER.search(symptoms):
        return CleanupAdvice(OTHER, "You mentioned a cache reset already. Check the flight again after the cache has rebuilt, then use AI Advisor if the stutters continue.")
    if _EARLY.search(wording) and not _PERSISTS.search(symptoms) and _STUTTER.search(symptoms):
        return CleanupAdvice("", "Do the stutters continue after loading finishes? Add that detail before reviewing a cache reset.")
    if stutters:
        return CleanupAdvice(STUTTERS, "A cache reset is worth testing if hitching continues after scenery has loaded.")
    if prediction == OTHER:
        return CleanupAdvice(OTHER, "AI Advisor can compare your symptoms with your graphics settings and a DevMode readout.")
    if _STUTTER.search(symptoms):
        return CleanupAdvice("", "Do the stutters go away after loading, or do they continue in flight? Add that detail or choose a reason.")
    return CleanupAdvice("", "Describe what happens and when, or choose a cleanup reason.")
