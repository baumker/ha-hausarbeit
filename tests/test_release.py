import re
import unittest

from hausarbeit import __version__

from . import ROOT


class ReleaseTest(unittest.TestCase):
    def test_version_is_the_same_everywhere(self):
        config = (ROOT / "hausarbeit" / "config.yaml").read_text(encoding="utf-8")
        changelog = (ROOT / "hausarbeit" / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertEqual(re.search(r'^version: "(.+)"$', config, re.M).group(1), __version__)
        self.assertEqual(re.search(r"^## (.+)$", changelog, re.M).group(1), __version__)
