"""Generate reproducible AXIOM verification figures."""

import csv
import hashlib
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap

RAW = Path("results/raw")
FIG = Path("results/figures")
DATA = Path("results/processed")

FIG.mkdir(parents=True, exist_ok=True)
DATA.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 11,
    "axes.titlesize": 15,
    "axes.labelsize": 11,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "savefig.facecolor": "white",
    "pdf.fonttype": 42,
    "svg.fonttype": "none",
})

exp4_path = RAW / "EXP-004.json"

exp10_path = RAW / "EXP-010_20261207T044823830135Z.json"

exp4 = json.loads(
    exp4_path.read_text(encoding="utf-8-sig")
)

exp10 = json.loads(
    exp10_path.read_text(encoding="utf-8-sig")
)

assert exp10["status"] == "verified"
assert exp10["human_approved"]
assert exp10["source_unchanged"]

manifest_path = FIG / "manifest.json"

manifest = (
    json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    if manifest_path.exists()
    else {"figures": []}
)

assert isinstance(manifest["figures"], list)


def save_figure(fig, name, caption, source):

    for extension in ("png", "svg", "pdf"):

        path = FIG / f"{name}.{extension}"

        fig.savefig(
            path,
            dpi=300,
            bbox_inches="tight",
        )

        entry = {
            "file": path.name,
            "caption": caption,
            "source": str(source).replace("\\", "/"),
            "sha256": hashlib.sha256(
                path.read_bytes()
            ).hexdigest(),
        }

        manifest["figures"] = [
            item for item in manifest["figures"]
            if item.get("file") != path.name
        ]

        manifest["figures"].append(entry)

        print("Saved:", path)

    plt.close(fig)


def save_csv(name, header, rows):

    with (DATA / f"{name}.csv").open(
        "w", newline="", encoding="utf-8"
    ) as file:

        writer = csv.writer(file)
        writer.writerow(header)
        writer.writerows(rows)


def verification_matrix(labels, values, title, name, source):

    fig, ax = plt.subplots(figsize=(8.2, 4.5))

    ax.imshow(
        values,
        cmap=ListedColormap(["#FCE8E6", "#DDF3E6"]),
        vmin=0,
        vmax=1,
        aspect="auto",
    )

    columns = [
        "Regression",
        "Independent",
        "Acceptance",
    ]

    ax.set_xticks(range(len(columns)), columns)
    ax.set_yticks(range(len(labels)), labels)

    for i, row in enumerate(values):
        for j, value in enumerate(row):

            if j == 2:
                text = "Accepted" if value else "Rejected"
            else:
                text = "Pass" if value else "Fail"

            ax.text(
                j,
                i,
                text,
                ha="center",
                va="center",
                fontweight="bold",
                color="#146C43" if value else "#B42318",
            )

    ax.set_title(
        title,
        loc="left",
        fontweight="bold",
        pad=20,
    )

    for spine in ax.spines.values():
        spine.set_visible(False)

    ax.tick_params(length=0, pad=12)

    save_figure(
        fig,
        name,
        title + ". Controlled synthetic experiment.",
        source,
    )

    save_csv(
        name,
        ["candidate"] + columns,
        [
            [label] + list(row)
            for label, row in zip(labels, values)
        ],
    )


# FIG-005: Human-defined verification controls

labels = []
values = []

display_names = {
    "original_defect": "Original defect",
    "hardcoded_repair": "Hardcoded repair",
    "general_repair": "General repair",
}

for candidate in exp4["candidates"]:

    labels.append(
        display_names.get(
            candidate["candidate"],
            candidate["candidate"],
        )
    )

    values.append([
        int(candidate["regression"]["passed"]),
        int(candidate["independent"]["passed"]),
        int(candidate["accepted"]),
    ])

verification_matrix(
    labels,
    values,
    "Regression tests alone can miss incorrect repairs",
    "FIG-005_behavioural_controls",
    exp4_path,
)


# FIG-006: Recovered model-generated repair

labels = [
    "Original defect",
    "Recovered model repair",
]

values = [
    [
        int(exp10[key]["regression"]["passed"]),
        int(exp10[key]["independent"]["passed"]),
        int(exp10[key]["accepted"]),
    ]
    for key in ("baseline", "repaired")
]

verification_matrix(
    labels,
    values,
    "Behavioural verification of a recovered model repair",
    "FIG-006_verified_model_repair",
    exp10_path,
)


# FIG-007: Recorded verification latency

checks = ["Regression", "Independent"]

baseline = [
    exp10["baseline"][key]["elapsed_seconds"]
    for key in ("regression", "independent")
]

repaired = [
    exp10["repaired"][key]["elapsed_seconds"]
    for key in ("regression", "independent")
]

fig, ax = plt.subplots(figsize=(8, 4.8))

positions = [0, 1]
width = 0.32

bars1 = ax.bar(
    [x - width / 2 for x in positions],
    baseline,
    width,
    label="Original defect",
    color="#64748B",
)

bars2 = ax.bar(
    [x + width / 2 for x in positions],
    repaired,
    width,
    label="Recovered repair",
    color="#087F5B",
)

ax.bar_label(bars1, fmt="%.3f", padding=4)
ax.bar_label(bars2, fmt="%.3f", padding=4)

ax.set_xticks(positions, checks)
ax.set_ylabel("Elapsed execution time (seconds)")

ax.set_title(
    "Recorded behavioural verification latency",
    loc="left",
    fontweight="bold",
)

ax.set_ylim(
    0,
    max(baseline + repaired) * 1.35,
)

ax.legend(frameon=False)
ax.grid(axis="y", alpha=0.15)
ax.set_axisbelow(True)

ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)

fig.text(
    0.12,
    -0.02,
    "Single controlled run; not a statistical speed benchmark.",
    fontsize=9,
    color="#64748B",
)

save_figure(
    fig,
    "FIG-007_verification_latency",
    "Recorded Docker verification latency for EXP-010. "
    "Single observation per condition.",
    exp10_path,
)

save_csv(
    "FIG-007_verification_latency",
    ["check", "original_seconds", "repaired_seconds"],
    [
        [check, a, b]
        for check, a, b in zip(
            checks, baseline, repaired
        )
    ],
)

manifest_path.write_text(
    json.dumps(manifest, indent=2),
    encoding="utf-8",
)

print("\nAll verification figures generated.")
print("Additional live inference calls: 0")
print("Additional inference cost: $0")

