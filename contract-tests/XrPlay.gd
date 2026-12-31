extends SceneTree

# The optional round trip drives named actions on the simulator's controller
# trackers. It never writes poses, player transforms, menus or gameplay state.
# Button sampling and physical controller acceptance are separate.
var tour := false
var tour_start := 0
var initial_board := false
var previous_board := false
var switches := 0
var traveled := [0.0, 0.0]
var last_position := Vector3.ZERO
var last_heading := Vector3.ZERO
var origin_node: Node
var left_input: XRPositionalTracker
var right_input: XRPositionalTracker
var finished := false
var profile: String
var in_read := false
var movie_milliseconds := 0
var frames := 0
var start_us := 0
var end_us := 0
var sampler: RID
var shader: RID
var pipeline: RID
var output: RID
var dimensions: Vector2i
var eye_size: Vector2i
var timeline: FileAccess

func _initialize():
    call_deferred("exercise")

func fail(reason):
    if finished:
        return
    finished = true
    push_error("OPENNV_XR_PLAY_FAIL " + str(reason))
    quit(5)

func setup_click(canvas, button):
    var point: Vector2 = button.get_global_transform_with_canvas() * (button.size * 0.5)
    print("OPENNV_XR_SETUP input=", button.name, " at=", point)
    var owner = button.get_viewport()
    var motion = InputEventMouseMotion.new()
    motion.position = point
    motion.global_position = point
    if not canvas.get_visible_rect().has_point(point):
        fail("menu control outside the actual panel " + str(point))
        return
    owner.push_input(motion, true)
    if owner.gui_get_hovered_control() != button:
        fail("menu hit went to a different control " + str(owner.gui_get_hovered_control()))
        return
    print("OPENNV_XR_ROUTE view=", owner.name, " hover=", canvas.gui_get_hovered_control(), " owner=", owner.gui_get_hovered_control(), " target=", button)
    for down in [true, false]:
        var event = InputEventMouseButton.new()
        event.button_index = MOUSE_BUTTON_LEFT
        event.position = point
        event.global_position = point
        event.pressed = down
        owner.push_input(event, true)

class StereoTap extends CompositorEffect:
    var read: Callable
    func _init():
        effect_callback_type = EFFECT_CALLBACK_TYPE_POST_TRANSPARENT
        access_resolved_color = true

    func _render_callback(kind, render_data):
        if kind != EFFECT_CALLBACK_TYPE_POST_TRANSPARENT or read.is_null():
            return
        var buffers = render_data.get_render_scene_buffers()
        if not read.call(buffers.get_color_texture(false)):
            read = Callable()

func release_targets():
    var device = RenderingServer.get_rendering_device()
    for owned in [output, sampler, pipeline, shader]:
        if owned.is_valid():
            device.free_rid(owned)
    output = RID()
    sampler = RID()
    pipeline = RID()
    shader = RID()

func reject(reason):
    release_targets()
    call_deferred("fail", reason)
    return false

# A runtime swapchain is not a mirror Texture2D. Sample both resolved layers
# of the same scene render before the tone mapper and runtime compositor.
func prepare(device, spec):
    print("OPENNV_XR_TEXTURE format=", spec.format, " width=", spec.width, " height=", spec.height, " layers=", spec.array_layers, " flags=", spec.usage_bits)
    if spec.array_layers != 2 or spec.width % 2 or spec.height % 2:
        return reject("expected two complete eye layers")
    var source = RDShaderSource.new()
    source.source_compute = """
#version 450
layout(local_size_x=8,local_size_y=8,local_size_z=1) in;
layout(set=0,binding=0) uniform sampler2DArray eyes;
layout(set=0,binding=1,rgba8) restrict writeonly uniform image2D output_image;
void main() {
    ivec2 at=ivec2(gl_GlobalInvocationID.xy);
    ivec2 size=imageSize(output_image);
    if(any(greaterThanEqual(at,size))) return;
    int w=size.x/2;
    int layer=at.x/w;
    vec2 uv=(vec2(at.x%w,at.y)+0.5)/vec2(w,size.y);
    vec3 c=max(textureLod(eyes,vec3(uv,float(layer)),0.0).rgb,vec3(0.0));
    vec3 srgb=mix(c*12.92,1.055*pow(c,vec3(1./2.4))-0.055,greaterThan(c,vec3(0.0031308)));
    imageStore(output_image,at,vec4(srgb,1.0));
}"""
    var code = device.shader_compile_spirv_from_source(source)
    if code.compile_error_compute:
        return reject(code.compile_error_compute)
    shader = device.shader_create_from_spirv(code)
    pipeline = device.compute_pipeline_create(shader)
    var fmt = RDTextureFormat.new()
    fmt.width = spec.width
    fmt.height = spec.height / 2
    fmt.format = RenderingDevice.DATA_FORMAT_R8G8B8A8_UNORM
    fmt.usage_bits = RenderingDevice.TEXTURE_USAGE_STORAGE_BIT | RenderingDevice.TEXTURE_USAGE_CAN_COPY_FROM_BIT
    output = device.texture_create(fmt, RDTextureView.new())
    var params = RDSamplerState.new()
    params.mag_filter = RenderingDevice.SAMPLER_FILTER_LINEAR
    params.min_filter = RenderingDevice.SAMPLER_FILTER_LINEAR
    sampler = device.sampler_create(params)
    dimensions = Vector2i(fmt.width, fmt.height)
    eye_size = Vector2i(fmt.width / 2, fmt.height)
    return true

func read_views(target):
    var stamp := Time.get_ticks_usec()
    if end_us != 0 and stamp - end_us < 55000:
        return true
    var device = RenderingServer.get_rendering_device()
    if not target.is_valid():
        return reject("no resolved scene texture")
    var spec = device.texture_get_format(target)
    if not output.is_valid() and not prepare(device, spec):
        return false
    if spec.width != dimensions.x or spec.height != dimensions.y * 2 or spec.array_layers != 2:
        return reject("render target changed")
    var src = RDUniform.new()
    src.uniform_type = RenderingDevice.UNIFORM_TYPE_SAMPLER_WITH_TEXTURE
    src.binding = 0
    src.add_id(sampler)
    src.add_id(target)
    var dst = RDUniform.new()
    dst.uniform_type = RenderingDevice.UNIFORM_TYPE_IMAGE
    dst.binding = 1
    dst.add_id(output)
    var inputs = device.uniform_set_create([src,dst],shader,0)
    var batch = device.compute_list_begin()
    device.compute_list_bind_compute_pipeline(batch,pipeline)
    device.compute_list_bind_uniform_set(batch,inputs,0)
    device.compute_list_dispatch(batch,(dimensions.x+7)/8,(dimensions.y+7)/8,1)
    device.compute_list_end()
    var data = device.texture_get_data(output,0)
    device.free_rid(inputs)
    if data.size() != dimensions.x * dimensions.y * 4:
        return reject("incomplete eye pair")
    if start_us == 0:
        start_us = stamp
    end_us = stamp
    var complete = stamp - start_us >= movie_milliseconds * 1000
    if complete:
        release_targets()
    call_deferred("accept", data, stamp - start_us, complete)
    return not complete

func accept(data, elapsed, complete):
    if finished:
        return
    var im = Image.create_from_data(dimensions.x, dimensions.y, false, Image.FORMAT_RGBA8, data)
    im.convert(Image.FORMAT_RGB8)
    var previous: PackedByteArray
    for eye in range(2):
        var sub = im.get_region(Rect2i(Vector2i(eye_size.x * eye, 0), eye_size))
        var pixels = sub.get_data()
        if eye == 1 and pixels == previous:
            fail("identical eye buffers")
            return
        previous = pixels
        var high = 0
        var low = 255
        for p in range(0, pixels.size(), 631):
            high = maxi(high, pixels[p])
            low = mini(low, pixels[p])
        if high - low < 8:
            fail("empty eye buffer " + str(eye))
            return
    if timeline:
        var name = "pair%03d.jpg" % frames
        if im.save_jpg(profile.path_join(name), 0.95) != OK:
            fail("stereo export")
            return
        timeline.store_line("%d,%s" % [elapsed, name])
    frames += 1
    if complete:
        if timeline:
            timeline.close()
        if tour:
            print("OPENNV_XR_ACTIONS simulator=true switches=", switches, " traveled=", traveled)
            if switches != 2 or previous_board != initial_board or traveled.min() < 0.25:
                fail("both views must move and restore the initial mode")
                return
        print("OPENNV_XR_PLAY_VIEWS size=", eye_size, " distinct=true pairs=", frames,
            " elapsedUs=", elapsed, " stage=post-transparent physical=false")
        finished = true
        quit()

# Test-only action samples, immediately after the runtime's input update.
# No controller transforms are supplied. The scene handles the chord and motion.
func controller_samples():
    if finished or not is_instance_valid(left_input) or not is_instance_valid(right_input):
        return
    var t = (Time.get_ticks_msec() - tour_start) / 1000.0
    var chord = (t >= 2.8 and t < 3.2) or (t >= 7.4 and t < 7.8)
    var move = Vector2.ZERO
    if t > 0.35 and t < 1.8:
        move = Vector2(0.0, -0.65)
    if t > 4.25 and t < 6.2:
        move = Vector2(0.0, 0.65)
    left_input.set_input(&"move", move)
    left_input.set_input(&"sprint", chord)
    right_input.set_input(&"grab", chord)

func check_subject(subject, mounted, heading):
    if not is_instance_valid(origin_node) or origin_node != subject:
        fail("lost active player while changing views")
        return
    var pos = subject.global_position
    var step = pos.distance_to(last_position)
    if mounted != previous_board:
        if last_heading.dot(heading) < 0.999:
            fail("view switch rotated the tracking space")
            return
        if step > 0.04:
            fail("subject moved during stationary view change")
            return
        print("OPENNV_XR_SWITCH atMs=", Time.get_ticks_msec() - tour_start, " hex=", mounted, " at=", pos)
        switches += 1
    traveled[int(mounted)] += step
    previous_board = mounted
    last_position = pos
    last_heading = heading

func exercise():
    var args = OS.get_cmdline_user_args()
    if not "--profile-root" in args or not "--presentation" in args or not "--campaign" in args:
        fail("missing simulator parameters")
        return
    profile = args[args.find("--profile-root") + 1]
    var presentation = args[args.find("--presentation") + 1]
    if not profile.is_absolute_path() or not profile.get_file().begins_with("opennv-profile-") or presentation not in ["openxr", "openxr-hex"]:
        fail("isolated simulator profile required")
        return
    if OS.get_environment("OPENXR_SIMULATOR_HEADLESS") != "1":
        fail("this test requires a simulator")
        return
    tour = OS.get_environment("OPENNV_XR_TEST_TOUR") == "1"
    movie_milliseconds = 9500 if tour else 0
    if OS.get_environment("OPENNV_XR_TEST_EXPORT") == "1":
        timeline = FileAccess.open(profile.path_join("pairs.csv"), FileAccess.WRITE)
        if not timeline:
            fail("cannot open export timeline")
            return
    var xr = XRServer.find_interface("OpenXR")
    if not xr or not xr.is_initialized():
        fail("runtime not initialized")
        return
    var game = args[args.find("--campaign") + 1]
    var classic = game in ["fallout-1", "fallout-2"]
    var board = presentation == "openxr-hex"
    if change_scene_to_file("res://main.tscn") != OK:
        fail("scene change")
        return
    var evidence = {}
    var ready := 0
    var clock := Time.get_ticks_msec()
    var report := clock + 6000
    var deadline := clock + 200000
    var next_setup := clock + 700
    var advance := ["ClassicCharacterSelection", "SaveCharacterChoice", "ClassicEnterWorld"] if classic else ["sContinue", "sYes"]
    while Time.get_ticks_msec() < deadline and not finished:
        await RenderingServer.frame_post_draw
        if finished:
            break
        var now = Time.get_ticks_msec()
        var rig = root.find_child("NativeOpenXR", true, false)
        if not rig:
            if in_read and not finished:
                fail("lost active rig")
            continue
        var head = rig.find_child("TrackedHead", true, false)
        var left = rig.find_child("LeftGrip", true, false)
        var right = rig.find_child("RightGrip", true, false)
        var aim = rig.find_child("RightAim", true, false)
        var canvas = rig.find_child("OriginalCanvas", true, false)
        var tracker = XRServer.get_tracker("head")
        var pose = tracker.get_pose("default") if tracker else null
        var subject = root.find_child("ClassicPlayerPosition", true, false) if classic else rig.get_parent() if rig.get_parent().name == "NativePlayer" else null
        if not subject and classic and now > clock + 50000 and advance.size() > 0:
            fail(["menu selection did not advance", advance, root.find_child("ClassicCharacterPicker", true, false)])
            return
        if not in_read and not subject and advance.size() > 0 and now > next_setup:
            var button = root.find_child(advance.front(), true, false)
            if button and not button.disabled and button.is_visible_in_tree():
                setup_click(canvas, button)
                next_setup = now + 1200
                advance.pop_front()
                continue
        var grid = root.find_child("SourceHexGrid" if classic else "WalkableHexFloor", true, false) if subject else null
        var visible = grid != null and grid.is_visible_in_tree() and (classic or grid.multimesh.visible_instance_count > 0)
        var eyes = xr.get_view_count()
        var tracked = pose and pose.has_tracking_data and left.get_has_tracking_data() and right.get_has_tracking_data() and aim.get_has_tracking_data()
        var mounted = rig.get_meta("opennv_tracked_hex", false)
        var valid = subject and tracked and head == root.get_camera_3d() and root.use_xr and eyes == 2 and mounted == board and visible == board and not paused
        if in_read:
            if not subject or not tracked or paused or eyes != 2 or head != root.get_camera_3d() or not root.use_xr:
                fail("gameplay sample t=%s player=%s tracked=%s paused=%s views=%s current=%s xr=%s" %
                    [now - tour_start, subject, tracked, paused, eyes, root.get_camera_3d(), root.use_xr])
                return
            if tour:
                check_subject(subject, mounted, head.global_basis.z)
            continue
        if valid:
            ready += 1
        else:
            ready = 0
        if now > report or ready == 30:
            evidence = {"campaign":game, "presentation":presentation, "next":advance, "head":str(head.global_position),
                "subject":str(subject.global_position) if subject else "", "mounted":mounted, "grid":visible, "tracked":tracked, "eyes":eyes, "paused":paused, "ready":ready}
            report = now + 9000
            print("OPENNV_XR_GAME ", JSON.stringify(evidence))
        if ready >= 30 and not in_read:
            in_read = true
            # Rebinding gear can rename a node while its old body awaits deletion.
            var bodies = root.find_children("*", "Node3D", true, false).filter(func(n):
                return n.get_meta("opennv_first_person_body", false) and n.is_visible_in_tree() and not n.is_queued_for_deletion())
            print("OPENNV_XR_ARMS eligible=", bodies.size())
            var arms = bodies[0] if bodies.size() == 1 else null
            var mesh_count = 0
            if arms:
                for mesh in arms.find_children("*", "MeshInstance3D", true, false):
                    if not mesh.is_visible_in_tree():
                        continue
                    var name = mesh.get_meta("opennv_nif_source_name", "")
                    print("OPENNV_XR_ARM_MESH ", name, " layers=", mesh.layers)
                    mesh_count += 1
            print("OPENNV_XR_ARMS visible=", mesh_count)
            if mesh_count < 2:
                fail("missing first-person geometry")
                return
            if tour:
                left_input = XRServer.get_tracker(left.tracker)
                right_input = XRServer.get_tracker(right.tracker)
                if not left_input or not right_input:
                    fail("missing simulator trackers")
                    return
                initial_board = board
                previous_board = board
                last_position = subject.global_position
                last_heading = head.global_basis.z
                origin_node = subject
                tour_start = now
                process_frame.connect(controller_samples)
            var tap = StereoTap.new()
            tap.read = read_views
            var compositor = head.compositor.duplicate() if head.compositor else Compositor.new()
            var effects = compositor.compositor_effects
            effects.append(tap)
            compositor.compositor_effects = effects
            head.compositor = compositor
    if not finished:
        fail(evidence)
