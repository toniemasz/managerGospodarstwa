"""Dashboard presentation uses the existing lifecycle dates without database writes."""

import re
from datetime import date
from pathlib import Path

import pytest
from django.template.loader import get_template, render_to_string

from sows.services.sow_lifecycle import Sow, SowEvent


@pytest.mark.parametrize("stage", ["lactating", "idle", "inseminated", "pregnant", "missing_date"])
def test_dashboard_farrowing_date_matches_current_status(stage):
    sow = Sow(1, "PL12", date(2024, 1, 1), date(2024, 1, 1))
    events = [SowEvent("FARROWING", date(2026, 10, 1), {"alive": 10})]
    if stage in {"idle", "inseminated", "pregnant"}:
        events.append(SowEvent("WEANING", date(2026, 10, 28), {"count": 10}))
    if stage in {"inseminated", "pregnant"}:
        events.append(SowEvent("INSEMINATION", date(2026, 11, 1), {}))
    if stage == "pregnant":
        events.append(SowEvent("PREGNANCY_CHECK", date(2026, 12, 1), {"result": "TAK"}))
    sow.load_history(events)
    if stage == "missing_date":
        sow.last_farrowing_date = None
        sow.expected_farrowing_date = date(2027, 2, 23)
    html = render_to_string("sows/dashboard.html", {"all_sows": [sow]})
    row = re.search(r'<tr class="sow-row"[\s\S]*?</tr>', html).group()
    cell = re.findall(r"<td\b[\s\S]*?</td>", row)[5]
    assert '<th data-sort-type="date">Poród</th>' in html
    if stage == "lactating":
        assert "01.10.2026" in cell
        assert "Ostatni poród" in cell
        assert 'data-sort-value="2026-10-01"' in cell
        assert "Przewidywany poród" not in cell
    elif stage in {"inseminated", "pregnant"}:
        assert sow.expected_farrowing_date.strftime("%d.%m.%Y") in cell
        assert "Przewidywany poród" in cell
        assert "Ostatni poród" not in cell
        assert "01.10.2026" not in cell
    else:
        assert 'data-sort-value=""' in cell
        assert "Ostatni poród" not in cell
        assert "Przewidywany poród" not in cell
        assert "01.10.2026" not in cell


def test_all_table_templates_compile():
    templates = Path(__file__).resolve().parents[3] / "templates"
    for path in templates.rglob("*.html"):
        if "<table" in path.read_text(encoding="utf-8"):
            get_template(str(path.relative_to(templates)))
