"""
Modelos 3D de accesorios que Apple no publica en 3D, construidos con Blender a partir de las
proporciones medidas en las fotos oficiales de la Apple Store. Se exportan a USD (.usdc) para
animarlos con anim_media_vuelta.py igual que los iPhone.

    blenv/bin/python modelos_accesorios.py -- cargador_20w salida.usdc
    blenv/bin/python modelos_accesorios.py -- cargador_magsafe salida.usdc
    blenv/bin/python modelos_accesorios.py -- cable_usbc salida.usdc

Medidas (mm):
  Cargador 20W USB-C (MWVV3AM/A): frente 42,5 x 42,3; profundidad 27,4 (0,645 del ancho, foto MWVV3_AV2);
    patas tipo A de 15,9 de largo (0,374 del ancho, foto MWVV3_AV1), 6,35 x 1,5, separadas 12,7, con
    agujero de 3 mm a 4 mm de la punta y puntas redondeadas (foto MWVV3); tapa superior apenas elevada;
    puerto USB-C de 8,4 x 2,6 en la cara opuesta.
  Cargador MagSafe (MGD74LL/A): disco de 55,9 de diámetro y 5,6 de espesor; aro de aluminio satinado de
    0,12 R, surco oscuro de 0,01 R y frente blanco (perfil medido en la foto MGD74); dorso de aluminio arenado gris mate que cubre todo el disco (foto MGD74_AV1);
    cable blanco de 3,5 de diámetro y conector USB-C (fotos MGD74, _AV2, _AV3).
  Cable de carga USB-C trenzado de 60 W, 1 m (MQKJ3AM/A, el que viene con el iPhone 15 en adelante):
    cable de 3,6 de diámetro con trenzado en diagonal (relieve de 0,1 en la geometría, paso de 1,3);
    enrollado en 3 vueltas de ~32 de radio y los dos extremos colgando; manguito liso de 4,6 a 3,6
    de diámetro y 8 de largo; carcasa del conector de 10,6 x 5,6 x 18 con los extremos redondeados;
    ficha USB-C metálica de 8,25 x 2,4 x 6,65.

Animación: anim_media_vuelta.py con INCL=12 (cable: GIRO=360 LINEAL=1, 120 cuadros, se renderizan 0-119 para el bucle) (20W: FILL 0.55, EXPO 0.65; MagSafe: INVERTIR=1, FILL 0.85,
EXPO 0.3) y luego blanco_neutro.py (croma al 25 %), como en las fotos de la Apple Store.
"""
import sys, math
import bpy, bmesh
from mathutils import Vector, Matrix
import numpy as np

args = sys.argv[sys.argv.index('--') + 1:]
modelo, salida = args[0], args[1]
MM = 0.001

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.unit_settings.scale_length = 1.0


def material(nombre, color, rough=0.4, metal=0.0, coat=0.0):
    m = bpy.data.materials.new(nombre); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if 'Coat Weight' in b.inputs: b.inputs['Coat Weight'].default_value = coat
    return m


def asignar(o, m):
    o.data.materials.clear(); o.data.materials.append(m)


def rect_redondeado(nombre, w, d, h, r, z0=0.0, bisel=0.0, segs=16):
    """Prisma de sección rectangular redondeada (w x d, radio r) extruido en Z desde z0 con altura h."""
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.active_object; o.name = nombre
    o.scale = (w * MM, d * MM, h * MM); o.location = (0, 0, (z0 + h / 2) * MM)
    bpy.ops.object.transform_apply(scale=True)
    # esquinas verticales redondeadas: bevel sólo en las aristas paralelas a Z
    bm = bmesh.new(); bm.from_mesh(o.data)
    verticales = [e for e in bm.edges if abs((e.verts[0].co - e.verts[1].co).normalized().z) > 0.99]
    bmesh.ops.bevel(bm, geom=verticales, offset=r * MM, segments=segs, affect='EDGES', profile=0.5)
    bm.to_mesh(o.data); bm.free()
    if bisel > 0:  # redondeo suave de las aristas superior e inferior
        mod = o.modifiers.new('bisel', 'BEVEL'); mod.width = bisel * MM; mod.segments = 6
        mod.limit_method = 'ANGLE'; mod.angle_limit = math.radians(50)
        bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.ops.object.shade_smooth()
    return o


def cubo(nombre, sx, sy, sz, loc, bisel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.active_object; o.name = nombre
    o.scale = (sx * MM, sy * MM, sz * MM); o.location = tuple(v * MM for v in loc)
    bpy.ops.object.transform_apply(scale=True)
    if bisel > 0:
        mod = o.modifiers.new('b', 'BEVEL'); mod.width = bisel * MM; mod.segments = 4
        bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.ops.object.shade_smooth()
    return o


def pata_tipo_a(nombre, x, z0, esp=1.5, ancho=6.35, largo=15.9, r_punta=1.3, d_agujero=3.0, agujero_desde_punta=4.0):
    """Pata NEMA 1-15: lámina de esp x ancho x largo, puntas redondeadas y agujero pasante (eje X)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= esp; v.co.y *= ancho; v.co.z *= largo
    # redondeo de las dos esquinas de la punta (aristas paralelas a X en la cara superior)
    punta = [e for e in bm.edges if abs((e.verts[0].co - e.verts[1].co).normalized().x) > 0.99
             and min(v.co.z for v in e.verts) > largo / 2 - 1e-6]
    bmesh.ops.bevel(bm, geom=punta, offset=r_punta, segments=8, affect='EDGES', profile=0.5)
    me = bpy.data.meshes.new(nombre); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(nombre, me); sc.collection.objects.link(o)
    o.scale = (MM, MM, MM); o.location = (x * MM, 0, (z0 + largo / 2) * MM)
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(scale=True)
    bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=d_agujero / 2 * MM, depth=esp * 3 * MM,
                                        location=(x * MM, 0, (z0 + largo - agujero_desde_punta) * MM),
                                        rotation=(0, math.radians(90), 0))
    hueco = bpy.context.active_object
    md = o.modifiers.new('agujero', 'BOOLEAN'); md.operation = 'DIFFERENCE'; md.object = hueco; md.solver = 'EXACT'
    bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier=md.name)
    bpy.data.objects.remove(hueco, do_unlink=True)
    md = o.modifiers.new('b', 'BEVEL'); md.width = 0.25 * MM; md.segments = 3
    md.limit_method = 'ANGLE'; md.angle_limit = math.radians(50)
    bpy.ops.object.modifier_apply(modifier=md.name)
    bpy.ops.object.shade_smooth()
    md = o.modifiers.new('n', 'WEIGHTED_NORMAL'); bpy.ops.object.modifier_apply(modifier=md.name)
    return o


def cargador_20w():
    blanco = material('plastico_blanco', (0.90, 0.90, 0.885), rough=0.32, coat=0.25)
    metal = material('metal_patas', (0.88, 0.88, 0.89), rough=0.46, metal=1.0)  # plateado satinado (foto MWVV3)
    negro = material('puerto_interior', (0.015, 0.015, 0.018), rough=0.6)
    W, D, H = 42.5, 27.4, 42.3
    cuerpo = rect_redondeado('cuerpo', W, D, H, r=7.2, bisel=1.6)
    asignar(cuerpo, blanco)
    # tapa superior: panel apenas elevado con su propio contorno redondeado (se ve en la foto MWVV3)
    tapa = rect_redondeado('tapa', W - 3.6, D - 3.6, 0.35, r=5.4, z0=H - 0.15, bisel=0.12, segs=16)
    asignar(tapa, blanco)
    # patas tipo A (cara superior); de frente se ven de canto (foto MWVV3_AV1) y de costado muestran
    # la cara ancha con el agujero de 3 mm a 4 mm de la punta y las puntas redondeadas (foto MWVV3)
    for x in (-6.35, 6.35):
        p = pata_tipo_a(f'pata_{x:+.0f}', x, H - 0.5)
        asignar(p, metal)
    # puerto USB-C en la cara inferior: carcasa metálica + interior oscuro + lengüeta
    shell = rect_redondeado('puerto_carcasa', 8.4, 2.6, 0.6, r=1.25, z0=-0.45, segs=10)
    asignar(shell, metal)
    hueco = rect_redondeado('puerto_hueco', 7.9, 2.1, 0.6, r=1.0, z0=-0.55, segs=10)
    asignar(hueco, negro)
    leng = cubo('puerto_lengueta', 6.6, 0.7, 0.3, (0, 0, -0.6))
    asignar(leng, material('lengueta', (0.12, 0.12, 0.13), rough=0.5))


def cargador_magsafe():
    blanco = material('frente_blanco', (0.93, 0.93, 0.925), rough=0.45, coat=0.15)
    alu = material('aluminio', (0.91, 0.91, 0.92), rough=0.7, metal=1.0)  # aro satinado claro (foto MGD74)
    alu_mate = material('aluminio_dorso', (0.74, 0.74, 0.76), rough=0.9, metal=0.0)  # arenado: gris plano y mate (foto MGD74_AV1)
    alu_mate.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value = 0.15
    cable_m = material('cable', (0.94, 0.94, 0.935), rough=0.65)
    negro = material('puerto_interior', (0.02, 0.02, 0.022), rough=0.6)
    R, T = 55.9 / 2, 5.6
    zc = 0.0  # centro del disco en el origen; el cable baja por -Z; el frente mira a -Y
    # cuerpo del disco (cilindro sobre el eje Y)
    bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=R * MM, depth=T * MM, location=(0, 0, zc * MM),
                                        rotation=(math.radians(90), 0, 0))
    aro = bpy.context.active_object; aro.name = 'aro'
    mod = aro.modifiers.new('b', 'BEVEL'); mod.width = 1.6 * MM; mod.segments = 8
    bpy.ops.object.modifier_apply(modifier=mod.name); bpy.ops.object.shade_smooth()
    asignar(aro, alu)
    # surco oscuro entre el aro y el frente (perfil de la foto MGD74: aro de 0,12 R y surco de 0,01 R)
    bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=(R - 3.45) * MM, depth=0.5 * MM,
                                        location=(0, -(T / 2 - 0.2) * MM, zc * MM), rotation=(math.radians(90), 0, 0))
    surco = bpy.context.active_object; surco.name = 'surco'; bpy.ops.object.shade_smooth()
    asignar(surco, material('surco', (0.16, 0.16, 0.17), rough=0.5))
    # frente blanco (disco apenas sobresaliente en -Y)
    bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=(R - 3.8) * MM, depth=0.8 * MM,
                                        location=(0, -(T / 2 - 0.25) * MM, zc * MM), rotation=(math.radians(90), 0, 0))
    fr = bpy.context.active_object; fr.name = 'frente'
    mod = fr.modifiers.new('b', 'BEVEL'); mod.width = 0.35 * MM; mod.segments = 4
    bpy.ops.object.modifier_apply(modifier=mod.name); bpy.ops.object.shade_smooth(); asignar(fr, blanco)
    # dorso de aluminio arenado: cubre todo el disco hasta el borde redondeado del aro
    bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=(R - 1.6) * MM, depth=0.4 * MM,
                                        location=(0, (T / 2 - 0.1) * MM, zc * MM), rotation=(math.radians(90), 0, 0))
    do = bpy.context.active_object; do.name = 'dorso'; asignar(do, alu_mate)  # sombreado plano: suavizado parecía una cúpula
    # alivio de tensión + cable hacia abajo + conector USB-C
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=2.4 * MM, depth=9 * MM, location=(0, 0, (zc - R - 3.5) * MM))
    al = bpy.context.active_object; al.name = 'alivio'; bpy.ops.object.shade_smooth(); asignar(al, cable_m)
    largo = 95.0
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=1.75 * MM, depth=largo * MM,
                                        location=(0, 0, (zc - R - 7 - largo / 2) * MM))
    ca = bpy.context.active_object; ca.name = 'cable'; bpy.ops.object.shade_smooth(); asignar(ca, cable_m)
    zcon = zc - R - 7 - largo
    carc = cubo('conector_carcasa', 11.5, 6.2, 16.0, (0, 0, zcon - 8.0), bisel=2.2); asignar(carc, cable_m)
    plug = rect_redondeado('conector_metal', 8.3, 2.5, 6.6, r=1.2, z0=zcon - 16.0 - 6.4, segs=10); asignar(plug, alu)
    boca = rect_redondeado('conector_boca', 6.9, 1.2, 0.4, r=0.6, z0=zcon - 16.0 - 6.55, segs=8); asignar(boca, negro)


def _catmull_rom(P, n_por_tramo=40):
    P = np.asarray(P, float); P = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]]); out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for t in np.linspace(0, 1, n_por_tramo, endpoint=False):
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(P[-2]); return np.array(out)


def _remuestrear(C, paso):
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
    s = np.arange(0, d[-1], paso); s = np.r_[s, d[-1]]
    return np.stack([np.interp(s, d, C[:, k]) for k in range(3)], 1), s


def tubo_trenzado(nombre, C, r, paso=0.12, lados=36, relieve=0.1, paso_trenza=1.3, hilos=8):
    """Tubo a lo largo de la curva C (mm) con marcos de transporte paralelo y trenzado diagonal en relieve."""
    C, s = _remuestrear(C, paso)
    T = np.gradient(C, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]
    N = np.zeros_like(T); a = np.cross(T[0], [0, 1, 0]); N[0] = a / np.linalg.norm(a)
    for i in range(1, len(T)):
        v = N[i - 1] - T[i] * np.dot(N[i - 1], T[i]); N[i] = v / np.linalg.norm(v)
    B = np.cross(T, N)
    ang = np.linspace(0, 2 * np.pi, lados, endpoint=False)
    # dos familias de hilos a ±45°: relieve tipo canasta (máximo donde un hilo pasa por encima)
    fa = 2 * np.pi * (s[:, None] / paso_trenza + ang[None, :] * hilos / (2 * np.pi))
    fb = 2 * np.pi * (s[:, None] / paso_trenza - ang[None, :] * hilos / (2 * np.pi))
    h = np.maximum(np.abs(np.sin(fa / 2)), np.abs(np.sin(fb / 2))) ** 0.6
    rr = r - relieve + relieve * h
    V = (C[:, None, :] + rr[..., None] * (np.cos(ang)[None, :, None] * N[:, None, :] + np.sin(ang)[None, :, None] * B[:, None, :]))
    V = V.reshape(-1, 3) * MM
    n = len(C); idx = np.arange(n * lados).reshape(n, lados)
    caras = np.stack([idx[:-1], np.roll(idx[:-1], -1, 1), np.roll(idx[1:], -1, 1), idx[1:]], -1).reshape(-1, 4)
    me = bpy.data.meshes.new(nombre); me.from_pydata(V.tolist(), [], caras.tolist()); me.update()
    me.shade_smooth()
    o = bpy.data.objects.new(nombre, me); sc.collection.objects.link(o)
    return o, C, T


def conector_usbc(nombre, P, d, mats, giro=0.0):
    """Manguito + carcasa + ficha USB-C, armado sobre -Z y llevado al extremo P con dirección d."""
    blanco, metal, negro, mate = mats
    partes = []
    bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=2.3 * MM, radius2=1.85 * MM, depth=8 * MM, location=(0, 0, -4 * MM))
    m = bpy.context.active_object; m.rotation_euler = (math.pi, 0, 0); bpy.ops.object.transform_apply(rotation=True)
    bpy.ops.object.shade_smooth(); asignar(m, mate); partes.append(m)
    c = rect_redondeado(nombre + '_carcasa', 10.6, 5.6, 18.0, r=2.8, z0=-8.0 - 18.0 + 0.3, bisel=1.4, segs=12)
    asignar(c, blanco); partes.append(c)
    zf = -8.0 - 18.0 + 0.3
    f = rect_redondeado(nombre + '_ficha', 8.25, 2.4, 6.65, r=1.15, z0=zf - 6.65 + 0.2, bisel=0.15, segs=10)
    asignar(f, metal); partes.append(f)
    b = rect_redondeado(nombre + '_boca', 7.5, 1.6, 0.4, r=0.75, z0=zf - 6.65 + 0.05, segs=8); asignar(b, negro); partes.append(b)
    l = cubo(nombre + '_lengueta', 5.6, 0.6, 3.0, (0, 0, zf - 6.65 + 1.6)); asignar(l, metal); partes.append(l)
    rot = Vector((0, 0, -1)).rotation_difference(Vector(d)).to_matrix().to_4x4()
    M = Matrix.Translation(Vector(P) * MM) @ rot @ Matrix.Rotation(giro, 4, 'Z')
    for o in partes:
        o.name = nombre + '_' + o.name; o.matrix_world = M @ o.matrix_world


def cable_usbc():
    blanco = material('trenzado_blanco', (0.90, 0.90, 0.89), rough=0.72)
    plast = material('plastico_blanco', (0.91, 0.91, 0.90), rough=0.35, coat=0.2)
    metal = material('metal_ficha', (0.88, 0.88, 0.89), rough=0.3, metal=1.0)
    negro = material('ficha_interior', (0.02, 0.02, 0.022), rough=0.6)
    manguito = material('manguito', (0.86, 0.86, 0.85), rough=0.6)
    R, VUELTAS = 32.0, 3.0
    # espiral en el plano XZ (de frente a -Y): cada vuelta se corre 4,2 mm en Y y su radio ondula un poco
    th = np.linspace(-np.pi / 2, -np.pi / 2 + 2 * np.pi * VUELTAS - math.radians(25), 900)
    k = (th - th[0]) / (2 * np.pi)
    rad = R + 2.2 * np.sin(k * 2 * np.pi * 0.9 + 0.7) + 1.2 * np.sin(k * 2 * np.pi * 2.3)
    cx, cz = 3.2 * np.sin(k * 2 * np.pi * 0.8), 2.6 * np.cos(k * 2 * np.pi * 0.6) - 2.6  # vueltas no concéntricas
    esp = np.stack([cx + rad * np.cos(th), -6.3 + 4.2 * k + 0.6 * np.sin(th * 1.5), cz + rad * np.sin(th)], 1)
    ini = _catmull_rom([(-9, -6.3, -112), (-9, -6.3, -78), (-8.5, -6.3, -55), (-5.5, -6.3, -38)], 30)
    fin_esp = esp[-1]
    fin = _catmull_rom([tuple(fin_esp), (8.0, 6.6, -38), (10.5, 6.6, -60), (11, 6.6, -88), (11, 6.6, -128)], 30)
    C = np.vstack([ini, esp, fin])
    # suavizado (gaussiano) para que las uniones no tengan quiebres; los extremos quedan fijos
    for _ in range(3):
        K = np.exp(-0.5 * (np.arange(-60, 61) / 20.0) ** 2); K /= K.sum()
        Cp = np.pad(C, ((60, 60), (0, 0)), mode='edge')
        Cs = np.stack([np.convolve(Cp[:, j], K, 'valid') for j in range(3)], 1)
        w = np.minimum(1, np.minimum(np.arange(len(C)), np.arange(len(C))[::-1]) / 120.0)[:, None]
        C = C * (1 - w) + Cs * w
    tubo, Cr, T = tubo_trenzado('cable_trenzado', C, r=1.8)
    asignar(tubo, blanco)
    conector_usbc('conector_a', Cr[0], -T[0], (plast, metal, negro, manguito))
    conector_usbc('conector_b', Cr[-1], T[-1], (plast, metal, negro, manguito))


{'cargador_20w': cargador_20w, 'cargador_magsafe': cargador_magsafe, 'cable_usbc': cable_usbc}[modelo]()
bpy.ops.wm.usd_export(filepath=salida, export_materials=True, selected_objects_only=False)
print('OK', salida, len([o for o in sc.objects if o.type == 'MESH']), 'mallas')
