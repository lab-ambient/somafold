"""Publish a small attributed research walkthrough, not a simulated personal account."""

import hashlib
import json
from pathlib import Path

import pyedflib

ROOT = Path(__file__).resolve().parents[2]
files = sorted((ROOT / ".cache/sleep-edf").glob("SC400*Hypnogram.edf"))
recordings = []
for path in files:
    with pyedflib.EdfReader(str(path)) as reader:
        onsets, durations, labels = reader.readAnnotations()
    annotations = [
        {"id": f"{path.stem}:{i}", "start_seconds": float(o), "duration_seconds": float(d), "stage": str(s)}
        for i, (o, d, s) in enumerate(zip(onsets, durations, labels, strict=True))
        if d > 0
    ]
    recordings.append(
        {
            "name": path.stem,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "annotations": annotations,
        }
    )
assert len(recordings) == 2
output = {
    "title": "Two nights, one traceable record",
    "dataset": "Sleep-EDF Expanded",
    "version": "1.0.0",
    "source_url": "https://physionet.org/content/sleep-edfx/1.0.0/",
    "license": "ODC-By-1.0",
    "citation": "Kemp et al. Analysis of a sleep-dependent neuronal feedback loop. IEEE Transactions on Biomedical Engineering 47(9):1185–1194 (2000). DOI:10.1109/10.867928.",
    "notice": "Contains information from Sleep-EDF Expanded, made available under the Open Data Commons Attribution License (ODC-By).",
    "limitations": "Expert sleep-stage annotations, not model predictions. Elapsed recording time replaces calendar dates. No demographics are included. Corrections are temporary browser-only examples.",
    "recordings": recordings,
}
(ROOT / "src/somafold/site/demo-data.json").write_text(json.dumps(output, indent=2) + "\n")
