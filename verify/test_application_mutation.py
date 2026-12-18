"""A missing run, unrelated failure or skipped protection is not a killed mutation."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import xml.etree.ElementTree as ET

from verify.application_mutation import FAULTS, GUARDS, ROOT, guard_report


class ApplicationMutationTest(unittest.TestCase):
    def test_each_archived_edit_has_one_real_target(self):
        edits = [(g.source, g.original, g.changed) for g in GUARDS.values()]
        edits.extend(("src/main/java/com/verity/" + path, before, after)
                     for path, before, after, _ in FAULTS.values())
        for source, original, changed in edits:
            with self.subTest(source=source, edit=original):
                self.assertNotEqual(original, changed)
                self.assertEqual((ROOT / source).read_text(encoding="utf-8").count(original), 1)

    def test_only_the_selected_assertion_can_reject_a_mutant(self):
        guard = GUARDS["admission"]
        with TemporaryDirectory() as tmp:
            target = Path(tmp)
            path = target / "failsafe-reports" / f"TEST-com.verity.{guard.suite}.xml"
            path.parent.mkdir()
            suite = ET.Element("testsuite", tests="1", skipped="0", errors="0", failures="0", flakes="0")
            case = ET.SubElement(suite, "testcase", name=guard.method, classname="com.verity." + guard.suite)

            def check(mutated):
                path.write_bytes(ET.tostring(suite))
                guard_report(target, guard, mutated)

            check(False)
            with self.assertRaises(ValueError):
                check(True)
            suite.set("failures", "1")
            failure = ET.SubElement(case, "failure", type="org.opentest4j.AssertionFailedError",
                                    message="ACCEPTED expected: 429 but was: 202")
            check(True)
            with self.assertRaises(ValueError):
                check(False)
            for element, field, wrong in ((failure, "message", "expected: 429 but was: 500"),
                                          (failure, "type", "java.lang.RuntimeException"),
                                          (case, "name", "unrelated"), (suite, "skipped", "1"),
                                          (suite, "errors", "1"), (suite, "flakes", "1")):
                with self.subTest(field=field), self.assertRaises(ValueError):
                    saved = element.get(field)
                    element.set(field, wrong)
                    check(True)
                element.set(field, saved)
