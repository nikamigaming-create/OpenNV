using System.Globalization;
using Godot;
using OpenNV.Runtime.Campaigns.Tactics;
using OpenNV.Runtime.Campaigns.Tactics.Bodies;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.Scenery;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Cuts a mission of an owned Fallout Tactics into sectors and photographs each: as the game painted it, as it is now from the same side, and as
/// somebody sees it who stands there. The three lie beside each other in one picture. A table lists the sectors for whoever judges them.
/// Arguments: install folder, New Vegas data folder, mission, folder for pictures, and then the sectors as COLUMN,ROW
/// or, where houses stand over cellars, as COLUMN,ROW,LOWEST FLOOR. Without any, all of them. "paint" photographs the writing on the actual walls instead.
/// </summary>
public sealed partial class TacticsGridAudit : Node3D
{
    // How long the side of a sector is, in metres.
    private const float Side = 24;
    private const float EyeHeight = 1.65f;
    private const int Settling = 8;

    private static readonly Vector2I View = new(800, 600);

    private readonly Camera3D _camera = new() { Near = .1f, Far = 4000 };
    private readonly List<string> _rows = [];
    private TacticsWorld _painted = null!, _made = null!;
    private TacticsGridSight _sight = null!;

    public override async void _Ready()
    {
        try
        {
            var arguments = OS.GetCmdlineUserArgs();
            var (mission, folder) = (arguments[2], arguments[3]);
            var travel = arguments.ElementAtOrDefault(4) == "track";
            if (!travel) GetWindow().Size = View;
            using var install = new TacticsInstall(arguments[0]);
            var content = new TacticsContent(install);
            using var maker = new TacticsBodyMaker(content, arguments[1]);
            var file = content.Mission(mission).File;
            var paint = Furnish(install, file, maker);
            if (travel)
            {
                _made.Show(false, null);
                _made.ShowSky(true);
                await RegionalCamera.Run(folder, _camera, Vector3.Zero);
            }
            else if (arguments.ElementAtOrDefault(4) == "paint") await Paint(paint, folder);
            else
            {
                _sight = new(file.Map);
                var sectors = arguments.Length > 4 ? arguments[4..].Select(Sector) : _sight.Sectors(Side).Select(sector => (sector, int.MinValue));
                foreach (var (sector, least) in sectors)
                {
                    _sight.Least = least;
                    await Photograph(sector, folder);
                }
                File.WriteAllLines(Path.Combine(folder, "sectors.csv"), _rows.Prepend("sector,frame ms,draws,stood,eye x,eye y,eye z"));
            }
            foreach (var what in maker.StillMissing) GD.Print($"TACTICS_GRID_MISSING {what}");
            GD.Print("TACTICS_GRID_PASS");
            GetTree().Quit();
        }
        catch (Exception error)
        {
            GD.PushError($"TACTICS_GRID_FAILED {error}");
            GetTree().Quit(1);
        }
        finally
        {
            // Swap deliberately leaves one representation off the tree. On failure this can be either one.
            foreach (var node in new Node?[] { _painted, _made, _camera })
                if (node is not null && GodotObject.IsInstanceValid(node) && node.GetParent() is null) node.Free();
        }
    }

    private static (Vector2I Place, int Least) Sector(string word)
    {
        var parts = word.Split(',');
        int Number(int at) => int.Parse(parts[at], CultureInfo.InvariantCulture);
        return (new(Number(0), Number(1)), parts.Length > 2 ? Number(2) : int.MinValue);
    }

    private TacticsWallPaint Furnish(TacticsInstall install, TacticsMission mission, TacticsBodyMaker maker)
    {
        var table = TacticsSceneryTable.Read(Godot.FileAccess.GetFileAsBytes("res://" + TacticsSceneryTable.Path));
        var began = Time.GetTicksMsec();
        _painted = new(TacticsWorld.Prepare(install, mission, null));
        var scene = TacticsWorld.Prepare(install, mission, table);
        _made = new(scene);
        GD.Print($"TACTICS_GRID_READ {Time.GetTicksMsec() - began} ms");
        AddChild(_camera);
        AddChild(_made);
        foreach (var step in _made.Furnish(maker))
        {
            var start = Time.GetTicksMsec();
            step();
            if (Time.GetTicksMsec() - start > 100) GD.Print($"TACTICS_GRID_SLOW_STEP {Time.GetTicksMsec() - start} ms");
        }
        GD.Print($"TACTICS_GRID_FURNISHED {Time.GetTicksMsec() - began} ms");
        var detail = scene.Scenery!;
        GD.Print($"TACTICS_GRID_TERRAIN layers={detail.Land.Stuffs.Count} materials={string.Join(",", detail.Land.Stuffs)}");
        var marks = detail.Masonry.Paint.Marks.ToArray();
        var hanging = marks.Count(mark => mark.Surface.Corners.Count == 0);
        var attached = marks.Count(mark => detail.ModelPaint.Pending(mark.Placed) && mark.Surface.Corners.Count > 0);
        GD.Print($"TACTICS_GRID_SURFACES marks={marks.Length} onModels={attached} unsupported={hanging} " +
            $"bowls={detail.Land.Craters.Count} parts={detail.Land.Craters.Pieces} unjoined={detail.Land.Craters.Pending.Count()}");
        return detail.Masonry.Paint;
    }

    private async Task Paint(TacticsWallPaint paint, string folder)
    {
        _made.Show(false, null);
        _made.ShowSky(true);
        var number = 0;
        foreach (var mark in paint.Marks)
        {
            if (mark.Surface.Corners.Count == 0) continue;
            var bounds = new Aabb(mark.Surface.Corners[0], Vector3.Zero);
            foreach (var vertex in mark.Surface.Corners) bounds = bounds.Expand(vertex);
            var normal = mark.Surface.Normals[0];
            var distance = Math.Max(1.5f, bounds.Size.Length() * 1.3f);
            var target = bounds.GetCenter();
            _camera.Fov = 55;
            _camera.LookAtFromPosition(target + distance * normal.Rotated(Vector3.Up, .21f), target);
            using var view = await Shot();
            if (view.SaveJpg(Path.Combine(folder, $"mark-{++number:00}.jpg"), .92f) != Error.Ok) throw new IOException("The picture could not be written.");
            GD.Print($"TACTICS_GRID_MARK {number} tile={mark.Placed.Tile} at={mark.Placed.From} triangles={mark.Surface.Corners.Count / 3}");
        }
        GD.Print($"TACTICS_GRID_PAINT {number}/{paint.Marks.Count()}");
    }

    private async Task Photograph(Vector2I sector, string folder)
    {
        var name = $"{sector.X:00}-{sector.Y:00}" + (_sight.Least == int.MinValue ? "" : $"-{_sight.Least}");
        var middle = _sight.Ground(new Vector2(sector.X + .5f, sector.Y + .5f) * Side);
        var back = new Vector3(0, Mathf.Sin(Mathf.DegToRad(52)), Mathf.Cos(Mathf.DegToRad(52))).Rotated(Vector3.Up, -Mathf.Pi / 4);
        _camera.Fov = 40;
        _camera.LookAtFromPosition(middle + back * 40, middle);
        // Houses are cut open a little above whoever would stand there.
        var cut = middle.Y + 2.6f;
        Swap(_painted, _made);
        _painted.ShowSky(false);
        _painted.Show(true, cut);
        using var original = await Shot();
        Swap(_made, _painted);
        _made.ShowSky(false);
        _made.Show(true, cut);
        using var above = await Shot();
        _made.Show(false, null);
        _made.ShowSky(true);
        var (eye, way, stood) = _sight.Best(new Rect2(new Vector2(sector.X, sector.Y) * Side, Vector2.One * Side), EyeHeight);
        if (!stood) GD.Print($"TACTICS_GRID_NO_FOOTHOLD {sector}");
        eye = _made.Ground(eye - Vector3.Up * EyeHeight) + Vector3.Up * EyeHeight;
        _camera.Fov = 60;
        _camera.LookAtFromPosition(eye, eye + way + Vector3.Down * .08f);
        var began = Time.GetTicksUsec();
        using var inside = await Shot();
        var took = (Time.GetTicksUsec() - began) / 1000f / (Settling + 1);
        _made.ShowSky(false);
        using var all = Image.CreateEmpty(View.X * 3, View.Y, false, Image.Format.Rgb8);
        Image[] three = [original, above, inside];
        for (var one = 0; one < three.Length; one++) all.BlitRect(three[one], new(Vector2I.Zero, View), new(View.X * one, 0));
        all.Resize(View.X * 3 * 3 / 4, View.Y * 3 / 4, Image.Interpolation.Lanczos);
        if (all.SaveJpg(Path.Combine(folder, $"{name}.jpg"), .88f) != Error.Ok) throw new IOException("The picture could not be written.");
        _rows.Add(string.Create(CultureInfo.InvariantCulture, $"{name},{took:f1},{Performance.GetMonitor(Performance.Monitor.RenderTotalDrawCallsInFrame)},{stood},{eye.X:f2},{eye.Y:f2},{eye.Z:f2}"));
    }

    private void Swap(TacticsWorld shown, TacticsWorld hidden)
    {
        if (hidden.GetParent() is not null) RemoveChild(hidden);
        if (shown.GetParent() is null) AddChild(shown);
    }

    private async Task<Image> Shot()
    {
        for (var picture = 0; picture < Settling; picture++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        var image = GetViewport().GetTexture().GetImage();
        image.Convert(Image.Format.Rgb8);
        if (image.GetSize() != View) image.Resize(View.X, View.Y);
        return image;
    }
}
