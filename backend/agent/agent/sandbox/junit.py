"""Parse pytest's junit XML into a TestReport."""
from __future__ import annotations

import xml.etree.ElementTree as ET

from agent.sandbox.models import TestReport


def _node_id(case: ET.Element) -> str:
    classname = case.get("classname", "")
    name = case.get("name", "")
    file = case.get("file")
    if not file:
        # pytest classname: "tests.test_pricing" or "tests.test_pricing.TestClass"
        parts = classname.split(".")
        module_parts = [p for p in parts if not p[:1].isupper()]
        class_parts = parts[len(module_parts):]
        file = "/".join(module_parts) + ".py" if module_parts else ""
        if class_parts:
            name = "::".join([*class_parts, name])
    return f"{file}::{name}" if file else name


def parse_junit(xml_text: str) -> TestReport:
    root = ET.fromstring(xml_text)
    total = passed = failed = errors = skipped = 0
    failed_tests: list[str] = []
    for case in root.iter("testcase"):
        total += 1
        if case.find("failure") is not None:
            failed += 1
            failed_tests.append(_node_id(case))
        elif case.find("error") is not None:
            errors += 1
            failed_tests.append(_node_id(case))
        elif case.find("skipped") is not None:
            skipped += 1
        else:
            passed += 1
    # Collection errors appear as suite-level errors with no testcase.
    for suite in root.iter("testsuite"):
        declared = int(suite.get("errors", 0))
        counted = sum(1 for c in suite.iter("testcase") if c.find("error") is not None)
        if declared > counted:
            errors += declared - counted
            failed_tests.append(f"<collection error in {suite.get('name', 'suite')}>")
    return TestReport(total, passed, failed, errors, skipped, sorted(failed_tests))
