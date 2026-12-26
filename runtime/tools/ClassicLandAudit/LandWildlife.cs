using System.Globalization;
using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Tools;

public sealed partial class ClassicLandAudit
{
    /// <summary>
    /// "wildlife:seconds:x,y;x,y" films the animals of the land on the way between spots of its map. A picture is kept every
    /// three seconds; Godot's own movie writer makes the film.
    /// </summary>
    private async Task Wildlife(ClassicCountry country, string folder, string asked)
    {
        var parts = asked.Split(':');
        var length = double.Parse(parts[1], CultureInfo.InvariantCulture);
        Vector2[] spots = [.. parts[2].Split(';').Select(spot => spot.Split(',')).Select(at => new Vector2(float.Parse(at[0], CultureInfo.InvariantCulture), float.Parse(at[1], CultureInfo.InvariantCulture)))];
        country.Anchor(spots[0], Vector3.Zero);
        Vector3[] places = [.. spots.Select(country.Scene)];
        country.Look(places[0]);
        country.Finish();
        var start = places[0] + new Vector3(0, 40, 0);
        var view = new Camera3D { Fov = 55, Far = 9000 };
        AddChild(view);
        view.MakeCurrent();
        (Vector2 At, float Wide, float Top)[] plants = [];
        var plantsAt = Vector3.Inf;
        var camera = new WildlifeCamera(start, start + (places[1 % places.Length] - places[0]).Normalized() * 40, places, Animals, Floor, Open);
        var kept = 0;
        for (var seconds = 0.0; seconds < length;)
        {
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            var delta = Math.Min(.1, GetProcessDeltaTime());
            seconds += delta;
            if (view.GlobalPosition.DistanceTo(plantsAt) > 30)
            {
                plantsAt = view.GlobalPosition;
                plants = [.. country.Growth.Standing().Where(plant => plant.Place.Origin.DistanceTo(plantsAt) < 110).Select(plant => (plant.Place * plant.Shape.GetAabb()))
                    .Select(box => (Flat(box.GetCenter()), Math.Max(box.Size.X, box.Size.Z) / 2, box.End.Y))];
            }
            var (eye, look) = camera.Advance((float)delta);
            view.LookAtFromPosition(eye, look);
            country.Look(eye);
            if (seconds < kept * 3) continue;
            using var shot = GetViewport().GetTexture().GetImage();
            shot.SaveJpg(Path.Combine(folder, $"wild-{kept++:000}.jpg"), .85f);
        }
        var life = country.Wildlife.Life;
        GD.Print($"OPENNV_CLASSIC_WILDLIFE_PASS kinds={string.Join(", ", camera.Kinds)} awake={life.Awake.Count()} kills={life.Kills}");

        static Vector2 Flat(Vector3 at) => new(at.X, at.Z);

        float Floor(Vector3 at, float _) => plants.Where(plant => plant.At.DistanceTo(Flat(at)) < plant.Wide + .8f).Select(plant => plant.Top).Append(country.Foot(at).Y).Max();

        bool Open(Vector3 eye, Vector3 at) => Enumerable.Range(1, 9).Select(part => eye.Lerp(at, part / 10f)).All(point => country.Foot(point).Y < point.Y) && plants.All(plant => Geometry2D.GetClosestPointToSegment(plant.At, Flat(eye), Flat(at)).DistanceTo(plant.At) > plant.Wide * .8f);

        Sighting[] Animals(Vector3 eye) =>
        [
            .. country.Wildlife.Shown.Where(row => row.Body.GlobalPosition.DistanceTo(eye) < WildlifeCamera.Sight).Select(row => new Sighting(row.Animal, row.Animal.Record.Kind.Art,
                row.Body.GlobalPosition, row.Animal.Record.Kind.Girth * 1.6f, row.Animal.Speed > 0,
                row.Animal.Deed is ClassicDeed.Bite or ClassicDeed.Hurt or ClassicDeed.Fall || row.Animal.Deed == ClassicDeed.Run, !row.Animal.Alive)),
        ];
    }
}
