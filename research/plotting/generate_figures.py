"""AXIOM reproducible scientific visualization pipeline."""

import csv
import hashlib
import json
import re
import subprocess
import sys
import os

from datetime import datetime, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parents[2]

RAW = ROOT / "results" / "raw"
PROCESSED = ROOT / "results" / "processed"
FIGURES = ROOT / "results" / "figures"

for directory in (RAW, PROCESSED, FIGURES):
    directory.mkdir(parents=True, exist_ok=True)


plt.rcParams.update({
    "figure.dpi": 150,
    "savefig.dpi": 300,
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.titlesize": 13,
    "axes.labelsize": 10,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "axes.axisbelow": True,
    "grid.alpha": 0.18,
    "pdf.fonttype": 42,
    "svg.fonttype": "none",
    "figure.facecolor": "white",
})

BLUE = "#34699A"
GREEN = "#27866D"
GRAY = "#AAB4BE"
ORANGE = "#D88A40"

manifest = []


def save_figure(fig, name, caption, source):
    for extension in ("png", "svg", "pdf"):
        path = FIGURES / f"{name}.{extension}"

        fig.savefig(
            path,
            dpi=300,
            bbox_inches="tight",
            facecolor="white",
        )

        manifest.append({
            "file": path.relative_to(ROOT).as_posix(),
            "sha256": hashlib.sha256(
                path.read_bytes()
            ).hexdigest(),
            "source": source,
            "caption": caption,
        })

        print(f"Saved: {path.relative_to(ROOT)}")

    plt.close(fig)


def write_csv(name, rows):
    if not rows:
        return

    path = PROCESSED / name

    with path.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as handle:

        writer = csv.DictWriter(
            handle,
            fieldnames=list(rows[0]),
        )

        writer.writeheader()
        writer.writerows(rows)


def plot_retrieval(data):
    records = data["semantic_ranking"]
    expected = data["expected_relevant_document"]

    labels = [
        item["document_id"] for item in records
    ]

    values = [
        item["similarity"] for item in records
    ]

    colors = [
        GREEN if label == expected else GRAY
        for label in labels
    ]

    fig, ax = plt.subplots(figsize=(7, 4))

    bars = ax.barh(
        labels,
        values,
        color=colors,
        height=0.55,
    )

    ax.invert_yaxis()
    ax.set_xlim(-1, 1.1)

    ax.bar_label(
        bars,
        fmt="%.4f",
        padding=5,
    )

    ax.set_xlabel("Cosine similarity")
    ax.set_title(
        "Semantic retrieval relevance",
        loc="left",
        fontweight="bold",
    )

    fig.text(
        0.12, 0.01,
        "EXP-002 | BAAI/bge-m3 | Synthetic smoke test",
        fontsize=8,
        color="#555555",
    )

    save_figure(
        fig,
        "FIG-001_semantic_retrieval",
        "Cosine similarity for three synthetic code "
        "documents. Green indicates the expected relevant "
        "document. A single query does not establish "
        "general retrieval performance.",
        "results/raw/EXP-002.json",
    )

    write_csv(
        "EXP-002_semantic_retrieval.csv",
        records,
    )


def plot_reranking(data):
    order = data["candidate_order"]
    expected = data["expected_relevant_document"]
    records = []

    for item in data["reranking"]:
        match = re.fullmatch(
            r"item-(\d+)",
            item["item_id"],
        )

        if match is None:
            raise ValueError(
                "Unrecognized reranker item identifier"
            )

        index = int(match.group(1))

        if index >= len(order):
            raise ValueError(
                "Reranker index outside candidate list"
            )

        records.append({
            "document_id": order[index],
            "rank": item["rank"],
            "score": item["score"],
        })

    records.sort(key=lambda item: item["rank"])

    labels = [
        item["document_id"] for item in records
    ]

    values = [
        item["score"] for item in records
    ]

    colors = [
        GREEN if label == expected else GRAY
        for label in labels
    ]

    fig, ax = plt.subplots(figsize=(7, 4))

    bars = ax.barh(
        labels,
        values,
        color=colors,
        height=0.55,
    )

    ax.invert_yaxis()
    ax.set_xlim(0, 1.12)

    ax.bar_label(
        bars,
        fmt="%.6f",
        padding=5,
        fontsize=9,
    )

    ax.set_xlabel("Reranker score")
    ax.set_title(
        "Specialist reranker relevance",
        loc="left",
        fontweight="bold",
    )

    fig.text(
        0.12, 0.01,
        "EXP-002 | Qwen3-Reranker-0.6B | One query",
        fontsize=8,
        color="#555555",
    )

    save_figure(
        fig,
        "FIG-002_specialist_reranking",
        "Reranker scores for three synthetic code "
        "documents. Scores are not calibrated probabilities "
        "and are not directly comparable to cosine similarity.",
        "results/raw/EXP-002.json",
    )

    write_csv(
        "EXP-002_reranking.csv",
        records,
    )


def plot_latency(data):
    records = data["metrics"]

    labels = []
    values = []

    encode_number = 0

    for item in records:
        if item["operation"] == "encode":
            encode_number += 1

            label = (
                "Document encoding"
                if encode_number == 1
                else "Query encoding"
            )
        else:
            label = item["operation"].capitalize()

        labels.append(label)
        values.append(item["elapsed_seconds"])

    total = sum(values)

    fig, ax = plt.subplots(figsize=(7, 4))

    bars = ax.barh(
        labels,
        values,
        color=[BLUE, GREEN, ORANGE][:len(values)],
        height=0.55,
    )

    ax.invert_yaxis()
    ax.set_xlim(0, max(values) * 1.3)

    ax.bar_label(
        bars,
        fmt="%.3f s",
        padding=5,
    )

    ax.set_xlabel("Client-observed elapsed time (seconds)")

    ax.set_title(
        "SIE inference operation latency",
        loc="left",
        fontweight="bold",
    )

    fig.text(
        0.12, 0.01,
        f"Single execution | Summed operation time: {total:.3f} s",
        fontsize=8,
        color="#555555",
    )

    save_figure(
        fig,
        "FIG-003_inference_latency",
        "Client-observed elapsed time for each SIE "
        "operation during EXP-002. This is a single run, "
        "not a latency distribution or throughput benchmark.",
        "results/raw/EXP-002.json",
    )

    write_csv(
        "EXP-002_inference_latency.csv",
        records,
    )


def capture_tests():
    environment = os.environ.copy()

    environment["PYTHONPATH"] = str(ROOT / "src")

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "unittest",
            "discover",
            "-s",
            "tests",
            "-p",
            "test_*.py",
            "-v",
        ],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=180,
    )

    output = result.stdout + result.stderr

    (RAW / "test_execution.log").write_text(
        output,
        encoding="utf-8",
    )

    records = []

    pattern = re.compile(
        r"^(test_\S+) \(([^)]+)\) "
        r"\.\.\. (.+)$",
        re.MULTILINE,
    )

    for match in pattern.finditer(output):
        test_name, identity, status = match.groups()

        records.append({
            "test": test_name,
            "identity": identity,
            "status": status,
        })

    summary = {
        "timestamp_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "return_code": result.returncode,
        "total_parsed": len(records),
        "passed": sum(
            item["status"] == "ok"
            for item in records
        ),
        "tests": records,
    }

    (RAW / "test_execution.json").write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8",
    )

    write_csv("test_execution.csv", records)

    if not records:
        raise RuntimeError(
            "No unittest results could be parsed."
        )

    expected_total = re.search(
        r"Ran (\d+) tests?",
        output,
    )

    if (
        expected_total is None
        or int(expected_total.group(1)) != len(records)
    ):
        raise RuntimeError(
            "Incomplete test parsing; inspect raw log."
        )

    return summary


def plot_tests(summary):
    groups = {}

    for item in summary["tests"]:
        parts = item["identity"].split(".")

        category = (
            parts[-2] if len(parts) >= 2
            else "Other"
        )

        if category not in groups:
            groups[category] = [0, 0]

        index = 0 if item["status"] == "ok" else 1
        groups[category][index] += 1

    labels = sorted(groups)

    passed = [groups[key][0] for key in labels]
    other = [groups[key][1] for key in labels]

    fig, ax = plt.subplots(figsize=(8, 4.5))

    bars = ax.barh(
        labels,
        passed,
        color=GREEN,
        label="Passed",
    )

    ax.barh(
        labels,
        other,
        left=passed,
        color=ORANGE,
        label="Other outcomes",
    )

    ax.bar_label(
        bars,
        padding=4,
        fmt="%d",
    )

    ax.set_xlim(
        0,
        max(
            sum(groups[key])
            for key in labels
        ) + 2,
    )

    ax.set_xlabel("Number of tests")

    ax.set_title(
        "AXIOM automated test execution",
        loc="left",
        fontweight="bold",
    )

    ax.invert_yaxis()
    ax.legend(frameon=False, loc="lower right")

    fig.text(
        0.12, 0.01,
        f"Passed: {summary['passed']} / "
        f"{summary['total_parsed']} tests",
        fontsize=9,
        color="#555555",
    )

    save_figure(
        fig,
        "FIG-004_automated_test_execution",
        "Observed automated test outcomes by test class. "
        "Passing tests do not establish code coverage, "
        "complete security, or real-world repair accuracy.",
        "results/raw/test_execution.json",
    )


def main():
    source = RAW / "EXP-002.json"

    if not source.exists():
        raise FileNotFoundError(source)

    data = json.loads(
        source.read_text(encoding="utf-8-sig")
    )

    plot_retrieval(data)
    plot_reranking(data)
    plot_latency(data)

    summary = capture_tests()
    plot_tests(summary)

    (FIGURES / "manifest.json").write_text(
        json.dumps({
            "generated_utc": datetime.now(
                timezone.utc
            ).isoformat(),
            "matplotlib_version": matplotlib.__version__,
            "figures": manifest,
        }, indent=2),
        encoding="utf-8",
    )

    print(
        f"\nGenerated {len(manifest)} figure files."
    )

    print(f"Figure directory: {FIGURES}")

    if summary["return_code"] != 0:
        raise SystemExit(
            "Tests did not all pass. Inspect captured logs."
        )


if __name__ == "__main__":
    main()
