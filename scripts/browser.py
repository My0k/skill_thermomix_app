"""Navegador para INSPECCIONAR la web de Cookidoo (no hace falta para crear/editar recetas: eso va por API).

  python3 browser.py open [url]          abre Chromium con perfil persistente y CDP en :9333 (queda corriendo;
                                         lánzalo en segundo plano). Inicia sesión si hace falta.
  python3 browser.py dump [nombre]       URL, captura <nombre>.png y lista de elementos interactivos
  python3 browser.py goto <url> [nombre] navega y hace dump
  python3 browser.py click <selector>    click y dump
  python3 browser.py js '<código>'       evalúa JS en la página (fetch con las cookies de la sesión)

Perfil: $COOKIDOO_PROFILE (por defecto ~/.cache/cookidoo-profile). Capturas: $COOKIDOO_SHOTS (por defecto el cwd).
"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
from cookidoo_api import LOCALE, login

PROFILE = os.path.expanduser(os.environ.get("COOKIDOO_PROFILE", "~/.cache/cookidoo-profile"))
SHOTS = os.environ.get("COOKIDOO_SHOTS", os.getcwd())
CDP = "http://localhost:9333"

DUMP_JS = r"""
() => {
  const out = [];
  const els = document.querySelectorAll('a,button,input,textarea,select,[role=button],[contenteditable=true],label');
  for (const e of els) {
    const r = e.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) continue;
    const t = (e.innerText || e.value || e.placeholder || e.getAttribute('aria-label') || '').trim().replace(/\s+/g,' ').slice(0,60);
    out.push([e.tagName.toLowerCase(), e.type||'', e.id||'', e.name||'', (e.className&&e.className.baseVal===undefined?e.className:'').toString().slice(0,50), t, e.getAttribute('href')||'', e.getAttribute('data-testid')||''].join(' | '));
  }
  return out;
}
"""


def dump(pg, name="dump"):
    print("URL:", pg.url, "| TITLE:", pg.title())
    pg.screenshot(path=os.path.join(SHOTS, name + ".png"), full_page=True)
    for l in pg.evaluate(DUMP_JS):
        print(l)


def open_browser(url=None):
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(PROFILE, headless=False, locale=LOCALE,
                                                   viewport={"width": 1280, "height": 900},
                                                   args=["--remote-debugging-port=9333"])
        pg = ctx.pages[0] if ctx.pages else ctx.new_page()
        login(pg)
        if url:
            pg.goto(url)
        print("READY", pg.url, flush=True)
        while ctx.pages:
            time.sleep(5)


if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else ""
    if a == "open":
        open_browser(sys.argv[2] if len(sys.argv) > 2 else None)
        sys.exit()
    if a not in ("dump", "goto", "click", "js"):
        sys.exit(__doc__)
    with sync_playwright() as p:
        pg = p.chromium.connect_over_cdp(CDP).contexts[0].pages[-1]
        if a == "dump":
            dump(pg, *(sys.argv[2:3] or ["dump"]))
        elif a == "goto":
            pg.goto(sys.argv[2], wait_until="domcontentloaded"); time.sleep(4)
            dump(pg, *(sys.argv[3:4] or ["dump"]))
        elif a == "click":
            pg.locator(sys.argv[2]).first.click(); time.sleep(3)
            dump(pg, *(sys.argv[3:4] or ["dump"]))
        elif a == "js":
            print(json.dumps(pg.evaluate(sys.argv[2]), ensure_ascii=False, indent=1))
