"""Match Haridwar pradhan seats on their complete printed place names."""

import json
from collections import Counter

import pandas as pd

from local_elections_uttarakhand.linkage.gp_links import DATA, KEY, OFFICE, OUT, sha

SOURCE = DATA / "release/panchayat_candidates_haridwar.parquet"
DIRECTORY = DATA / "raw/state_biodiversity_board/local_bodies_2019.pdf"
AMBIGUOUS = ("हरिद्वार", "रूड़की", "टोडा कल्याणपुर")


def offices(records, year):
    rows = records.loc[
        records.year.eq(year) & records.office_raw.str.strip().eq(OFFICE)
    ].copy()
    for key in KEY:
        rows[key] = rows[f"{key}_raw"].str.strip()
        if rows[key].isna().any() or rows[key].eq("").any():
            raise ValueError(f"Missing {key} in {year}")
    grouped = rows.groupby(KEY)
    if (
        grouped[["winner_raw", "winner_votes_raw", "reserved_raw"]]
        .nunique(dropna=False)
        .gt(1)
        .any()
        .any()
        or rows.duplicated([*KEY, "candidate_serial_raw"]).any()
    ):
        raise ValueError(f"Conflicting contests under a single place key in {year}")
    return grouped.candidate_raw.agg(lambda s: set(s.dropna().str.strip()) - {""})


def build():
    source = pd.read_parquet(SOURCE)
    earlier, later = (offices(source, y).to_dict() for y in [2010, 2015])
    if (
        AMBIGUOUS not in earlier
        or not {AMBIGUOUS, (*AMBIGUOUS[:2], "टोडा कल्याणपुर अह0")} <= later.keys()
    ):
        raise ValueError("Recheck the two Toda Kalyanpur entries against the directory")
    keys = sorted((earlier.keys() & later.keys()) - {AMBIGUOUS})
    rows = []
    for place in keys:
        row = {
            f"{k}_{year}": value
            for year in [2010, 2015]
            for k, value in zip(KEY, place, strict=True)
        }
        row["name_score"] = 1.0
        row["shared_candidate_name"] = bool(earlier[place] & later[place])
        rows.append(row)
    # Same-block off-diagonal pairs provide a benchmark for common personal names.
    other = [
        bool(earlier[a] & later[b])
        for a in keys
        for b in keys
        if a[:2] == b[:2] and a != b
    ]
    output = OUT / "gp_2010_2015.parquet"
    table = pd.DataFrame(rows)
    table.to_parquet(output, index=False)
    manifest = {
        "rule": (
            "Identical trimmed district, block and full GP names. "
            "See README.md for the ambiguous Roorkee entry."
        ),
        "inputs": {str(p): sha(p) for p in [SOURCE, DIRECTORY]},
        "code_sha256": sha(__file__),
        "file": {"path": output.name, "rows": len(rows), "sha256": sha(output)},
        "validation": {
            "gps_2010": len(earlier),
            "gps_2015": len(later),
            "linked_by_block": dict(sorted(Counter(p[1] for p in keys).items())),
            "linked_pairs_sharing_candidate": int(table.shared_candidate_name.sum()),
            "other_same_block_pairs": len(other),
            "other_same_block_pairs_sharing_candidate": sum(other),
        },
    }
    output.with_suffix(".manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    )


if __name__ == "__main__":
    build()
