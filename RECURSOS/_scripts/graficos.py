#!/usr/bin/env python3
"""
Gráficos animados para edición (complementos de subtítulos), con el color que pida cada video.
Las plantillas están en RECURSOS/GRAFICOS/_plantillas/graficos.html y se renderizan con Chromium
(render_graficos.mjs) cuadro por cuadro, con desenfoque de movimiento (4 submuestras por cuadro).

  # generar un gráfico (sale <nombre>.mov ProRes 4444 + .webm VP9 con alfa + _preview.mp4 + _quieto.png)
  python3 RECURSOS/_scripts/graficos.py generar marcador --color "#FF2D55" --duracion 2.4 --salida proyecto/graficos
  python3 RECURSOS/_scripts/graficos.py generar icono --variante garantia --color "#30D158"
  python3 RECURSOS/_scripts/graficos.py generar precio --texto '$999' --texto2 '$1.199' --color "#FFD60A"
  python3 RECURSOS/_scripts/graficos.py generar caja --texto "Carga rápida" --ancho 760 --color "#111111"

  # color de acento sacado del propio video (el color saturado más presente)
  python3 RECURSOS/_scripts/graficos.py color video.mp4

  # sugerir gráficos a partir de los subtítulos (palabras clave -> gráfico, con tiempos)
  python3 RECURSOS/_scripts/graficos.py sugerir transcripcion.srt

  # rehacer la biblioteca (versiones en blanco), catalogo.json e índice visual
  python3 RECURSOS/_scripts/graficos.py biblioteca

Tipos: marcador, subrayado (recto|ondulado), circulo, caja, flecha (curva|recta), icono (check|cruz|bateria|
garantia|rayo|camara), precio, enfasis (derecha|izquierda). Detalle en CATALOGO.
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
DEST = RAIZ / "GRAFICOS"
FPS = 30

CATALOGO = {
    "marcador": {
        "descripcion": "Barra de resaltador redondeada que se pinta de izquierda a derecha detrás de una palabra",
        "uso": "Detrás de la palabra clave del subtítulo (capa debajo del texto). --ancho = ancho de la palabra + 80 px",
        "variantes": [None], "tamano": "ancho x 240 (por defecto 1000 x 240)",
        "entrada_s": 0.5, "salida_s": 0.35, "duracion_s": 1.8,
        "palabras": [],
    },
    "subrayado": {
        "descripcion": "Línea que se dibuja debajo de una palabra (recta con leve curva u ondulada)",
        "uso": "Debajo de la palabra clave. --ancho = ancho de la palabra + 120 px",
        "variantes": ["recto", "ondulado"], "tamano": "ancho x 150 (por defecto 1000 x 150)",
        "entrada_s": 0.5, "salida_s": 0.32, "duracion_s": 1.8,
        "palabras": ["importante", "clave", "ojo", "atención", "atencion", "nunca", "siempre", "solo", "sólo"],
    },
    "circulo": {
        "descripcion": "Óvalo trazado a mano alzada (limpio) que rodea una palabra o un detalle del producto",
        "uso": "Alrededor de un detalle del video o de una palabra. Alto = 0,46 x ancho",
        "variantes": [None], "tamano": "ancho x 0,46 ancho (por defecto 1000 x 460)",
        "entrada_s": 0.7, "salida_s": 0.4, "duracion_s": 2.0,
        "palabras": ["mirá", "fijate", "fíjate", "este detalle", "prestá atención", "presta atención"],
    },
    "caja": {
        "descripcion": "Fondo redondeado para el subtítulo que se estira desde el centro; con --texto lleva el texto adentro",
        "uso": "Detrás de un subtítulo o como cartel propio con --texto. --ancho = ancho de la caja",
        "variantes": [None], "tamano": "(ancho + 80) x 260 (por defecto 1000 x 260)",
        "entrada_s": 0.55, "salida_s": 0.3, "duracion_s": 2.2,
        "palabras": [],
    },
    "flecha": {
        "descripcion": "Flecha cuyo cuerpo se dibuja y la punta aparece con rebote; apunta arriba a la derecha",
        "uso": "Señalar algo en pantalla: rotala o espejala en el editor para que apunte donde haga falta",
        "variantes": ["curva", "recta"], "tamano": "700 x 700",
        "entrada_s": 0.65, "salida_s": 0.35, "duracion_s": 1.8,
        "palabras": ["acá abajo", "aca abajo", "link", "enlace", "bio", "por acá", "por aca"],
    },
    "icono": {
        "descripcion": "Insignia circular que aparece con rebote y el ícono se dibuja adentro",
        "uso": "Al costado del subtítulo cuando se menciona lo que representa. 420 x 420",
        "variantes": ["check", "cruz", "bateria", "garantia", "rayo", "camara"], "tamano": "420 x 420",
        "entrada_s": 0.7, "salida_s": 0.3, "duracion_s": 1.6,
        "palabras": {"check": ["incluye", "viene con", "perfecto", "funciona", "original", "sellado", "nuevo"],
                     "cruz": ["no tiene", "no incluye", "sin ", "cuidado", "evitá", "evita", "falso", "réplica", "replica"],
                     "bateria": ["batería", "bateria", "condición de batería", "autonomía", "autonomia"],
                     "garantia": ["garantía", "garantia", "certificado", "respaldo"],
                     "rayo": ["carga rápida", "carga rapida", "cargador", "rápido", "rapido", "potencia", "watts", "20w"],
                     "camara": ["cámara", "camara", "foto", "fotos", "video", "megapíxeles", "megapixeles", "mp"]},
    },
    "precio": {
        "descripcion": "Etiqueta en píldora con texto grande (--texto), entra con rebote y la cruza un brillo; "
                       "con --texto2 suma el precio anterior, chico y tachado, arriba dentro de la etiqueta",
        "uso": "Precio, descuento u oferta (\"$999\", \"-20%\", \"OFERTA\", \"NUEVO\")",
        "variantes": [None], "tamano": "se ajusta al texto (mín. 520) x 340, o x 420 con --texto2",
        "entrada_s": 0.6, "salida_s": 0.3, "duracion_s": 2.2,
        "palabras": ["precio", "cuesta", "sale ", "oferta", "descuento", "promo", "cuotas", "$", "dólares", "dolares", "pesos"],
    },
    "enfasis": {
        "descripcion": "Tres rayitas que salen disparadas en abanico, para remarcar una palabra o un momento",
        "uso": "En la esquina superior de la palabra (derecha) o del lado izquierdo (izquierda)",
        "variantes": ["derecha", "izquierda"], "tamano": "420 x 420",
        "entrada_s": 0.45, "salida_s": 0.3, "duracion_s": 1.2,
        "palabras": ["increíble", "increible", "impresionante", "wow", "brutal", "mejor", "top", "nuevo"],
    },
}


def run(*a):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *a], check=True)


def normalizar_color(c):
    c = c.strip()
    if not re.fullmatch(r"#?[0-9a-fA-F]{6}", c):
        raise SystemExit(f"color inválido: {c} (usá #RRGGBB)")
    return "#" + c.lstrip("#").upper()


def promediar(cuadros_sub):
    """Promedio con alfa premultiplicado (el desenfoque de movimiento no oscurece los bordes)."""
    acc = None
    for p in cuadros_sub:
        a = np.asarray(Image.open(p).convert("RGBA")).astype(np.float64) / 255
        pm = np.dstack([a[..., :3] * a[..., 3:], a[..., 3:]])
        acc = pm if acc is None else acc + pm
    acc /= len(cuadros_sub)
    al = acc[..., 3:]
    rgb = np.where(al > 1e-6, acc[..., :3] / np.maximum(al, 1e-6), 0)
    return Image.fromarray((np.dstack([rgb, al]) * 255).round().clip(0, 255).astype(np.uint8), "RGBA")


def generar(tipo, salida, nombre=None, variante=None, color="#FFFFFF", color_texto=None, texto=None, texto2=None,
            duracion=None, ancho=None, submuestras=4, escala=1, formatos=("mov", "webm", "preview", "quieto")):
    if tipo not in CATALOGO:
        raise SystemExit(f"tipo desconocido: {tipo}. Tipos: {', '.join(CATALOGO)}")
    vs = CATALOGO[tipo]["variantes"]
    if variante and variante not in vs:
        raise SystemExit(f"variante desconocida para {tipo}: {variante}. Variantes: {vs}")
    P = {"tipo": tipo, "variante": variante or vs[0], "color": normalizar_color(color)}
    if color_texto: P["colorTexto"] = normalizar_color(color_texto)
    if texto: P["texto"] = texto
    if texto2: P["texto2"] = texto2
    if duracion: P["duracion"] = float(duracion)
    if ancho: P["ancho"] = int(ancho)
    salida = Path(salida); salida.mkdir(parents=True, exist_ok=True)
    nombre = nombre or "_".join(x for x in [tipo, P["variante"], P["color"].lstrip("#")] if x)
    base = salida / nombre
    tmp = Path(tempfile.mkdtemp(prefix="graf_"))
    try:
        subprocess.run(["node", str(AQUI / "render_graficos.mjs"), json.dumps(P), str(tmp / "sub"), str(FPS),
                        str(submuestras), str(escala)], check=True)
        info = json.loads((tmp / "sub" / "info.json").read_text())
        (tmp / "f").mkdir()
        for f in range(info["cuadros"]):
            subs = sorted((tmp / "sub").glob(f"{f:04d}_*.png"))
            im = promediar(subs)
            if im.width % 2 or im.height % 2:  # yuv420 necesita lados pares
                lienzo = Image.new("RGBA", (im.width + im.width % 2, im.height + im.height % 2)); lienzo.paste(im); im = lienzo
            im.save(tmp / "f" / f"{f:04d}.png")
        pat = str(tmp / "f" / "%04d.png")
        rutas = {}
        if "mov" in formatos:
            run("-framerate", str(FPS), "-i", pat, "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le",
                "-vendor", "apl0", "-qscale:v", "9", f"{base}.mov"); rutas["mov_prores4444_alfa"] = f"{base}.mov"
        if "webm" in formatos:
            run("-framerate", str(FPS), "-i", pat, "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "24",
                "-row-mt", "1", "-auto-alt-ref", "0", f"{base}.webm"); rutas["webm_vp9_alfa"] = f"{base}.webm"
        if "preview" in formatos:
            w, h = Image.open(tmp / "f" / "0000.png").size
            fondo = "0x2A2C33" if _claro(P["color"]) else "0xE9EAEE"
            run("-f", "lavfi", "-i", f"color=c={fondo}:s={w}x{h}:r={FPS}", "-framerate", str(FPS), "-i", pat,
                "-filter_complex", "[0:v][1:v]overlay=shortest=1,format=yuv420p", "-c:v", "libx264", "-crf", "20",
                "-movflags", "+faststart", f"{base}_preview.mp4"); rutas["preview_mp4"] = f"{base}_preview.mp4"
        if "quieto" in formatos:  # cuadro con el gráfico completo (mitad del tramo quieto)
            fq = int(round((info["entrada"] + (info["duracion"] - info["salida"])) / 2 * FPS))
            shutil.copy(tmp / "f" / f"{min(fq, info['cuadros'] - 1):04d}.png", f"{base}_quieto.png")
            rutas["quieto_png"] = f"{base}_quieto.png"
        if "cuadros" in formatos:
            shutil.copytree(tmp / "f", f"{base}_cuadros", dirs_exist_ok=True); rutas["cuadros_png"] = f"{base}_cuadros"
        w, h = Image.open(tmp / "f" / "0000.png").size
        return {"tipo": tipo, "variante": P["variante"], "color": P["color"], "color_texto": info["colorTexto"],
                "texto": texto, "texto2": texto2, "resolucion": f"{w}x{h}", "fps": FPS, "cuadros": info["cuadros"],
                "duracion_s": info["duracion"], "entrada_s": info["entrada"],
                "salida_desde_s": round(info["duracion"] - info["salida"], 3), **rutas}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _claro(hexc):
    v = [int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2] > 0.6


def color_de_video(video, muestras=12):
    """Color de acento: el tono saturado más presente en el video, con brillo y saturación de su grupo."""
    import colorsys
    tmp = Path(tempfile.mkdtemp(prefix="col_"))
    try:
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                                   capture_output=True, text=True).stdout.strip() or 1)
        run("-i", str(video), "-vf", f"fps={muestras / max(dur, 0.1)},scale=160:-1", str(tmp / "%03d.png"))
        px = np.concatenate([np.asarray(Image.open(p).convert("RGB")).reshape(-1, 3) for p in sorted(tmp.glob("*.png"))]) / 255
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    mx, mn = px.max(1), px.min(1); sat = (mx - mn) / np.maximum(mx, 1e-6)
    sel = px[(sat > 0.35) & (mx > 0.35)]
    if len(sel) < 200:
        return {"color": "#FFFFFF", "motivo": "video sin colores saturados: se usa blanco"}
    hsv = np.array([colorsys.rgb_to_hsv(*c) for c in sel[:: max(1, len(sel) // 20000)]])
    hist, bordes = np.histogram(hsv[:, 0], bins=24, range=(0, 1))
    b = hist.argmax(); grupo = hsv[(hsv[:, 0] >= bordes[b]) & (hsv[:, 0] < bordes[b + 1])]
    h = float(np.median(grupo[:, 0])); s = float(np.clip(np.percentile(grupo[:, 1], 70), 0.55, 0.95))
    v = float(np.clip(np.percentile(grupo[:, 2], 70), 0.75, 1.0))
    r, g, bb = colorsys.hsv_to_rgb(h, s, v)
    return {"color": "#{:02X}{:02X}{:02X}".format(round(r * 255), round(g * 255), round(bb * 255)),
            "presencia_pct": round(100 * len(grupo) / len(hsv) * len(sel) / len(px), 1)}


def _seg(ts):
    h, m, s = ts.replace(",", ".").split(":"); return int(h) * 3600 + int(m) * 60 + float(s)


def sugerir(srt):
    bloques = re.split(r"\n\s*\n", Path(srt).read_text(encoding="utf-8-sig").strip())
    out = []
    for b in bloques:
        ls = b.strip().splitlines()
        tl = next((l for l in ls if "-->" in l), None)
        if not tl: continue
        ini, fin = [_seg(x.strip().split()[0]) for x in tl.split("-->")]
        texto = " ".join(ls[ls.index(tl) + 1:]); bajo = " " + texto.lower() + " "
        for tipo, c in CATALOGO.items():
            pal = c["palabras"]
            grupos = pal.items() if isinstance(pal, dict) else [(None, pal)]
            for var, lista in grupos:
                hit = next((p for p in lista if p in bajo), None)
                if hit:
                    sug = {"inicio_s": round(ini, 3), "fin_s": round(fin, 3), "subtitulo": texto, "palabra": hit.strip(),
                           "tipo": tipo, "variante": var or c["variantes"][0], "duracion_s": round(max(fin - ini, c["entrada_s"] + c["salida_s"] + 0.3), 2)}
                    if tipo == "precio":
                        m = re.search(r"(?:\$|usd\s?|u\$s\s?)\s?[\d.,]+|[\d.,]+\s?(?:dólares|dolares|pesos|%)", texto, re.I)
                        sug["texto"] = m.group(0).replace(" ", "") if m else None
                    out.append(sug)
                    break
    return out


def biblioteca(solo=None):
    """Versiones listas para usar en BLANCO (sobre video oscuro) + catálogo + índice visual en 4 colores.
    solo: lista de tipos a rehacer (los demás se conservan del catálogo anterior)."""
    previo = json.loads((DEST / "catalogo.json").read_text())["tipos"] if (DEST / "catalogo.json").exists() else {}
    cat = {"biblioteca": "RECURSOS/GRAFICOS", "script": "RECURSOS/_scripts/graficos.py",
           "plantillas": "RECURSOS/GRAFICOS/_plantillas/graficos.html", "fps": FPS,
           "nota": "Las versiones guardadas son en blanco. Para otro color, generá con graficos.py generar --color.",
           "tipos": {}}
    for tipo, c in CATALOGO.items():
        if solo and tipo not in solo and tipo in previo:
            cat["tipos"][tipo] = previo[tipo]; continue
        d = DEST / tipo; d.mkdir(parents=True, exist_ok=True)
        e = {k: v for k, v in c.items() if k != "palabras"}
        e["palabras_clave"] = c["palabras"]; e["archivos"] = []
        for var in c["variantes"]:
            extra = {"texto": "$999"} if tipo == "precio" else ({"texto": "Texto"} if tipo == "caja" else {})
            color = "#FFFFFF"
            nombre = "_".join(x for x in [tipo, var, "blanco"] if x)
            r = generar(tipo, d, nombre=nombre, variante=var, color=color, **extra)
            rel = {k: (str(Path(v).relative_to(RAIZ.parent)) if isinstance(v, str) and v.startswith(str(RAIZ)) else v)
                   for k, v in r.items()}
            e["archivos"].append(rel); print("✓", nombre)
        cat["tipos"][tipo] = e
    (DEST / "catalogo.json").write_text(json.dumps(cat, ensure_ascii=False, indent=2) + "\n")
    indice()


def indice(colores=("#FFFFFF", "#0A84FF", "#FF375F", "#FFD60A")):
    """Hoja de muestra: cada gráfico (cuadro quieto) en varios colores sobre fondo oscuro y claro."""
    filas = []
    for tipo, c in CATALOGO.items():
        for var in c["variantes"]:
            filas.append((tipo, var))
    cw, ch, pie = 300, 200, 28
    hoja = Image.new("RGB", (cw * len(colores), (ch + pie) * len(filas)), (20, 21, 24)); dr = ImageDraw.Draw(hoja)
    try: f = ImageFont.truetype(str(DEST / "_fuentes" / "Inter-700.ttf"), 14)
    except OSError: f = ImageFont.load_default()
    tmp = Path(tempfile.mkdtemp(prefix="idx_"))
    try:
        for i, (tipo, var) in enumerate(filas):
            for j, col in enumerate(colores):
                extra = {"texto": "$999", "texto2": "$1.199"} if tipo == "precio" else ({"texto": "Carga rápida", "ancho": 700} if tipo == "caja" else {})
                r = generar(tipo, tmp, nombre=f"{i}_{j}", variante=var, color=col, submuestras=1, formatos=("quieto",), **extra)
                im = Image.open(r["quieto_png"]).convert("RGBA")
                fondo = (44, 46, 52) if j % 2 == 0 else (232, 233, 238)
                if col == "#FFFFFF": fondo = (44, 46, 52)
                x0, y0 = j * cw, i * (ch + pie)
                dr.rectangle([x0, y0, x0 + cw - 1, y0 + ch - 1], fill=fondo)
                im.thumbnail((cw - 24, ch - 24)); hoja.paste(im, (x0 + (cw - im.width) // 2, y0 + (ch - im.height) // 2), im)
                dr.text((x0 + 8, y0 + ch + 6), f"{tipo}{' · ' + var if var else ''} · {col}", fill=(235, 235, 235), font=f)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    hoja.save(DEST / "_indice_visual.jpg", quality=90)
    print("✓ índice", DEST / "_indice_visual.jpg")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    g = sp.add_parser("generar"); g.add_argument("tipo", choices=list(CATALOGO))
    g.add_argument("--variante"); g.add_argument("--color", default="#FFFFFF"); g.add_argument("--color-texto")
    g.add_argument("--color-de-video", help="tomar el color de acento de este video")
    g.add_argument("--texto"); g.add_argument("--texto2"); g.add_argument("--duracion", type=float)
    g.add_argument("--ancho", type=int); g.add_argument("--salida", default="."); g.add_argument("--nombre")
    g.add_argument("--submuestras", type=int, default=4); g.add_argument("--escala", type=float, default=1)
    g.add_argument("--cuadros", action="store_true", help="además, guardar la secuencia PNG")
    c = sp.add_parser("color"); c.add_argument("video")
    s = sp.add_parser("sugerir"); s.add_argument("srt")
    bi = sp.add_parser("biblioteca"); bi.add_argument("--solo", nargs="*"); sp.add_parser("indice")
    a = ap.parse_args()
    if a.cmd == "generar":
        color = color_de_video(a.color_de_video)["color"] if a.color_de_video else a.color
        fm = ("mov", "webm", "preview", "quieto") + (("cuadros",) if a.cuadros else ())
        r = generar(a.tipo, a.salida, a.nombre, a.variante, color, a.color_texto, a.texto, a.texto2, a.duracion,
                    a.ancho, a.submuestras, a.escala, fm)
        print(json.dumps(r, ensure_ascii=False, indent=2))
    elif a.cmd == "color": print(json.dumps(color_de_video(a.video), ensure_ascii=False, indent=2))
    elif a.cmd == "sugerir": print(json.dumps(sugerir(a.srt), ensure_ascii=False, indent=2))
    elif a.cmd == "biblioteca": biblioteca(a.solo)
    elif a.cmd == "indice": indice()


if __name__ == "__main__":
    main()
