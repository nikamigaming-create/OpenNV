"""Animate the installed Roadster steering wheel and weighted Fallout outfits."""

from math import sin, sqrt

import bpy
from mathutils import Matrix, Quaternion, Vector

from crossing_rig import U, empty, linear, parts, piece_as_mesh


def aligned(target, origin):
    return origin.rotation_difference(target).to_matrix()


def two_link(shoulder, palm, upper, lower, hint):
    direction = (palm - shoulder).normalized()
    distance = min(upper + lower - .004, max(abs(upper - lower) + .002, (palm - shoulder).length))
    along = (distance**2 + upper**2 - lower**2) / (2 * distance)
    off_axis = (hint - direction * hint.dot(direction)).normalized()
    elbow = shoulder + direction * along + off_axis * sqrt(max(0, upper**2 - along**2))
    return elbow, shoulder + direction * distance


def skin_group(name):
    name = name.removeprefix('Bip01 ')
    side, limb = name[:1], name[1:].strip()
    if side in ('L', 'R'):
        for prefixes, group in (
            (('UpperArm', 'UpArm'), 'upper'),
            (('Forearm', 'ForeTwist'), 'lower'),
            (('Hand', 'Finger', 'Thumb'), 'hand'),
            (('Thigh',), 'thigh'),
            (('Calf',), 'shin'),
            (('Foot', 'Toe'), 'shoe'),
        ):
            if limb.startswith(prefixes):
                return f'{side}_{group}'
    return 'torso'


def create_armature(car, collection, rests):
    data = bpy.data.armatures.new(collection.name + ' bind rig')
    armature = bpy.data.objects.new(collection.name + ' control rig', data)
    collection.objects.link(armature)
    armature.parent = car
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode='EDIT')
    for name, origin in rests.items():
        bone = data.edit_bones.new(name)
        bone.head = origin
        bone.tail = origin + Vector((0, 0, .12))
    bpy.ops.object.mode_set(mode='OBJECT')
    for bone in armature.pose.bones:
        bone.rotation_mode = 'QUATERNION'
    return armature


class Occupant:
    def __init__(self, car, materials, sex, seat_x, driver):
        self.driver = driver
        self.pelvis = Vector((seat_x, .52 if driver else .39, .84 if driver else .80))
        self.base_tilt = -.285 if driver else -.07
        scale = U * (.94 if driver else .90)
        people = bpy.data.collections.new('Original Fallout costume / ' + sex)
        bpy.context.scene.collection.children.link(people)
        points = {
            name.removeprefix('Bip01 '): Vector(value) * scale
            for piece in parts('crew_' + sex)['pieces']
            for name, value in (piece['pivots'] or {}).items()
        }
        self.bind_pelvis = Vector((0., .657, 67.77)) * scale
        self.bind_head = points.get('Head', Vector((0, .35, 112.8)) * scale)
        self.rests = {'torso': self.bind_pelvis}
        for side in ('L', 'R'):
            for group, name in (
                ('upper', 'UpperArm'), ('lower', 'Forearm'), ('hand', 'Hand'),
                ('thigh', 'Thigh'), ('shin', 'Calf'), ('shoe', 'Foot'),
            ):
                self.rests[f'{side}_{group}'] = points[f'{side} {name}']
        self.armature = create_armature(car, people, self.rests)
        self.head = empty('Courier head checks' if driver else 'Navigator checks and braces', car, people)
        self.head.rotation_mode = 'QUATERNION'
        self.contacts = {side: empty(f'Driver wrist {side}', car, people) for side in ('L', 'R')} if driver else {}
        self.last_rotations = {}
        self.max_grip_error = 0.
        self.max_hand_reach = 0.
        self.frames = 0
        self._build_meshes(car, people, materials, sex, scale)
        self._anchor_legs()

    def _build_meshes(self, car, people, materials, sex, scale):
        gear = ['crew_mask'] if self.driver else ['crew_wrap', 'crew_breath']
        names = ['crew_' + sex, 'crew_' + sex + '_l', 'crew_' + sex + '_r', 'crew_head_' + sex, *gear]
        visible = 0
        for name in names:
            is_head = name.startswith('crew_head')
            rigid = is_head or name in gear
            for part in parts(name)['pieces']:
                if part['name'].lower().startswith(('meat', 'headmeat', 'bodymeat', 'pipboyon')):
                    continue
                vertices = [Vector(v) * scale for v in part['vertices']]
                if is_head and min(v.z for v in vertices) < .5:
                    vertices = [v + self.bind_head for v in vertices]
                if rigid:
                    vertices = [v - self.bind_head for v in vertices]
                mesh = piece_as_mesh(part, vertices, 'environment', people)
                mesh.parent = self.head if rigid else car
                if rigid and not part['materials'][:1]:
                    mesh.data.materials.clear()
                    mesh.data.materials.append(materials['skin'])
                if not rigid:
                    groups = {name: mesh.vertex_groups.new(name=name) for name in self.rests}
                    modifier = mesh.modifiers.new('Installed skin weights', 'ARMATURE')
                    modifier.object = self.armature
                    modifier.use_deform_preserve_volume = True
                    for index in range(len(vertices)):
                        totals = {}
                        for bone, weight in (part['skin'][index] if part['skin'] else []):
                            group = skin_group(bone)
                            totals[group] = totals.get(group, 0.) + weight
                        total = sum(totals.values())
                        for group, weight in (totals.items() if total > 1e-5 else [('torso', 1.)]):
                            groups[group].add([index], weight / max(total, 1e-5) if total > 1e-5 else 1., 'REPLACE')
                visible += 1
        if visible < 7:
            raise RuntimeError('The installed Roadster occupant kit is incomplete')

    def _pose(self, name, target, rotation, frame=None):
        bone = self.armature.pose.bones[name]
        rest_axes = bone.bone.matrix_local.to_3x3()
        inverse = rest_axes.transposed()
        bone.location = inverse @ (target - self.rests[name])
        quaternion = (inverse @ rotation @ rest_axes).to_quaternion()
        if name in self.last_rotations:
            quaternion.make_compatible(self.last_rotations[name])
        bone.rotation_quaternion = quaternion
        self.last_rotations[name] = quaternion
        if frame is not None:
            bone.keyframe_insert('location', frame=frame)
            bone.keyframe_insert('rotation_quaternion', frame=frame)

    def _anchor_legs(self):
        torso = Matrix.Rotation(self.base_tilt, 3, 'X')
        for side, sign in (('L', -1), ('R', 1)):
            thigh, shin, foot = (self.rests[f'{side}_{n}'] for n in ('thigh', 'shin', 'shoe'))
            hip = self.pelvis + torso @ (thigh - self.bind_pelvis)
            knee = hip + Vector((sign * .017, (shin - thigh).length * .98, -.049))
            ankle = knee + Vector((sign * .017, .06, -(foot - shin).length * .99))
            self._pose(f'{side}_thigh', hip, aligned(knee - hip, shin - thigh))
            self._pose(f'{side}_shin', knee, aligned(ankle - knee, foot - shin))
            self._pose(f'{side}_shoe', ankle, Matrix.Rotation(.11, 3, 'X'))

    def animate(self, frame, steering, delayed, ring, spin):
        if self.driver:
            yaw = -.24 * delayed + .028 * sin(frame * .16)
            roll = -.37 * delayed + .018 * sin(frame * .19)
            pitch = self.base_tilt + .017 * sin(frame * .39) + .011 * sin(frame * .63)
            glance = .17 * sin(frame * .079) ** 5 - .11 * sin(frame * .041) ** 7
        else:
            yaw = .22 * sin(frame * .053) + .10 * delayed
            roll = .28 * delayed + .033 * sin((frame - 4) * .18)
            pitch = self.base_tilt + .03 * sin((frame - 3) * .30)
            glance = .34 * sin((frame - 11) * .035) ** 3
        torso = Matrix.Rotation(yaw, 3, 'Z') @ Matrix.Rotation(roll, 3, 'Y') @ Matrix.Rotation(pitch, 3, 'X')
        self._pose('torso', self.pelvis, torso, frame)
        self.head.location = self.pelvis + torso @ (self.bind_head - self.bind_pelvis)
        head = Matrix.Rotation(glance + .22 * steering, 3, 'Z') @ Matrix.Rotation(.09 + .026 * sin(frame * .21), 3, 'X')
        self.head.rotation_quaternion = (torso @ head).to_quaternion()
        self.head.keyframe_insert('location', frame=frame)
        self.head.keyframe_insert('rotation_quaternion', frame=frame)
        for side, sign in (('L', -1), ('R', 1)):
            a, b, c = (self.rests[f'{side}_{name}'] for name in ('upper', 'lower', 'hand'))
            shoulder = self.pelvis + torso @ (a - self.bind_pelvis)
            if self.driver:
                palm = ring + spin @ Vector((sign * .125, .021, .061))
            else:
                brace = .5 + .5 * sin(frame * .047 - 1.7)
                palm = self.pelvis + Vector((sign * (.16 + .07 * brace), .33 - .08 * brace, .13 - .04 * brace))
            upper, lower = b - a, c - b
            elbow, wrist = two_link(shoulder, palm, upper.length, lower.length, Vector((sign * .74, -.19, -.94)))
            lower_rotation = aligned(wrist - elbow, lower)
            self._pose(f'{side}_upper', shoulder, aligned(elbow - shoulder, upper), frame)
            self._pose(f'{side}_lower', elbow, lower_rotation, frame)
            hand_rotation = lower_rotation @ Matrix.Rotation(-.19 * sign, 3, 'Y')
            self._pose(f'{side}_hand', wrist, hand_rotation, frame)
            if self.driver:
                self.max_grip_error = max(self.max_grip_error, (palm - wrist).length)
                self.max_hand_reach = max(self.max_hand_reach, (palm - shoulder).length / (upper.length + lower.length))
                self.contacts[side].location = palm
                self.contacts[side].keyframe_insert('location', frame=frame)
        self.frames += 1


class Crew:
    def __init__(self, car, materials):
        stock = [obj for obj in car.children if obj.name.partition('.')[0] in ('SteeringWheelA', 'SteeringWheelB')]
        rim = next(obj for obj in stock if obj.name.partition('.')[0] == 'SteeringWheelA')
        bounds = [vertex.co for vertex in rim.data.vertices]
        self.ring = Vector([(max(v[i] for v in bounds) + min(v[i] for v in bounds)) / 2 for i in range(3)])
        self.axis = Vector((0., .9393, -.3432)).normalized()
        self.wheel = empty('Native steering ring / contact control', car)
        self.wheel.location = self.ring
        self.wheel.rotation_mode = 'QUATERNION'
        for obj in stock:
            obj.parent = self.wheel
            obj.location = -self.ring
        self.driver = Occupant(car, materials, 'm', -.28, True)
        self.passenger = Occupant(car, materials, 'f', .286, False)

    def animate_shot(self, sample, first, last):
        def steering(frame):
            ahead = sample(frame + 1.2)[2]
            behind = sample(frame - 1.2)[2]
            movement = 13. * (ahead - behind)
            return max(-.25, min(.25, movement))

        for frame in range(first, last + 1):
            intent = steering(frame) + .039 * sin(frame * .25) + .025 * sin(frame * .092)
            spin = Quaternion(self.axis, intent)
            self.wheel.rotation_quaternion = spin
            self.wheel.keyframe_insert('rotation_quaternion', frame=frame)
            delayed = steering(max(first, frame - 4))
            for occupant in (self.driver, self.passenger):
                occupant.animate(frame, intent, delayed, self.ring, spin)

    def finish(self):
        linear(self.wheel)
        for occupant in (self.driver, self.passenger):
            linear(occupant.armature)
            linear(occupant.head)
            for contact in occupant.contacts.values():
                linear(contact)
        if self.driver.max_grip_error > .008:
            raise AssertionError(('Unreachable native steering grip', self.driver.max_grip_error))
        scene = bpy.context.scene
        grip_error, foot_drift = 0., 0.
        planted = {}
        for frame in range(1, scene.frame_end, 5):
            scene.frame_set(frame, subframe=.5)
            graph = bpy.context.evaluated_depsgraph_get()
            for occupant in (self.driver, self.passenger):
                poses = occupant.armature.evaluated_get(graph).pose.bones
                for side in ('L', 'R'):
                    feet = poses[f'{side}_shoe'].head.copy()
                    key = occupant.driver, side
                    foot_drift = max(foot_drift, (feet - planted.setdefault(key, feet)).length)
                    if occupant.driver:
                        wrist = poses[f'{side}_hand'].head
                        contact = occupant.contacts[side].evaluated_get(graph).location
                        grip_error = max(grip_error, (wrist - contact).length)
        if grip_error > .009 or foot_drift > .001:
            raise AssertionError(('Evaluated crew contacts', grip_error, foot_drift))
        return {
            'keyed_frames_per_occupant': self.driver.frames,
            'maximum_solved_driver_wrist_error_mm': self.driver.max_grip_error * 1000,
            'maximum_evaluated_driver_wrist_error_mm': grip_error * 1000,
            'maximum_local_foot_drift_mm': foot_drift * 1000,
            'maximum_driver_reach_fraction': self.driver.max_hand_reach,
            'steering_rim_center_m': list(self.ring),
        }
