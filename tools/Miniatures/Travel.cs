using Godot;

public partial class Atlas
{
    private static List<Landscape>? catalog;
    private static int nextWorld = -1;
    private static string? nextPlace;
    private bool roaming;
    private float speed = 1;
    private PanelContainer menu = null!;
    private LineEdit search = null!;
    private ItemList destinations = null!;
    private readonly List<(int Map, string Place)> choices = [];

    private void VerifyControls(Landscape world)
    {
        Filter("");
        if (choices.Count == 0) throw new InvalidDataException("Empty destination picker");
        GD.Print($"Destinations {choices.Count}");
        Filter(choices[0].Place);
        if (choices.Count == 0) throw new InvalidDataException("Search");
        _UnhandledInput(new InputEventKey { Pressed = true, Keycode = Key.End });
        Frame();
        var start = camera.Transform;
        _UnhandledInput(new InputEventKey { Pressed = true, Keycode = Key.F });
        _UnhandledInput(new InputEventMouseMotion { Relative = new(90, 25) });
        if (!roaming || camera.Transform == start) throw new InvalidDataException("Free look");
        MoveCamera(Vector3.Right, 1, .1);
        if (camera.Position.X <= start.Origin.X) throw new InvalidDataException("Free flight");
        if (current != null)
        {
            var nearby = world.Tiles.Keys.FirstOrDefault(c =>
                new Vector2(c.X + .5f, c.Y + .5f).DistanceTo(loadedCenter) is > 1.1f and < 1.8f);
            if (world.Tiles.ContainsKey(nearby))
            {
                Page(new Vector2(nearby.X + .5f, nearby.Y + .5f));
                int radius = detailRadius ?? 3;
                var origin = new Vector2I(Mathf.RoundToInt(loadedCenter.X), Mathf.RoundToInt(loadedCenter.Y));
                for (int x = -radius; x < radius; ++x)
                    for (int y = -radius; y < radius; ++y)
                        if (!chunks.ContainsKey(origin + new Vector2I(x, y))) throw new InvalidDataException("Cell paging");
            }
        }
        _UnhandledInput(new InputEventKey { Pressed = true, Keycode = Key.R });
        if (roaming || seconds != 0) throw new InvalidDataException("Replay");
        GD.Print("Travel controls passed");
    }

    private void MakeMenu()
    {
        menu = new PanelContainer { Visible = false, Position = new(30, 26), Size = new(540, 400) };
        AddChild(menu);
        var box = new VBoxContainer();
        menu.AddChild(box);
        box.AddChild(new Label { Text = "   DESTINATIONS     /     Enter to fly     ·     Esc to close" });
        search = new LineEdit { PlaceholderText = "Search by place or worldspace…" };
        box.AddChild(search);
        destinations = new ItemList { SizeFlagsVertical = Control.SizeFlags.ExpandFill };
        box.AddChild(destinations);
        box.AddChild(new Label { Text = "   F   Free flight     WASD   Move     Q/E   Height     Shift   Fast" });
        search.TextChanged += Filter;
        search.TextSubmitted += _ => Travel(0);
        destinations.ItemActivated += Travel;
        GetWindow().Title = "OpenNV Miniatures    /    M  Destinations     F  Fly     R  Replay     End  Town";
    }

    private void Filter(string query)
    {
        destinations.Clear();
        choices.Clear();
        for (int i = 0; i < catalog!.Count; i++)
        {
            var world = catalog[i];
            foreach (var (name, point) in world.Places.OrderBy(p => p.Key))
            {
                if (!world.Tiles.ContainsKey((Mathf.FloorToInt(point.X), Mathf.FloorToInt(point.Y)))) continue;
                string line = $"{name}     ·     {world.Name}";
                if (!line.Contains(query, StringComparison.OrdinalIgnoreCase)) continue;
                choices.Add((i, name));

            }
        }
        int Rank(string place)
        {
            if (query.Length == 0) return 0;
            if (place.Equals(query, StringComparison.OrdinalIgnoreCase)) return 0;
            if (place.Equals(query + "World", StringComparison.OrdinalIgnoreCase)) return 1;
            if (place.StartsWith(query, StringComparison.OrdinalIgnoreCase)) return 2;
            return place.Contains(query, StringComparison.OrdinalIgnoreCase) ? 3 : 4;
        }
        choices.Sort((a, b) =>
        {
            int rank = Rank(a.Place).CompareTo(Rank(b.Place));
            return rank != 0 ? rank : StringComparer.OrdinalIgnoreCase.Compare(a.Place, b.Place);
        });
        foreach (var (index, name) in choices)
            destinations.AddItem($"{name}     ·     {catalog[index].Name}");
        if (choices.Count > 0) destinations.Select(0);
    }

    private void Travel(long index)
    {
        if (index < 0 || index >= choices.Count) return;
        (nextWorld, nextPlace) = choices[(int)index];
        if (GetTree().ReloadCurrentScene() != Error.Ok) throw new InvalidOperationException("Scene reload failed");
    }

    private void SetRoaming(bool value)
    {
        roaming = value;
        if (value)
        {
            camera.Near = .001f * mapScale;
            camera.Far = 48 * mapScale;
            camera.Fov = 65;
        }
        else
        {
            camera.Fov = 19;
            var start = new Vector2(focus.X, -focus.Z);
            if (start.DistanceTo(loadedCenter) > .5f) Page(start);
        }
        Input.MouseMode = value ? Input.MouseModeEnum.Captured : Input.MouseModeEnum.Visible;
    }

    private void Fly(double delta)
    {
        static int Axis(Key plus, Key minus) => (Input.IsKeyPressed(plus) ? 1 : 0) - (Input.IsKeyPressed(minus) ? 1 : 0);
        var movement = camera.Basis * new Vector3(Axis(Key.D, Key.A), 0, Axis(Key.S, Key.W)) +
            Vector3.Up * Axis(Key.E, Key.Q);
        float rate = Input.IsKeyPressed(Key.Shift) ? 6 : .35f;
        MoveCamera(movement, rate, delta);
    }

    private void MoveCamera(Vector3 movement, float rate, double delta)
    {
        camera.Position += movement.Normalized() * (float)Math.Min(delta, .1) * rate * speed;
        var point = new Vector2(camera.Position.X, -camera.Position.Z);
        CenterTerrain(point);
        var cell = (Mathf.FloorToInt(point.X), Mathf.FloorToInt(point.Y));
        if (current != null && current.Tiles.TryGetValue(cell, out var heights))
        {
            float altitude = Mathf.Max(0, camera.Position.Y - heights[heights.Length / 2]);
            camera.Near = Mathf.Clamp(altitude * .025f, .001f, .1f) * mapScale;
            camera.Far = (48 + altitude * 3) * mapScale;
            if (point.DistanceTo(loadedCenter) > .6f && altitude < 2.5f) Page(point);
        }
    }

    public override void _Input(InputEvent e)
    {
        if (!ready || encoder != null || e is not InputEventKey { Pressed: true, Echo: false } key) return;
        if (menu.Visible && key.Keycode == Key.Escape)
        {
            menu.Hide();
            if (microphone != null) microphone.StreamPaused = false;
            SetRoaming(roaming);
            GetViewport().SetInputAsHandled();
        }
        else if (!menu.Visible && key.Keycode == Key.M)
        {
            Input.MouseMode = Input.MouseModeEnum.Visible;
            if (microphone != null) microphone.StreamPaused = true;
            menu.Show();
            menu.MoveToFront();
            search.Clear();
            Filter("");
            search.GrabFocus();
            GetViewport().SetInputAsHandled();
        }
    }
}
