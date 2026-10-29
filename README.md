# skill_thermomix_app

Skill para agentes de IA (Claude Code, u otro que lea `SKILL.md`) y librería Python para **controlar la
Thermomix (TM7/TM6/TM5) a través de la app Cookidoo**: crear, editar y borrar *Recetas creadas* con pasos
guiados (tiempo / temperatura / velocidad, Varoma, giro inverso, modos), subir la foto, listar y leer recetas,
y detectar la máquina en la red local. Sin navegador: HTTP directo contra la API que usa la web de Cookidoo.

> *Agent skill + Python client to drive a Thermomix through Cookidoo "Created Recipes" (guided steps with
> time/temperature/speed settings), reverse-engineered from the Cookidoo web app. Docs are in Spanish.*

**No oficial.** No está afiliado a Vorwerk. La API no es pública ni estable: puede cambiar sin aviso. Úsalo con tu
propia cuenta y respetando los términos de Cookidoo.

## Instalación

```bash
git clone <este repo> skill_thermomix_app
pip install -r skill_thermomix_app/requirements.txt && playwright install chromium
cp skill_thermomix_app/.env.example skill_thermomix_app/.env   # y rellena tus credenciales
set -a; . skill_thermomix_app/.env; set +a
python3 skill_thermomix_app/scripts/cookidoo_api.py check      # (200, None) = OK
```

Como skill de Claude Code: `ln -s "$PWD/skill_thermomix_app" ~/.claude/skills/thermomix-app`.

## Uso rápido

```bash
python3 scripts/build_recipe.py examples/huevos_pochados.json --dry   # ver anotaciones sin subir
python3 scripts/build_recipe.py examples/huevos_pochados.json         # crear / actualizar en Cookidoo
python3 scripts/cookidoo_api.py list | get <id> | hints <id>
python3 scripts/find_thermomix.py                                      # ¿está la máquina en la red?
```

## Contenido

| Ruta | Qué es |
|---|---|
| `SKILL.md` | Instrucciones para el agente |
| `scripts/cookidoo_api.py` | Cliente: sesión, CRUD, anotación de pasos, imagen |
| `scripts/build_recipe.py` | Crea/actualiza una receta desde un JSON |
| `scripts/browser.py` | Chromium con CDP para inspeccionar la web |
| `scripts/find_thermomix.py` | Descubrimiento SSDP de la máquina |
| `references/` | API, gotchas, cómo escribir recetas, respuestas de ejemplo |
| `examples/` | Specs de recetas listas para subir |

Las credenciales y cookies nunca se guardan en el repo (`.env` y `*.id.json` están en `.gitignore`).
