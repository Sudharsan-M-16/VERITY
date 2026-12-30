from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree as ET

from verify.suite_reports import check_suite


class SuiteReportsTest(unittest.TestCase):
    def test_full_gate_rejects_omissions_and_infrastructure_skips(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / "SampleIT.java"
            source.write_text("""class SampleIT {
                @Test void guard() {}
                @ParameterizedTest
                @CsvSource({"1", "2"})
                void replay(int i) {}
            }""")
            path = Path(tmp) / "TEST-SampleIT.xml"
            root = ET.Element("testsuite", name="SampleIT", tests="3", failures="0", errors="0", skipped="0")
            for name in ("guard", "replay(int)[1]", "replay(int)[2]"):
                ET.SubElement(root, "testcase", name=name, classname="SampleIT")

            def check():
                path.write_bytes(ET.tostring(root))
                return check_suite(source, path)

            self.assertEqual(3, check())
            with self.assertRaisesRegex(ValueError, "stale"):
                check_suite(source, path, path.stat().st_mtime_ns // 1_000_000 + 1)
            for field in ("skipped", "failures", "errors", "flakes"):
                root.set(field, "1")
                with self.assertRaises(ValueError):
                    check()
                root.set(field, "0")
            ET.SubElement(root[0], "skipped")
            with self.assertRaises(ValueError):
                check()
            root.remove(root[0])
            root.set("tests", "2")
            with self.assertRaisesRegex(ValueError, "methods"):
                check()
