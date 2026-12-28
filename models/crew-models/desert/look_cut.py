"""The bare shape on real people: outline and whether skin comes through."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from suit_cut import *
from stage import *
import sys
def shape(who):
    p = Piece('suit', 'plain'); c = Chart(.1, .1, .01, 1); a = Atlas(64); a.put(c)
    for front in (0, 1):
        P, *_ = trunk_points(who, front, 60, 64); N = grid_normals(P); p.sheet(P, a, c, suit_weights, flip=False)
    for side in (1, -1):
        P, *_ = sleeve_points(who, 50, 44, -.40, lambda t: (.80 if side > 0 else 1.78) + 0 * t); out = ((P - P.mean(1, keepdims=True)) * grid_normals(P)).sum() > 0
        p.sheet(P * [side, 1, 1], a, c, suit_weights, flip=out == (side < 0))
        for half in (outer, inner):
            P, _, _ = half(who.legs, side, 60, 30 if half is outer else 12); p.sheet(P, a, c, hip_weights, flip=side < 0)
    return p, a
clear(); studio((1000, 1000), samples=16); m = bpy.data.materials.new('plain'); m.use_nodes = True; m.node_tree.nodes['Principled BSDF'].inputs[0].default_value = (.06, .12, .3, 1); m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = .8
poses = [None, 'p_mtidle', 'p_walk0', 'p_walk5']
for j, who in enumerate((Man, Woman)):
    q = Person(who.name); p, a = shape(who)
    for i, pose in enumerate(poses):
        at = (i * 1.35, -j * 3., 0); made, w = q.show(pose, at); out, v = wear(p, q, w, {'plain': m}, at)
        for row in q.shapes:
            if row['name'] in ('Arms:0', 'outfit01:1'): print(who.name, pose, row['name'], through(v, p, q.points(row, w), .02))
for j, n in enumerate(('man', 'woman')):
    shoot(f'{HERE}/out/cut_{n}_back.jpg', (2., -j * 3., 1.0), (2., -j * 3. - 6.5, 1.3), 42, (1800, 800)); 
    if j == 0: shoot(f'{HERE}/out/cut_{n}_front.jpg', (2., 0, 1.0), (2.8, 6.5, 1.3), 42, (1800, 800))
shoot(f'{HERE}/out/cut_near.jpg', (1.35, 0, 1.35), (1.6, -1.5, 1.45), 50, (1200, 1000))
