"""Link pradhan (gram panchayat head) seats between consecutive elections.

No GP identifier survives between elections. All 89 block names agree across
2008, 2014 and 2019, so a GP pair is a candidate only inside the same district
and block. gp_match decides which names match. No second fact is available.

2014 prints a serial before every name ("103-अजोलीमल्ली"); it is a list position,
not part of the name, and is removed. Kumaon and Garhwal names distinguish
neighbouring villages by position (मल्ला upper, बिचला middle, तल्ला lower, often
abbreviated म0, त0), twins by खुर्द/कलां, and parts by number (नं0-2). These
are read off the name here, and a pair that states different ones never links.

Names repeated within a block in one election (one name for two GPs, or one
name printed with two reservations) are left unlinked: nothing in the file tells
the two apart.

The check shares nothing with the GP name: the share of linked pairs that have a
candidate name in common across the two elections, against random pairs in the
same block.
"""

import argparse
import hashlib
import json
import re
import unicodedata
from importlib.metadata import version
from pathlib import Path

import gp_match
import numpy as np
import pandas as pd

DATA = Path("data")
SOURCE = DATA / "release" / "panchayat_candidates.parquet"
OUT = DATA / "release" / "linkage"
REVIEW = DATA / "checks" / "gp_links_to_review.csv"
OFFICE = "प्रधान (ग्राम पंचायत)"
PAIRS = [(2008, 2014), (2014, 2019)]
KEY = ["district", "block", "gram_panchayat"]
SCRIPT = "hindi_hindi"
EXCEPTIONS = DATA / "manual" / "gp_exceptions.csv"
# No second fact can stop a doubtful name here, so the cutoff is above gp_match's 0.5.
# With half the GPs hidden, 0.65 halved the share of wrong links.
NAME_SHARE = 0.65

# 2014 prints त० and धारी-१ where the other years print त0 and धारी-1.
DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
SERIAL = re.compile(r"^\s*\d+\s*[-.]\s*")
QUALIFIERS = {
    "position": {
        "upper": r"मल्ल[ाी]|म0",
        "middle": r"बिचल[ाी]|बि0",
        "lower": r"तल्ल[ाी]|त0",
    },
    "twin": {"khurd": r"खुर्द", "kalan": r"कलां|कला[ंँ]"},
}
NUMBER = re.compile(r"(?:नं?0\s*-?\s*|[-&\s])([0-9]+)\s*\)?\s*$")
FOLDS = [
    (r"[‌‍़]", ""),  # joiners, nukta
    (r"ँ", "ं"),  # chandrabindu -> anusvara
    (r"[ङञणनम]्", "ं"),  # nasal + virama -> anusvara (काण्डा = कांडा)
    (r"ी", "ि"),
    (r"ू", "ु"),
    (r"ै", "े"),
    (r"ौ", "ो"),
    (r"[शष]", "स"),
    (r"ण", "न"),
    (r"व", "ब"),
    (r"[^ऀ-ॿ]", ""),  # spaces, digits, brackets, abbreviation zeros
]


def qualifiers(name):
    name = name.translate(DIGITS)
    found = {}
    for family, members in QUALIFIERS.items():
        hits = {m for m, p in members.items() if re.search(p, name)}
        if len(hits) == 1:
            found[family] = hits.pop()
    number = NUMBER.search(name)
    if number:
        found["number"] = int(number.group(1))
    return found


def fold(name):
    text = unicodedata.normalize("NFC", SERIAL.sub("", (name or "").translate(DIGITS)))
    for members in QUALIFIERS.values():
        for pattern in members.values():
            text = re.sub(pattern, " ", text)
    text = NUMBER.sub(" ", text)
    for pattern, replacement in FOLDS:
        text = re.sub(pattern, replacement, text)
    return text


def read(printed):
    """A `gp_match.Name` with Kumaon and Garhwal qualifiers read off."""
    text = SERIAL.sub("", printed.translate(DIGITS))
    found = qualifiers(printed)
    number = found.pop("number", None)
    rest = text
    for members in QUALIFIERS.values():
        for pattern in members.values():
            rest = re.sub(pattern, " ", rest)
    words = re.split(r"[\s()\-.]+", NUMBER.sub(" ", rest))
    return gp_match.Name(
        words=tuple(w for w in map(gp_match.letters, map(gp_match.clean, words)) if w),
        whole=gp_match.letters(gp_match.clean(text)),
        numbers=(number,) if number else (),
        qualifiers=frozenset(found.items()),
    )


def seats(source, year):
    d = source[(source["year"] == year) & (source["office_raw"].str.strip() == OFFICE)]
    d = d.assign(
        district=d["district_raw"].str.strip(),
        block=d["block_raw"].str.strip(),
        gram_panchayat=d["gram_panchayat_raw"].str.strip(),
    )
    candidates = d.groupby(KEY)["candidate_raw"].agg(
        lambda s: frozenset(fold(n) for n in s.dropna() if fold(n))
    )
    g = (
        d.groupby(KEY)
        .agg(
            candidates=("candidate_raw", "size"),
            reservations=("reserved_raw", "nunique"),
        )
        .join(candidates.rename("candidate_names"))
    )
    # one name printed with two reservations is two GPs the file cannot tell
    # apart (the pooled build splits them); neither is linked
    g = g[g["reservations"] <= 1]
    g = g.reset_index()
    g["base"] = g["gram_panchayat"].map(fold)
    g["qualifiers"] = g["gram_panchayat"].map(
        lambda n: json.dumps(qualifiers(n), sort_keys=True)
    )
    # one name for two GPs in a block: neither can be linked
    g = g[~g.duplicated(["district", "block", "base", "qualifiers"], keep=False)].copy()
    g["group"] = g["district"] + "|" + g["block"]
    return g.reset_index(drop=True)


def link(left, right, elections):
    """Linked rows, rows to review, and the share of wrong links with half hidden."""
    sides = [
        {
            key: name
            for key, n in zip(seat_keys(g), g["gram_panchayat"], strict=True)
            if (name := read(n)).words
        }
        for g in (left, right)
    ]
    pairs = gp_match.candidates(
        *(
            {k: {group} for k, group in zip(seat_keys(g), g["group"], strict=True)}
            for g in (left, right)
        )
    )
    pairs = [(a, b) for a, b in pairs if a in sides[0] and b in sides[1]]
    same, different = gp_match.read_exceptions(
        EXCEPTIONS,
        elections,
        *(
            dict(zip(seat_keys(g), g["gram_panchayat"], strict=True))
            for g in (left, right)
        ),
    )
    found, review = gp_match.link(
        pairs,
        *sides,
        SCRIPT,
        name_share=NAME_SHARE,
        same=same,
        different=different,
    )
    scored = gp_match.score_pairs(pairs, *sides, SCRIPT)

    def as_rows(table):
        rows = table.to_pandas()
        for side, g in (("left", left), ("right", right)):
            rows[side] = rows[side].map(dict(zip(seat_keys(g), g.index, strict=True)))
        return rows.astype({"left": "int64", "right": "int64"})

    return as_rows(found), as_rows(review), gp_match.hold_out(scored, NAME_SHARE)


def seat_keys(seats):
    return ["|".join(k) for k in seats[KEY].itertuples(index=False)]


def shared_candidate(a, b):
    return np.array([len(x & y) > 0 for x, y in zip(a, b, strict=True)])


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build_pair(source, a, b):
    ga, gb = seats(source, a), seats(source, b)
    found, review, half_hidden = link(ga, gb, f"{a}_{b}")
    left = ga.loc[found["left"], [*KEY, "base", "candidate_names"]].reset_index(
        drop=True
    )
    right = gb.loc[found["right"], [*KEY, "base", "candidate_names"]].reset_index(
        drop=True
    )
    # random pairs within the same block, as the benchmark for that agreement
    rng = np.random.default_rng(1)
    shuffled = right.groupby(right["district"] + right["block"])[
        "candidate_names"
    ].transform(lambda s: s.iloc[rng.permutation(len(s))].to_numpy())
    random_shared = shared_candidate(left["candidate_names"], shuffled)
    table = pd.concat(
        [
            left[KEY].add_suffix(f"_{a}"),
            right[KEY].add_suffix(f"_{b}"),
            found[["name_log_odds", "name_share", "link_basis"]].round(3),
        ],
        axis=1,
    )
    table["shared_candidate_name"] = shared_candidate(
        left["candidate_names"], right["candidate_names"]
    )
    table["identical"] = (left["base"] == right["base"]).to_numpy()
    table = table.sort_values([f"district_{a}", f"block_{a}", f"gram_panchayat_{a}"])
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"gp_{a}_{b}.parquet"
    identical = table.pop("identical").to_numpy()
    table.to_parquet(path, index=False)
    shared = table["shared_candidate_name"].to_numpy()
    exact = identical.mean()
    checks = {
        f"gps_{a}": len(ga),
        f"gps_{b}": len(gb),
        "linked": len(table),
        "folded_names_identical_share": round(float(exact), 4),
        "shared_candidate_name_linked": round(float(shared.mean()), 4),
        "shared_candidate_name_random_in_block": round(float(random_shared.mean()), 4),
        "shared_candidate_name_identical_names": round(
            float(shared[identical].mean()), 4
        ),
        "shared_candidate_name_fuzzy_names": round(float(shared[~identical].mean()), 4),
        "fuzzy_links": int((~identical).sum()),
        "to_review": len(review),
        "half_hidden": half_hidden,
    }
    to_review = pd.DataFrame(
        {
            "elections": f"{a}_{b}",
            **{k: ga.loc[review["left"], k].to_numpy() for k in KEY[:2]},
            "gram_panchayat_earlier": ga.loc[
                review["left"], "gram_panchayat"
            ].to_numpy(),
            "gram_panchayat_later": gb.loc[
                review["right"], "gram_panchayat"
            ].to_numpy(),
            "name_share": review["name_share"].round(3).to_numpy(),
            "review_reason": review["review_reason"].to_numpy(),
        }
    )
    return {
        "validation": checks,
        "file": {"path": path.name, "rows": len(table), "sha256": sha(path)},
    }, to_review.sort_values(list(to_review.columns[:5]))


def build():
    source = pd.read_parquet(SOURCE)
    built = {f"{a}_{b}": build_pair(source, a, b) for a, b in PAIRS}
    manifest = {
        "purpose": (
            "Research crosswalks between pradhan seats of consecutive elections. "
            "A link states that GP names agree inside the same block, not that "
            "boundaries are unchanged."
        ),
        "matcher": {
            "preclink": version("preclink"),
            "gp_match": version("gp-match"),
            "name_share": NAME_SHARE,
        },
        "inputs": {str(p): sha(p) for p in (SOURCE, EXCEPTIONS)},
        "code_sha256": sha(__file__),
        "pairs": {label: entry for label, (entry, _) in built.items()},
    }
    REVIEW.parent.mkdir(parents=True, exist_ok=True)
    pd.concat([rows for _, rows in built.values()]).to_csv(REVIEW, index=False)
    (OUT / "MANIFEST.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    )
    print(
        json.dumps({k: v["validation"] for k, v in manifest["pairs"].items()}, indent=2)
    )


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    build()
