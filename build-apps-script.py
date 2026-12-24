#!/usr/bin/env python3
"""Pack the tool into apps-script/ for hosting on Google Apps Script.

Apps Script serves a single HTML file, so the artwork and the extension zip are
embedded. Edit index.html, never the generated files. Run: python3 build-apps-script.py
"""
import base64
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'apps-script'
TYPES = {'.svg': 'image/svg+xml', '.png': 'image/png', '.zip': 'application/zip'}
ASSETS = ['front.svg', 'back.svg', 'product-shot.png', 'product-img.zip']


def b64(data):
    return base64.b64encode(data).decode()


html = (ROOT / 'index.html').read_text()

# Point the page at embedded copies; the loader fills in the addresses.
for name in ASSETS:
    html, count = re.subn(rf'(src|href)="{re.escape(name)}"( download)?',
                          lambda m: f'data-embed="{name}"' + (f' download="{name}"' if m[2] else ''), html)
    if not count:
        raise SystemExit(f'{name} is no longer used in index.html')

# Inside Google's frame the reserved scrollbar space shows up white, so keep the
# scrollbar itself visible instead.
if 'scrollbar-gutter: stable;' not in html:
    raise SystemExit('scrollbar-gutter rule not found in index.html')
html = html.replace('scrollbar-gutter: stable;', 'overflow-y: scroll;')

# Apps Script can mistake "//" inside template strings for a comment and cut the
# code short, so inline scripts travel as base64.
def pack(match):
    return ('<script>(() => { const s = document.createElement("script"); '
            's.textContent = new TextDecoder().decode(Uint8Array.from(atob("'
            + b64(match[1].encode()) + '"), c => c.charCodeAt(0))); document.body.append(s); })();</script>')

html, count = re.subn(r'<script>(.*?)</script>', pack, html, flags=re.S)
if not count:
    raise SystemExit('No inline script found in index.html')

embedded = {n: f'data:{TYPES[Path(n).suffix]};base64,{b64((ROOT / n).read_bytes())}' for n in ASSETS}
loader = ('<script>const EMBEDDED = ' + json.dumps(embedded) + ';'
          'document.querySelectorAll("[data-embed]").forEach(el => {'
          'el[el.tagName === "A" ? "href" : "src"] = EMBEDDED[el.dataset.embed]; });</script>\n</body>')
html = html.replace('</body>', loader)

OUT.mkdir(exist_ok=True)
(OUT / 'Index.html').write_text(html)
(OUT / 'Code.gs').write_text('''// Serves the Kadence Brand Assets tool. Index.html is generated: edit index.html
// in the kadence-brand-tools repo and run build-apps-script.py.
function doGet() {
  return HtmlService.createHtmlOutputFromFile('Index')
    .setTitle('Kadence Brand Assets')
    .addMetaTag('viewport', 'width=device-width, initial-scale=1');
}
''')
(OUT / 'appsscript.json').write_text(json.dumps({
    'timeZone': 'Europe/London',
    'exceptionLogging': 'STACKDRIVER',
    'runtimeVersion': 'V8',
    'oauthScopes': [],
    'webapp': {'access': 'DOMAIN', 'executeAs': 'USER_DEPLOYING'},
}, indent=2) + '\n')
print(f'Built {OUT.name}/ ({len(html) // 1024} KB)')
