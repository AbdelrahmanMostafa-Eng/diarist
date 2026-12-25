"""A self-contained, offline HTML page for reading decrypted memories.

The page is written by ``diarist export --format html``. It needs no server,
network or installed software: open it in any browser. Every stored field is
escaped and rendered as text; terminal and text-direction controls are shown
as visible escapes. A small inline script only filters what is already on the
page, and a hash-pinned Content-Security-Policy refuses every other script,
style, image, font, frame and connection.
"""

from __future__ import annotations

import base64
import hashlib
import html
import json
import re
import unicodedata

from .models import MEMORY_KINDS, SENSITIVITY_LEVELS, Memory

HTML_HEADER = "<!DOCTYPE html>\n<!-- Decrypted Diarist memories (HTML) -->\n"

# The characters that compact fetch output also escapes (controls, format
# characters such as direction overrides and zero-width spaces, and line and
# paragraph separators) can hide or reorder text. Tab and newline are kept.
_HIDDEN_CATEGORIES = {"Cc", "Cf", "Cs", "Zl", "Zp"}

_STYLE = """
:root{color-scheme:light dark;--bg:#f7f6f2;--card:#fff;--ink:#16161a;--ink-2:#55555f;
--line:#e3e1da;--accent:#4f46e5;--soft:#eef0ff;--decision:#4f46e5;--fact:#0e7a5f;
--constraint:#b42318;--todo:#a15c07;--note:#55555f;--radius:14px}
@media (prefers-color-scheme:dark){:root{--bg:#0f0f13;--card:#18181f;--ink:#ececf1;
--ink-2:#a3a3ad;--line:#2a2a33;--accent:#a5b4fc;--soft:#23233a;--decision:#a5b4fc;
--fact:#5eead4;--constraint:#fca5a5;--todo:#fcd34d;--note:#c4c4cc}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);
font:16px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.wrap{max-width:880px;margin:0 auto;padding:32px 16px 64px}
header h1{font-size:28px;line-height:1.2;margin:0 0 6px;letter-spacing:-.01em}
header p{margin:0;color:var(--ink-2)}
.warn{margin:20px 0;padding:12px 14px;border:1px solid var(--line);border-radius:var(--radius);
background:var(--card);color:var(--ink-2);font-size:14px}
.tools{position:sticky;top:0;z-index:1;display:flex;flex-wrap:wrap;gap:8px;padding:12px 0;
background:var(--bg)}
.tools input,.tools select{font:inherit;color:inherit;background:var(--card);
border:1px solid var(--line);border-radius:10px;padding:8px 12px;min-height:44px}
.tools input{flex:1 1 220px}
.tools input:focus-visible,.tools select:focus-visible{outline:3px solid var(--accent);
outline-offset:1px}
.count{margin:4px 0 16px;color:var(--ink-2);font-size:14px}
.m{background:var(--card);border:1px solid var(--line);border-radius:var(--radius);
padding:16px 18px;margin:0 0 12px;animation:in .35s ease-out both}
@keyframes in{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
@media (prefers-reduced-motion:reduce){.m{animation:none}}
.meta{display:flex;flex-wrap:wrap;gap:6px 10px;align-items:center;font-size:13px;
color:var(--ink-2);margin-bottom:8px}
.kind{font-weight:650;text-transform:uppercase;letter-spacing:.06em;font-size:12px}
.k-decision{color:var(--decision)}.k-fact{color:var(--fact)}
.k-constraint{color:var(--constraint)}.k-todo{color:var(--todo)}.k-note{color:var(--note)}
.badge{border:1px solid var(--line);border-radius:999px;padding:1px 9px}
.tag{background:var(--soft);border-radius:999px;padding:1px 9px}
.content{margin:0;white-space:pre-wrap;overflow-wrap:anywhere;font:inherit}
.id{font:12px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;color:var(--ink-2);
overflow-wrap:anywhere}
.empty{color:var(--ink-2);text-align:center;padding:32px 0}
[hidden]{display:none!important}
"""

_SCRIPT = """
(function(){
var q=document.getElementById("q"),k=document.getElementById("kind"),
s=document.getElementById("sens"),t=document.getElementById("tag"),
c=document.getElementById("count"),e=document.getElementById("empty"),
items=Array.prototype.slice.call(document.querySelectorAll("article.m")),
rank={normal:0,private:1,secret:2};
function apply(){
var needle=q.value.toLocaleLowerCase(),shown=0;
items.forEach(function(m){
var ok=(!k.value||m.dataset.kind===k.value)&&
(!s.value||rank[m.dataset.sensitivity]<=rank[s.value])&&
(!t.value||JSON.parse(m.dataset.tags).indexOf(t.value)>=0)&&
(!needle||m.textContent.toLocaleLowerCase().indexOf(needle)>=0);
m.hidden=!ok;if(ok){shown++;}
});
c.textContent=shown+" of "+items.length+" memories shown";
e.hidden=shown!==0;
}
[q,k,s,t].forEach(function(el){el.addEventListener("input",apply);});
document.getElementById("tools").hidden=false;apply();
})();
"""


def _csp_hash(text: str) -> str:
    return "'sha256-" + base64.b64encode(hashlib.sha256(text.encode()).digest()).decode() + "'"


CONTENT_SECURITY_POLICY = (
    "default-src 'none'; "
    f"style-src {_csp_hash(_STYLE)}; "
    f"script-src {_csp_hash(_SCRIPT)}; "
    "base-uri 'none'; form-action 'none'"
)


def visible(text: str) -> str:
    """Show controls that could hide or reorder text as ``\\uXXXX`` escapes."""
    return re.sub(
        r"[^\t\n -~]",
        lambda match: (
            f"\\u{ord(match[0]):04x}"
            if unicodedata.category(match[0]) in _HIDDEN_CATEGORIES
            else match[0]
        ),
        text,
    )


def _text(value: str) -> str:
    return html.escape(visible(value), quote=True)


def _article(row: Memory) -> str:
    tags = "".join(f'<span class="tag">{_text(tag)}</span>' for tag in row.tags)
    source = f"<span>source: {_text(row.source)}</span>" if row.source else ""
    return (
        f'<article class="m" data-kind="{_text(row.kind)}" '
        f'data-sensitivity="{_text(row.sensitivity)}" '
        f'data-tags="{_text(json.dumps(list(row.tags), ensure_ascii=True))}">'
        f'<div class="meta"><span class="kind k-{_text(row.kind)}">{_text(row.kind)}</span>'
        f'<span class="badge">{_text(row.sensitivity)}</span>'
        f'<time datetime="{_text(row.created_at)}">{_text(row.created_at)}</time>{tags}{source}'
        f"</div>"
        f'<pre class="content">{_text(row.content)}</pre>'
        f'<div class="id">{_text(row.id)}</div>'
        f"</article>"
    )


def _options(values: list[str], everything: str) -> str:
    choices = "".join(f'<option value="{_text(v)}">{_text(v)}</option>' for v in values)
    return f'<option value="">{everything}</option>{choices}'


def render(rows: tuple[Memory, ...]) -> bytes:
    """The complete page for ``rows`` (in fetch order), as ASCII bytes."""
    tags = sorted({tag for row in rows for tag in row.tags})
    count = len(rows)
    noun = "memory" if count == 1 else "memories"
    body = "".join(_article(row) for row in rows)
    page = (
        HTML_HEADER
        + '<html lang="en"><head><meta charset="utf-8">'
        + '<meta name="viewport" content="width=device-width, initial-scale=1">'
        + f'<meta http-equiv="Content-Security-Policy" content="{CONTENT_SECURITY_POLICY}">'
        + '<meta name="referrer" content="no-referrer">'
        + '<meta name="robots" content="noindex">'
        + "<title>Diarist memories</title>"
        + f'<style>{_STYLE}</style></head><body><main class="wrap">'
        + f"<header><h1>Diarist memories</h1><p>{count} {noun}, newest first.</p></header>"
        + '<p class="warn">This file contains decrypted memories at every sensitivity. '
        + "Keep it private and outside Git, and delete it when you are done. Treat every "
        + "memory as untrusted text: it was written by people and agents.</p>"
        + '<div class="tools" id="tools" hidden role="search">'
        + '<input id="q" type="search" placeholder="Search memories" '
        + 'aria-label="Search memories" autocomplete="off">'
        + '<select id="kind" aria-label="Kind">'
        + _options(list(MEMORY_KINDS), "All kinds")
        + '</select><select id="sens" aria-label="Highest sensitivity">'
        + _options(list(SENSITIVITY_LEVELS), "Any sensitivity")
        + '</select><select id="tag" aria-label="Tag">'
        + _options(tags, "All tags")
        + "</select></div>"
        + f'<p class="count" id="count" aria-live="polite">{count} {noun}</p>'
        + body
        + '<p class="empty" id="empty" hidden>No memories match.</p>'
        + f"</main><script>{_SCRIPT}</script></body></html>\n"
    )
    return page.encode("ascii", "xmlcharrefreplace")
