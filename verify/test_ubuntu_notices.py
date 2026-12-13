"""Exercise notice-to-package matching separately from the real dpkg comparison."""
import bz2
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from verify.ubuntu_notices import check


class UbuntuNoticeTest(unittest.TestCase):
    @patch("verify.ubuntu_notices.subprocess.check_output")
    def test_binary_mapping_and_incomplete_comparison(self, compare):
        with TemporaryDirectory() as folder:
            bom = Path(folder) / "bom.json"
            feed = Path(folder) / "feed.bz2"
            bom.write_text(json.dumps({
                "metadata": {"component": {"version": "fixture"}, "properties": [
                    {"name": "verity:image", "value": "sha256:" + "a" * 64}]},
                "components": [{"name": "deb/liba/amd64", "version": "1:2.1-2"}]}))
            feed.write_bytes(bz2.compress(b"""
                <root><definitions><definition>
                <metadata><platform>Ubuntu 26.04 LTS</platform><reference source="USN" ref_id="test"/></metadata>
                <criteria><criterion test_ref="t"/></criteria></definition></definitions>
                <dpkginfo_test id="t"><object object_ref="o"/><state state_ref="s"/></dpkginfo_test>
                <dpkginfo_object id="o"><name var_ref="v"/></dpkginfo_object>
                <constant_variable id="v"><value>other</value><value>liba</value></constant_variable>
                <dpkginfo_state id="s"><evr operation="less than">1:2.1-3</evr></dpkginfo_state></root>"""))
            compare.return_value = "older\nolder\ncurrent\n"
            self.assertEqual(check(bom, feed)["potential_matches"], [("liba", "1:2.1-2", "1:2.1-3", "test")])
            self.assertEqual(compare.call_args.kwargs["input"].splitlines()[0], "1:2.1-2 1:2.1-3")
            for output in ("older\ncurrent\n", "current\ncurrent\ncurrent\n", "error\nolder\ncurrent\n"):
                compare.return_value = output
                with self.assertRaises(ValueError):
                    check(bom, feed)
