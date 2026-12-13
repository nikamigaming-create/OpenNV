extends SceneTree

func _initialize():
    call_deferred("exercise")
    create_timer(120.0).timeout.connect(func(): fail("timeout"))

func fail(message):
    push_error("OPENNV_START_MENU_FAIL " + message)
    quit(5)

func click(control):
    await process_frame
    var position = control.get_global_rect().get_center()
    var motion = InputEventMouseMotion.new()
    motion.position = position
    root.push_input(motion, true)
    await process_frame
    var hovered = root.gui_get_hovered_control()
    print("OPENNV_MENU_INPUT ", control.name, " target=", hovered.name if hovered else "none", " center=", position, " root=", root.size)
    for pressed in [true, false]:
        var event = InputEventMouseButton.new()
        event.position = position
        event.button_index = MOUSE_BUTTON_LEFT
        event.pressed = pressed
        root.push_input(event, true)
        await process_frame
    await process_frame

func cancel():
    for pressed in [true, false]:
        var event = InputEventKey.new()
        event.keycode = KEY_ESCAPE
        event.physical_keycode = KEY_ESCAPE
        event.pressed = pressed
        root.push_input(event, true)
        await process_frame
    await process_frame

func exercise():
    var args = OS.get_cmdline_user_args()
    if DisplayServer.get_name() != "headless" or "--new-game" in args or not "--settings-path" in args or not "--headless-live" in args:
        quit(2)
        return
    var path = args[args.find("--settings-path") + 1]
    if not path.is_absolute_path() or FileAccess.file_exists(path) or not path.get_base_dir().get_file().begins_with("opennv-profile-"):
        fail("requires fresh temporary settings")
        return
    root.size = Vector2i(1280, 720)
    if change_scene_to_file("res://main.tscn") != OK:
        quit(3)
        return
    var deadline = Time.get_ticks_msec() + 90000
    var canvas
    while Time.get_ticks_msec() < deadline:
        await process_frame
        canvas = root.get_node_or_null("OpenNV/NativeLiveMenu/StartMenu/SourceCanvas")
        if canvas and canvas.is_visible_in_tree():
            break
    if not canvas or not canvas.is_visible_in_tree() or canvas.get_node("sNew").disabled:
        push_error("Start menu did not become interactive")
        quit(4)
        return
    print("OPENNV_START_MENU_READY")
    if not canvas.get_node("sContinue").disabled or not canvas.get_node("sNew").has_focus():
        fail("fresh session did not focus New with Continue disabled")
        return
    await click(canvas.get_node("sSettings"))
    var options = root.find_child("OpenNVRuntimeSettings", true, false)
    if not options or not paused or canvas.is_visible_in_tree():
        fail("settings did not take focus")
        return
    var scale = options.find_child("MouseSensitivityScale", true, false)
    var apply = options.find_child("ApplyRuntimeSettings", true, false)
    scale.text = "NaN"
    await click(apply)
    if FileAccess.file_exists(path):
        fail("invalid input was saved")
        return
    var up = options.find_child("IncreaseSensitivity", true, false)
    await click(up)
    await click(options.find_child("DecreaseSensitivity", true, false))
    for i in range(5):
        await click(up)
    await click(apply)
    if not FileAccess.file_exists(path) or JSON.parse_string(FileAccess.get_file_as_string(path)).mouseSensitivityScale != 1.5:
        fail("apply did not save sensitivity")
        return
    await click(options.find_child("CloseRuntimeSettings", true, false))
    if paused or not canvas.get_node("sSettings").has_focus():
        fail("settings did not return to title")
        return
    await click(canvas.get_node("sSettings"))
    options = root.find_child("OpenNVRuntimeSettings", true, false)
    if not options or options.find_child("MouseSensitivityScale", true, false).text != "1.5":
        fail("settings reopened with stale value")
        return
    await click(options.find_child("RestoreRuntimeSettings", true, false))
    await cancel()
    if paused or JSON.parse_string(FileAccess.get_file_as_string(path)).mouseSensitivityScale != 1.0:
        fail("restore and cancel failed")
        return
    print("OPENNV_TITLE_SETTINGS_PASS")
    await click(canvas.get_node("sCrew"))
    if not root.find_child("CreditsMenu", true, false) or canvas.is_visible_in_tree():
        fail("credits did not open")
        return
    await cancel()
    if not canvas.get_node("sCrew").has_focus():
        fail("credits did not restore focus")
        return
    await click(canvas.get_node("sDownloads"))
    var addons = root.find_child("ActiveAddons", true, false)
    if not addons or canvas.is_visible_in_tree():
        fail("downloads did not open")
        return
    var count = addons.get_child_count()
    if count != int(OS.get_environment("OPENNV_EXPECT_ADDONS")):
        fail("unexpected active DLC count " + str(count))
        return
    await cancel()
    if not canvas.get_node("sDownloads").has_focus():
        fail("downloads did not restore focus")
        return
    await click(canvas.get_node("sLoad"))
    if not paused or not root.find_child("SessionMenu", true, false):
        fail("save browser did not open")
        return
    await cancel()
    if paused or not canvas.get_node("sLoad").has_focus():
        fail("save browser did not release input")
        return
    await click(canvas.get_node("sNew"))
    if not canvas.has_node("confirm_container") or not canvas.get_node("sNew").disabled:
        fail("new game did not request confirmation")
        return
    await cancel()
    if canvas.has_node("confirm_container") or not canvas.get_node("sNew").has_focus():
        fail("new game cancel failed")
        return
    var first_id = canvas.get_instance_id()
    if reload_current_scene() != OK:
        fail("title scene reload rejected")
        return
    canvas = null
    while Time.get_ticks_msec() < deadline:
        await process_frame
        canvas = root.get_node_or_null("OpenNV/NativeLiveMenu/StartMenu/SourceCanvas")
        if canvas and canvas.is_visible_in_tree():
            break
    if not canvas or canvas.get_instance_id() == first_id or not canvas.get_node("sNew").has_focus():
        fail("title did not rebuild")
        return
    await click(canvas.get_node("sDownloads"))
    var rebuilt = root.find_child("ActiveAddons", true, false)
    if not rebuilt or rebuilt.get_child_count() != count:
        fail("rebuilt menu lost active add-ons")
        return
    await click(root.find_child("DownloadsMenu", true, false).find_child("Back", true, false))
    if not canvas.get_node("sDownloads").has_focus():
        fail("rebuilt title did not restore focus")
        return
    print("OPENNV_START_MENU_PASS addons=", count, " campaign=false rebuilt=true")
    quit(0)
