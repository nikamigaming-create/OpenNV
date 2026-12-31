extends SceneTree

# Samples a real OpenXR session through the game renderer. No hand injection,
# saved frames or physical headset claims.
func _initialize():
    call_deferred("exercise")
    create_timer(120.0).timeout.connect(func(): fail("timeout"))

func fail(message):
    push_error("OPENNV_XR_LAUNCH_FAIL " + message)
    quit(5)

func exercise():
    var args = OS.get_cmdline_user_args()
    if not "--profile-root" in args or not "--presentation" in args or not "--campaign" in args:
        quit(2)
        return
    var profile = args[args.find("--profile-root") + 1]
    if not profile.is_absolute_path() or not profile.get_file().begins_with("opennv-profile-") or args[args.find("--presentation") + 1] not in ["openxr", "openxr-hex"]:
        fail("requires isolated profile and OpenXR presentation")
        return
    var xr = XRServer.find_interface("OpenXR")
    if not xr or not xr.is_initialized():
        fail("runtime not initialized")
        return
    var game = args[args.find("--campaign") + 1]
    if change_scene_to_file("res://main.tscn") != OK:
        quit(3)
        return
    var evidence = {}
    var ready = 0
    var deadline = Time.get_ticks_msec() + 100000
    while Time.get_ticks_msec() < deadline:
        await RenderingServer.frame_post_draw
        var rig = root.find_child("NativeOpenXR", true, false)
        if not rig:
            continue
        var head = rig.find_child("TrackedHead", true, false)
        var left = rig.find_child("LeftGrip", true, false)
        var right = rig.find_child("RightGrip", true, false)
        var aim = rig.find_child("RightAim", true, false)
        var panel = rig.find_child("ReadableMenuSurface", true, false)
        var tracker = XRServer.get_tracker("head")
        var pose = tracker.get_pose("default") if tracker else null
        var size = xr.get_render_target_size()
        evidence = {
            "campaign": game, "presentation": args[args.find("--presentation") + 1], "views": xr.get_view_count(), "size": str(size),
            "current": head == root.get_camera_3d(), "stereo": root.use_xr,
            "head": pose != null and pose.has_tracking_data,
            "left": left.get_is_active() and left.get_has_tracking_data(),
            "right": right.get_is_active() and right.get_has_tracking_data(),
            "aim": aim.get_has_tracking_data(), "panel": panel.is_visible_in_tree(),
            "scale": XRServer.world_scale,
        }
        var classic = game in ["fallout-1", "fallout-2"]
        var expected = "ClassicCharacterSelection" if classic else "sNew"
        var action = root.find_child(expected, true, false)
        evidence.action = action != null and action.is_visible_in_tree() and not action.disabled
        var tracked = evidence.head and evidence.left and evidence.right and evidence.aim
        if tracked and evidence.action and evidence.current and evidence.stereo and evidence.views == 2 and evidence.panel and is_equal_approx(evidence.scale, 1.0) and size.x > 0 and size.y > 0:
            ready += 1
        else:
            ready = 0
        if ready >= 30:
            var image = rig.find_child("OriginalCanvas", true, false).get_texture().get_image()
            if not image or image.is_empty():
                fail("menu canvas has no drawable image")
                return
            var visible_samples = 0
            var min_light = 1.0
            var max_light = 0.0
            for y in range(0, image.get_height(), 8):
                for x in range(0, image.get_width(), 8):
                    var pixel = image.get_pixel(x, y)
                    if pixel.a > 0.5:
                        visible_samples += 1
                        var light = pixel.get_luminance()
                        min_light = min(light, min_light)
                        max_light = max(light, max_light)
            if visible_samples < 128 or max_light - min_light < 0.1:
                fail("empty or uniform XR menu")
                return
            evidence.visible_samples = visible_samples
            evidence.button = expected
            print("OPENNV_XR_LAUNCH_PASS simulator=true physical=false tracked_draws=", ready, " ", JSON.stringify(evidence))
            quit(0)
            return
    fail(JSON.stringify(evidence))
