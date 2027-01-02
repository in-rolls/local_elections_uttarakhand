"""Check that a change in match order cannot switch the two agreement rates."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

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
            {"left": [1, 0], "right": [1, 0], "name_score": [1.0, 6 / 7]}
        )
        with (
            TemporaryDirectory() as tmp,
            patch.object(gp_links, "OUT", Path(tmp)),
            patch.object(gp_links, "link", return_value=matches),
        ):
            result = gp_links.build_pair(source, 2008, 2014)["validation"]
        self.assertEqual(result["shared_candidate_name_identical_names"], 1)
        self.assertEqual(result["shared_candidate_name_fuzzy_names"], 0)
