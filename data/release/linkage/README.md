# Pradhan seat links between consecutive elections

| File | Row |
| --- | --- |
| `gp_2008_2014.parquet` | A 2008 pradhan seat paired with its 2014 seat |
| `gp_2014_2019.parquet` | A 2014 pradhan seat paired with its 2019 seat |

Each side carries its source key (`district`, `block`, `gram_panchayat`, as
printed and trimmed), suffixed with its year, with the folded name used for
matching. `name_score` is the match score, and `shared_candidate_name` says
whether any folded candidate name appears in both elections. A link states
that two GP names agree inside one block. It is not an official identifier or proof of
unchanged boundaries.

All 89 block names agree across 2008, 2014 and 2019, so pairs are formed only
inside the same district and block. Names are folded to absorb Devanagari
spelling variants: nukta, chandrabindu, a nasal before a consonant written as
anusvara, long and short vowels, श/ष/स, ण/न, व/ब. 2014's list serials
("103-अजोलीमल्ली") are removed. Place qualifiers veto a pair whose counterpart
states a different one: position (मल्ला/म0 upper, बिचला middle, तल्ला/त0
lower), twin villages (खुर्द, कलां) and part numbers (नं0-2). preclink makes the
optimal one-to-one assignment among pairs scoring at least 0.80.

A name printed twice in one block, or printed once with two reservations, is
two GPs that the file cannot tell apart. Neither is linked.

## Checks

The check shares nothing with the GP name: whether any candidate name recurs
across the two elections. Common names (सुनीता देवी) recur by chance, so the
benchmark shuffles the later candidate lists once within each block. A list
can stay in its original position. Identical and fuzzy refer to whether the
folded GP names agree.

| Pair | GPs (earlier / later) | Linked | Fuzzy links | Shared candidate, identical names | Shared candidate, fuzzy names | Shared candidate, random pairs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2008→2014 | 6,354 / 6,607 | 5,403 | 892 | 8.2% | 7.6% | 3.1% |
| 2014→2019 | 6,607 / 5,840 | 5,042 | 684 | 5.0% | 5.3% | 1.8% |

In 2008→2014, candidate names recur on 372 of 4,511 identical-name links
and 68 of 892 fuzzy links. In 2014→2019, the counts are 218 of 4,358 and
36 of 684. Both groups exceed the shuffled benchmark in each period.
Similar recurrence rates alone cannot establish equal match accuracy.

For comparison, among the same eligible seats in 2008 and 2014, 3,528 pairs
agree on district, block and the printed GP name after removing the list
serial and trimming outer whitespace, before folding or assignment.
`MANIFEST.json` records input and output hashes, the threshold and the
recurrence checks.

```sh
uv run python -m local_elections_uttarakhand.linkage.gp_links
```

## Haridwar, 2010 to 2015

The district polled on a separate schedule. Of 314 GP head contests in the 2010 returns and 308 in the 2015 returns, 271 share their entire printed GP, block and district names after trimming outer whitespace. Each key has one reported winner and reservation and no repeated candidate serial. The [crosswalk](gp_2010_2015.parquet) retains 270 of these pairs. Numbers, suffixes, word order and spelling must all agree. Winner sex and reservation histories play no role in choosing the pairs.

One exact name is ambiguous. Roorkee's 2010 returns contain टोडा कल्याणपुर. The 2015 returns list both टोडा कल्याणपुर and टोडा कल्याणपुर अह0. Page 54 of the Uttarakhand Biodiversity Board's [March 2019 GP directory](../../raw/state_biodiversity_board/local_bodies_2019.pdf) separately lists Toda Kalyanpur Mustakam and TondaKalyanpur Ah. The old result does not identify which extent it covered, so neither successor receives a link. The district's other links establish agreement on the office name and location. Historical boundary schedules would be needed to establish whether every linked GP retained its full territory.

As an independent diagnostic, 32 of 270 linked pairs (11.9%) share a printed candidate name across elections. Among all 12,810 other pairings of linked places within the same block, 641 (5.0%) also share a candidate. The [manifest](gp_2010_2015.manifest.json) records the six block totals and input and output hashes. Rebuild this pair with `uv run python -m local_elections_uttarakhand.linkage.haridwar`.
