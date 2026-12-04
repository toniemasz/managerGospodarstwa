"""Focused browser checks; requires optional Playwright and local Chrome."""

import os
from html import escape
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_BROWSER_TESTS") != "1",
    reason="Optional browser checks: set RUN_BROWSER_TESTS=1",
)


@pytest.fixture(scope="module")
def browser():
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as runtime:
        browser = runtime.chromium.launch(channel="chrome", headless=True)
        yield browser
        browser.close()


@pytest.fixture
def page(browser):
    page = browser.new_page(viewport={"width": 1440, "height": 1000})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)
    yield page
    page.close()
    assert not errors


def table(table_id, values, sort_type="auto", attributes=""):
    rows = "".join(
        f'<tr data-key="{index}" data-filter="{index % 2}" data-search="wiersz {index}">'
        f'<td data-sort-value="{escape(value, quote=True)}">{escape(value)}</td>'
        '<td><button type="button">Szczegóły</button></td></tr>'
        for index, value in enumerate(values)
    )
    return (
        f'<div class="table-scroll"><table id="{table_id}" {attributes}>'
        f'<thead><tr><th data-sort-type="{sort_type}">Wartość</th>'
        f'<th data-sort-type="none">Akcje</th></tr></thead><tbody>{rows}</tbody></table></div>'
    )


def mount(page, markup):
    page.set_content(
        f'<html lang="pl"><body><section class="panel">{markup}</section></body></html>'
    )
    for path in (
        "base/variables.css", "base/base.css", "components/tables.css",
        "components/forms.css", "pages/responsive.css",
    ):
        page.add_style_tag(path=str(ROOT / "static/css" / path))
    page.add_script_tag(path=str(ROOT / "static/js/core/table-manager.js"))
    page.evaluate("enhanceDataTables()")


def row_order(page, table_id="first", visible=False):
    suffix = ":visible" if visible else ""
    return page.locator(f"#{table_id} tbody tr[data-key]{suffix}").evaluate_all(
        "rows => rows.map(row => Number(row.dataset.key))"
    )


@pytest.mark.parametrize(
    "sort_type,values,ascending,descending",
    [
        ("number", ["10", "-2.5", "0", "", "10"], [1, 2, 0, 4, 3], [0, 4, 2, 1, 3]),
        ("auto", ["1\u00a0234,50 zł", "−5,25 zł", "0 zł", "—"], [1, 2, 0, 3], [0, 2, 1, 3]),
        ("natural", ["PL10", "PL2", "PL1", ""], [2, 1, 0, 3], [0, 1, 2, 3]),
        ("text", ["Żyto", "Łubin", "Żółć", "Zboże", ""], [1, 3, 2, 0, 4], [0, 2, 3, 1, 4]),
        ("date", ["2026-01-02", "2025-12-31", "2026-01-01", ""], [1, 2, 0, 3], [0, 2, 1, 3]),
        ("auto", ["02.01.2026", "31.12.2025", "01.01.2026", "--"], [1, 2, 0, 3], [0, 2, 1, 3]),
        (
            "datetime",
            ["2026-01-01T10:00:00+01:00", "2026-01-01T08:30:00Z", "2026-01-01T09:30:00+01:00", ""],
            [1, 2, 0, 3], [0, 1, 2, 3],
        ),
        (
            "auto", ["01.01.2026 10:00", "31.12.2025 23:59", "01.01.2026 09:59", ""],
            [1, 2, 0, 3], [0, 2, 1, 3],
        ),
    ],
)
def test_sort_types_and_empty_values_in_both_directions(
    page, sort_type, values, ascending, descending,
):
    mount(page, table("first", values, sort_type, 'data-no-pagination="true"'))
    assert row_order(page) == list(range(len(values)))
    page.locator("#first th button").click()
    assert row_order(page) == ascending
    assert page.locator("#first th").first.get_attribute("aria-sort") == "ascending"
    page.locator("#first th button").click()
    assert row_order(page) == descending
    assert page.locator("#first th").first.get_attribute("aria-sort") == "descending"
    assert page.locator(".pagination-controls").count() == 0


def test_sort_all_filtered_rows_before_pagination_and_keep_nodes_and_events(page):
    mount(page, table("first", [str(value) for value in range(24, 0, -1)], "number"))
    page.evaluate("""() => {
        window.originalRows = [...document.querySelectorAll('#first tbody tr[data-key]')];
        window.clicked = 0;
        originalRows[23].querySelector('button').addEventListener('click', () => window.clicked++);
    }""")
    assert row_order(page, visible=True) == list(range(10))
    page.locator("#first th button").click()
    assert row_order(page, visible=True) == list(range(23, 13, -1))
    page.locator('#first tr[data-key="23"] td button').click()
    assert page.evaluate("window.clicked") == 1
    assert page.evaluate("""originalRows.every(row =>
        document.querySelector('#first tr[data-key="' + row.dataset.key + '"]') === row)
    """)
    page.get_by_role("button", name="Następna strona").click()
    assert row_order(page, visible=True) == list(range(13, 3, -1))
    controls = page.locator('[data-table-owner="first"].table-footer-controls')
    controls.locator('input[type="search"]').fill("wiersz 2")
    assert row_order(page, visible=True) == [23, 22, 21, 20, 2]
    controls.locator('input[type="search"]').fill("nieistniejący")
    assert page.locator('#first .empty-table').is_visible()
    controls.locator('input[type="search"]').fill("")
    assert row_order(page, visible=True) == list(range(23, 13, -1))


def test_multiple_tables_have_independent_existing_and_generated_controls(page):
    controls = """<div class="table-footer-controls"><input type="search">
        <select data-table-filter><option value="ALL">Wszystkie</option>
            <option value="1">Nieparzyste</option></select>
        <select data-table-limit><option>2</option><option>10</option></select></div>"""
    mount(
        page, table("first", ["3", "1", "2"], "number") + controls
        + '<div class="pagination-controls"></div>' + table("second", ["B", "A"]),
    )
    assert page.locator(".table-footer-controls").count() == 2
    assert page.locator(".pagination-controls").count() == 2
    page.locator("#first th button").click()
    assert row_order(page, visible=True) == [1, 2]
    assert row_order(page, "second", visible=True) == [0, 1]
    page.locator('[data-table-owner="first"] [data-table-filter]').select_option("1")
    assert row_order(page, visible=True) == [1]
    page.locator('[data-table-owner="first"] input[type="search"]').fill("brak wyniku")
    assert row_order(page, visible=True) == []
    assert row_order(page, "second", visible=True) == [0, 1]
    page.locator("#second th button").click()
    assert row_order(page, "second", visible=True) == [1, 0]
    page.evaluate("enhanceDataTables()")
    assert page.locator(".table-footer-controls").count() == 2
    assert page.locator("#second th button").count() == 1


def test_checkbox_columns_and_editable_tables_and_explicit_opt_out(page):
    selectable = table("first", ["3", "2", "1"], "number").replace(
        '<td><button', '<td><input type="checkbox"><button',
    )
    editable = table("editable", ["2", "1"]).replace(
        "<td data-sort-value=", '<td><input type="number" value="1"></td><td data-sort-value=',
    )
    mount(
        page, selectable + editable
        + table("fixed", ["2", "1"], attributes='data-table-sort="false"'),
    )
    page.locator('#first tr[data-key="0"] input').check()
    page.locator("#first th button").click()
    assert row_order(page) == [2, 1, 0]
    assert page.locator('#first tr[data-key="0"] input').is_checked()
    assert page.locator("#first th button").count() == 1
    assert page.locator("#editable th button, #fixed th button").count() == 0
    assert page.locator(".pagination-controls").count() == 0


def test_mobile_controls_keyboard_reset_and_authoritative_empty_key(page):
    page.set_viewport_size({"width": 360, "height": 800})
    markup = table("first", ["10", "2", ""], "number", 'data-no-pagination="true"')
    markup = markup.replace('data-sort-value=""></td>', 'data-sort-value="">Podpis 99</td>')
    mount(page, markup)
    column = page.locator("#first-sort-column")
    direction = page.locator("#first-sort-direction")
    assert column.is_visible() and direction.is_visible()
    assert direction.is_disabled()
    column.select_option("0")
    assert row_order(page) == [1, 0, 2]
    direction.select_option("desc")
    assert row_order(page) == [0, 1, 2]
    direction.select_option("asc")
    assert row_order(page) == [1, 0, 2]
    column.select_option("")
    assert row_order(page) == [0, 1, 2]
    page.set_viewport_size({"width": 1440, "height": 1000})
    button = page.locator("#first th button")
    button.focus()
    page.keyboard.press("Enter")
    assert row_order(page) == [1, 0, 2]
    assert button.evaluate("element => getComputedStyle(element).outlineStyle") != "none"


def test_dashboard_layout_widths_themes_densities_and_zoom(page, tmp_path):
    from datetime import date

    from django.template.loader import render_to_string

    from sows.services.sow_lifecycle import Sow, SowEvent

    sows = []
    for index in range(12):
        sow = Sow(index + 1, f"PL{12 - index}", date(2024, 1, 1), date(2024, 1, 1))
        sow.load_history([SowEvent("FARROWING", date(2026, 11, 20), {"born_alive": 12})])
        sow.piglets_in_care = 12
        sow.operational_label = "Kontrola maciory i prosiąt — najbliższa czynność produkcyjna"
        sow.operational_date = date(2026, 12, 4)
        sow.operational_priority = "today"
        sows.append(sow)
    html = render_to_string("sows/dashboard.html", {"all_sows": sows, "total_sows": len(sows)})

    def serve(route):
        path = route.request.url.split("manager.test", 1)[-1].split("?", 1)[0]
        if path.startswith("/static/"):
            route.fulfill(path=str(ROOT / path.lstrip("/")))
        else:
            route.fulfill(body=html, content_type="text/html")

    page.route("http://manager.test/**", serve)
    page.goto("http://manager.test/", wait_until="networkidle")
    for width in (360, 720, 900, 1024, 1440):
        page.set_viewport_size({"width": width, "height": 1000})
        themes = (("light", "light"), ("dark", "dark"), ("system", "light"), ("system", "dark"))
        for theme, system in themes:
            page.emulate_media(color_scheme=system)
            for density in ("compact", "standard", "comfortable"):
                page.evaluate("""([theme, density]) => {
                    document.documentElement.className = `theme-${theme} ui-density-${density}`;
                    document.body.className = `ui-scale-${density}`;
                }""", [theme, density])
                assert page.evaluate(
                    "document.documentElement.scrollWidth <= innerWidth"
                ), (width, theme, density)
                column = page.locator("#sowsTable-sort-column")
                assert column.is_visible() == (width <= 720)
                if width <= 720:
                    assert column.bounding_box()["height"] >= 44
                    assert column.bounding_box()["width"] >= 150
                    column.select_option("0")
                    page.locator("#sowsTable-sort-direction").select_option("desc")
                else:
                    page.locator("#sowsTable th button").first.click()
                assert page.locator('#sowsTable tr[data-pagination-empty="true"]').is_hidden()
    page.set_viewport_size({"width": 1440, "height": 1000})
    page.evaluate("document.documentElement.style.zoom = '2'")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.evaluate("document.documentElement.style.zoom = ''")
    page.screenshot(path=str(tmp_path / "dashboard-desktop.png"), full_page=True)
    page.set_viewport_size({"width": 360, "height": 1000})
    page.goto("http://manager.test/", wait_until="networkidle")
    page.locator("#sowsTable-sort-column").scroll_into_view_if_needed()
    page.screenshot(path=str(tmp_path / "dashboard-mobile.png"))
