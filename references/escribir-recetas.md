# Escribir y adaptar recetas para la Thermomix

## Ingredientes

- Gramos siempre que se pueda, con "de": `100 g de azúcar`. Sin peso: `1 huevo`, `3 dientes de ajo`.
- Notas después de una coma: `143 g de mantequilla, a temperatura ambiente`.
- Una línea por ingrediente; esa línea exacta es la `description` de los vínculos.

## Pasos

- Notación es-ES que reconocen los anotadores:
  `1 min/vel 10` · `5 seg/vel 5` · `3 min/120°C/vel 1` · `10 min/Varoma/vel 1` ·
  `5 min/90°C/giro inverso/vel cuchara` · `2 min/Modo amasar` · `Calentar/75°C/vel 1`.
- Frases completas en imperativo de usted, como las recetas oficiales: "Ponga el aceite en el vaso y sofría
  3 min/120°C/vel 1." (los pasos telegráficos dan 422 en `annotate/steps`).
- **Nombra la cantidad en el paso** ("Añada 400 g de leche y cocine 5 min/90°C/vel 2.") y vincula esa frase
  completa al ingrediente: se puede cocinar leyendo solo el paso.
- Una acción de máquina por paso, como mucho dos; añadir ingrediente + programar en el mismo paso está bien.
- Rangos: la máquina toma el primer valor; descríbelo ("Triture 1 min/vel 5-10 aumentando progresivamente").
- Indica cubilete, cestillo, espátula y tandas en el texto.
- `hints`: variantes, sustituciones, conservación, por qué no se debe escalar algo, origen de la receta.

## Programaciones típicas

| Operación | Programación |
|---|---|
| Picar / moler | 5-10 seg/vel 7-10 |
| Trocear cebolla | 4-5 seg/vel 5 |
| Mezclar secos | 5 seg/vel 4 |
| Batir mantequilla + azúcar | 1 min/vel 4 |
| Incorporar huevo / líquidos | 20 seg/vel 3 |
| Integrar secos con suavidad | 15 seg/giro inverso/vel 2 |
| Añadir trozos sin romperlos | 10 seg/giro inverso/vel 1 (o a mano) |
| Amasar | 2 min/Modo amasar |
| Sofreír | X min/120°C/vel 1 (sin cubilete, cestillo encima) |
| Hervir / cocer | X min/100°C/vel 1 |
| Guisar sin romper | X min/100°C/giro inverso/vel cuchara |
| Vapor | X min/Varoma/vel 1 |
| Triturar crema | 1 min/vel 5-10 progresivo |

## Límites por modelo

Temperatura máx.: TM7 180 °C · TM6 160 °C · TM5 120 °C · TM31 100 °C. Modos guiados
(dorar, calentar, arrocera, cocción lenta…) solo en TM6/TM7. Si un paso supera el modelo, quítalo de `tools`
o mándalo al horno/sartén en el texto. Capacidad del vaso ≈ 2,2 L: trabaja por tandas.

## Adaptar técnicas que la Thermomix no tiene

- **Olla a presión** → guisar largo: `X min/100°C/giro inverso/vel cuchara` (40 min a presión ≈ 90+ min).
- **Sellar / dorar** → la Thermomix genera vapor y no sella bien: sartén en tandas y devolver al vaso, o
  modo dorar / ~160 °C/giro inverso sin cubilete en TM6/TM7.
- **Reducir una salsa** → `X min/Varoma/giro inverso/vel 1` sin cubilete, cestillo encima.
- **Sous-vide** → no es guiado en recetas creadas: precalienta con `Calentar/T°C/vel 1` y cocina
  `X min/T°C/vel 1` (ej.: huevos 14 min/75°C con cáscara en el cestillo).
- **Hervir agua** (hervidor) → `X min/100°C/vel 1`.
- **Arroz suelto** → en el cestillo, lavado hasta que el agua salga clara, sobre agua hirviendo.

## Escalado

Cookidoo escala ingredientes al cambiar raciones. Si una cantidad no debe escalar (agua de un baño, de vapor),
explícalo en `hints` y en el paso.
