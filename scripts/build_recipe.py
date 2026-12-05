"""Crea o actualiza una receta creada en Cookidoo desde un JSON de especificación.

Uso:  python3 build_recipe.py ruta/receta.json [--dry] [--image foto.jpg [--owned]]

- TTS/MODE se anotan por regex (local_step); los ingredientes con el mapa explícito `links`
  (más fiable que annotate/steps del servidor).
- La primera vez crea la receta y guarda el id en ruta/receta.id.json; las siguientes la actualiza.
- --dry solo imprime las anotaciones, sin tocar Cookidoo.

JSON: name, prepTime, totalTime (segundos), yield {value, unitText}, tools ["TM7","TM6"], ingredients [str],
      steps [str], links [{ "frase exacta del paso": índice_de_ingrediente }, ...] (uno por paso), hints (str)
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cookidoo_api import Cookidoo, local_step


def build(R):
    if len(R["links"]) != len(R["steps"]):
        sys.exit(f"links tiene {len(R['links'])} entradas y steps {len(R['steps'])}: debe haber una por paso")
    out = []
    for n, (text, links) in enumerate(zip(R["steps"], R["links"]), 1):
        step = local_step(text)  # solo TTS/MODE
        ann = step.get("annotations", [])
        for phrase, idx in links.items():
            i = text.find(phrase)  # str.find, no \b: \b falla con "¼", "½"...
            if i < 0:
                sys.exit(f"paso {n}: no aparece {phrase!r}")
            ann.append({"type": "INGREDIENT", "data": {"description": R["ingredients"][idx]},
                        "position": {"offset": i, "length": len(phrase)}})
        step["annotations"] = sorted(ann, key=lambda a: a["position"]["offset"])
        out.append(step)
    return out


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        sys.exit(__doc__)
    spec = args[0]
    R = json.load(open(spec, encoding="utf-8"))
    id_file = os.path.splitext(spec)[0] + ".id.json"
    steps = build(R)
    for i, s in enumerate(steps, 1):
        print(f"PASO {i}: " + " | ".join(
            f"{a['type']}:{s['text'][a['position']['offset']:a['position']['offset'] + a['position']['length']]!r}"
            for a in s["annotations"]))
    if "--dry" in sys.argv:
        sys.exit()
    ck = Cookidoo()
    rid = json.load(open(id_file))["recipeId"] if os.path.exists(id_file) else ck.create(R["name"])
    json.dump({"recipeId": rid}, open(id_file, "w"))
    ck.patch(rid, yield_=R["yield"], prepTime=R["prepTime"], totalTime=R["totalTime"],
             tools=R["tools"], hints=R.get("hints", ""))
    ck.set_ingredients(rid, R["ingredients"])
    ck.patch(rid, instructions=steps)
    if "--image" in sys.argv:
        ck.upload_image(rid, sys.argv[sys.argv.index("--image") + 1], owned="--owned" in sys.argv)
    print(rid, ck.get(rid).get("modifiedAt"))
