"""
Animación 3D de la hoja de garantía (Blender, fondo transparente):
  0–30   la hoja entra desde abajo girando y se endereza (el papel llega curvado y se aplana)
  32–46  el sello dorado con ✓ cae sobre la hoja como un timbrado (la hoja acusa el golpe)
  48–68  un reflejo de luz cruza la hoja y hace brillar el sello
  68–72  quieta (congelar el último cuadro para alargar)

    blenv/bin/python anim_garantia.py -- garantia_hoja.png garantia_sello.png carpeta_frames/ [ancho alto cuadros muestras]

Las texturas salen de hoja_garantia.py. Variables: EXPO (exposición), FILL (fracción del alto del cuadro
que ocupa la hoja, 0.66), FRAME / RANGO (sólo esos cuadros, para pruebas).
"""
import math, os, sys, time
import bpy, mathutils

args = sys.argv[sys.argv.index('--') + 1:]
hoja_png, sello_png, outdir = args[0], args[1], args[2]
RW = int(args[3]) if len(args) > 3 else 1080
RH = int(args[4]) if len(args) > 4 else 1920
NF = int(args[5]) if len(args) > 5 else 72
SPP = int(args[6]) if len(args) > 6 else 16
os.makedirs(outdir, exist_ok=True)
V = mathutils.Vector

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
W, H = 0.210, 0.297  # A4 en metros


def ease(obj, path):
    ad = obj.animation_data if hasattr(obj, 'animation_data') else None
    act = ad.action if ad else None
    if act is None: return
    curvas = act.fcurves if hasattr(act, 'fcurves') else [c for l in act.layers for s in l.strips for b in s.channelbags for c in b.fcurves]
    for fc in curvas:
        if path is None or fc.data_path.startswith(path):
            for kp in fc.keyframe_points:
                kp.interpolation = 'BEZIER'; kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'


# ---------- hoja: grilla en el plano XZ, frente hacia -Y ----------
bpy.ops.mesh.primitive_grid_add(x_subdivisions=48, y_subdivisions=68, size=1)
hoja = bpy.context.active_object; hoja.name = 'hoja'
hoja.rotation_euler = (math.radians(90), 0, 0); hoja.scale = (W, H, 1)
bpy.ops.object.transform_apply(rotation=True, scale=True)
# la grilla rotada queda con normal +Y o -Y según la orientación: forzar el frente hacia -Y
if hoja.data.polygons[0].normal.y > 0:
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.flip_normals(); bpy.ops.object.mode_set(mode='OBJECT')
# UV: x → u, z → v (la imagen derecha vista desde -Y)
uv = hoja.data.uv_layers.active.data
for poly in hoja.data.polygons:
    for li in poly.loop_indices:
        co = hoja.data.vertices[hoja.data.loops[li].vertex_index].co
        uv[li].uv = (co.x / W + 0.5, co.z / H + 0.5)
# curvatura con shape keys: base casi plana; "curva" = papel arqueado (bordes laterales hacia atrás)
hoja.shape_key_add(name='base')
k_curva = hoja.shape_key_add(name='curva')
k_plano = hoja.shape_key_add(name='plano')
for i, v in enumerate(hoja.data.vertices):
    x, z = v.co.x / (W / 2), v.co.z / (H / 2)
    k_curva.data[i].co.y = v.co.y + 0.030 * x * x + 0.008 * (z + 1) ** 2 * 0.25   # arco + punta levantada
    hoja.data.shape_keys.key_blocks['base'].data[i].co.y = v.co.y + 0.0016 * x * x   # leve ondulación final
mod = hoja.modifiers.new('espesor', 'SOLIDIFY'); mod.thickness = 0.00018; mod.offset = 1.0
bpy.ops.object.shade_smooth()

img = bpy.data.images.load(hoja_png)
m = bpy.data.materials.new('papel'); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
tx = nt.nodes.new('ShaderNodeTexImage'); tx.image = img; tx.interpolation = 'Cubic'
nt.links.new(tx.outputs['Color'], b.inputs['Base Color'])
b.inputs['Roughness'].default_value = 0.58
if 'Specular IOR Level' in b.inputs: b.inputs['Specular IOR Level'].default_value = 0.35
nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 900; nz.inputs['Detail'].default_value = 4
bm = nt.nodes.new('ShaderNodeBump'); bm.inputs['Strength'].default_value = 0.035
nt.links.new(nz.outputs['Fac'], bm.inputs['Height']); nt.links.new(bm.outputs['Normal'], b.inputs['Normal'])
hoja.data.materials.append(m)

# ---------- sello: plano con la roseta, pegado a la hoja abajo a la derecha ----------
S = 0.26 * W
bpy.ops.mesh.primitive_plane_add(size=1)
sello = bpy.context.active_object; sello.name = 'sello'
sello.rotation_euler = (math.radians(90), 0, 0); sello.scale = (S, S, 1)
bpy.ops.object.transform_apply(rotation=True, scale=True)
if sello.data.polygons[0].normal.y > 0:
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.flip_normals(); bpy.ops.object.mode_set(mode='OBJECT')
uvs = sello.data.uv_layers.active.data
for poly in sello.data.polygons:
    for li in poly.loop_indices:
        co = sello.data.vertices[sello.data.loops[li].vertex_index].co
        uvs[li].uv = (co.x / S + 0.5, co.z / S + 0.5)
ms = bpy.data.materials.new('sello'); ms.use_nodes = True; nt = ms.node_tree; bs = nt.nodes['Principled BSDF']
ts = nt.nodes.new('ShaderNodeTexImage'); ts.image = bpy.data.images.load(sello_png)
nt.links.new(ts.outputs['Color'], bs.inputs['Base Color'])
bs.inputs['Metallic'].default_value = 0.3; bs.inputs['Roughness'].default_value = 0.3
opac = nt.nodes.new('ShaderNodeMath'); opac.operation = 'MULTIPLY'; opac.inputs[1].default_value = 1.0
nt.links.new(ts.outputs['Alpha'], opac.inputs[0]); nt.links.new(opac.outputs[0], bs.inputs['Alpha'])
sello.data.materials.append(ms)

# pivote de la hoja (centro); el sello cuelga de la hoja
piv = bpy.data.objects.new('pivote', None); sc.collection.objects.link(piv)
hoja.parent = piv; sello.parent = hoja
xs, zs = (0.74 - 0.5) * W, (0.5 - 0.875) * H
y_hoja = 0.0016 * (xs / (W / 2)) ** 2
sello.location = (xs, y_hoja - 0.0013, zs)  # 1,3 mm delante: el espesor del papel no lo tapa

# ---------- cámara ----------
cam_d = bpy.data.cameras.new('cam'); cam_d.lens = 85; cam_d.sensor_fit = 'VERTICAL'; cam_d.sensor_height = 24
cam = bpy.data.objects.new('cam', cam_d); sc.collection.objects.link(cam); sc.camera = cam
vfov = 2 * math.atan(cam_d.sensor_height / (2 * cam_d.lens))
D = (H / float(os.environ.get('FILL', '0.66'))) / (2 * math.tan(vfov / 2))
incl = math.radians(4)
cam.location = V((0, -D * math.cos(incl), D * math.sin(incl)))
cam.rotation_euler = (V((0, 0, 0)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
cam_d.clip_start = 0.01; cam_d.clip_end = 20

# ---------- luz de estudio (misma receta que las otras animaciones, escalada al tamaño de la hoja) ----------
world = bpy.data.worlds.new('w'); sc.world = world; world.use_nodes = True
wn = world.node_tree; bg = wn.nodes['Background']
env = wn.nodes.new('ShaderNodeTexEnvironment')
env.image = bpy.data.images.load(os.path.join(bpy.utils.system_resource('DATAFILES', path='studiolights/world'), 'interior.exr'))
tinte = wn.nodes.new('ShaderNodeMix'); tinte.data_type = 'RGBA'; tinte.blend_type = 'MULTIPLY'
tinte.inputs['Factor'].default_value = 1.0; tinte.inputs[7].default_value = (1.0, 0.975, 0.94, 1)  # el HDRI es frío: papel blanco cálido
wn.links.new(env.outputs['Color'], tinte.inputs[6]); wn.links.new(tinte.outputs[2], bg.inputs['Color'])
bg.inputs['Strength'].default_value = 0.35
k = H / 0.163; front, right = V((0, -1, 0)), V((1, 0, 0))


def area(name, offset, energy, sx, sy):
    d = bpy.data.lights.new(name, 'AREA'); d.energy = energy * k * k; d.shape = 'RECTANGLE'; d.size = sx * k; d.size_y = sy * k
    o = bpy.data.objects.new(name, d); sc.collection.objects.link(o)
    o.location = offset * k; o.rotation_euler = (-o.location).to_track_quat('-Z', 'Y').to_euler()
    return o


area('key', -right * 0.25 + front * 0.35 + V((0, 0, 0.30)), 0.9, 0.35, 0.35)
area('fill', right * 0.30 + front * 0.30 + V((0, 0, 0.05)), 0.4, 0.30, 0.50)
area('top', front * 0.10 + V((0, 0, 0.45)), 0.3, 0.40, 0.20)
area('rim', -front * 0.30 + right * 0.20 + V((0, 0, 0.20)), 0.5, 0.20, 0.40)
# reflejo que cruza: tira de luz alta y angosta que pasa de izquierda a derecha delante de la hoja
d = bpy.data.lights.new('barrido', 'AREA'); d.shape = 'RECTANGLE'; d.size = 0.02 * k; d.size_y = 0.6 * k
barrido = bpy.data.objects.new('barrido', d); sc.collection.objects.link(barrido)
barrido.visible_diffuse = False  # sólo reflejo: no aclara toda la hoja
barrido.rotation_euler = (math.radians(90), 0, 0)

# ---------- animación ----------
sc.frame_start, sc.frame_end = 0, NF
R = math.radians


def clave(obj, f, loc=None, rot=None, esc=None):
    if loc is not None: obj.location = loc; obj.keyframe_insert('location', frame=f)
    if rot is not None: obj.rotation_euler = [R(a) for a in rot]; obj.keyframe_insert('rotation_euler', frame=f)
    if esc is not None: obj.scale = (esc,) * 3; obj.keyframe_insert('scale', frame=f)


# hoja: entra desde abajo girada y se acomoda en 3/4 suave; acusa el sellado; luego deriva apenas
clave(piv, 0, loc=(0.02, 0.06, -0.30), rot=(38, -14, -62))
clave(piv, 30, loc=(0, 0, 0), rot=(5, -1.5, -11))
clave(piv, 38, loc=(0, 0, 0), rot=(5, -1.5, -11))
clave(piv, 41, loc=(0, 0.004, 0), rot=(5.6, -1.5, -10.6))
clave(piv, 47, loc=(0, 0, 0), rot=(5, -1.5, -10.4))
clave(piv, NF, loc=(0, 0, 0), rot=(4.4, -1.2, -7.5))
ease(piv, None)
kb = hoja.data.shape_keys.key_blocks
kb['curva'].value = 1.0; kb['curva'].keyframe_insert('value', frame=0)
kb['curva'].value = 0.0; kb['curva'].keyframe_insert('value', frame=30)
ease(hoja.data.shape_keys, None)
# sello: cae desde la cámara, grande y transparente, y se asienta con un pequeño rebote
s0 = sello.location.copy()
clave(sello, 0, loc=s0 + V((0, -0.09, 0)), esc=2.4)
clave(sello, 32, loc=s0 + V((0, -0.09, 0)), esc=2.4)
clave(sello, 40, loc=s0, esc=0.94)
clave(sello, 45, loc=s0, esc=1.0)
ease(sello, None)
for f_, a_ in ((0, 0.0), (32, 0.0), (36, 1.0)):
    opac.inputs[1].default_value = a_; opac.inputs[1].keyframe_insert('default_value', frame=f_)
# barrido de luz: fuera del cuadro a la izquierda → derecha
for f_, x_, e_ in ((0, -0.55, 0.0), (46, -0.55, 0.0), (48, -0.45, 2.5), (66, 0.45, 2.5), (68, 0.55, 0.0)):
    barrido.location = V((x_ * k * 0.5, -0.35 * k, 0.02 * k)); barrido.keyframe_insert('location', frame=f_)
    d.energy = e_ * k * k; d.keyframe_insert('energy', frame=f_)
barrido.rotation_euler = (V((0, 0, 0)) - V((0, -0.35, 0.02))).to_track_quat('-Z', 'Y').to_euler()

# ---------- render ----------
r = sc.render
r.resolution_x, r.resolution_y, r.resolution_percentage = RW, RH, 100
r.fps = 30; r.film_transparent = True; r.engine = 'CYCLES'
sc.cycles.device = 'CPU'; sc.cycles.samples = SPP; sc.cycles.use_denoising = True; sc.cycles.use_adaptive_sampling = True
sc.cycles.max_bounces = 6
r.use_persistent_data = True
r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGBA'; r.image_settings.color_depth = '8'
sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'
sc.view_settings.exposure = float(os.environ.get('EXPO', '0.6'))

only, rng = os.environ.get('FRAME'), os.environ.get('RANGO')
if only: frames = [int(x) for x in only.split(',')]
elif rng: a_, b_ = map(int, rng.split('-')); frames = range(a_, b_ + 1)
else: frames = range(sc.frame_start, sc.frame_end + 1)
for f in frames:
    sc.frame_set(f)
    if os.environ.get('DEBUG'):
        print('DBG', f, 'sello', [round(v, 4) for v in sello.matrix_world.translation], 'esc', round(sello.scale[0], 3),
              'alfa', round(opac.inputs[1].default_value, 3), 'cam', [round(v, 3) for v in cam.location], flush=True)
    r.filepath = os.path.join(outdir, f'{f:04d}.png')
    t0 = time.time(); bpy.ops.render.render(write_still=True); print('FRAME', f, round(time.time() - t0, 1), 's', flush=True)
print('OK', outdir, len(list(frames)), 'frames', RW, RH)
