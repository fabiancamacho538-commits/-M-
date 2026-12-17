#!/usr/bin/env python3
"""
Biblioteca de accesorios Apple: RECURSOS/ACCESORIOS/<Accesorio>/
  <Accesorio>_media_vuelta.mov / .webm / _preview.mp4   animación 3D media vuelta (fondo transparente)
  <Accesorio>_frontal.png / _trasera.png                cuadro inicial y final de la animación (PNG RGBA)
  <Accesorio>_oficial.png                               foto oficial de la Apple Store (PNG RGBA)
y genera RECURSOS/ACCESORIOS/catalogo.json + _indice_visual.jpg.

Las animaciones se generan con Blender:
  AirPods Pro 3 ............ modelo 3D oficial de Apple (AR Quick Look)            anim_media_vuelta.py
  Cargadores 20W y MagSafe . modelos 3D a medida (modelos_accesorios.py)           anim_media_vuelta.py
  Cable USB-C trenzado ..... modelo 3D a medida (modelos_accesorios.py)            anim_media_vuelta.py (GIRO=360 LINEAL=1)
  Funda de silicona ........ funda a medida (funda_silicona.py) sobre el 18 Pro Max anim_media_vuelta.py
  Glass (vidrio templado) .. se apoya sobre la pantalla del 18 Pro Max             anim_media_vuelta.py + escena_glass.py
  Hoja de garantía ......... certificado con sello (hoja_garantia.py)              anim_garantia.py
Los dos últimos no son "media vuelta": su video se llama <Clave>_animacion.* y sus imágenes fijas son
_inicio/_final (primer y último cuadro); la garantía suma la hoja y el sello planos (_hoja.png, _sello.png).
El cable gira una vuelta entera en bucle: su video se llama <Clave>_giro_360.* (120 cuadros, 4 s).

uso: python3 RECURSOS/_scripts/accesorios.py --cuadros DIR [--solo Clave ...]
     (DIR/<Accesorio>[_c]/0000.png ...; sin --cuadros sólo rehace catálogo e índice)
"""
import argparse, datetime as dt, json, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from descargar_iphones import analizar_alfa, descargar, guardar_png  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
DEST = RAIZ / "ACCESORIOS"
STORE = "https://store.storeimages.cdn-apple.com/4982/as-images.apple.com/is/{}?scl=1&fmt=png-alpha"
AR = "https://www.apple.com/105/media/us/{}"

ACCESORIOS = {
    "AirPods_Pro_3": {
        "nombre": "AirPods Pro 3", "oficial": "airpods-pro-3-hero-select-202509",
        "alias": ["airpods pro", "airpods pro 3", "airpods"],
        "metodo_3d": "Modelo 3D oficial de Apple (AR Quick Look): estuche abierto con los auriculares",
        "fuente_3d": AR.format("airpods-pro/2025/7acffb13-4adb-40b1-9393-8f1c99bc6c90/ar/airpods-pro.usdz"),
        "vistas": {"frontal": "Frente del estuche abierto (LED) con los auriculares", "trasera": "Dorso del estuche con la tapa"},
    },
    "Cargador_20W_USB-C": {
        "nombre": "Cargador Apple 20W USB-C (MWVV3AM/A)", "oficial": "MWVV3",
        "alias": ["cargador 20w", "cargador de 20w", "cargador usb-c", "cubo", "cargador del iphone", "cargador"],
        "metodo_3d": "Modelo 3D hecho a medida con Blender (Apple no publica modelo 3D): 42,5 x 42,3 x 27,4 mm, "
                     "patas tipo A y puerto USB-C, proporciones medidas en las fotos oficiales MWVV3, _AV1 y _AV2",
        "fuente_3d": "RECURSOS/_scripts/modelos_accesorios.py (cargador_20w)",
        "vistas": {"frontal": "Cara ancha con las patas arriba", "trasera": "Cara opuesta"},
    },
    "Cargador_MagSafe": {
        "nombre": "Cargador MagSafe de Apple (MGD74LL/A)", "oficial": "MGD74",
        "alias": ["magsafe", "cargador magsafe", "cargador inalámbrico", "cargador inalambrico"],
        "metodo_3d": "Modelo 3D hecho a medida con Blender (Apple no publica modelo 3D): disco de 55,9 mm con "
                     "aro de aluminio, cable y conector USB-C, según las fotos oficiales MGD74, _AV2 y _AV3",
        "fuente_3d": "RECURSOS/_scripts/modelos_accesorios.py (cargador_magsafe)",
        "vistas": {"frontal": "Cara blanca de carga", "trasera": "Dorso de aluminio"},
    },
    "Cable_USB-C_Trenzado": {
        "nombre": "Cable de carga USB-C trenzado de Apple, 60 W, 1 m (MQKJ3AM/A)", "oficial": "MQKJ3",
        "alias": ["cable", "cable cargador", "cable de carga", "cable usb-c", "cable usb c", "cable trenzado",
                  "cable del cargador", "cable del iphone", "cable de apple"],
        "metodo_3d": "Modelo 3D hecho a medida con Blender (Apple no publica modelo 3D): cable trenzado blanco de "
                     "3,6 mm enrollado en 3 vueltas, con los dos conectores USB-C colgando; gira 360° sobre su eje "
                     "vertical a velocidad constante (bucle sin cortes)",
        "fuente_3d": "RECURSOS/_scripts/modelos_accesorios.py (cable_usbc)",
        "animacion": "giro_360", "cuadros_fijos": {"frontal": "0000", "trasera": "0060"},
        "linea_de_tiempo": {"0-119": "vuelta completa de 360° a velocidad constante; el cuadro 119 empalma con "
                                     "el 0, así que el video se puede repetir en bucle"},
        "vistas": {"frontal": "Cable enrollado de frente, con los dos conectores USB-C abajo",
                   "trasera": "El mismo cable girado 180°"},
    },
    "Funda_Silicona_iPhone_18_Pro_Max_Magenta": {
        "nombre": "Funda de silicona con MagSafe para iPhone 18 Pro Max – Magenta (MK904ZM/A)", "oficial": "MK904",
        "alias": ["funda", "funda de silicona", "case", "funda magenta", "funda del iphone"],
        "metodo_3d": "Funda construida a medida (funda_silicona.py) sobre el modelo 3D oficial del iPhone 18 Pro Max: "
                     "pared de 1,3 mm, borde sobre la pantalla, recorte de la meseta de cámaras; color y logo "
                     "tomados de la foto oficial MK904",
        "fuente_3d": AR.format("iphone-18-pro/2026/591df885-5ee2-4173-86e6-401021249f7c/ar/iphone-18-pro-e-sim.usdz")
                     + " + RECURSOS/_scripts/funda_silicona.py",
        "vistas": {"frontal": "iPhone 18 Pro Max de frente con la funda", "trasera": "Dorso de la funda Magenta"},
    },
    "Glass_iPhone_18_Pro_Max": {
        "nombre": "Glass (vidrio templado / protector de pantalla) en el iPhone 18 Pro Max", "oficial": None,
        "alias": ["glass", "vidrio templado", "templado", "protector de pantalla", "protector", "mica", "vidrio"],
        "metodo_3d": "Glass modelado a medida (escena_glass.py) sobre el modelo 3D oficial del iPhone 18 Pro Max: "
                     "0,4 mm de espesor, canto 2.5D y borde negro de 1,9 mm; llega flotando, se apoya sobre la "
                     "pantalla y lo cruza una franja de luz",
        "fuente_3d": AR.format("iphone-18-pro/2026/591df885-5ee2-4173-86e6-401021249f7c/ar/iphone-18-pro-e-sim.usdz")
                     + " + RECURSOS/_scripts/escena_glass.py",
        "animacion": "animacion", "cuadros_fijos": {"inicio": "0000", "final": "0072"},
        "linea_de_tiempo": {"0-32": "el glass llega flotando delante del equipo y se alinea",
                            "32-40": "se apoya sobre la pantalla", "44-62": "franja de luz en diagonal",
                            "62-72": "quieto (congelar el último cuadro para alargar)"},
        "vistas": {"inicio": "Glass flotando delante del iPhone (primer cuadro)",
                   "final": "Glass colocado en el iPhone 18 Pro Max (último cuadro)"},
    },
    "Garantia_Escrita": {
        "nombre": "Hoja de garantía escrita (certificado con sello)", "oficial": None,
        "alias": ["garantía", "garantia", "garantía escrita", "certificado de garantía", "certificado"],
        "metodo_3d": "Hoja A4 en 3D (anim_garantia.py) con el certificado diseñado en hoja_garantia.py: entra "
                     "girando y se aplana, cae el sello dorado con ✓ y un reflejo de luz cruza la hoja",
        "fuente_3d": "RECURSOS/_scripts/hoja_garantia.py + RECURSOS/_scripts/anim_garantia.py",
        "animacion": "animacion", "cuadros_fijos": {"final": "0072"},
        "linea_de_tiempo": {"0-30": "la hoja entra desde abajo girando y se endereza",
                            "32-46": "el sello dorado cae sobre la hoja", "48-68": "reflejo de luz que hace brillar el sello",
                            "68-72": "quieta (congelar el último cuadro para alargar)"},
        "vistas": {"final": "Hoja con el sello, en 3D (último cuadro)",
                   "hoja": "Certificado plano sin sello, A4 (para usar como gráfico 2D)",
                   "sello": "Sello dorado con ✓ solo, fondo transparente"},
        "licencia": {"titular_derechos": "Diseño propio generado para esta biblioteca (sin marcas de terceros)",
                     "uso_previsto_permitido": "Libre para videos y anuncios propios. El texto es genérico: los "
                                               "campos quedan en blanco y no promete plazos ni condiciones."},
    },
}
LICENCIA = {
    "titular_derechos": "Apple Inc. (productos, fotos y modelos 3D oficiales)",
    "uso_previsto_permitido": "Uso nominativo/editorial: identificar el producto en reseñas, comparativas, "
                              "tutoriales y contenido de venta de productos Apple, sin sugerir patrocinio de Apple.",
    "precaucion": "Los modelos a medida (cargadores, funda y glass) son recreaciones 3D del producto real. Para "
                  "publicidad paga con el producto como protagonista, revisar las pautas de marca de Apple.",
}


def recortar(im, m=6):
    bb = im.getchannel("A").getbbox()
    return im.crop((max(0, bb[0] - m), max(0, bb[1] - m), min(im.width, bb[2] + m), min(im.height, bb[3] + m)))


def quitar_linea_piso(im):
    """Algunas fotos oficiales (MGD74) traen una línea de "piso" fina a todo el ancho abajo: se borra."""
    import numpy as np
    a = np.asarray(im).copy(); al = a[..., 3] > 16; H, W = al.shape
    filas = [y for y in range(int(H * 0.9), H) if al[y].mean() > 0.5]
    if filas and len(filas) <= 16:
        a[min(filas) - 2:max(filas) + 3, :, 3] = 0
        print("  línea de piso borrada en las filas", min(filas), "-", max(filas))
    return Image.fromarray(a, "RGBA")


def info_video(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries",
                        "stream=width,height,nb_read_frames", "-of", "json", str(p)], capture_output=True, text=True)
    s = json.loads(r.stdout)["streams"][0]
    return {"resolucion": f"{s['width']}x{s['height']}", "cuadros": int(s["nb_read_frames"]), "fps": 30,
            "duracion_s": round(int(s["nb_read_frames"]) / 30, 2)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cuadros", help="carpeta con los cuadros renderizados (para las imágenes fijas)")
    ap.add_argument("--solo", nargs="*", help="actualizar sólo estos accesorios (el catálogo conserva los demás)")
    args = ap.parse_args()
    previo = {}
    if (DEST / "catalogo.json").exists():
        previo = {e["clave"]: e for e in json.loads((DEST / "catalogo.json").read_text())["accesorios"]}
    cat = []
    for clave, a in ACCESORIOS.items():
        d = DEST / clave; d.mkdir(parents=True, exist_ok=True)
        if args.solo and clave not in args.solo:
            if clave in previo:
                cat.append(previo[clave])
            continue
        e = {"accesorio": a["nombre"], "clave": clave, "carpeta": f"RECURSOS/ACCESORIOS/{clave}", "alias": a["alias"],
             "metodo_3d": a["metodo_3d"], "fuente_3d": a["fuente_3d"], "licencia": a.get("licencia", LICENCIA), "imagenes": {}}
        if "linea_de_tiempo" in a:
            e["linea_de_tiempo_cuadros"] = a["linea_de_tiempo"]
        if args.cuadros:
            fr = Path(args.cuadros) / f"{clave}_c"
            fr = fr if fr.exists() else Path(args.cuadros) / clave
            for vista, n in a.get("cuadros_fijos", {"frontal": "0000", "trasera": "0048"}).items():
                if (fr / f"{n}.png").exists():
                    guardar_png(recortar(Image.open(fr / f"{n}.png").convert("RGBA")), d / f"{clave}_{vista}.png")
        of = d / f"{clave}_oficial.png"
        if a["oficial"] and not of.exists():
            try:
                im = Image.open(__import__("io").BytesIO(descargar(STORE.format(a["oficial"])))).convert("RGBA")
                guardar_png(recortar(quitar_linea_piso(recortar(im))), of)
            except RuntimeError as err:  # sin acceso a la Apple Store: sigue sin la foto oficial
                print("  ⚠ sin foto oficial:", err)
        vistas = list(a["vistas"]) + (["oficial"] if a["oficial"] else [])
        for vista in vistas:
            p = d / f"{clave}_{vista}.png"
            if p.exists():
                im = Image.open(p)
                e["imagenes"][vista] = {
                    "ruta": f"RECURSOS/ACCESORIOS/{clave}/{p.name}", "resolucion": f"{im.width}x{im.height}",
                    "descripcion": a["vistas"].get(vista, "Foto oficial de la Apple Store"),
                    "transparencia": analizar_alfa(im),
                    "url_original": STORE.format(a["oficial"]) if vista == "oficial" else None,
                }
        nombre_anim = a.get("animacion", "media_vuelta")
        base = d / f"{clave}_{nombre_anim}"
        if Path(f"{base}.webm").exists():
            e[f"animacion_{nombre_anim}" if nombre_anim != "animacion" else "animacion"] = {"mov_prores4444_alfa": f"RECURSOS/ACCESORIOS/{clave}/{base.name}.mov",
                                           "webm_vp9_alfa": f"RECURSOS/ACCESORIOS/{clave}/{base.name}.webm",
                                           "preview_mp4": f"RECURSOS/ACCESORIOS/{clave}/{base.name}_preview.mp4",
                                           **info_video(f"{base}.webm")}
        cat.append(e)
        print("✓", clave, list(e["imagenes"]), "animación" if any(k.startswith("animacion") for k in e) else "")
    (DEST / "catalogo.json").write_text(json.dumps({
        "biblioteca": "RECURSOS/ACCESORIOS", "generado": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "script": "RECURSOS/_scripts/accesorios.py", "accesorios": cat}, ensure_ascii=False, indent=2) + "\n")
    # índice visual: oficial | frontal | trasera
    filas = len(cat); cw, ch, pie = 360, 420, 34
    hoja = Image.new("RGB", (3 * cw, filas * (ch + pie)), (255, 255, 255)); dr = ImageDraw.Draw(hoja)
    for y in range(0, hoja.height, 14):
        for x in range(0, hoja.width, 14):
            if (x // 14 + y // 14) % 2: dr.rectangle([x, y, x + 13, y + 13], fill=(222, 222, 222))
    try: f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 15)
    except OSError: f = ImageFont.load_default()
    for i, e in enumerate(cat):
        orden = sorted(e["imagenes"], key=lambda v: ("oficial", "frontal", "trasera", "inicio", "final", "hoja", "sello").index(v)
                       if v in ("oficial", "frontal", "trasera", "inicio", "final", "hoja", "sello") else 9)[:3]
        for j, v in enumerate(orden):
            if v in e["imagenes"]:
                im = Image.open(RAIZ.parent / e["imagenes"][v]["ruta"]).convert("RGBA"); im.thumbnail((cw - 30, ch - 30))
                hoja.paste(im, (j * cw + (cw - im.width) // 2, i * (ch + pie) + (ch - im.height) // 2), im)
            dr.rectangle([j * cw, i * (ch + pie) + ch, (j + 1) * cw, (i + 1) * (ch + pie)], fill=(18, 18, 18))
            dr.text((j * cw + 8, i * (ch + pie) + ch + 8), f"{e['clave'][:28]} · {v}", fill=(255, 255, 255), font=f)
    hoja.save(DEST / "_indice_visual.jpg", quality=88)


if __name__ == "__main__":
    main()
