import bpy, bmesh, math, os
from mathutils import Vector

OUT_DIR = r"C:\Blender\Task1"
os.makedirs(OUT_DIR, exist_ok=True)
BLEND = os.path.join(OUT_DIR, "basic_prop_modeling.blend")
STILL = os.path.join(OUT_DIR, "render.png")
VIDEO = os.path.join(OUT_DIR, "turntable.mp4")
RENDER_VIDEO = True   # set False to skip the turntable video

# ---------- fresh empty scene ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
world = bpy.data.worlds.new("World")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.70, 0.85, 1)
scene.world = world

# ---------- helpers ----------
def make_mat(name, color, metallic=0.0, rough=0.8):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = color
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    m.diffuse_color = color
    return m

def obj_from_bm(name, bm, material, loc=(0, 0, 0), rot=(0, 0, 0)):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    ob.rotation_euler = rot
    ob.data.materials.append(material)
    scene.collection.objects.link(ob)
    return ob

def box(name, size, loc, material, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    return obj_from_bm(name, bm, material, loc, rot)

def cylinder(name, r1, r2, depth, segments, loc, material, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segments,
                          radius1=r1, radius2=r2, depth=depth)
    return obj_from_bm(name, bm, material, loc, rot)

# ---------- materials ----------
wood   = make_mat("Wood",   (0.45, 0.26, 0.11, 1), 0.0, 0.9)
metal  = make_mat("Metal",  (0.25, 0.26, 0.30, 1), 0.9, 0.4)
crate  = make_mat("Crate",  (0.70, 0.50, 0.25, 1), 0.0, 0.9)
ground = make_mat("Ground", (0.35, 0.55, 0.30, 1), 0.0, 1.0)

props = []

# ---------- barrel (low-poly cylinder with a bulge) ----------
def barrel_radius(z):
    return 0.5 * (1 + 0.15 * (1 - (z / 0.6) ** 2))

bm = bmesh.new()
bmesh.ops.create_cone(bm, cap_ends=True, segments=12,
                      radius1=0.5, radius2=0.5, depth=1.2)
vert_edges = [e for e in bm.edges
              if abs(e.verts[0].co.z - e.verts[1].co.z) > 0.01]
bmesh.ops.subdivide_edges(bm, edges=vert_edges, cuts=3, use_grid_fill=True)
for v in bm.verts:
    s = barrel_radius(v.co.z) / 0.5
    v.co.x *= s
    v.co.y *= s
props.append(obj_from_bm("Barrel", bm, wood, (0, 0, 0.6)))

for z in (-0.3, 0.3):
    r = barrel_radius(z) + 0.02
    props.append(cylinder(f"Hoop_{z}", r, r, 0.1, 12, (0, 0, 0.6 + z), metal))

# ---------- anvil (boxes + cone horn) ----------
ax, ay = 1.7, 0.0
props.append(box("Anvil_Base",  (0.9, 0.55, 0.12), (ax, ay, 0.06), metal))
props.append(box("Anvil_Waist", (0.45, 0.35, 0.30), (ax, ay, 0.27), metal))
props.append(box("Anvil_Top",   (1.1, 0.50, 0.20), (ax, ay, 0.52), metal))
props.append(cylinder("Anvil_Horn", 0.10, 0.03, 0.5, 8,
                      (ax + 0.8, ay, 0.52), metal,
                      rot=(0, math.radians(90), 0)))

# ---------- crates ----------
props.append(box("Crate_1", (0.6, 0.6, 0.6), (-1.5, 0, 0.3), crate))
props.append(box("Crate_2", (0.4, 0.4, 0.4), (-1.4, 0.05, 0.8), crate,
                 rot=(0, 0, math.radians(25))))

# ---------- ground ----------
box("Ground", (9, 9, 0.1), (0, 0, -0.05), ground)

# ---------- turntable pivot ----------
pivot = bpy.data.objects.new("Pivot", None)
scene.collection.objects.link(pivot)
for p in props:
    p.parent = pivot

bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
scene.frame_start, scene.frame_end = 1, 96
pivot.rotation_euler = (0, 0, 0)
pivot.keyframe_insert("rotation_euler", index=2, frame=1)
pivot.rotation_euler = (0, 0, math.radians(360))
pivot.keyframe_insert("rotation_euler", index=2, frame=97)

# ---------- camera + light ----------
target = bpy.data.objects.new("Target", None)
target.location = (0, 0, 0.5)
scene.collection.objects.link(target)

cam_data = bpy.data.cameras.new("Camera")
cam_data.lens = 35
cam = bpy.data.objects.new("Camera", cam_data)
cam.location = (5.5, -5.5, 3.5)
scene.collection.objects.link(cam)
con = cam.constraints.new('TRACK_TO')
con.target = target
con.track_axis = 'TRACK_NEGATIVE_Z'
con.up_axis = 'UP_Y'
scene.camera = cam

sun_data = bpy.data.lights.new("Sun", 'SUN')
sun_data.energy = 3.5
sun = bpy.data.objects.new("Sun", sun_data)
sun.rotation_euler = (math.radians(50), 0, math.radians(30))
scene.collection.objects.link(sun)

# ---------- render settings ----------
for engine in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE'):
    try:
        scene.render.engine = engine
        break
    except TypeError:
        continue
try:
    scene.eevee.taa_render_samples = 32
except Exception:
    pass
scene.view_settings.view_transform = 'Standard'
scene.render.resolution_x = 1280
scene.render.resolution_y = 720

bpy.ops.wm.save_as_mainfile(filepath=BLEND)

# ---------- render still ----------
scene.frame_set(1)
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = STILL
bpy.ops.render.render(write_still=True)

# ---------- render turntable video ----------
if RENDER_VIDEO:
    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = 'VIDEO'
    scene.render.image_settings.file_format = 'FFMPEG'
    scene.render.ffmpeg.format = 'MPEG4'
    scene.render.ffmpeg.codec = 'H264'
    scene.render.ffmpeg.constant_rate_factor = 'MEDIUM'
    scene.render.filepath = VIDEO
    bpy.ops.render.render(animation=True)

bpy.ops.wm.save_as_mainfile(filepath=BLEND)
print("DONE ->", OUT_DIR)