---
name: thermomix-app
description: Controla la Thermomix (TM7/TM6/TM5) a través de la app/nube Cookidoo, sin navegador. Crea, edita, anota y borra "Recetas creadas" con pasos guiados (tiempo/temperatura/velocidad, Varoma, giro inverso, Modo amasar, Calentar) que la máquina ejecuta paso a paso; sube la foto; lista y lee recetas; adapta recetas comunes a la Thermomix; y detecta la máquina en la red local. Activar cuando pidan "crea/sube esta receta a la Thermomix", "pásala a Cookidoo", "edita la receta X", "adapta esta receta a Thermomix", "programa la Thermomix para…", "qué recetas tengo creadas", "ponle foto a la receta", "¿está conectada la Thermomix?".
---

# Thermomix vía Cookidoo

La Thermomix **no tiene API de control local**: lo que ejecuta la máquina son recetas guiadas que bajan
de la nube de Cookidoo. Para "controlarla" se crean **Recetas creadas** (Created Recipes) cuyos pasos llevan
anotaciones TTS/MODE (tiempo, temperatura, velocidad, modo); en la máquina aparecen en la cuenta y se cocinan en
modo guiado, con cada programación lista para iniciar.

Todo va por **HTTP directo** contra la API JSON que usa la propia web (cookies de sesión + User-Agent de
navegador). El navegador solo hace falta para el login (headless, automático) o para inspeccionar.

## Configuración

```bash
pip install requests playwright && playwright install chromium
export COOKIDOO_EMAIL=... COOKIDOO_PASSWORD=...        # o COOKIDOO_BW_ITEM=<id de Bitwarden>
export COOKIDOO_HOST=cookidoo.es COOKIDOO_LOCALE=es-ES  # por defecto; ver "País e idioma"
python3 scripts/cookidoo_api.py check                    # (200, None) = sesión OK
```

Las cookies se guardan en `~/.config/cookidoo/cookies.json` (600, ~30 días) y se renuevan solas.
Nunca imprimas ni subas credenciales o cookies.

## Flujo recomendado (receta nueva)

1. **Redactar la receta** siguiendo `references/escribir-recetas.md` (formato de ingredientes, notación de
   pasos, límites por modelo, cómo adaptar técnicas que la máquina no tiene).
2. **Escribir la spec JSON** como `examples/*.json`: `name, prepTime, totalTime, yield, tools,
   ingredients, steps, links, hints`. `links` = un objeto por paso `{"frase exacta del paso": índice_ingrediente}`.
3. **Probar** sin tocar la cuenta: `python3 scripts/build_recipe.py receta.json --dry` y revisar que cada
   paso tenga su TTS/MODE y sus ingredientes.
4. **Subir**: `python3 scripts/build_recipe.py receta.json [--image foto.jpg [--owned]]`. Crea la receta la
   primera vez y guarda el id en `receta.id.json`; al repetir la actualiza (el PATCH es idempotente).
5. **Verificar** con `python3 scripts/cookidoo_api.py get <id>` (`modifiedAt`, ingredientes, pasos) y
   `... hints <id>` (el GET no trae las sugerencias).

Desde Python:

```python
import sys; sys.path.insert(0, "scripts")
from cookidoo_api import Cookidoo, local_step
ck = Cookidoo()
rid = ck.create("Título")                                   # POST → recipeId
ck.patch(rid, prepTime=900, totalTime=1800, yield_={"value": 2, "unitText": "portion"}, tools=["TM7", "TM6"])
ck.set_ingredients(rid, ["2 huevos", "500 g de agua"])
ck.patch(rid, instructions=[local_step("Ponga 500 g de agua en el vaso y caliente 10 min/Varoma/vel 1.", ["500 g de agua"])])
ck.patch(rid, hints="…"); ck.upload_image(rid, "foto.jpg", owned=False)
ck.list(); ck.get(rid); ck.get_hints(rid); ck.delete(rid)
```

`ck.set_steps(rid, pasos)` usa el anotador del servidor (`annotate/steps`) y cae al local si da 422; es cómodo
pero **vincula mal los ingredientes** — para recetas finales usa `build_recipe.py` con `links` explícitos.

## Gotchas imprescindibles (detalle en `references/gotchas.md`)

- Sin **User-Agent** de navegador → **403** del CDN.
- `annotate/steps` **no guarda** y da **422** con pasos cortos/poco naturales: escribe frases completas.
- El anotador del servidor inventa o se salta vínculos de ingredientes: usa `links` explícitos; cada
  `description` debe ser idéntica a una línea de `ingredients`.
- **Varoma** = `temperature: {"value": "varoma"}` sin `unit`. Vel cuchara = `"soft"`. Giro inverso = `"CCW"`.
- Solo algunos **modos** son guiados en recetas creadas (amasar, turbo, triturar, dorar, calentar, arrocera,
  vapor). **Al vacío/Sous-vide** y hervidor quedan "unsupported": usa un TTS equivalente.
- `;` se guarda como `；` (U+FF1B). Tiempos en **segundos**. Límite: **300 recetas** por cuenta.
- El GET JSON no devuelve `hints` ni anotaciones (usa `get_hints`, o el HTML del editor).

## País e idioma

`COOKIDOO_HOST`/`COOKIDOO_LOCALE` cambian el portal (p. ej. `cookidoo.international` + `en`, `cookidoo.de` + `de-DE`).
Las recetas pertenecen a la cuenta Vorwerk y se ven en todos los portales. Si `check` devuelve **307**, ese
locale no está habilitado en ese host. La API y el formato son iguales en todos, pero **`local_step` entiende
solo la notación en español** (`min/°C/vel`, `giro inverso`, `vel cuchara`, `Modo amasar`, `Calentar`); en otro
idioma usa `ck.set_steps` (anotador del servidor) o amplía las regex de `scripts/cookidoo_api.py`.

## Referencias

- `references/api.md` — endpoints, campos del PATCH, formato STEP/TTS/MODE/INGREDIENT, formato del GET, imagen.
- `references/gotchas.md` — todo lo aprendido a golpes.
- `references/escribir-recetas.md` — cómo redactar y adaptar recetas para la Thermomix.
- `references/ejemplo_annotate_steps.json`, `references/ejemplo_get_receta.json` — respuestas reales (anonimizadas).
- `scripts/browser.py` — Chromium con CDP para inspeccionar la web si cambia algo.
- `scripts/find_thermomix.py` — ¿está la máquina encendida y en la red?
