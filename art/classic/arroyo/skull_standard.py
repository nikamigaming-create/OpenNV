"""Sculpted animal skull standard. Blank Blender scene to an original Godot prop.
Local Z is elevation in metres. The long axis of the muzzle points along -Y.
The game, not this file, positions and orients the assembly from MAP records.
"""
import bpy
import bmesh
from math import cos, pi, sin, tau
from mathutils import Vector, Matrix, noise
from pathlib import Path
from random import Random

studio = Path(__file__).resolve().parent
target = studio.parents[2] / "runtime/assets/classic/arroyo/skull_standard.glb"
rng = Random(24651)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0


def pigment(name, color, rough):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = rough
    material.diffuse_color = (*color, 1)
    material.use_backface_culling = True
    return material


bone = pigment("Sun cracked bone", (.31, .238, .151), .72)
root = pigment("Fossil brown", (.112, .064, .028), .89)
cavity = pigment("Deep bone", (.026, .013, .008), .94)
enamel = pigment("Worn ivory", (.39, .31, .189), .52)
wood = pigment("Split heartwood", (.082, .041, .021), .9)
splinter = pigment("Ash grain", (.159, .085, .045), .79)
cord = pigment("Dry hemp", (.197, .121, .065), .88)
hide = pigment("Oxhide", (.078, .027, .012), .76)
ochre = pigment("Burnt ochre", (.28, .047, .014), .84)
quill = pigment("Raven flight", (.025, .031, .031), .66)
inlay = pigment("River stone", (.024, .103, .081), .46)
pieces = []
up = Vector((0, 0, 1))


def mesh(name, verts, faces, mat, smooth=True):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.materials.append(mat)
    bm = bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(data)
    bm.free()
    for p in data.polygons:
        p.use_smooth = smooth
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    pieces.append(obj)
    return obj


def loft(name, mat, rings, closed=False, smooth=True):
    count = len(rings[0])
    faces = []
    for i in range(len(rings) if closed else len(rings) - 1):
        for j in range(count):
            a, b = count * i, count * ((i + 1) % len(rings))
            k = (j + 1) % count
            faces.append((a+j, a+k, b+k, b+j))
    if not closed:
        faces += [tuple(reversed(range(count))), tuple(range(count * (len(rings) - 1), count * len(rings)))]
    return mesh(name, [p for row in rings for p in row], faces, mat, smooth)


def strand(mat, points, widths, n=7, name="Lashing", closed=False, smooth=True):
    pts = [Vector(p) for p in points]
    rows = []
    axis = None
    if isinstance(widths, (float, int)):
        widths = [widths]*len(points)
    for i, (pt, width) in enumerate(zip(pts, widths)):
        a = (i - 1) % len(pts) if closed else max(0, i - 1)
        b = (i + 1) % len(pts) if closed else min(i + 1, len(pts)-1)
        direction = (pts[b] - pts[a]).normalized()
        if axis is None:
            axis = direction.orthogonal()
        axis = (axis - direction * direction.dot(axis)).normalized()
        ortho = direction.cross(axis)
        rows.append([pt + width * (cos(tau*j/n)*axis + sin(tau*j/n)*ortho) for j in range(n)])
    return loft(name, mat, rows, closed, smooth)


def oval(mat, center, radii, n=12, steps=8, tilt=0, name="Knot"):
    rot = Matrix.Rotation(tilt, 3, "X")
    x, y, z = radii
    rows = []
    for k in range(steps+1):
        b = .002 + (pi - .004)*k/steps
        rows.append([Vector(center)+rot @ Vector((x*cos(tau*j/n)*sin(b), y*sin(tau*j/n)*sin(b), z*cos(b))) for j in range(n)])
    return loft(name, mat, rows)


def apply(obj, kind, **attributes):
    bpy.context.view_layer.objects.active = obj
    mod = obj.modifiers.new(kind, kind)
    for key, value in attributes.items():
        setattr(mod, key, value)
    bpy.ops.object.modifier_apply(modifier=mod.name)


def cut(obj, tool):
    apply(obj, "BOOLEAN", operation="DIFFERENCE", object=tool, solver="EXACT")
    pieces.remove(tool)
    bpy.data.objects.remove(tool, do_unlink=True)


# Uneven cranium, brows and nasal bridge. The open palate, lower jaw and
# cheekbone are made independently, preserving their gaps in silhouette.
sections = [
    (.204, .019, 1.604, .032), (.184, .101, 1.602, .098),
    (.132, .143, 1.603, .133), (.062, .156, 1.6, .148),
    (-.009, .148, 1.594, .15), (-.067, .142, 1.594, .137),
    (-.133, .136, 1.592, .119), (-.182, .113, 1.598, .086),
    (-.226, .091, 1.594, .069), (-.29, .074, 1.572, .06),
    (-.365, .07, 1.542, .058), (-.423, .068, 1.521, .055),
    (-.449, .051, 1.511, .041), (-.46, .016, 1.502, .029)]
rings = []
for y, w, z, h in sections:
    row=[]
    for j in range(32):
        a = j*tau/32
        ridge = .006*cos(4*a) + rng.uniform(-.0025, .0025)
        row.append(((w+ridge)*cos(a), y + .003*sin(a*3), z+(h+ridge)*sin(a)))
    rings.append(row)
head = loft("Frontal, parietal and nasal bones", bone, rings)
apply(head, "SUBSURF", levels=1, render_levels=1)
for s in [-1, 1]:
    cut(head, oval(cavity,(s*.122,-.102,1.587),(.108,.081,.083),24,16,-.12))
    cut(head, oval(cavity,(s*.058,-.383,1.543),(.054,.078,.034),18,12,.35))
apply(head,"BEVEL",width=.0028,segments=2,angle_limit=.42)
head.data.materials.append(root)
head.data.materials.append(cavity)
for p in head.data.polygons:
    x, y, z = p.center
    if ((-.185 < y < -.021 and 1.505 < z < 1.671 and abs(x)<.108)
            or (-.466 < y < -.314 and abs(x)<.047 and 1.493<z<1.595)):
        p.material_index = 2 if abs(x)<(.075 if y>-.2 else .030) else 1
    p.use_smooth = True
for v in head.data.vertices:
    v.co += v.normal * (.0026*noise.noise(v.co*43) + .0019*noise.noise(v.co*128))

for s in [-1,1]:
    def side(points):
        return [(s*x, y, z) for x, y, z in points]
    # Brow orbit, zygoma and broken horn core.
    strand(bone, side([(.123,-.186,1.591),(.149,-.167,1.638),(.162,-.118,1.681),
        (.169,-.05,1.672),(.145,.006,1.634),(.142,.048,1.574)]),
        [.009,.013,.019,.022,.023,.013],10,"Supraorbital rim")
    strand(bone, side([(.088,-.205,1.56),(.139,-.177,1.506),(.162,-.112,1.488),
        (.176,-.003,1.499),(.15,.047,1.534),(.134,.06,1.587)]),
        [.013,.02,.014,.015,.03,.024],9,"Jugular arch")
    strand(bone, side([(.106,.041,1.68),(.157,.064,1.703),(.198,.084,1.72),
        (.234,.12,1.755),(.245,.127,1.771 if s==1 else 1.808)]),
        [.053,.047,.036,.024,.011],12,"Horn core")
    strand(root, side([(.201,.089,1.721),(.224,.109,1.743)]),[.035,.027],12,"Horn striation")
    # The nasal spear, separate lower mandible and individual worn molars.
    strand(enamel,side([(.09,-.176,1.614),(.087,-.255,1.59),(.067,-.332,1.533),
        (.058,-.401,1.494),(.045,-.466,1.472)]),[.014,.013,.011,.012,.005],7,"Nasal ridge")
    strand(bone,side([(.116,.025,1.52),(.111,-.024,1.432),(.106,-.072,1.384),
        (.09,-.166,1.372),(.069,-.26,1.36),(.042,-.363,1.369),(.016,-.428,1.396)]),
        [.019,.038,.033,.025,.016,.015,.018],10,"Mandible")
    strand(root,side([(.101,-.102,1.408),(.083,-.202,1.397),(.062,-.258,1.39)]),
        [.019,.016,.01],8,"Gum line")
    strand(bone,side([(.094,-.113,1.504),(.097,-.159,1.49),(.071,-.268,1.485),
        (.047,-.366,1.492)]),[.023,.034,.027,.012],10,"Maxilla")
    for i in range(6):
        y = -.133 - i*.027
        x = s*(.098-.0053*i)
        strand(enamel,[(x,y,1.491),(x,y-.003,1.456),(x,y-.005,1.439+rng.uniform(-.005,.009))],
               [.012,.014,.009],6,"Upper molar",smooth=False)
        if i != 4 or s < 0:
            strand(enamel,[(x,y-.012,1.39),(x,y-.011,1.41),(x,y-.015,1.426+rng.uniform(-.005,.003))],
                   [.011,.013,.009],6,"Lower molar",smooth=False)
    for k in range(2):
        x = s*(.008+.012*k)
        strand(enamel,[(x,-.418,1.39),(x,-.437,1.42),(x,-.445,1.442)], [.013,.0095,.007],6,"Incisor")
    # Dark seams running over the temple, with small branching fissures.
    for points in [
        [(.155,.011,1.63),(.153,.027,1.609),(.161,.048,1.6),(.156,.058,1.571),(.145,.106,1.552)],
        [(.155,.047,1.601),(.16,.081,1.598),(.153,.106,1.583)],
        [(.106,-.201,1.614),(.092,-.229,1.605),(.086,-.24,1.589)]]:
        strand(root,side(points),.0023,5,"Fissure")

# Three splintered staves. Individual slivers break up the edges at eye height.
for i in range(3):
    a = tau*i/3 + .32
    def stave(k):
        radius = .216*(1-k)**2+.033
        return Vector((radius*cos(a), .036+radius*sin(a), k*1.514))
    strand(wood,[stave(i/8) for i in range(9)],[.057,.055,.049,.052,.042,.04,.039,.036,.03],
           10,"Split mesquite",smooth=False)
    for j in range(8):
        v = a+j*tau/8
        t = rng.uniform(.02,.7)
        length = rng.uniform(.16,.29)
        strand(splinter if j%3 else hide, [stave(t+length*k/4)+Vector((cos(v),sin(v),0))*(.056-.024*(t+length*k/4))
               for k in range(5)],[.0008,.003,.004,.002,.001],4,"Bark")
    for j in [-1,1]:
        strand(splinter,[stave(.28),stave(.36)+Vector((.034*j,.017,0)),stave(.39)+Vector((.083*j,.055,.025))],
               [.026,.018,.003],6,"Snapped twig")

for z, r, turns in [(.85,.122,5),(1.205,.092,6),(1.33,.082,3)]:
    strand(hide,[(0,.036,z-.008),(0,.036,z+turns*.015)], [r-.006,r-.01],17,"Hide collar")
    for j in range(turns):
        pts=[]
        for k in range(40):
            a = tau*k/40
            radius = r+.004*sin(a*5+j*.35)-.001*j
            pts.append((radius*cos(a),.036+radius*sin(a),z+.015*j+.018*sin(2*a+j*.88)))
        strand(cord if j%4 else ochre,pts,.0088,6,"Twisted jute",True)
        strand(root,[(p[0]*1.07,(p[1]-.036)*1.07+.036,p[2]+.004*sin(i*1.9)) for i,p in enumerate(pts)],
               .0019,4,"Ply",True)

# Lash around the rear of the cranium. Thongs, beads, little hanging bones
# and damaged feathers, naturally varying in length, catch the grazing light.
for i in range(2):
    t = i*.022
    strand(hide,[(-.068,.01+t,1.289),(-.15,.025+t,1.518),(-.161,.03+t,1.611),
                 (-.136,.03+t,1.687),(-.083,.035+t,1.735),(0,.03+t,1.749),
                 (.081,.037+t,1.731),(.139,.03+t,1.686),(.165,.03+t,1.599),
                 (.153,.022+t,1.517),(.08,.009+t,1.28)],.0095,7,"Crown strap")
for i in range(8):
    a=tau*i/8
    x,y=cos(a),sin(a)
    z = rng.uniform(.76,1.03)
    at=(.177*x,.036+.176*y,z)
    strand(hide,[(.088*x,.036+.088*y,1.303),(.137*x,.036+.123*y,1.194),at],
           [.012,.008,.006],6,"Rawhide strip")
    for k,m in enumerate([ochre,cord,inlay,enamel]):
        c = Vector(at)+Vector((0,0,-.026*k))
        oval(m,c,(.016,.016,.015),9,5,name="Trade bead")
    if i%2 == 0:
        end = c+Vector((.05*x,.08*y,-.24))
        strand(bone,[c,c.lerp(end,.6),end],[.019,.012,.02],7,"Hung bone")
        for p in [c,end]:
            for q in [-1,1]:
                oval(bone,p+Vector((.011*q,.001,0)),(.017,.018,.024),8,5)
        continue
    tip = c+Vector((x*.097,y*.08,-.335))
    u=Vector((x,y,0))
    v=Vector((-y,x,0))
    def vane(t):
        return c.lerp(tip,t)+u*(.018*sin(pi*t))
    strand(cord,[vane(i/6) for i in range(7)],[.005,.005,.004,.003,.003,.002,.001],5,"Quill")
    for s in [-1,1]:
        for j in range(14):
            t = .108+j*.054
            w = (.025 if s<0 else .038)*sin(t*pi)**.75*s
            if j==7 and s<0:
                continue
            pts = [vane(t),vane(t+.058),vane(t+.152)+w*v-.003*u,vane(t+.098)+w*v-.003*u]
            feather = loft("Barb",enamel if j in (1,2,11) else (quill if i>2 else ochre),
                           [pts,[p+.0007*u for p in pts]],smooth=False)

# The pole is static. Merge the original mesh islands to one draw per finish.
bpy.ops.object.select_all(action="SELECT")
bpy.context.view_layer.objects.active = head
bpy.ops.object.join()
head.name = "Weathered skull standard"
head.data.name = "Skull, mesquite and handwoven lashings"
head.data.validate(verbose=True)
if head.data.validate(verbose=True):
    raise RuntimeError("Skull mesh did not validate")
bpy.ops.wm.save_as_mainfile(filepath=str(studio / "skull_standard.blend"), compress=True)
bpy.ops.export_scene.gltf(filepath=str(target), export_format="GLB", use_selection=True,
                          export_yup=True, export_materials="EXPORT", export_extras=False)
print("Standard",len(head.data.vertices),len(head.data.polygons),len(head.data.materials))
