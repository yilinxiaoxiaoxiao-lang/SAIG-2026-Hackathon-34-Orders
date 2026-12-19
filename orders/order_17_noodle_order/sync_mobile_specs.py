"""Refresh the standalone HTML after changing the menu specs, note policy or picker."""
import json
from pathlib import Path

import app


def sync():
    path = Path(__file__).with_name("mobile_order.html")
    html = path.read_text(encoding="utf8")
    groups = [app.spec_groups(dict(name=name, category=category)) for name, category, *_ in app.SEED]
    js = (app.STATIC / 'care.js').read_text(encoding='utf8') + "\n"
    js += (app.STATIC / 'specs.js').read_text(encoding='utf8')
    css = (app.STATIC / 'care.css').read_text(encoding='utf8')
    js += f"const offlineSpecs = {json.dumps(groups, ensure_ascii=False)};\n"
    js += "FALLBACK_MENU.forEach(d=>d.spec_groups=offlineSpecs[d.id-1]);\n"
    js += f"const blockedNote = new RegExp({json.dumps(app.FORBIDDEN.pattern)}, 'iu');"
    for prefix, code in [('//', js), ('/*', css + (app.STATIC / 'specs.css').read_text(encoding='utf8'))]:
        start = html.index('\n', html.index(prefix + ' embedded specs')) + 1
        end = html.index('    ' + prefix + ' end specs', start)
        html = html[:start] + code.rstrip() + '\n' + html[end:]
    path.write_text(html, encoding='utf8')


if __name__ == '__main__':
    sync()

