"""Cliente HTTP directo para "Recetas creadas" de Cookidoo (sin navegador).

Autenticación: cookies de sesión (~30 días) guardadas en $COOKIDOO_COOKIES
(por defecto ~/.config/cookidoo/cookies.json, permisos 600). Si faltan o expiraron,
`refresh_cookies()` inicia sesión con Chromium headless (Playwright) y las vuelve a guardar.

Credenciales (solo para el login), en este orden:
  1. COOKIDOO_EMAIL + COOKIDOO_PASSWORD
  2. COOKIDOO_BW_ITEM = id de un item de Bitwarden (`bw get item`); BW_SESSION en el entorno
     o en ~/.config/bw/session
Nunca se imprimen.

Host y locale: COOKIDOO_HOST (por defecto cookidoo.es) y COOKIDOO_LOCALE (por defecto es-ES).

Uso:
    from cookidoo_api import Cookidoo
    ck = Cookidoo()
    rid = ck.create("Mi receta")
    ck.patch(rid, prepTime=900, totalTime=1800, yield_={"value": 2, "unitText": "portion"}, tools=["TM7", "TM6"])
    ck.set_ingredients(rid, ["2 huevos", "500 g de agua"])
    ck.set_steps(rid, ["Ponga 500 g de agua en el vaso y caliente 10 min/Varoma/vel 1."])
    print(ck.get(rid))

CLI:  python3 cookidoo_api.py refresh | check | list | get <id> | hints <id> | annotate <id> "<paso>" ...
"""
import html, json, os, re, subprocess, sys, time
import requests

HOST = os.environ.get("COOKIDOO_HOST", "cookidoo.es")
LOCALE = os.environ.get("COOKIDOO_LOCALE", "es-ES")
ORIGIN = f"https://{HOST}"
BASE = f"{ORIGIN}/created-recipes/{LOCALE}"
LOGIN_URL = f"{ORIGIN}/profile/{LOCALE}/login?redirectAfterLogin=%2Fcreated-recipes%2F{LOCALE}"
COOKIE_FILE = os.path.expanduser(os.environ.get("COOKIDOO_COOKIES", "~/.config/cookidoo/cookies.json"))
# Sin User-Agent de navegador el CDN responde 403 (HTML "ERROR").
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"
# Imagen: atributos públicos de <core-upload-modal> en /{id}/edit (no son secretos; si cambian, releerlos ahí).
CLOUDINARY_UPLOAD = "https://api-eu.cloudinary.com/v1_1/vorwerk-users-gc/image/upload"
CLOUDINARY_KEY = "993585863591145"
UPLOAD_PRESET = "prod-customer-recipe-signed"
HEADERS = {"User-Agent": UA, "Accept": "application/json", "Accept-Language": f"{LOCALE},{LOCALE[:2]};q=0.9",
           "Origin": ORIGIN, "Referer": BASE}


def credentials():
    user, pwd = os.environ.get("COOKIDOO_EMAIL"), os.environ.get("COOKIDOO_PASSWORD")
    if user and pwd:
        return user, pwd
    item_id = os.environ.get("COOKIDOO_BW_ITEM")
    if item_id:
        env = dict(os.environ)
        sess_file = os.path.expanduser("~/.config/bw/session")
        if "BW_SESSION" not in env and os.path.exists(sess_file):
            env["BW_SESSION"] = open(sess_file).read().strip()
        item = json.loads(subprocess.run(["bw", "get", "item", item_id], capture_output=True,
                                         text=True, encoding="utf-8", env=env, check=True).stdout)
        return item["login"]["username"], item["login"]["password"]
    raise RuntimeError("Faltan credenciales: define COOKIDOO_EMAIL y COOKIDOO_PASSWORD, o COOKIDOO_BW_ITEM")


def login(pg):
    """Inicia sesión en una página de Playwright (redirige a login.vorwerk.com). No hace nada si ya hay sesión."""
    pg.goto(LOGIN_URL, wait_until="domcontentloaded")
    try:
        pg.wait_for_url("**login.vorwerk**", timeout=15000)
    except Exception:
        return  # ya había sesión
    try:
        pg.locator("#onetrust-accept-btn-handler").click(timeout=3000)  # banner de cookies
    except Exception:
        pass
    user, pwd = credentials()
    pg.locator("input[type=email], input[name=username], #email").first.fill(user)
    pg.locator("input[type=password]").first.fill(pwd)
    pg.locator("button[type=submit], input[type=submit]").first.click()
    pg.wait_for_url(f"**{HOST}/**", timeout=30000)


def refresh_cookies():
    """Login con Playwright (headless) y guarda las cookies."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        br = p.chromium.launch(headless=True)
        ctx = br.new_context(locale=LOCALE, user_agent=UA)
        login(ctx.new_page())
        cookies = ctx.cookies(ORIGIN)
        br.close()
    os.makedirs(os.path.dirname(COOKIE_FILE), mode=0o700, exist_ok=True)
    with open(os.open(COOKIE_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        json.dump(cookies, f)
    return cookies


def _temperature(st):
    t = {"value": st["temperature"]}
    if "temperature-unit" in st:  # Varoma llega sin unidad: no inventarla
        t["unit"] = st["temperature-unit"]
    return t


def segments_to_step(segments):
    """Convierte la salida de annotate/steps (lista de segmentos) al formato STEP del PATCH."""
    text, annotations = "", []
    for seg in segments:
        t, st = seg["text"], seg.get("settings") or {}
        if seg["type"] == "TTS":
            data = {k: st[k] for k in ("speed", "direction", "time") if k in st}
            if "temperature" in st:
                data["temperature"] = _temperature(st)
            annotations.append({"type": "TTS", "data": data})
        elif seg["type"] == "MODE":
            data = {k: v for k, v in st.items() if k not in ("name", "time-unit", "temperature-unit")}
            if "temperature" in st:
                data["temperature"] = _temperature(st)
            annotations.append({"type": "MODE", "name": st.get("name"), "data": data})
        elif seg["type"] == "INGREDIENT":
            annotations.append({"type": "INGREDIENT", "data": {"description": st.get("description", t)}})
        if seg["type"] != "TEXT":
            annotations[-1]["position"] = {"offset": len(text), "length": len(t)}
        text += t
    step = {"type": "STEP", "text": text.replace(";", "；")}
    if annotations:
        step["annotations"] = annotations
    return step


# Notación es-ES: "5 seg/vel 5", "3 min/120°C/vel 1", "10-11 min/Varoma/vel 1",
# "5 min/90°C/giro inverso/vel cuchara", "2 min/Modo amasar". Los rangos toman el primer valor.
TTS_RE = re.compile(r"(?P<t>\d+)(?:-\d+)?\s*(?P<tu>seg|min|h)"
                    r"(?:/(?:(?P<temp>\d+)\s*°C|(?P<var>Varoma)))?"
                    r"(?P<rev>/giro inverso)?/vel\s*(?P<sp>cuchara|\d+(?:[.,]5)?)(?:-\d+(?:[.,]5)?)?", re.I)
MODE_RE = re.compile(r"(?P<t>\d+)\s*(?P<tu>seg|min|h)/Modo amasar", re.I)
# "Al vacío /14 min/75°C" o "Sous-vide 14 min/75°C". OJO: en recetas creadas es un modo NO guiado
# (annotate lo marca "unsupported"); preferir TTS "14 min/75°C/vel 1".
SOUS_RE = re.compile(r"(?:Sous-vide|Al vacío)\s*/?\s*(?P<t>\d+)\s*(?P<tu>seg|min|h)/(?P<temp>\d+)\s*°C", re.I)
# Modo Calentar (WARM_UP, guiado, 37-90°C): calienta hasta la temperatura y la mantiene. "Calentar/75°C/vel 1".
WARM_RE = re.compile(r"Calentar\s*/\s*(?P<temp>\d+)\s*°C(?:/vel\s*(?P<sp>cuchara|\d+(?:[.,]5)?))?", re.I)
UNIT_S = {"seg": 1, "min": 60, "h": 3600}


def _speed(sp):
    return "soft" if sp.lower() == "cuchara" else sp.replace(",", ".")


def local_step(text, ingredients=()):
    """Anota un paso sin llamar a Cookidoo: TTS/MODE por regex e INGREDIENT si la línea completa
    del ingrediente aparece en el texto. Offsets en caracteres de Python (° cuenta 1, igual que JS)."""
    ann = []
    for m in TTS_RE.finditer(text):
        data = {"time": int(m["t"]) * UNIT_S[m["tu"].lower()], "speed": _speed(m["sp"])}
        if m["temp"]:
            data["temperature"] = {"value": m["temp"], "unit": "C"}
        elif m["var"]:
            data["temperature"] = {"value": "varoma"}
        if m["rev"]:
            data["direction"] = "CCW"
        ann.append({"type": "TTS", "data": data, "position": {"offset": m.start(), "length": m.end() - m.start()}})
    for m in MODE_RE.finditer(text):
        ann.append({"type": "MODE", "name": "dough", "data": {"time": int(m["t"]) * UNIT_S[m["tu"].lower()]},
                    "position": {"offset": m.start(), "length": m.end() - m.start()}})
    for m in WARM_RE.finditer(text):
        data = {"temperature": {"value": m["temp"], "unit": "C"}}
        if m["sp"]:
            data["speed"] = _speed(m["sp"])
        ann.append({"type": "MODE", "name": "warm_up", "data": data,
                    "position": {"offset": m.start(), "length": m.end() - m.start()}})
    for m in SOUS_RE.finditer(text):
        ann.append({"type": "MODE", "name": "sous_vide",
                    "data": {"time": int(m["t"]) * UNIT_S[m["tu"].lower()], "temperature": {"value": m["temp"], "unit": "C"}},
                    "position": {"offset": m.start(), "length": m.end() - m.start()}})
    for ing in ingredients:
        i = text.find(ing)
        if ing and i >= 0:
            ann.append({"type": "INGREDIENT", "data": {"description": ing}, "position": {"offset": i, "length": len(ing)}})
    step = {"type": "STEP", "text": text.replace(";", "；")}
    if ann:
        step["annotations"] = sorted(ann, key=lambda a: a["position"]["offset"])
    return step


class Cookidoo:
    def __init__(self):
        self.s = requests.Session()
        self.s.headers.update(HEADERS)
        cookies = json.load(open(COOKIE_FILE)) if os.path.exists(COOKIE_FILE) else refresh_cookies()
        self._load(cookies)
        if self.check_auth()[0] != 200:
            self._load(refresh_cookies())

    def _load(self, cookies):
        self.s.cookies.clear()
        for c in cookies:
            self.s.cookies.set(c["name"], c["value"], domain=c["domain"], path=c["path"])

    def _req(self, method, url, **kw):
        r = self.s.request(method, url, **kw)
        if r.status_code >= 400:
            raise RuntimeError(f"{method} {url} -> {r.status_code}: {r.text[:300]}")
        return r.json() if "json" in r.headers.get("content-type", "") else r.text

    def check_auth(self):
        """200 = sesión OK; 401 = cookies vencidas; 307 = locale no habilitado en este host."""
        r = self.s.get(BASE, allow_redirects=False)
        return r.status_code, r.headers.get("location")

    def list(self):
        """{'meta': {'recipeLimit': 300, ...}, 'items': [{recipeId, workStatus, recipeContent, ...}]}"""
        return self._req("GET", BASE)

    def get(self, rid):
        """Formato schema.org: recipeIngredient/recipeInstructions como texto plano, sin anotaciones ni hints."""
        return self._req("GET", f"{BASE}/{rid}")

    def get_hints(self, rid):
        """El GET JSON no trae las sugerencias: se leen del <textarea name="hints"> de la página de edición."""
        r = self.s.get(f"{BASE}/{rid}/edit", headers={"Accept": "text/html"})
        r.raise_for_status()
        m = re.search(r'<textarea[^>]*name="hints"[^>]*>(.*?)</textarea>', r.text, re.S)
        return html.unescape(m[1]) if m else None

    def create(self, name):
        r = self._req("POST", BASE, json={"recipeName": name})
        return r["recipeId"] if isinstance(r, dict) and "recipeId" in r else r

    def patch(self, rid, yield_=None, **fields):
        if yield_ is not None:
            fields["yield"] = yield_
        return self._req("PATCH", f"{BASE}/{rid}", json=fields)

    def delete(self, rid):
        return self._req("DELETE", f"{BASE}/{rid}")

    def upload_image(self, rid, path, owned=True):
        """Sube una imagen (máx. 10 MB, idealmente cuadrada) a Cloudinary con firma de Cookidoo y la asigna.
        owned=False si la foto no es del usuario (p. ej. una CC0 de Wikimedia Commons)."""
        ts = int(time.time())
        params = {"timestamp": ts, "source": "uw"}  # el widget no manda upload_preset a firmar
        sig = self._req("POST", f"{BASE}/image/signature", json=params)["signature"]
        with open(path, "rb") as f:
            r = requests.post(CLOUDINARY_UPLOAD, files={"file": f},
                              data={**params, "upload_preset": UPLOAD_PRESET, "api_key": CLOUDINARY_KEY, "signature": sig})
        if r.status_code >= 400:
            raise RuntimeError(f"Cloudinary -> {r.status_code}: {r.text[:300]}")
        up = r.json()
        return self.patch(rid, image=f"{up['public_id']}.{up['format']}", isImageOwnedByUser=owned)

    def set_ingredients(self, rid, lines):
        return self.patch(rid, ingredients=[{"type": "INGREDIENT", "text": l.replace(";", "；")} for l in lines])

    def annotate(self, rid, steps, ingredients=()):
        """Pide a Cookidoo que anote los pasos. NO guarda nada. Devuelve una lista de segmentos por paso."""
        body = {"recipe": {"recipeId": rid,
                           "instructions": [{"type": "STEP", "text": t} for t in steps],
                           "ingredients": [{"type": "INGREDIENT", "text": t} for t in ingredients]},
                "options": {"stepIndexes": list(range(len(steps)))}}
        return self._req("POST", f"{BASE}/annotate/steps", json=body)["recipeContent"]["instructions"]

    def set_steps(self, rid, steps, ingredients=None):
        """Anota los pasos (texto plano con '1 min/vel 10', etc.) con Cookidoo y los guarda.
        Revisa los INGREDIENT que devuelve: el anotador del servidor se equivoca a menudo (ver gotchas)."""
        if ingredients is None:
            ingredients = self.get(rid)["recipeContent"].get("recipeIngredient", [])
        try:
            instructions = [segments_to_step(s) for s in self.annotate(rid, steps, ingredients)]
        except RuntimeError as e:
            # annotate responde 422 con pasos muy cortos / poco naturales: se anota localmente.
            if "-> 422" not in str(e):
                raise
            print("annotate 422: anotando localmente", file=sys.stderr)
            instructions = [local_step(t, ingredients) for t in steps]
        return self.patch(rid, instructions=instructions)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    dump = lambda o: print(json.dumps(o, ensure_ascii=False, indent=1))
    if cmd == "refresh":
        print("cookies:", len(refresh_cookies()))
    elif cmd == "check":
        print(Cookidoo().check_auth())
    elif cmd == "list":
        data = Cookidoo().list()
        print("meta:", data.get("meta"))
        for it in data.get("items", []):
            print(it["recipeId"], it.get("workStatus"), it["recipeContent"].get("name"))
    elif cmd == "get":
        dump(Cookidoo().get(sys.argv[2]))
    elif cmd == "hints":
        print(Cookidoo().get_hints(sys.argv[2]))
    elif cmd == "annotate":
        ck = Cookidoo()
        dump([segments_to_step(s) for s in ck.annotate(sys.argv[2], sys.argv[3:])])
    else:
        sys.exit(__doc__)
