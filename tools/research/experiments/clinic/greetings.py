"""Replay premarked natural greetings from the public CSL-Clinic test split, without training."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import av
import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent / "external"))
import evaluate as probe

WINDOWS = HERE / "windows.csv"
PAD = 0.4
LABELS = "5803628d13dcaab980d5bca0f16902085632c585f625d19a5ab9ed9a6f3d6c3a"


def decode(raw, first, last):
    # Same fixed 3:4 crop and 12 Hz sampling as the independent cross-source checks.
    with av.open(io.BytesIO(raw)) as video:
        stream = video.streams.video[0]
        times, images = [], []
        for frame in video.decode(stream):
            rgb = np.rot90(frame.to_ndarray(format="rgb24"), frame.rotation // 90)
            h, w = rgb.shape[:2]
            size = min(h // 4, w // 3)
            x, y = (w - 3 * size) // 2, (h - 4 * size) // 2
            crop = rgb[y:y + 4 * size, x:x + 3 * size]
            images.append(cv2.resize(crop, (480, 640), interpolation=cv2.INTER_LINEAR))
            times.append(frame.time)
        seconds = float(times[-1] - times[0] + 1 / stream.average_rate)
    pts = np.asarray(times) - times[0]
    assert np.all(np.diff(pts) > 0) and 1 <= first < last < len(pts)
    left, right = float(pts[first - 1]), float(pts[last])
    assert left >= PAD and right + PAD <= seconds and seconds >= probe.WINDOW
    start = max(0.0, min((left + right - probe.WINDOW) / 2, seconds - probe.WINDOW))
    windows = {"phone": (start, start + probe.WINDOW),
               "context": (left - PAD, right + PAD), "core": (left, right)}
    source = dict(size=[w, h], rotation=frame.rotation, seconds=round(seconds, 6), frames=len(images))
    output = {}
    for key, (lo, hi) in windows.items():
        # Sample the last source frame at or before each tick in [lo, hi).
        ticks = lo + np.arange(0, hi - lo - 1e-9, 1 / probe.FPS)
        indices = np.searchsorted(pts, ticks, side="right") - 1
        assert indices[0] >= 0 and np.all(np.diff(indices) > 0)
        if key == "core":
            assert indices[0] + 1 == first and indices[-1] + 1 <= last
        images_in_window = [images[i] for i in indices]
        digest = hashlib.sha256()
        for rgb in images_in_window:
            digest.update(rgb)
        metadata = dict(start=round(lo, 6), stop=round(hi, 6), frames=(indices + 1).tolist(),
                        rgb_sha256=digest.hexdigest())
        output[key] = metadata, images_in_window
    return source, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=Path, help="project root or preserved snapshot")
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    if args.report.exists():
        raise FileExistsError(args.report)
    assert (probe.FPS, probe.WINDOW) == (12, 3.6)
    assert probe.digest(WINDOWS) == "c20c8046156ec945d804d89438292c2092adabfa36c77fdf34f7292b3501632c"
    labels = probe.get(probe.CL + "metadata.csv")
    assert hashlib.sha256(labels).hexdigest() == LABELS
    selected = {}
    for i, row in enumerate(csv.DictReader(io.StringIO(labels.decode("utf-8-sig"))), 1):
        for term in ("你好", "您好"):
            if term in row["gloss"].split():
                selected[i] = term, row["file_name"]
    assert i == 500
    cases = list(csv.DictReader(WINDOWS.read_text("utf8").splitlines()))
    assert list(selected) == [int(c["row"]) for c in cases]
    cv2.setNumThreads(1)
    assets = args.project / "unity/Assets"
    files = [assets / "Scripts/SignRecognizer.cs", assets / "Resources/SignModel.bytes",
             assets / "StreamingAssets/catalog/sign_catalog_300.json", probe.HERE / "Replay.cs"]
    with TemporaryDirectory(dir=ROOT / ".work") as tmp:
        folder = Path(tmp)
        for file in files:
            shutil.copy(file, folder)
        (folder / "Replay.csproj").write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
            '<OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework></PropertyGroup></Project>')
        subprocess.run(["dotnet", "build", "-c", "Release", "--nologo"], cwd=folder, check=True)
        tracked = [folder / f.name for f in files] + [probe.MODEL, probe.POSE_MODEL, WINDOWS, Path(__file__),
                    Path(probe.__file__), HERE.parents[1] / "extract_hands.py", assets / "Scripts/SignCamera.cs"]
        hashes = {f.name: probe.digest(f) for f in tracked}
        records = json.loads((folder / files[2].name).read_text("utf8"))["records"]
        words = {}
        for record in records:
            if record["recognition_id"]:
                words.setdefault(record["recognition_id"], []).append(record["term"])
        assert set(words["9001"]) == {"你好", "您好"}
        report = dict(source=probe.CL, metadata_sha256=LABELS, sha256=hashes, fps=probe.FPS,
                      seconds=probe.WINDOW, pad=PAD, size=[480, 640], target="9001",
                      versions=dict(av=av.__version__, mediapipe=probe.mp.__version__, opencv=cv2.__version__),
                      items=[])
        for case in cases:
            row = int(case["row"])
            term, path = selected[row]
            assert (term, path) == (case["term"], "video/" + case["file"])
            raw = probe.get(probe.CL + path)
            digest = hashlib.sha256(raw).hexdigest()
            assert digest == case["sha256"]
            source, windows = decode(raw, int(case["first"]), int(case["last"]))
            item = dict(row=row, term=term, sha256=digest, source=source)
            for key, (metadata, images) in windows.items():
                result = probe.measure(images, folder)
                prediction = result["predict"]
                item[key] = dict(**metadata, **result, terms=words[prediction] if prediction else [])
            report["items"].append(item)
            print(row, "verified", flush=True)
        with args.report.open("x", encoding="utf8") as output:
            json.dump(report, output, ensure_ascii=False, indent=2)
            output.write("\n")


if __name__ == "__main__":
    main()
