"""Check catalog identity, source labels, missing entries and external links offline."""
import csv
import json
import re
from collections import Counter
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZipFile

root = Path(__file__).resolve().parents[2]


def read_records(file):
    return json.loads((root / "content" / file).read_text("utf-8"))["records"]


with (root / ".work/gloss.csv").open(encoding="utf-8-sig", newline="") as source:
    gloss = {row["#ID"]: row["Chinese Sign Language Word"] for row in csv.DictReader(source)}

catalog = read_records("sign_catalog_300.json")
index = read_records("official/word_index.json")
links = read_records("official/external_references.json")
terms = {row["term"] for row in catalog}
if len(terms) != 300 or len({row["id"] for row in catalog}) != 300:
    raise ValueError("Expected 300 distinct catalog ids and terms")
for item, row in zip(catalog, index, strict=True):
    if any(row[k] != item[k] for k in ("id", "term", "category")):
        raise ValueError(f"Catalog mismatch at {item['id']}")
    clips = row["clips"]
    if row["glosses"] != [gloss[key] for key in clips] or not row["note"].strip():
        raise ValueError(f"Unverified source label or empty note at {row['term']}")
    sizes = {"missing": 0, "exact": 1, "alias": 1, "sequence": 2}
    if min(len(clips), 2) != sizes[row["kind"]]:
        raise ValueError(f"Clip count does not match {row['kind']} at {row['term']}")

if len({row["term"] for row in links}) != len(links):
    raise ValueError("Duplicate reference")
for row in links:
    url = urlsplit(row["url"])
    if row["term"] not in terms or row["term"].replace("星期", "周") != row["title"]:
        raise ValueError(f"Reference title mismatch at {row['term']}")
    if (url.scheme, url.netloc) != ("https", "gysy.org.cn") or not url.path.removeprefix("/dictionary/").isdigit():
        raise ValueError(f"Unexpected reference URL at {row['term']}")

streams = json.loads((root / "content/csl_streams.json").read_text("utf-8"))
addresses = {item["term"]: item["stream"] for item in streams}
for row in catalog:
    term, keys = row["term"], row["clips"]
    if row["kind"] == "online":
        if keys or row["video_file"] != addresses[term] or urlsplit(addresses[term]).netloc != "gysy.org.cn":
            raise ValueError(f"Unexpected stream for {term}")
    elif row["kind"] == "missing":
        if keys or row["video_file"] or row["recognition_id"]:
            raise ValueError(f"Missing term has media or prediction for {term}")
    else:
        name = "CSL/" + "-".join(keys) + ".mp4"
        if row["video_file"] != name or not (root / "unity/Assets" / name).is_file():
            raise ValueError(f"Unexpected local video for {term}")
        if row["kind"] == "excerpt":
            if (term, keys, gloss[keys[0]]) != ("十二月", ["5400"], "腊月"):
                raise ValueError(f"Unverified excerpt for {term}")
        elif row["gloss"] != " · ".join(re.sub(r"\d-\d$", "", gloss[k]) for k in keys):
            raise ValueError(f"Source labels do not match for {term}")
        for k in keys:
            if not (root / ".work/csl" / str(int(row["signer"])) / (k + ".zip")).is_file():
                raise ValueError(f"Missing performer source {k} for {term}")
    if row["recognition_id"]:
        ids = ["1925","2092"] if row["recognition_id"] == "9001" else [row["recognition_id"]]
        if ids != keys:
            raise ValueError(f"Prediction does not match video for {term}")

views = json.loads((root / "content/side_views.json").read_text("utf-8"))["views"]
assets = root / "unity/Assets"
seen = set()
for view in views:
    key = view["recognition_id"]
    rows = [r for r in catalog if r["recognition_id"] == key]
    path = f"CSL/Left/{key}.mp4"
    if not key or not rows or key in seen or view["video_file"] != path or not (assets / path).is_file():
        raise ValueError(f"Invalid side view for {key}")
    seen.add(key)
    # These three side demonstrations use a different performer.
    signer = view["signer"]
    for row in rows:
        expected = {"1188": "06", "1902": "03", "1201": "04"}.get(key, row["signer"])
        if signer != expected:
            raise ValueError(f"Unexpected side performer for {row['term']}")
    frames = 0
    for clip in rows[0]["clips"]:
        with ZipFile(root / ".work/csl_left" / str(int(signer)) / f"{clip}.zip") as source:
            names = sorted(source.namelist())
            if key == "9001":
                names = names[3:9] if clip == "1925" else names[5:14]
            frames += len(names)
    if frames != view["frames"] or frames == 0:
        raise ValueError(f"Side frame count mismatch for {key}")
if seen != {p.stem for p in (assets / "CSL/Left").glob("*.mp4")}:
    raise ValueError("Side catalog does not match videos")

phrases = read_records("phrases.json")
questions = {"哪些": "0858", "哪几个": "1919", "谁": "5637", "为什么": "3492", "怎样": "4525"}
if {r["term"]: r["clips"][0] for r in phrases if r["term"] in questions} != questions:
    raise ValueError("Unexpected question word or source id")
if len({r["term"] for r in catalog + phrases + read_records("senses.json")}) != 319:
    raise ValueError("Missing or duplicate catalog term")
labels = {r["recognition_id"] for r in catalog}
for row in phrases:
    key, = row["clips"]
    path = f"CSL/Phrases/{key}.mp4"
    if row["kind"] != "exact" or row["recognition_id"] or key in labels:
        raise ValueError(f"Expected a playback-only word at {row['term']}")
    if row["glosses"] != [gloss[key]] or row["gloss"] != re.sub(r"\d-\d$", "", gloss[key]):
        raise ValueError(f"Source label mismatch at {row['term']}")
    if row["video_file"] != path or sha256((assets / path).read_bytes()).hexdigest() != row["sha256"]:
        raise ValueError(f"Unexpected video at {row['term']}")
    with ZipFile(root / ".work/csl" / str(int(row["signer"])) / f"{key}.zip") as source:
        if len(source.namelist()) != row["frames"]:
            raise ValueError(f"Incomplete phrase {row['term']}")
if {r["clips"][0] for r in phrases} != {p.stem for p in (assets / "CSL/Phrases").glob("*.mp4")}:
    raise ValueError("Phrase catalog does not match videos")
for name in ("phrases.json", "side_views.json"):
    if (root / "content" / name).read_bytes() != (assets / "StreamingAssets/catalog" / name).read_bytes():
        raise ValueError(f"Outdated Unity catalog {name}")
print("Supplementary clips", len(phrases), "clips", sum(r["frames"] for r in phrases), "frames")
print("Side views", len(seen), "clips", sum(v["frames"] for v in views), "frames")
print("Source index", Counter(row["kind"] for row in index), len(links), "external references")
print("App catalog", Counter(row["kind"] for row in catalog))
