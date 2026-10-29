# Gotchas (verificados en uso real)

## Acceso

1. **Sin `User-Agent` de navegador → 403** (HTML "ERROR" del CDN). Con un UA de Chrome basta; no hace falta
   imitar TLS (`curl_cffi`).
2. **Sesión**: cookies `_oauth2_proxy`, `v-authenticated`, `v-is-authenticated`, duran ~30 días. Comprueba con
   `GET /created-recipes/{LOCALE}` **sin seguir redirects**: 200 OK, 401 vencida, 307 locale no habilitado.
3. **Login automático**: el botón "Iniciar sesión" de la página de explorar no responde bien a clics
   automatizados; ve directo a `/profile/{LOCALE}/login?redirectAfterLogin=...`. Acepta el banner de cookies
   (`#onetrust-accept-btn-handler`) antes de rellenar.
4. Las recetas son de la **cuenta Vorwerk**: creadas desde un portal se ven en todos y en la máquina.
5. **Límite: 300 recetas creadas por cuenta** (`meta.recipeLimit`).

## Guardar

6. `annotate/steps` **no guarda nada**; solo el `PATCH` guarda. Verifica con `modifiedAt` del GET.
7. El PATCH es parcial e idempotente: se puede reintentar sin duplicar.
8. Los `;` se guardan como `；` (U+FF1B), igual que hace la web.
9. Tiempos (`prepTime`, `totalTime`, `time`) en **segundos**; el GET los devuelve como ISO 8601 (`PT10M`).
10. El GET **no devuelve `hints`** ni anotaciones; léelos del HTML de `/{id}/edit`.

## Anotaciones

11. **`annotate/steps` da 422** con pasos muy cortos o poco naturales ("Sofría 3 min/120°C/vel 1." solo), pero
    funciona con frases normales ("Ponga el aceite y sofría 3 min/120°C/vel 1."). Es determinista.
12. **No confíes en `annotate/steps` para los ingredientes**: en una receta dejó sin vincular 10 de 15, inventó
    descripciones que no estaban en la lista y vinculó el verbo "Caliente" a "1 diente de ajo" por coincidencia
    difusa. Sus TTS/MODE, en cambio, salen bien. Ejemplo real en `ejemplo_annotate_steps.json`: "cebolla" →
    `description: "de cebolla morada"` (no existe esa línea) con `notes: "overuse"`.
13. Método fiable: TTS/MODE con `local_step` (regex, da lo mismo que el servidor) + **mapa explícito
    frase→línea de ingrediente** (`links` en `build_recipe.py`). Cada `description` debe ser idéntica a una
    línea de `ingredients`.
14. Para buscar la frase en el paso usa `str.find`, no `\b…\b`: los límites de palabra fallan con `¼`, `½`.
15. **Varoma**: `temperature: {"value": "varoma"}` **sin** `unit`. No inventes `"unit": "C"`. Un TTS con Varoma
    se guarda y se muestra como `<cr-mode>` en vez de `<cr-tts>`; es normal.
16. Rangos (`10-11 min`, `vel 5-10`) se guardan con el primer valor; explica el rango en el texto.
17. **Modos**: solo son guiados en recetas creadas amasar (`dough`), turbo, triturar (`blend`), dorar
    (`browning`, 140-160 °C), calentar (`warm_up`, 37-90 °C), arrocera y vapor (`steaming`). **Al vacío
    (sous-vide)** y **hervidor** se anotan como MODE con `unsupported: true`: se ven resaltados pero la máquina
    no los programa. Usa un TTS equivalente (p. ej. "14 min/75°C/vel 1").
18. Para **precalentar hasta una temperatura** (sin tiempo) usa el modo guiado "Calentar/75°C/vel 1".

## Imagen

19. Se sube por API (firma de Cookidoo + Cloudinary); no hace falta el navegador. El `upload_preset` se envía
    pero no entra en la firma. Máx. 10 MB, recorte 1:1. Marca `isImageOwnedByUser: false` si no es tuya.

## La máquina

20. La Thermomix (TM6/TM7) responde a **SSDP** con `deviceType urn:device:vorwerk:nwotdevice:1` y un
    `description.xml` en el puerto **49152**. No anuncia mDNS ni abre otros puertos TCP: **no hay control
    local**. Sirve solo para saber si está encendida y en la red (`scripts/find_thermomix.py`). La IP la asigna
    DHCP y puede cambiar.

## Entorno del agente

21. En shells de agentes, `pkill -f <patrón>` / `pgrep -f` también encuentran la propia shell (el patrón está en
    su línea de comandos) y la matan. Mata por PID.
22. No llames a un script `inspect.py`: tapa el módulo `inspect` de Python y rompe Playwright.
23. Si usas Bitwarden (`COOKIDOO_BW_ITEM`), la shell del agente suele no tener `BW_SESSION`; el cliente lo lee
    de `~/.config/bw/session` si existe.
