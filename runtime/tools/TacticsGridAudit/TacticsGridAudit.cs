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
/// Arguments: install folder, New Vegas data folder, mission, folder for pictures, and then the sectors as COLUMN,ROW. Without any, all of them.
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
            GetWindow().Size = View;
            using var install = new TacticsInstall(arguments[0]);
            var content = new TacticsContent(install);
            using var maker = new TacticsBodyMaker(content, arguments[1]);
            var file = content.Mission(mission).File;
            Furnish(install, file, maker);
            _sight = new(file.Map);
            var sectors = arguments.Length > 4 ? arguments[4..].Select(Sector) : _sight.Sectors(Side);
            foreach (var sector in sectors) await Photograph(sector, folder);
            File.WriteAllLines(Path.Combine(folder, "sectors.csv"), _rows.Prepend("sector,frame ms,draws"));
            foreach (var what in maker.StillMissing) GD.Print($"TACTICS_GRID_MISSING {what}");
            GD.Print("TACTICS_GRID_PASS");
            GetTree().Quit();
        }
        catch (Exception error)
        {
            GD.PushError($"TACTICS_GRID_FAILED {error}");
            GetTree().Quit(1);
        }
    }

    private static Vector2I Sector(string word)
    {
        var parts = word.Split(',');
        return new(int.Parse(parts[0], CultureInfo.InvariantCulture), int.Parse(parts[1], CultureInfo.InvariantCulture));
    }

    private void Furnish(TacticsInstall install, TacticsMission mission, TacticsBodyMaker maker)
    {
        var table = TacticsSceneryTable.Read(Godot.FileAccess.GetFileAsBytes("res://" + TacticsSceneryTable.Path));
        var began = Time.GetTicksMsec();
        _painted = new(TacticsWorld.Prepare(install, mission, null));
        _made = new(TacticsWorld.Prepare(install, mission, table));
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
    }

    private async Task Photograph(Vector2I sector, string folder)
    {
        var middle = _sight.Ground(new Vector2(sector.X + .5f, sector.Y + .5f) * Side);
        var back = new Vector3(0, Mathf.Sin(Mathf.DegToRad(52)), Mathf.Cos(Mathf.DegToRad(52))).Rotated(Vector3.Up, -Mathf.Pi / 4);
        _camera.Fov = 40;
        _camera.LookAtFromPosition(middle + back * 40, middle);
        // Houses are cut open a little above whoever would stand there.
        var cut = middle.Y + 2.6f;
        Swap(_painted, _made);
        _painted.Show(true, cut);
        using var original = await Shot();
        Swap(_made, _painted);
        _made.Show(true, cut);
        using var above = await Shot();
        _made.Show(false, null);
        _made.ShowSky(true);
        var (eye, way) = _sight.Best(new Rect2(new Vector2(sector.X, sector.Y) * Side, Vector2.One * Side), EyeHeight);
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
        if (all.SaveJpg(Path.Combine(folder, $"{sector.X:00}-{sector.Y:00}.jpg"), .88f) != Error.Ok) throw new IOException("The picture could not be written.");
        _rows.Add(string.Create(CultureInfo.InvariantCulture, $"{sector.X:00}-{sector.Y:00},{took:f1},{Performance.GetMonitor(Performance.Monitor.RenderTotalDrawCallsInFrame)}"));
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
