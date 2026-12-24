"""The offline HTML page written by ``diarist export --format html``."""

import base64
import hashlib
import html
import json
import re

from diarist import Vault, viewer
from diarist.models import Memory
from tests.helpers import run_cli


def _inline(page: str, tag: str) -> str:
    match = re.search(f"<{tag}>(.*?)</{tag}>", page, re.S)
    assert match, tag
    return match[1]


def _sha256(text: str) -> str:
    return "'sha256-" + base64.b64encode(hashlib.sha256(text.encode()).digest()).decode() + "'"


def test_export_writes_an_offline_page_that_escapes_every_field(project, tmp_path):
    vault = Vault.open(project)
    hostile = "<script>alert(1)</script><img src=x onerror=alert(2)>\"'&\u202eevil\u200b\u2066"
    first = vault.record("Use SQLite", kind="decision", tags=("storage",)).memory
    second = vault.record(
        hostile, kind="note", tags=('a"b', "<t>"), source="</pre>", sensitivity="private"
    ).memory
    target = tmp_path / "memories.html"
    args = ["export", str(target), "--path", str(project), "--format", "html"]

    result = run_cli(*args)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {"exported": 2}
    assert "decrypted" in result.stderr

    raw = target.read_bytes()
    raw.decode("ascii")  # every non-ASCII character is a character reference
    page = raw.decode()
    assert page.startswith(viewer.HTML_HEADER)
    assert "<script>alert" not in page and "<img" not in page and '</pre>"' not in page
    assert "\u202e" not in page and "\u200b" not in page and "\u2066" not in page
    assert "\\u202eevil\\u200b\\u2066" in html.unescape(page)
    order = [m.id for m in vault.fetch().memories]
    assert sorted(order) == sorted((first.id, second.id))
    assert re.findall(r'<div class="id">([^<]+)</div>', page) == order  # fetch order
    for tags in re.findall(r'data-tags="([^"]*)"', page):
        assert isinstance(json.loads(html.unescape(tags)), list)

    # Only the page's own style and script may run; nothing may load.
    policy = re.search(r'Content-Security-Policy" content="([^"]+)"', page)[1]
    assert "default-src 'none'" in policy and "http" not in policy
    assert _sha256(_inline(page, "style")) in policy
    assert _sha256(_inline(page, "script")) in policy
    assert page.count("<script>") == 1 and page.count("<style>") == 1
    assert not re.search(r"<[^>]*\s(src|href|on\w+)=", page)  # no real tag loads or runs

    # A second export needs --force, which may replace an earlier HTML export.
    assert run_cli(*args).returncode == 1
    assert run_cli(*args, "--force").returncode == 0


def test_force_still_refuses_to_replace_a_file_that_is_not_an_export(project, tmp_path):
    target = tmp_path / "notes.html"
    target.write_text("<!DOCTYPE html>\n<p>my own page</p>\n")
    result = run_cli("export", str(target), "--path", str(project), "--format", "html", "--force")
    assert result.returncode == 1
    assert target.read_text() == "<!DOCTYPE html>\n<p>my own page</p>\n"


def test_an_empty_vault_renders_an_empty_page():
    page = viewer.render(()).decode()
    assert "0 memories, newest first." in page
    assert "<article" not in page


def test_visible_keeps_text_and_layout_but_shows_hidden_characters():
    text = "Straße 漢字\n\tindented \u202eflipped\u200b\u2028\x00\x7f"
    shown = viewer.visible(text)
    assert shown.startswith("Straße 漢字\n\tindented ")
    assert shown.endswith("\\u202eflipped\\u200b\\u2028\\u0000\\u007f")


def test_one_memory_is_counted_in_the_singular():
    row = Memory(
        id="00000000-0000-4000-8000-000000000000",
        kind="fact",
        content="x",
        tags=(),
        source=None,
        sensitivity="normal",
        created_at="2026-01-01T00:00:00Z",
    )
    assert "1 memory, newest first." in viewer.render((row,)).decode()
