"""Uttarakhand's qualifiers, and agreement rates that ignore match order."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import gp_match
import pandas as pd

from local_elections_uttarakhand.linkage import gp_links


class AgreementTest(TestCase):
    def test_reverse_order(self):
        source = pd.DataFrame(
            {
                "year": [2008, 2008, 2014, 2014],
                "district_raw": "D",
                "block_raw": "B",
                "office_raw": gp_links.OFFICE,
                "reserved_raw": "R",
                "gram_panchayat_raw": ["कमल", "राम", "कमला", "राम"],
                "candidate_raw": ["क", "प", "द", "प"],
            }
        )
        matches = pd.DataFrame(
            {
                "left": [1, 0],
                "right": [1, 0],
                "name_log_odds": [5.0, 3.0],
                "name_share": [1.0, 0.6],
                "link_basis": "name",
            }
        )
        review = pd.DataFrame(columns=["left", "right", "name_share", "review_reason"])
        with (
            TemporaryDirectory() as tmp,
            patch.object(gp_links, "OUT", Path(tmp)),
            patch.object(gp_links, "link", return_value=(matches, review, {})),
        ):
            result = gp_links.build_pair(source, 2008, 2014)[0]["validation"]
        self.assertEqual(result["shared_candidate_name_identical_names"], 1)
        self.assertEqual(result["shared_candidate_name_fuzzy_names"], 0)


class NameTest(TestCase):
    def linked(self, earlier, later):
        sides = [{n: gp_links.read(n) for n in names} for names in (earlier, later)]
        pairs = [(a, b) for a in earlier for b in later]
        links, _ = gp_match.link(pairs, *sides, gp_links.SCRIPT)
        return dict(links.select("left", "right").iter_rows())

    def test_upper_and_lower_villages_stay_apart(self):
        self.assertEqual(self.linked(["सिमली मल्ली"], ["सिमली तल्ली"]), {})
        self.assertEqual(self.linked(["जोशीखोला म0"], ["जोशीखोला त0"]), {})
        self.assertEqual(self.linked(["खेड़ा म0"], ["68-खेड़ा त०"]), {})
        self.assertEqual(self.linked(["रामपुर नं0-1"], ["रामपुर नं0-2"]), {})

    def test_serials_and_usual_spellings_link(self):
        pairs = {
            "103-अजोलीमल्ली": "अजोली मल्ली",
            "काण्डा": "कांडा",
            "97-सीली त०": "सीली तल्ली",
        }
        self.assertEqual(self.linked(list(pairs), list(pairs.values())), pairs)
