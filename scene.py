"""Blender 4.2 headless scene: landscape + simple house + 2 characters, vertical 1080x1920, 30 fps.
Run:  blender -b -P scene.py -- [--preview] [--start N --end M] [--still N] [--out DIR]
Shots, timings and walker path live in shots.json.
"""
import bpy, bmesh, math, os, sys, glob, random, json

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, "shots.json")))
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def arg(name, default=None):
    return args[args.index(name) + 1] if name in args else default


PREVIEW = "--preview" in args
W, H = (540, 960) if PREVIEW else (1080, 1920)
SAMPLES = 16 if PREVIEW else 64
FPS = CFG["fps"]
OUT = arg("--out", os.path.join(HERE, "frames"))
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
random.seed(7)


# ---------- helpers ----------
def mat(name, rgb, rough=0.6, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m


def grass_mat(scale=400):
    m = bpy.data.materials.new("Grass")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = 8
    r = nt.nodes.new("ShaderNodeValToRGB")
    r.color_ramp.elements[0].color = (0.04, 0.16, 0.03, 1)
    r.color_ramp.elements[1].color = (0.13, 0.32, 0.06, 1)
    nt.links.new(n.outputs["Fac"], r.inputs["Fac"])
    nt.links.new(r.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.9
    return m


def box(name, loc, dim, m, parent=None, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = dim
    o.data.materials.append(m)
    if parent:
        o.parent = parent
    return o


def mesh_obj(name, verts, faces, m, parent=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    o.data.materials.append(m)
    if parent:
        o.parent = parent
    return o


def empty(name):
    e = bpy.data.objects.new(name, None)
    scene.collection.objects.link(e)
    return e


def linearize(datablock):
    ad = datablock.animation_data
    if ad and ad.action:
        for fc in ad.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'


# ---------- world / sky / light ----------
world = bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
nt = world.node_tree
nt.nodes.clear()
sky = nt.nodes.new("ShaderNodeTexSky")
sky.sky_type = 'NISHITA'
sky.sun_disc = False
sky.sun_elevation = math.radians(45)
bg = nt.nodes.new("ShaderNodeBackground")
out = nt.nodes.new("ShaderNodeOutputWorld")
nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

sun_data = bpy.data.lights.new("Sun", 'SUN')
sun_data.energy = 4.0
sun_data.angle = math.radians(1.5)
sun = bpy.data.objects.new("Sun", sun_data)
scene.collection.objects.link(sun)
sun.rotation_euler = (math.radians(55), 0, math.radians(-30))  # light comes from front-left

# ---------- landscape ----------
bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, 0))
ground = bpy.context.active_object
ground.name = "Ground"
ground.data.materials.append(grass_mat())

for i, (hx, hy) in enumerate([(-90, 120), (40, 150), (130, 90), (-140, 30), (150, -60)]):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=(hx, hy, -6), segments=48, ring_count=24)
    h = bpy.context.active_object
    h.scale = (random.uniform(45, 70), random.uniform(35, 50), 16)
    h.data.materials.append(grass_mat(200))
    bpy.ops.object.shade_smooth()

leaf = mat("Pine", (0.03, 0.14, 0.05), 0.8)
bark = mat("Bark", (0.2, 0.12, 0.06), 0.9)
for i in range(45):
    ang = random.uniform(0, math.tau)
    rad = random.uniform(24, 75)
    x, y = math.cos(ang) * rad, math.sin(ang) * rad
    s = random.uniform(0.9, 1.7)
    bpy.ops.mesh.primitive_cone_add(radius1=1.6 * s, depth=6 * s, location=(x, y, 3 * s + 1))
    bpy.context.active_object.data.materials.append(leaf)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.25 * s, depth=1.5 * s, location=(x, y, 0.75 * s))
    bpy.context.active_object.data.materials.append(bark)

# ---------- house (parented to an empty so the whole house can rotate) ----------
house = empty("House")
wall = mat("Wall", (0.10, 0.52, 0.36), 0.7)
trim = mat("Trim", (0.92, 0.92, 0.90), 0.5)
roof_m = mat("Roof", (0.05, 0.05, 0.06), 0.9)
found = mat("Foundation", (0.45, 0.45, 0.45), 0.9)
wood = mat("Deck", (0.25, 0.15, 0.08), 0.8)
glass = mat("Glass", (0.10, 0.20, 0.30), 0.05, 0.3)

box("Foundation", (0, 0, 0.2), (6.2, 8.2, 0.4), found, house)
box("Body", (0, 0, 1.7), (6.0, 8.0, 3.0), wall, house)  # z 0.2 .. 3.2
mesh_obj("GableWall", [(-3, -4, 3.2), (3, -4, 3.2), (0, -4, 5.0), (-3, 4, 3.2), (3, 4, 3.2), (0, 4, 5.0)],
         [(0, 1, 2), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (0, 3, 5, 2)], wall, house)
ang = math.atan2(1.9, 3.6)
slab_w = math.hypot(3.6, 1.9)
box("RoofR", (1.8, 0, 4.17), (slab_w, 8.9, 0.15), roof_m, house, rot=(0, ang, 0))
box("RoofL", (-1.8, 0, 4.17), (slab_w, 8.9, 0.15), roof_m, house, rot=(0, -ang, 0))
# porch
box("PorchDeck", (1.2, -4.9, 0.15), (3.2, 1.6, 0.3), wood, house)
box("PorchPostL", (-0.3, -5.6, 1.4), (0.14, 0.14, 2.3), trim, house)
box("PorchPostR", (2.7, -5.6, 1.4), (0.14, 0.14, 2.3), trim, house)
box("PorchRoof", (1.2, -4.9, 2.6), (3.6, 1.9, 0.12), roof_m, house)
box("Door", (1.2, -4.03, 1.45), (1.0, 0.08, 2.1), trim, house)
# windows
for i, (x, y, side) in enumerate([(-1.8, -4.03, 'F'), (3.03, -1.5, 'S'), (3.03, 1.5, 'S'), (-3.03, -1.5, 'S'), (-3.03, 1.5, 'S')]):
    fd = (1.3, 0.08, 1.3) if side == 'F' else (0.08, 1.3, 1.3)
    gd = (1.05, 0.1, 1.05) if side == 'F' else (0.1, 1.05, 1.05)
    box(f"WinFrame{i}", (x, y, 2.0), fd, trim, house)
    box(f"WinGlass{i}", (x, y, 2.0), gd, glass, house)

# rotate the whole house one full turn (eased); timing from shots.json "house_spin"
spin0, spin1 = CFG["house_spin"]
house.rotation_euler = (0, 0, 0)
house.keyframe_insert("rotation_euler", frame=int(round(spin0 * FPS)) + 1)
house.rotation_euler = (0, 0, math.tau)
house.keyframe_insert("rotation_euler", frame=int(round(spin1 * FPS)))
house.rotation_euler = (0, 0, 0)


# ---------- characters ----------
CHAR_PATTERNS = [os.path.join(HERE, "characters", "{n}." + ext) for ext in ("glb", "gltf", "fbx")]


def import_person(name, path):
    before = set(bpy.data.objects)
    if path.lower().endswith(".fbx"):
        bpy.ops.import_scene.fbx(filepath=path)
    else:
        bpy.ops.import_scene.gltf(filepath=path)
    root = empty(name)
    for o in [o for o in bpy.data.objects if o not in before]:
        if o.parent is None:
            o.parent = root
    return root


def placeholder_person(name, color):
    root = empty(name)
    skin = mat(name + "_skin", (0.8, 0.6, 0.5), 0.5)
    cloth = mat(name + "_cloth", color, 0.8)
    pants = mat(name + "_pants", (0.35, 0.30, 0.25), 0.8)
    box(name + "_legL", (-0.1, 0, 0.45), (0.16, 0.18, 0.9), pants, root)
    box(name + "_legR", (0.1, 0, 0.45), (0.16, 0.18, 0.9), pants, root)
    box(name + "_torso", (0, 0, 1.2), (0.42, 0.24, 0.62), cloth, root)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.12, location=(0, 0, 1.68))
    head = bpy.context.active_object
    head.data.materials.append(skin)
    head.parent = root
    return root


def make_person(name, color):
    for pat in CHAR_PATTERNS:
        hits = glob.glob(pat.format(n=name))
        if hits:
            print("Using character file:", hits[0])
            return import_person(name, hits[0])
    print("No file for", name, "-> placeholder figure (add characters/" + name + ".glb or .fbx to the repo)")
    return placeholder_person(name, color)


man = make_person("man", (0.45, 0.1, 0.25))
woman = make_person("woman", (0.85, 0.6, 0.6))

man.location = (-4, -9, 0)
man.rotation_euler = (0, 0, 0)  # glTF characters face -Y (toward the camera in shot C)

walk = CFG["walker"]
woman.rotation_euler = (0, 0, math.pi)  # faces the house (+Y)
woman.location = walk["from"]
woman.keyframe_insert("location", frame=int(round(walk["t0"] * FPS)) + 1)
woman.location = walk["to"]
woman.keyframe_insert("location", frame=int(round(walk["t1"] * FPS)))
linearize(woman)

# ---------- camera: hard cuts between shots ----------
cam_data = bpy.data.cameras.new("Cam")
cam_data.sensor_fit = 'HORIZONTAL'
cam = bpy.data.objects.new("Cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
tgt = empty("Target")
tc = cam.constraints.new('TRACK_TO')
tc.target = tgt
tc.track_axis = 'TRACK_NEGATIVE_Z'
tc.up_axis = 'UP_Y'

SHOTS = CFG["shots"]  # edit shots.json
for s in SHOTS:
    f0, f1 = int(round(s["t0"] * FPS)) + 1, int(round(s["t1"] * FPS))
    for f, c, t in ((f0, s["cam0"], s["tgt0"]), (f1, s["cam1"], s["tgt1"])):
        cam.location = c
        cam.keyframe_insert("location", frame=f)
        tgt.location = t
        tgt.keyframe_insert("location", frame=f)
        cam_data.lens = s["lens"]
        cam_data.keyframe_insert("lens", frame=f)
linearize(cam)
linearize(tgt)
linearize(cam_data)
TOTAL = int(round(SHOTS[-1]["t1"] * FPS))

# ---------- render settings ----------
r = scene.render
r.engine = 'CYCLES'
r.resolution_x, r.resolution_y, r.resolution_percentage = W, H, 100
r.fps = FPS
r.image_settings.file_format = 'PNG'
r.use_motion_blur = not PREVIEW
scene.frame_start, scene.frame_end = int(arg("--start", 1)), int(arg("--end", TOTAL))
scene.cycles.samples = SAMPLES
scene.cycles.use_adaptive_sampling = True
scene.cycles.use_denoising = True

scene.cycles.device = 'CPU'  # GitHub's free runners have no GPU
scene.render.threads_mode = 'AUTO'
print("Rendering frames", scene.frame_start, "to", scene.frame_end, "at", W, "x", H, "samples", SAMPLES)

if "--still" in args:
    n = int(args[args.index("--still") + 1])
    scene.frame_set(n)
    r.filepath = os.path.join(OUT, "still.png")
    bpy.ops.render.render(write_still=True)
else:
    r.filepath = os.path.join(OUT, "f_")
    bpy.ops.render.render(animation=True)
