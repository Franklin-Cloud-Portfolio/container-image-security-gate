import unittest
from discover import discover


class DiscoveryTests(unittest.TestCase):
    def test_stages(self):
        self.assertEqual(discover("from alpine AS build\nFROM build\nCOPY --from=0 /x /x"), ["alpine"])

    def test_copy(self):
        self.assertEqual(discover("FROM scratch\nCOPY --chown=1 --from=org/tool:1 /x /x"), ["org/tool:1"])

    def test_scratch(self):
        self.assertEqual(discover("FROM scratch"), [])

    def test_repeat(self):
        self.assertEqual(discover("FROM a\nFROM b\nFROM a"), ["a", "b"])

    def test_continuation(self):
        self.assertEqual(discover("FROM --platform=$TARGETPLATFORM \\\n# comment\n alpine"), ["alpine"])

    def test_unsupported(self):
        for text in ["", "FROM $IMAGE", "FROM x\nCOPY --from=2 /x /x",
                     "FROM x\nRUN --mount=from=y true", "FROM x\nRUN <<EOF",
                     "FROM a AS b\nFROM c AS b", "FROM x\nCOPY --from=$SRC a b"]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                discover(text)
