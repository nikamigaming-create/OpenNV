"""match.py <person> [step]: ours in the frame of the original: same height, turn, tilt and one hard lamp from the same side. Private, stays under local/."""
import sys; sys.path.insert(0, 'D:/code/OpenNV/local/heads')
from kit import *
import importlib, studio
from mathutils import Vector, Euler
from bpy_extras.object_utils import world_to_camera_view as seen
# crown, chin, middle in the 700 x 600 frame; turn (towards the right of the picture) and tilt (chin up); lamp: right, up, front; its colour; light behind
VIEW = dict(over=(10, 418, 355, 2, 5, (-.80, 1.10, .98), (1.62, 1.52, 1.12), None, (.30, .05, .02)), ahelder=(28, 478, 342, 9, 2, (.85, .42, .95), (1.3, 1.14, .84), None), killian=(14, 474, 396, 9, 3, (-.48, .75, 1.05), (1.5, 1.2, .72), None),
    aradesh=(14, 552, 345, 0, -1, (-.62, .60, 1.), (1.35, 1.05, .74), None), set=(4, 456, 368, -5, 8, (-.95, .42, .72), (1.7, 1.45, 1.0), (.2, .5, 1.6)), tandi=(14, 436, 352, 2, 2, (-.50, .32, 1.), (.95, .62, .48), None))
W = (1.35, 1.12, .84); C = (1.15, 1.1, .95)
VIEW.update(nicole=(55, 378, 410, 14, 4, (-.45, .8, .9), W, None), laura=(40, 443, 352, 0, 2, (-.3, .4, 1.1), (1.5, 1.3, 1.1), None), morph=(22, 545, 350, 0, 0, (-.5, .9, .8), W, None), jain=(40, 430, 375, 5, 3, (-.55, .4, 1.), (.8, .55, .42), None), decker=(20, 498, 355, 0, 3, (-.22, .5, 1.2), W, None), butch=(18, 470, 350, 0, 6, (.2, .3, 1.2), W, None),
    cabbot=(30, 410, 318, -9, 7, (.85, .7, .8), W, None), maxson=(38, 552, 350, 0, 2, (-.1, .8, 1.), W, None), vree=(45, 440, 335, -3, 3, (.55, .35, 1.), (.75, .48, .40), None), loxley=(8, 388, 368, 7, 4, (-.5, .5, 1.), W, None), rhombus=(10, 425, 355, 0, 3, (.60, .5, .9), W, None), vclynett=(10, 442, 318, -4, 4, (0, .8, 1.), W, None),
    shtandi=(-18, 540, 325, -2, 3, (.6, .5, .8), W, None), nhmyron=(2, 480, 345, -2, 3, (-.7, .3, .9), C, None), kcsulik=(3, 397, 390, 0, 8, (-.1, .9, .8), W, None), qhprzrch=(10, 455, 310, -4, 2, (-.8, .6, .8), C, None))
DEFAULT_VIEW = (14, 460, 350, 0, 3, (-.8, .7, .9), (1, .86, .66), None)
A = sys.argv[sys.argv.index('--') + 1:]; name = A[0]; step = float(A[1]) if len(A) > 1 else .11
fresh(); who = importlib.import_module('people.' + name).person; h = who.head
s = who.sculpt(step); put('head', s.p, s.q, who.skin_material(), s.m); who.show_parts('skin', s)
import man
from skin import blob
neck = lambda P: su(su(ell(P, (0, -2.6, -27.5), (21.5, 9.5, 10.5)), ell(P, (0, -3.4, -19.5), (11., 6.5, 5.)), 4.), np.maximum(np.abs(nrm((P - V3(0, -1.6, 0)) * V3(1, 1.02, 0)) - 7.6 * h.neck ** .5) - .45, np.abs(P[:, 2] + 15.2 - .28 * P[:, 1]) - 2.1), 1.2)       # plain shoulders and a collar, only for the picture
if not getattr(who, 'clothed', False): p, q = mesh_of(neck, (-23, -13, -30), (23, 9, -10), .35); cm = Mat('coat'); cm.done(getattr(who, 'coat', (.09, .085, .075)), .9); put('coat', p, q, cm.m)
tooth = man.bone('tooth', *getattr(who, 'teeth_colour', ((.72, .62, .45), (.30, .19, .09)))); gum = man.flesh('gum', (.26, .07, .055)); T = man.Teeth(h.line, h.mouth_w * .90, 9.02 + h.lips_out, (.41, .24, .78), 10, 4, getattr(who, 'crooked', 3), getattr(who, 'gone', ()), 3.4)
for low in (0, 1): T.front = 9.02 + h.lips_out - .30 * low; k = T.skin(low, .08); put('teeth%d' % low, k.p, k.q, tooth, k.m); k = T.gum(low); k.p[:, 1] -= .3; put('gum%d' % low, k.p, k.q, gum, k.m)
top, chin, mid, yaw, tilt, lamp, colour, rim, *glow = VIEW.get(name.replace('_hood', ''), DEFAULT_VIEW); sc = bpy.context.scene
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; sc.render.resolution_x, sc.render.resolution_y = 700, 600; cam.data.sensor_width = 36; cam.data.lens = 62
s_view = getattr(who, 'view', None)
if s_view:                                                                                                    # the portrait's own camera, solved by fit.py
    v = s_view; at = Vector((0, .02, .005)); a, e = math.radians(v['yaw']), math.radians(-v['pitch']); far = v['far'] * .01; cam.location = at + far * Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))
    q = (at - cam.location).to_track_quat('-Z', 'Y'); q = q @ Euler((0, 0, math.radians(-v['roll']))).to_quaternion(); cam.rotation_euler = q.to_euler(); cam.data.lens = v['size'] * .75 * v['far'] * 36 / 700; cam.data.shift_x = (350 - (v['cx'] * .75 - 232)) / 700; cam.data.shift_y = (v['cy'] * .75 - 300) / 700; bpy.context.view_layer.update()
else:
    at = Vector((0, .02, .005)); a, e = math.radians(yaw), math.radians(-tilt); far = 1.1; cam.location = at + far * Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e))); cam.rotation_euler = (at - cam.location).to_track_quat('-Z', 'Y').to_euler(); bpy.context.view_layer.update()
    skull = float(s.p[np.abs(s.p[:, 0]) < 2][:, 2].max()); crown = Vector((0, -.01, (skull + getattr(who, 'pile', .9 if who.hair else 0)) * .01)); low = Vector((0, .083, (h.chin_z - 1.35) * .01))
    for _ in range(3):                                                                                            # brings crown and chin to the heights they have in the original
        p, q = seen(sc, cam, crown), seen(sc, cam, low); cam.data.lens *= (chin - top) / 600 / (p.y - q.y); bpy.context.view_layer.update(); p, q = seen(sc, cam, crown), seen(sc, cam, low)
        cam.data.shift_y += (.5 * (p.y + q.y) - (1 - .5 * (top + chin) / 600)) * 600 / 700; cam.data.shift_x += .5 * (p.x + q.x) - mid / 700; bpy.context.view_layer.update()
M = cam.matrix_world.to_3x3(); right, up, front = M @ Vector((1, 0, 0)), M @ Vector((0, 1, 0)), M @ Vector((0, 0, 1))
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.10, .10, .13, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .10
studio.lamp('key', at + (right * lamp[0] + up * lamp[1] + front * lamp[2]).normalized() * 1.4, at, 20, .06, colour)
if rim: studio.lamp('rim', at + (right * 1.0 + up * .5 - front * .5) * 1.0, at, 9, .2, rim)

if glow: studio.lamp('glow', at + (-right * .7 - up * .75 + front * .5) * 1.1, at, 12, .3, glow[0])
sc.render.film_transparent = True; sc.cycles.samples = 24; sc.cycles.use_denoising = True; sc.cycles.transparent_max_bounces = 96; sc.view_settings.view_transform = 'Standard'; sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGBA'; sc.render.filepath = str(OUT / f'{name}_same.png'); bpy.ops.render.render(write_still=True); log('looked', name)
