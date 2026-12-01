"""
Escena del glass (vidrio templado) que se coloca sobre la pantalla del iPhone. No se ejecuta sola: la carga
anim_media_vuelta.py con ESCENA=escena_glass.py y usa sus variables globales (sc, piv, V, mid, ax, front,
front_v, c, z0, ext, right, keep...).

    ESCENA=RECURSOS/_scripts/escena_glass.py GIRO=0 FILL=0.66 EXPO=0.3 KEEP=wUOhcMgiBmCgGaw \\
    GANANCIA_PANTALLA="0.696 0.57 0.611" \\
    blenv/bin/python RECURSOS/_scripts/anim_media_vuelta.py -- iphone-18-pro-e-sim.usdz cuadros/ 1080 1920 72 8

  0–32   el glass llega flotando delante del equipo, inclinado, y se alinea con la pantalla
  32–40  se apoya (queda a 0,03 mm de la pantalla)
  44–62  una franja de luz cruza el vidrio en diagonal (brillo propio del material, sin ruido)
  64–72  quieto (congelar el último cuadro para alargar)
El equipo gira apenas de 14° a 8° durante toda la toma (vista 3/4); el glass llega desde la cámara para no
salirse de la silueta del equipo (el vidrio sobre fondo transparente se vería granulado).

Glass: 0,4 mm de espesor, 0,7 mm más chico que el frente por lado, canto 2.5D redondeado y borde negro
serigrafiado de 1,9 mm. GANANCIA_PANTALLA calibra el color de la pantalla del modelo AR contra el frontal
oficial (ganancias lineales; las del 18 Pro Max salen de funda_post.py) sin teñir los reflejos del vidrio.
"""
import bmesh

MM = 0.001
NFG = int(os.environ.get('NF_GLASS', '72'))
sc.frame_start, sc.frame_end = 0, NFG
sc.frame_set(0)

# ---- pantalla: ganancia de color en la emisión (sólo la pantalla, no los reflejos) ----
gan = [float(x) for x in os.environ.get('GANANCIA_PANTALLA', '1 1 1').split()]
for mat in bpy.data.materials:
    if not mat.use_nodes: continue
    bsdf = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if not bsdf or not bsdf.inputs['Emission Color'].is_linked: continue
    ntm = mat.node_tree; lk = bsdf.inputs['Emission Color'].links[0]; origen = lk.from_socket
    mul = ntm.nodes.new('ShaderNodeVectorMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = gan
    ntm.links.remove(lk); ntm.links.new(origen, mul.inputs[0]); ntm.links.new(mul.outputs[0], bsdf.inputs['Emission Color'])
    print('pantalla calibrada:', mat.name, gan, flush=True)

# ---- medidas del frente del equipo (en metros, coordenadas de mundo con el equipo sin girar) ----
lat = 1 - ax
x_min, x_max = np.percentile(mid[:, lat], 0.2), np.percentile(mid[:, lat], 99.8)
Wp, Hp = x_max - x_min, ext[2]; xc, zc = (x_min + x_max) / 2, z0 + ext[2] / 2
plano = np.percentile(V @ front, 99.95)               # superficie de la pantalla a lo largo de "front"
R_TEL = 0.155 * Wp                                     # radio de esquina del equipo (iPhone recientes)
e_lat = mathutils.Vector([1.0 if i == lat else 0.0 for i in range(3)]); e_z = mathutils.Vector((0, 0, 1))
P0 = mathutils.Vector([0.0, 0.0, 0.0]); P0[lat] = xc; P0[ax] = plano * front[ax]; P0[2] = zc
print('glass: frente del equipo', round(Wp / MM, 1), 'x', round(Hp / MM, 1), 'mm', flush=True)


def contorno(cx, cz, r, n=18):
    pts = []
    for (sx, sz, a0) in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((sx * cx + r * math.cos(a), sz * cz + r * math.sin(a)))
    return pts


def a_mundo(u, w, d): return P0 + e_lat * u + e_z * w + front_v * d


GAP, ESP, MARGEN, BORDE = 0.03 * MM, 0.4 * MM, 0.7 * MM, 1.9 * MM
Wg, Hg, rg = Wp - 2 * MARGEN, Hp - 2 * MARGEN, R_TEL - MARGEN
cx, cz = Wg / 2 - rg, Hg / 2 - rg

# vidrio: cara frontal + extrusión hacia el equipo
bm_ = bmesh.new()
vs = [bm_.verts.new(a_mundo(u, w, GAP + ESP)) for u, w in contorno(cx, cz, rg)]
cara = bm_.faces.new(vs)
ext_ = bmesh.ops.extrude_face_region(bm_, geom=[cara])
mov = [e for e in ext_['geom'] if isinstance(e, bmesh.types.BMVert)]
bmesh.ops.translate(bm_, verts=mov, vec=-front_v * ESP)
bmesh.ops.recalc_face_normals(bm_, faces=bm_.faces)
me = bpy.data.meshes.new('glass'); bm_.to_mesh(me); bm_.free()
vidrio = bpy.data.objects.new('glass', me); sc.collection.objects.link(vidrio)
bv = vidrio.modifiers.new('canto_2_5D', 'BEVEL'); bv.width = 0.22 * MM; bv.segments = 4
bv.limit_method = 'ANGLE'; bv.angle_limit = math.radians(40)

# borde negro serigrafiado (anillo dentro del vidrio, sobre la cara trasera)
o_ = contorno(cx, cz, rg - 0.1 * MM); i_ = contorno(cx, cz, rg - 0.1 * MM - BORDE)
bm_ = bmesh.new(); dd = GAP + 0.015 * MM
vo = [bm_.verts.new(a_mundo(u, w, dd)) for u, w in o_]; vi = [bm_.verts.new(a_mundo(u, w, dd)) for u, w in i_]
for k_ in range(len(vo)):
    j_ = (k_ + 1) % len(vo); bm_.faces.new((vo[k_], vo[j_], vi[j_], vi[k_]))
me = bpy.data.meshes.new('glass_borde'); bm_.to_mesh(me); bm_.free()
borde = bpy.data.objects.new('glass_borde', me); sc.collection.objects.link(borde)

# material del vidrio, controlado para video (sin ruido): transparente + brillo propio en tres capas:
#   velo muy leve (se nota que hay vidrio), canto 2.5D que brilla, y la franja de luz que cruza en diagonal.
# Un vidrio con reflejo físico espeja las luces del estudio y vela toda la pantalla con 8 muestras.
mg = bpy.data.materials.new('vidrio_templado'); mg.use_nodes = True; ntg = mg.node_tree
for n_ in list(ntg.nodes):
    if n_.type != 'OUTPUT_MATERIAL': ntg.nodes.remove(n_)
out = ntg.nodes['Material Output']
N = ntg.nodes.new; L = ntg.links.new
tr = N('ShaderNodeBsdfTransparent'); tr.inputs['Color'].default_value = (0.975, 0.99, 0.985, 1)
em = N('ShaderNodeEmission'); em.inputs['Color'].default_value = (1.0, 1.0, 1.0, 1)
suma = N('ShaderNodeAddShader'); L(tr.outputs[0], suma.inputs[0]); L(em.outputs[0], suma.inputs[1]); L(suma.outputs[0], out.inputs['Surface'])


def mat(op, a=None, b=None, va=None, vb=None):
    n_ = N('ShaderNodeMath'); n_.operation = op
    if a is not None: L(a, n_.inputs[0])
    elif va is not None: n_.inputs[0].default_value = va
    if b is not None: L(b, n_.inputs[1])
    elif vb is not None: n_.inputs[1].default_value = vb
    return n_.outputs[0]


tc = N('ShaderNodeTexCoord')
dir_ = (e_lat * math.cos(math.radians(62)) + e_z * math.sin(math.radians(62))).normalized()
dot = N('ShaderNodeVectorMath'); dot.operation = 'DOT_PRODUCT'; L(tc.outputs['Object'], dot.inputs[0]); dot.inputs[1].default_value = dir_
centro = N('ShaderNodeValue'); centro_v = centro.outputs[0]
p0 = float(np.dot(np.array(P0), np.array(dir_)))  # el centro del glass en esa dirección
d_ = mat('ABSOLUTE', mat('SUBTRACT', dot.outputs['Value'], centro_v))
franja = mat('POWER', mat('MAXIMUM', mat('SUBTRACT', None, mat('DIVIDE', d_, None, vb=0.024), va=1.0), None, vb=0.0), None, vb=2.0)
intensidad = N('ShaderNodeValue')
lw = N('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.5
canto = mat('MULTIPLY', mat('POWER', lw.outputs['Facing'], None, vb=5.0), None, vb=0.38)   # sólo donde la superficie se pone de canto
total = mat('ADD', mat('ADD', mat('MULTIPLY', franja, intensidad.outputs[0]), canto), None, vb=0.006)
L(total, em.inputs['Strength'])
# animación de la franja: cruza de abajo-izquierda a arriba-derecha entre los cuadros 44 y 62
for f_, c_, i_ in ((0, -0.13, 0.0), (43, -0.13, 0.0), (44, -0.11, 0.32), (62, 0.11, 0.32), (63, 0.13, 0.0)):
    centro.outputs[0].default_value = p0 + c_; centro.outputs[0].keyframe_insert('default_value', frame=f_)
    intensidad.outputs[0].default_value = i_; intensidad.outputs[0].keyframe_insert('default_value', frame=f_)
vidrio.data.materials.append(mg)
mb = bpy.data.materials.new('tinta_negra'); mb.use_nodes = True; bb_ = mb.node_tree.nodes['Principled BSDF']
bb_.inputs['Base Color'].default_value = (0.006, 0.006, 0.007, 1); bb_.inputs['Roughness'].default_value = 0.35
borde.data.materials.append(mb)

# grupo del glass colgado del pivote del equipo (conserva la posición de mundo)
gp = bpy.data.objects.new('glass_pivote', None); sc.collection.objects.link(gp); gp.location = P0
bpy.context.view_layer.update()
for o_ in (vidrio, borde):
    mw = o_.matrix_world.copy(); o_.parent = gp; o_.matrix_world = mw
mw = gp.matrix_world.copy(); gp.parent = piv; gp.matrix_world = mw
bpy.context.view_layer.update()
L0 = gp.location.copy(); gp.rotation_mode = 'QUATERNION'
eje_incl = front_v.cross(e_z).normalized()  # ángulo negativo: la parte de arriba se inclina hacia la cámara


YAW0, YAW1 = 14, 8  # giro del equipo al principio y al final (vista 3/4 que se abre hacia el frente)
# el glass llega desde la cámara (no desde el costado): dirección cámara→equipo expresada en el espacio del pivote
hacia_cam = mathutils.Quaternion((0, 0, 1), math.radians(-YAW0)) @ (cam.location - c).normalized()


def pose_glass(f, d_mm, h_mm, incl_deg, giro_deg):
    gp.location = L0 + hacia_cam * (d_mm * MM) + e_z * (h_mm * MM); gp.keyframe_insert('location', frame=f)
    gp.rotation_quaternion = mathutils.Quaternion(eje_incl, math.radians(incl_deg)) @ mathutils.Quaternion(front_v, math.radians(giro_deg))
    gp.keyframe_insert('rotation_quaternion', frame=f)


pose_glass(0, 42, 6, -12, 4)
pose_glass(32, 1.6, 0, 0, 0)
pose_glass(40, 0, 0, 0, 0)
pose_glass(NFG, 0, 0, 0, 0)

# el equipo gira apenas (3/4 que se va abriendo hacia el frente)
piv.animation_data_clear()
for f_, a_ in ((0, YAW0), (NFG, YAW1)):
    piv.rotation_euler = (0, 0, math.radians(a_)); piv.keyframe_insert('rotation_euler', frame=f_)


def suavizar(obj):
    act = obj.animation_data.action
    curvas = act.fcurves if hasattr(act, 'fcurves') else [c_ for l_ in act.layers for s_ in l_.strips for b_ in s_.channelbags for c_ in b_.fcurves]
    for fc in curvas:
        for kp in fc.keyframe_points:
            kp.interpolation = 'BEZIER'; kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'


suavizar(gp); suavizar(piv)

sc.cycles.transparent_max_bounces = 16
