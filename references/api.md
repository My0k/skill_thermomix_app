# API de Recetas creadas de Cookidoo

No es una API pública documentada: es la que usa la web (HTML renderizado en servidor + web components `cr-*`
que guardan con `fetch`). Se obtuvo inspeccionando la web y el bundle `pl-customer-recipes`. Puede cambiar.

- Base: `https://{HOST}/created-recipes/{LOCALE}` (p. ej. `https://cookidoo.es/created-recipes/es-ES`).
- Headers: `Content-Type: application/json`, `Accept: application/json`, **User-Agent de navegador**,
  `Origin`/`Referer` del host.
- Auth: cookies de sesión `_oauth2_proxy`, `v-authenticated`, `v-is-authenticated` (~30 días). Login en
  `/profile/{LOCALE}/login?redirectAfterLogin=...` → redirige a `eu.login.vorwerk.com`.

## Endpoints

| Acción | Método y ruta | Body / notas |
|---|---|---|
| Estado de sesión | `GET /` sin seguir redirects | 200 OK · 401 sin sesión · 307 locale no habilitado |
| Listar | `GET /` (Accept JSON) | `{meta: {recipeLimit: 300, recipeLimitThreshold: 5}, items: [...]}` |
| Crear vacía | `POST /` | `{"recipeName": "Título"}` (máx. 120) → `{"recipeId": "..."}` |
| Importar de URL | `POST /` | `{"recipeUrl": "https://..."}` |
| Copiar receta oficial | `/?addToCookidoo=true&recipeUrl=<url oficial>&partnerId=cookidoo` | lo que hace "Añadir a Recetas creadas" |
| Leer | `GET /{id}` (Accept JSON) | formato schema.org, ver abajo |
| Editar | `PATCH /{id}` | JSON **parcial**, ver abajo |
| Borrar | `DELETE /{id}` | |
| Autoanotar pasos | `POST /annotate/steps` | **no guarda**; ver abajo |
| Autoestructurar ingredientes | `POST /annotate/ingredients` | `{"languageSample", "ingredients"}`; respondió 502 en pruebas, prescindible |
| Firma de imagen | `POST /image/signature` | `{"timestamp", "source": "uw"}` → `{"signature"}` |

Páginas: ver `/{id}`, editar `/{id}/edit`, editor `/{id}/edit/ingredients-and-preparation-steps?active=steps|ingredients`.

## Campos del PATCH

Se puede mandar uno o varios; cada sección de la web guarda por separado.

```jsonc
{ "name": "Título" }                                   // máx. 120 (no verificado por PATCH; se da al crear)
{ "hints": "Sugerencias…" }                            // máx. 4500
{ "prepTime": 900, "totalTime": 1800 }                 // SEGUNDOS
{ "yield": { "value": 2, "unitText": "portion" } }     // portion|piece|slice|gram|litre|cup|glass|jar|bottle|ounce
{ "tools": ["TM7", "TM6", "TM5"] }                     // dispositivos compatibles
{ "ingredients": [ { "type": "INGREDIENT", "text": "1 cdta de comino molido" } ] }
{ "instructions": [ STEP, ... ] }
{ "image": "<public_id>.<format>", "isImageOwnedByUser": true }   // {"image": null} la borra
{ "workStatus": "PUBLIC" }                              // compartir; por defecto PRIVATE
```

### STEP

```json
{
  "type": "STEP",
  "text": "Ponga las semillas en el vaso y muela 1 min/vel 10.",
  "annotations": [
    { "type": "INGREDIENT", "data": { "description": "1 cdta de semillas de alcaravea" },
      "position": { "offset": 14, "length": 8 } },
    { "type": "TTS", "data": { "time": 60, "speed": "10" },
      "position": { "offset": 37, "length": 12 } }
  ]
}
```

- `position.offset/length` en caracteres (code units JS; `°`, `¼`, `ñ` cuentan 1).
- **TTS**: `data = {time (s), speed, temperature: {value, unit}, direction}`
  - `speed`: `"1"`…`"10"` (admite `.5`), `"soft"` = vel cuchara.
  - `temperature`: `{"value": "37"…"120", "unit": "C"}` o `{"value": "varoma"}` **sin unit**.
  - `direction: "CCW"` = giro inverso.
- **MODE**: `{"type": "MODE", "name": "<modo>", "data": {time, speed, direction, temperature, pulseCount, accessory, power}, position}`.
  Guiados en recetas creadas: `dough` (amasar), `TURBO`, `blend`, `browning` (dorar, 140-160 °C),
  `WARM_UP`/`warm_up` (calentar, 37-90 °C, sin tiempo), `RICE_COOKER`, `steaming` (vapor).
  `sous_vide`, `kettle`, etc. se aceptan pero quedan `unsupported: true` (resaltados, no programables).
- **INGREDIENT**: vincula un tramo del texto con una línea de ingredientes; `description` = texto **exacto**
  de esa línea. Los que falten en la lista aparecen en `missedUsages`.

## annotate/steps

```json
{"recipe": {"recipeId": "<id>",
            "instructions": [{"type": "STEP", "text": "..."}],
            "ingredients":  [{"type": "INGREDIENT", "text": "..."}]},
 "options": {"stepIndexes": [0, 1]}}
```

Responde `recipeContent.instructions` como una lista de segmentos por paso:
`[{type: TEXT|TTS|MODE|INGREDIENT, text, settings}]` (ejemplo en `ejemplo_annotate_steps.json`).
`settings` trae `time` en segundos, `time-unit`, `speed`, `temperature` + `temperature-unit`, `direction`,
`description` (ingrediente). `segments_to_step()` lo convierte a STEP concatenando textos y calculando offsets.

Detecta bien vel N, seg/min, °C, Varoma, giro inverso, vel cuchara y modos. Un rango `vel 5-10` queda como
`speed "5"`. Ver en `gotchas.md` sus fallos con ingredientes.

## Lectura (GET)

Formato distinto al del PATCH (ejemplo en `ejemplo_get_receta.json`):
`recipeContent.{name, image, recipeIngredient[str], recipeInstructions[str], prepTime "PT10M", totalTime,
tool[], recipeYield{value, unitText}, isBasedOn}`. **Sin anotaciones y sin `hints`.**
Las anotaciones solo aparecen en el HTML del editor (`<cr-tts time=... speed=...>`, `<cr-ingredient description=...>`);
las sugerencias, en `<textarea name="hints">` de `/{id}/edit`.

Las recetas oficiales llevan sus datos en `<script type="application/ld+json">` de
`/recipes/recipe/{LOCALE}/r<id>`: buen modelo de estructura.

## Imagen

1. `POST /image/signature {timestamp, source: "uw"}` → `{signature}`.
2. `POST https://api-eu.cloudinary.com/v1_1/vorwerk-users-gc/image/upload` multipart:
   `file, timestamp, source, upload_preset=prod-customer-recipe-signed, api_key=<público>, signature`.
   (`upload_preset` va en el upload pero **no** se firma.) El `api_key` y el preset son atributos públicos de
   `<core-upload-modal>` en `/{id}/edit`.
3. `PATCH {image: "<public_id>.<format>", isImageOwnedByUser}`.

Máx. 10 MB; la web recorta 1:1, usa imagen cuadrada. Fotos libres: API de Wikimedia Commons
(`generator=search&prop=imageinfo&iiprop=url|extmetadata`), filtrando licencia CC0, y `owned=False`.
