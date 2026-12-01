#!/usr/bin/env python3
"""
Texturas de la hoja de garantía: el certificado (proporción A4) y el sello dorado con ✓.
Las usa anim_garantia.py; también sirven solas como gráficos planos (PNG RGBA).

    python3 RECURSOS/_scripts/hoja_garantia.py carpeta_salida/ [alto_px]

Salida: garantia_hoja.png (2000 x 2828 por defecto) y garantia_sello.png (1200 x 1200, fondo transparente).
El texto es genérico (sin nombre de tienda ni plazos): los campos quedan en blanco para completar.
"""
import math, os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

INTER = "/usr/share/fonts/opentype/inter/"
def f(nombre, px): return ImageFont.truetype(INTER + nombre, px)

TINTA = (24, 26, 31); GRIS = (120, 124, 132); LINEA = (206, 208, 213)
ORO_C, ORO, ORO_O = (246, 222, 150), (205, 160, 62), (140, 98, 24)


def espaciado(d, xy, txt, fuente, color, track, centrado=True):
    """Texto con interletrado (tracking) en px."""
    anchos = [d.textlength(c, font=fuente) for c in txt]
    total = sum(anchos) + track * (len(txt) - 1)
    x = xy[0] - total / 2 if centrado else xy[0]
    for c, w in zip(txt, anchos):
        d.text((x, xy[1]), c, font=fuente, fill=color); x += w + track
    return total


def firma(d, x0, y0, s, color):
    """Firma manuscrita genérica: curva Catmull-Rom suave con trazo variable."""
    p = [(6, 70), (14, 34), (26, 4), (34, 14), (28, 50), (16, 86), (22, 92), (38, 60), (50, 50), (54, 62),
         (48, 72), (60, 66), (72, 50), (78, 60), (74, 72), (88, 58), (100, 30), (108, 6), (110, 30), (106, 68),
         (118, 56), (132, 50), (136, 62), (148, 54), (160, 48), (166, 60), (180, 52), (200, 44)]
    p = [(x0 + x * s, y0 + y * s) for x, y in p]
    pts = []
    for i in range(len(p) - 1):
        a, b = p[max(i - 1, 0)], p[i]; c, e = p[i + 1], p[min(i + 2, len(p) - 1)]
        for t in [k / 24 for k in range(24)]:
            t2, t3 = t * t, t * t * t
            pts.append(tuple(0.5 * ((2 * b[j]) + (-a[j] + c[j]) * t + (2 * a[j] - 5 * b[j] + 4 * c[j] - e[j]) * t2
                                    + (-a[j] + 3 * b[j] - 3 * c[j] + e[j]) * t3) for j in (0, 1)))
    for i in range(len(pts) - 1):
        w = max(2, int(s * (1.6 + 1.2 * math.sin(i / len(pts) * math.pi))))
        d.line([pts[i], pts[i + 1]], fill=color, width=w)
    rub = [(x0 + (12 + 200 * t) * s, y0 + (104 - 18 * t + 10 * math.sin(t * math.pi)) * s) for t in [i / 60 for i in range(61)]]
    d.line(rub, fill=color, width=max(2, int(1.3 * s)), joint="curve")  # rúbrica


def hoja(H=2828):
    W = round(H / math.sqrt(2)); k = W / 2000
    im = Image.new("RGB", (W, H), (251, 250, 247)); d = ImageDraw.Draw(im)
    m = int(90 * k)  # marco fino doble
    d.rounded_rectangle([m, m, W - m, H - m], radius=int(18 * k), outline=LINEA, width=max(2, int(3 * k)))
    d.rounded_rectangle([m + int(16 * k), m + int(16 * k), W - m - int(16 * k), H - m - int(16 * k)],
                        radius=int(10 * k), outline=ORO, width=max(1, int(2 * k)))
    cx = W / 2
    espaciado(d, (cx, 330 * k), "CERTIFICADO DE", f("Inter-SemiBold.otf", int(52 * k)), GRIS, 16 * k)
    espaciado(d, (cx, 400 * k), "GARANTÍA", f("InterDisplay-Bold.otf", int(250 * k)), TINTA, 6 * k)
    d.line([(cx - 120 * k, 720 * k), (cx + 120 * k, 720 * k)], fill=ORO, width=max(3, int(6 * k)))
    # campos en blanco
    campos = ["Cliente", "Equipo", "IMEI / N.º de serie", "Fecha de compra", "Válida hasta"]
    fl = f("Inter-Medium.otf", int(44 * k)); y = 900 * k
    for c in campos:
        d.text((m + 170 * k, y), c.upper(), font=f("Inter-SemiBold.otf", int(34 * k)), fill=GRIS)
        d.line([(m + 170 * k, y + 120 * k), (W - m - 170 * k, y + 120 * k)], fill=LINEA, width=max(2, int(3 * k)))
        y += 205 * k
    # condiciones: bloque de texto simulado (líneas grises, sin texto legal inventado)
    y += 40 * k
    d.text((m + 170 * k, y), "CONDICIONES", font=f("Inter-SemiBold.otf", int(34 * k)), fill=GRIS); y += 90 * k
    for i, frac in enumerate([1, .96, 1, .9, .58]):
        x1 = m + 170 * k + (W - 2 * m - 340 * k) * frac
        d.rounded_rectangle([m + 170 * k, y, x1, y + 16 * k], radius=int(8 * k), fill=(226, 227, 231)); y += 46 * k
    # firma
    # firma abajo a la izquierda; abajo a la derecha queda lugar para el sello
    yl = H - m - 250 * k
    firma(d, m + 200 * k, yl - 235 * k, 2.0 * k, (32, 44, 92))
    d.line([(m + 170 * k, yl), (m + 790 * k, yl)], fill=(150, 153, 160), width=max(2, int(3 * k)))
    d.text((m + 170 * k, yl + 30 * k), "FIRMA Y SELLO", font=f("Inter-SemiBold.otf", int(34 * k)), fill=GRIS)
    del fl
    return im


def sello(S=1200):
    """Roseta dorada con borde dentado, anillo con 'GARANTÍA · ORIGINAL' y ✓ en el centro."""
    sup = 2; T = S * sup; c = T / 2
    im = Image.new("RGBA", (T, T), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    n, r1, r2 = 36, T * 0.49, T * 0.445  # borde dentado
    pts = [(c + (r1 if i % 2 == 0 else r2) * math.cos(i * math.pi / n - math.pi / 2),
            c + (r1 if i % 2 == 0 else r2) * math.sin(i * math.pi / n - math.pi / 2)) for i in range(2 * n)]
    d.polygon(pts, fill=ORO)
    # degradado radial dorado (brillo arriba a la izquierda)
    grad = Image.new("RGBA", (T, T)); gd = ImageDraw.Draw(grad)
    for i in range(120, 0, -1):
        t = i / 120; r = T * 0.47 * t
        col = tuple(int(ORO_C[j] * (1 - t) + ORO[j] * t) for j in range(3)) + (255,)
        ox, oy = c - T * 0.08 * (1 - t), c - T * 0.10 * (1 - t)
        gd.ellipse([ox - r, oy - r, ox + r, oy + r], fill=col)
    mask = im.getchannel("A"); im = Image.composite(grad, im, mask); d = ImageDraw.Draw(im)
    for rr, w in ((0.405, 0.012), (0.30, 0.008)):
        d.ellipse([c - T * rr, c - T * rr, c + T * rr, c + T * rr], outline=ORO_O, width=int(T * w))
    # texto en el anillo
    fuente = f("Inter-Bold.otf", int(T * 0.062)); txt = "GARANTÍA  ·  GARANTÍA  ·  GARANTÍA  ·  "
    R = T * 0.352; a = -math.pi / 2  # arranca arriba
    total = sum(d.textlength(ch, font=fuente) for ch in txt)
    extra = (2 * math.pi * R - total) / len(txt)  # interletrado para cerrar la vuelta completa
    for ch in txt:
        w = d.textlength(ch, font=fuente); a_c = a + (w / 2) / R
        g = Image.new("RGBA", (int(T * 0.12), int(T * 0.12)), (0, 0, 0, 0))
        ImageDraw.Draw(g).text((g.width / 2, g.height / 2), ch, font=fuente, fill=ORO_O, anchor="mm")
        g = g.rotate(-math.degrees(a_c) - 90, resample=Image.BICUBIC, expand=False)
        im.alpha_composite(g, (int(c + R * math.cos(a_c) - g.width / 2), int(c + R * math.sin(a_c) - g.height / 2)))
        a += (w + extra) / R
    # ✓ central con relieve
    chk = [(c - T * 0.13, c + T * 0.0), (c - T * 0.035, c + T * 0.095), (c + T * 0.15, c - T * 0.105)]
    sombra = Image.new("RGBA", (T, T), (0, 0, 0, 0))
    ImageDraw.Draw(sombra).line([(x + T * 0.006, y + T * 0.01) for x, y in chk], fill=(90, 60, 10, 160),
                                width=int(T * 0.06), joint="curve")
    im.alpha_composite(sombra.filter(ImageFilter.GaussianBlur(T * 0.006)))
    d = ImageDraw.Draw(im)
    d.line(chk, fill=(255, 255, 255), width=int(T * 0.058), joint="curve")
    for p in (chk[0], chk[2]):
        r = T * 0.029; d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=(255, 255, 255))
    return im.resize((S, S), Image.LANCZOS)


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    H = int(sys.argv[2]) if len(sys.argv) > 2 else 2828
    os.makedirs(out, exist_ok=True)
    hoja(H).save(os.path.join(out, "garantia_hoja.png"))
    sello().save(os.path.join(out, "garantia_sello.png"))
    print("OK", out)
