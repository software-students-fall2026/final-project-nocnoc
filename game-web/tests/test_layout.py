"""Tests for the shared layout: the window, htmx, the script and the CSS."""

import json
import re
from pathlib import Path

import pytest
from flask import render_template

STATIC_FOLDER = Path(__file__).parent.parent / "static"
HTMX_CONFIG = {
    "includeIndicatorStyles": False,
    "allowEval": False,
    "allowScriptTags": False,
    "selfRequestsOnly": True,
}
HTMX_CONFIG_TAG = re.compile(r"""<meta name="htmx-config" content='([^']*)'>""")
HTMX_VERSION = re.compile(r'version:"2\.0\.\d+"')
CSS_URL = re.compile(r'url\("([^"]+)"\)')
ROOT_BLOCK = re.compile(r":root\s*\{[^}]*\}")
WRITTEN_COLOR = re.compile(
    r"""
    \#[0-9a-f]{3,8}(?![\w-])    # a hex color such as #fff, not an id like #fade-in
    | \b(?:rgb|hsl)a?\(         # or a color function, such as rgb( or hsla(
    """,
    re.VERBOSE | re.IGNORECASE,
)
DEFINED_VARIABLE = re.compile(r"(--[\w-]+)\s*:")
USED_VARIABLE = re.compile(r"var\(\s*(--[\w-]+)")
ERROR_LISTENERS = [
    'addEventListener("htmx:responseError", showResponseError)',
    'addEventListener("htmx:sendError", showSendError)',
    'addEventListener("htmx:afterRequest", hideErrorAfterSuccess)',
]
LOOKED_UP_ID = re.compile(r'getElementById\("([^"]+)"\)')


@pytest.fixture(name="page")
def render_base_page(app, client):
    """Return base.html rendered on its own, with no page inside."""

    # No real page renders base.html on its own until sign-in exists.
    def show_base_page():
        return render_template("base.html")

    app.add_url_rule("/layout", view_func=show_base_page)

    return client.get("/layout").text


def test_page_sits_in_a_window_and_loads_our_files(page):
    assert '<div class="monitor" data-size="full">' in page
    assert '<main class="desktop" data-layout="single">' in page
    assert '<h1 class="title-bar" id="main-title">' in page
    assert '<footer class="taskbar">' in page
    assert '<div id="error-box" class="message-box" role="alert" hidden></div>' in page
    assert page.index("error-box") < page.index('class="monitor"')
    assert 'href="/static/game.css"' in page
    assert 'src="/static/htmx.min.js"' in page
    assert 'src="/static/game.js"' in page


def test_every_page_but_the_shift_fills_the_browser(client, sign_in):
    sign_in("mei-chen")

    page = client.get("/lounges").text

    assert '<div class="monitor" data-size="full">' in page
    assert '<main class="desktop" data-layout="faculty-lounge">' in page


def test_htmx_config_allows_no_eval_or_inline_styles(page):
    config = HTMX_CONFIG_TAG.search(page).group(1)

    assert json.loads(config) == HTMX_CONFIG


def test_served_htmx_is_version_2_0(client):
    with client.get("/static/htmx.min.js") as response:
        assert HTMX_VERSION.search(response.text)


@pytest.mark.parametrize("listener", ERROR_LISTENERS)
def test_served_game_js_shows_and_clears_errors(client, listener):
    with client.get("/static/game.js") as response:
        assert listener in response.text


def test_game_js_writes_into_the_error_box_on_the_page(page, client):
    with client.get("/static/game.js") as response:
        box_ids = set(LOOKED_UP_ID.findall(response.text))

    assert box_ids == {"error-box"}
    assert 'id="error-box" class="message-box" role="alert" hidden' in page


def test_every_css_url_points_to_a_file():
    css = (STATIC_FOLDER / "game.css").read_text()
    paths = CSS_URL.findall(css)

    assert paths
    for path in paths:
        assert (STATIC_FOLDER / path).is_file(), path


def test_colors_come_only_from_the_palette():
    css = (STATIC_FOLDER / "game.css").read_text()
    outside_root = ROOT_BLOCK.sub("", css)

    assert ROOT_BLOCK.search(css)
    assert not WRITTEN_COLOR.search(outside_root)


def test_every_css_variable_used_is_defined():
    css = (STATIC_FOLDER / "game.css").read_text()
    defined = set(DEFINED_VARIABLE.findall(css))
    used = set(USED_VARIABLE.findall(css))

    assert used
    assert used <= defined, used - defined


def test_the_game_name_shows_once_on_the_sign_in_page(client):
    page = client.get("/login").text
    body = page.split("<body>")[1]

    assert body.count("Homework, Please") == 1


HOME_BUTTON = '<a class="button start-button" href="/">Home</a>'


@pytest.mark.parametrize("path", ["/lounges", "/packs/new", "/no-such-page"])
def test_every_signed_in_page_has_a_home_button(client, sign_in, path):
    sign_in("mei-chen")

    assert HOME_BUTTON in client.get(path).text


def test_home_itself_and_signed_out_pages_have_no_home_button(client, sign_in):
    signed_out = client.get("/login").text
    sign_in("mei-chen")

    assert HOME_BUTTON not in signed_out
    assert HOME_BUTTON not in client.get("/").text


def test_the_browser_tab_names_the_window(client, sign_in):
    signed_out = client.get("/login").text
    sign_in("mei-chen")

    assert "<title>Sign in - Homework, Please</title>" in signed_out
    assert "<title>Home - Homework, Please</title>" in client.get("/").text
