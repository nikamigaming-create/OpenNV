extends SceneTree

func _initialize():
    call_deferred("exercise")
    create_timer(120.0).timeout.connect(func(): fail("timeout"))

func fail(message):
    push_error("OPENNV_PICKER_FAIL " + message)
    quit(5)

func settle():
    for frame in range(4):
        await process_frame

func click(launcher, target):
    await settle()
    var button = launcher.find_child(target, true, false)
    if not button or not button.is_visible_in_tree() or button.disabled or not root.get_visible_rect().encloses(button.get_global_rect()):
        fail("button unavailable " + target + " " + str(button.get_global_rect() if button else "-"))
        return false
    var position = button.get_global_rect().get_center()
    var motion = InputEventMouseMotion.new()
    motion.position = position
    root.push_input(motion, true)
    await process_frame
    if root.gui_get_hovered_control() != button:
        fail("pointer missed " + target)
        return false
    for pressed in [true, false]:
        var event = InputEventMouseButton.new()
        event.position = position
        event.button_index = MOUSE_BUTTON_LEFT
        event.pressed = pressed
        root.push_input(event, true)
        await process_frame
    return true

func exercise():
    var args = OS.get_cmdline_user_args()
    if DisplayServer.get_name() != "headless" or not "--launcher" in args or not "--profile-root" in args:
        quit(2)
        return
    var profile = args[args.find("--profile-root") + 1]
    if not profile.is_absolute_path() or not profile.get_file().begins_with("opennv-profile-"):
        fail("requires isolated launcher profile")
        return
    root.size = Vector2i(1280, 720)
    if change_scene_to_file("res://main.tscn") != OK:
        quit(3)
        return
    await settle()
    var launcher = root.find_child("OpenNVGodotLauncher", true, false)
    if not launcher:
        fail("missing game picker")
        return
    if not launcher.find_child("LauncherInterface", true, false).is_visible_in_tree():
        for pressed in [true, false]:
            var key = InputEventKey.new()
            key.keycode = KEY_F2
            key.physical_keycode = KEY_F2
            key.pressed = pressed
            root.push_input(key, true)
            await process_frame
    var game = OS.get_environment("OPENNV_PICKER_GAME")
    var mode = OS.get_environment("OPENNV_PICKER_MODE")
    if not await click(launcher, "Campaign_" + game):
        return
    await settle()
    for route in ["first-person", "hex-tactical", "openxr", "openxr-hex"]:
        var button = launcher.find_child("Presentation_" + route, true, false)
        if not button or not button.is_visible_in_tree() or button.disabled != (route in ["openxr", "openxr-hex"]):
            fail("unexpected availability " + game + " " + route)
            return
    if not await click(launcher, "Presentation_" + mode):
        return
    var mo2 = launcher.find_child("TogglePortableProfile", true, false)
    if mo2.is_visible_in_tree() != (game in ["fallout3", "newvegas"]):
        fail("profile eligibility")
        return
    print("OPENNV_PICKER_SELECTED game=", game, " mode=", mode)
    if not await click(launcher, "LaunchSelectedWorld"):
        return
    if game in ["newvegas", "fallout3"]:
        while true:
            await process_frame
            var canvas = root.get_node_or_null("OpenNV/NativeLiveMenu/StartMenu/SourceCanvas")
            if canvas and canvas.is_visible_in_tree() and not canvas.get_node("sNew").disabled:
                print("OPENNV_PICKER_TITLE_READY game=", game, " mode=", mode)
                quit(0)
                return
            if is_instance_valid(launcher) and launcher.is_visible_in_tree():
                fail("launch returned to picker")
                return
