"""The documents must not promise what the program does not do, and no number may be typed by hand."""

import ast
import json
import re

import pytest
from conftest import ROOT

from twoclocks import delivery, report, validate, words

DOCS = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]
RESULTS = ROOT / "docs" / "results.json"


def test_the_transfer_specification_is_up_to_date():
    spec = delivery.load_spec(ROOT / "specs" / "boas.yaml")
    text = (ROOT / "docs" / "TRANSFER_SPEC.md").read_text(encoding="utf-8")
    assert text == delivery.describe(spec), "please run: twoclocks docs"


def test_every_test_in_the_requirements_exists():
    text = (ROOT / "docs" / "REQUIREMENTS.md").read_text(encoding="utf-8")
    real = {
        f.name
        for p in (ROOT / "tests").glob("test_*.py")
        for f in ast.walk(ast.parse(p.read_text(encoding="utf-8")))
        if isinstance(f, ast.FunctionDef)
    }
    named = set(re.findall(r"`(test_\w+)`", text))
    assert len(named) > 25 and named <= real, named - real
    rows = [r for r in text.splitlines() if re.match(r"\| R\d+ ", r)]
    assert [int(r.split()[1][1:]) for r in rows] == list(range(1, len(rows) + 1)) and all("`test_" in r for r in rows)


@pytest.mark.parametrize("path", DOCS, ids=lambda p: p.name)
def test_links_lead_somewhere(path):
    for link in re.findall(r"\]\((?!https?:|mailto:|#)([^)#]+)", path.read_text(encoding="utf-8")):
        assert (path.parent / link).exists(), link


def test_the_example_page_is_up_to_date():
    before, after = (ROOT / "src" / "twoclocks" / "page.html").read_text(encoding="utf-8").split("/*DATA*/")
    page = (ROOT / "docs" / "demo.html").read_text(encoding="utf-8")
    assert page.startswith(before) and page.endswith(
        after
    ), "please run: twoclocks demo, and copy demo/curated/dashboard.html to docs/demo.html"
    assert "made-up" in page and "sub-" not in page, "only made-up nights belong into the example"


@pytest.mark.skipif(not RESULTS.exists(), reason="the study has not been run")
def test_the_numbers_in_the_documents_are_those_of_the_study():
    n = json.loads(RESULTS.read_text(encoding="utf-8"))
    assert (ROOT / "docs" / "RESULTS.md").read_text(encoding="utf-8") == words.results(n)
    assert (ROOT / "docs" / "VALIDATION.md").read_text(encoding="utf-8") == validate.document(n["q10"])
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert readme.split(report.MARKS[0])[1].split(report.MARKS[1])[0].strip() == words.summary(n)
