using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>A town ahead whose map already stands where it will be entered.</summary>
internal sealed record ClassicTownAhead(ClassicCountryPlace Place, ClassicTravelStop Way, ClassicWorldPreview World, HashSet<int> Within);

/// <summary>
/// The player out in the open country: the same body, views, inventory and clock as on a map, walking or driving freely
/// over the land. The map left behind stays where it was, and the next one is walked into.
/// </summary>
internal sealed partial class ClassicPlayerController
{
    private const float Pace = 4.6f, Run = 9.5f, Steepest = 1.15f, Near = 240;
    private ClassicCountry? _country;
    private Vector3 _feet, _facing = Vector3.Forward;
    private Vector3? _goal;
    private Vector3 _push;
    private float _speed, _stride, _ring = -1;
    private Vector2 _counted;
    private Node3D? _car;
    private Node3D[] _wheels = [];
    private MeshInstance3D? _lattice;
    private Vector3 _latticeAt = Vector3.Inf;
    private ClassicCountryCompass? _compass;
    private HashSet<int> _within = [];
    private bool _asking, _left;
    private int _inner = -1;
    private ClassicCountryPlace? _here;
    internal bool Afield => _country is not null;
    internal Vector3 PlayerPlace => _position.GlobalPosition;
    internal Vector3 Facing => _facing;
    internal bool CountryDriving => _car is not null;
    /// <summary>Asked for the country around this map. Null keeps the world map as the only way out.</summary>
    internal Func<ClassicCountry?>? CountryWanted { get; set; }
    internal Func<ClassicCountryPlace, bool, (bool Over, ClassicTownAhead? Town)>? Approach { get; set; }
    internal event Action<ClassicTownAhead, int, Vector3>? TownReached;

    /// <summary>The floor of a map that is reached from its entrance without crossing its edge.</summary>
    internal static HashSet<int> Inside(ClassicMapLevel level, int elevation, int from, IReadOnlySet<int> walkable)
    {
        var edge = level.Objects.TopLevelObjects.Where(row => row.Elevation == elevation && Fallout1NativeObjectGraphReader.IsExitGrid(row.Prototype)).Select(row => row.Tile).ToHashSet();
        var within = new HashSet<int> { from };
        var pending = new Queue<int>(within);
        while (pending.TryDequeue(out var tile)) foreach (var next in ClassicHexGrid.Neighbors(tile)) if (walkable.Contains(next) && !edge.Contains(next) && within.Add(next)) pending.Enqueue(next);
        return within;
    }

    private bool StepOutside()
    {
        if (_country is not null || CountryWanted?.Invoke() is not { } country) return false;
        _here = country.PlaceAt(Player.WorldPosition);
        var at = _here?.At ?? (Player.WorldPosition is { } spot ? new Vector2(spot.X, spot.Y) : Vector2.Zero);
        Player.SetOut(((int)at.X, (int)at.Y));
        Player.Stop();
        if (_world.Outdoors)
        {
            _feet = _position.Position;
            var neighbor = Fo1HexMath.TileInDirection(Player.Tile, Player.Rotation);
            _facing = neighbor < 0 ? Vector3.Forward : (Fo1HexMath.Center(neighbor) - Fo1HexMath.Center(Player.Tile)).Normalized();
            _within = _inner < 0 ? [] : Inside(Player.Level, Player.Elevation, _inner, Player.Walkable);
        }
        else
        {
            // Out of the ground into the light, a few steps before the way in.
            _world.GoOutside(this);
            _within = [];
            var opens = _here?.Opens ?? Vector2.Down;
            country.Visible = true;
            country.ProcessMode = ProcessModeEnum.Inherit;
            country.Lay(_here, at, false);
            _facing = new Vector3(opens.X, 0, opens.Y);
            _feet = country.Foot(ClassicCountry.Middle + _facing * 9);
            if (_world.Camera.FirstPerson) _world.Camera.EnterFirstPerson(_feet, _facing);
        }
        Begin(country);
        return true;
    }

    /// <summary>Goes on from where a game was saved out in the country.</summary>
    internal void Resume(ClassicCountry country, Vector2 at)
    {
        _world.GoOutside(this);
        country.Visible = true;
        country.ProcessMode = ProcessModeEnum.Inherit;
        country.Lay(null, at, false);
        country.Clear(null);
        _feet = country.Foot(country.Scene(at));
        Begin(country);
        if (_world.Camera.FirstPerson) _world.Camera.EnterFirstPerson(_feet, _facing);
    }

    private void Begin(ClassicCountry country)
    {
        _country = country;
        _goal = null;
        _speed = 0;
        _left = false;
        _counted = country.MapPoint(_world.ToGlobal(_feet));
        _hover.Visible = false;
        _pendingLoot = null;
        _pendingUse = null;
        _world.QuietGrid(true);
        _compass = new ClassicCountryCompass();
        Hud.GetParent().AddChild(_compass);
        _compass.Configure(_art, Player, country);
        if (Player.Progress.Driving) Board();
        Hud.Message(Player.Progress.Driving ? "You drive out into the wastes. M opens the map." : "You walk out into the wastes. M opens the map.");
        Stand(0);
    }

    private void Board()
    {
        _car = NativeHold.Keep(GD.Load<PackedScene>("res://assets/classic/vehicles/highwayman_whole.glb")).Instantiate<Node3D>();
        AddChild(_car);
        foreach (var part in _car.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>())
        {
            part.MaterialOverride = ClassicWorldDrive.Paint;
            part.Layers = ClassicWorldPreview.PresentationLayer;
        }
        _wheels = [.. _car.FindChildren("wheel*", "Node3D", true, false).Cast<Node3D>()];
    }

    /// <summary>The land and everything on it was moved, the map left behind with it.</summary>
    internal void Moved(Vector3 by)
    {
        _world.Position += by;
        _latticeAt = Vector3.Inf;
    }

    internal string Hindrance(Vector3 toward)
    {
        var to = _feet + toward.Normalized() * .4f;
        var scene = _world.ToGlobal(to);
        var at = _country!.MapPoint(scene);
        return $"dry={_country.Map.Dry(at)} thing={_country.Blocks(at, .35f)} climb={(_country.Map.HeightAt(at) - _country.Map.HeightAt(_country.MapPoint(_world.ToGlobal(_feet)))) / .4f:f2} " +
            $"left={(Standing(to, out var tile) && !_world.Gone && _world.Outdoors ? _world.Navigation.Blocked.Contains(tile) : null)} ahead={(_ahead is { } town && Standing(scene, out var there) ? town.World.Navigation.Blocked.Contains(there) : null)} place={_ahead?.Place.Name} asking={_asking} left={_left} paused={GetTree().Paused}";
    }

    // A stretch of ground nobody can cross: too steep, under water, or with something solid on it.
    private bool Free(Vector3 from, Vector3 to, float girth)
    {
        var scene = _world.ToGlobal(to);
        var at = _country!.MapPoint(scene);
        var map = _country.Map;
        if (at.X < 6 || at.Y < 6 || at.X > map.Width - 7 || at.Y > map.Height - 7 || !map.Dry(at) || _country.Blocks(at, girth)) return false;
        var way = new Vector2(to.X - from.X, to.Z - from.Z).Length();
        if (way > .001f && (map.HeightAt(at) - map.HeightAt(_country.MapPoint(_world.ToGlobal(from)))) / way > Steepest) return false;
        // The walls and rocks of the map left behind, and of the one ahead.
        if (Standing(to, out var tile) && _world.Outdoors && !_world.Gone && Player.Walkable is var walkable && !walkable.Contains(tile) && _world.Navigation.Blocked.Contains(tile)) return false;
        if (!_world.Gone && _world.Gorge?.Open(to) == true || _ahead?.World.Gorge?.Open(scene) == true) return false;
        return _ahead is not { } town || town.Place.Under || !Standing(scene, out var there) || !town.World.Navigation.Blocked.Contains(there);
    }
    private static bool Standing(Vector3 at, out int tile)
    {
        tile = -1;
        if (at.X > .4f || at.X < -Fo1HexMath.Width * Fo1HexMath.ColumnSpacingMeters + .4f || at.Z < .5f || at.Z > Fo1HexMath.Height - 1) return false;
        tile = Fo1HexMath.NearestTile(at with { Y = 0 });
        return tile >= 0;
    }

    private ClassicTownAhead? _ahead;
    internal ClassicTownAhead? Ahead => _ahead;
    private void Wander(double seconds)
    {
        var country = _country!;
        var delta = (float)Math.Min(seconds, .1);
        var tracked = _trackedView;
        var eyes = _world.Camera.FirstPerson;
        Player.Doors.Advance(seconds);
        Player.Animations.Advance(seconds);
        PublishMessages();
        AnswerRequests(seconds);
        if (!IsInsideTree() || _left || _asking || GetTree().Paused) return;
        var input = _push;
        _push = Vector3.Zero;
        if (Presentation.FreeFlight.Active != _watched)
        {
            _watched = Presentation.FreeFlight.Active;
            _position.Visible = _watched || !eyes;
        }
        if (!tracked && !_watched)
        {
            var keys = new Vector3((Input.IsPhysicalKeyPressed(Key.D) ? 1 : 0) - (Input.IsPhysicalKeyPressed(Key.A) ? 1 : 0), 0, (Input.IsPhysicalKeyPressed(Key.S) ? 1 : 0) - (Input.IsPhysicalKeyPressed(Key.W) ? 1 : 0));
            if (keys != Vector3.Zero && (_car is null || !eyes)) keys = keys.Rotated(Vector3.Up, _world.Camera.Rotation.Y);
            input += keys;
            if (input != Vector3.Zero) _goal = null;
        }
        input.Y = 0;
        var before = _feet;
        if (_goal is { } goal)
        {
            var off = (goal - _feet) with { Y = 0 };
            if (off.Length() < (_car is null ? .15f : 3)) _goal = null; else input = off.Normalized();
        }
        if (_car is not null) Drive(input, delta, eyes && _goal is null && !tracked);
        else
        {
            _speed = input == Vector3.Zero ? 0 : (Input.IsPhysicalKeyPressed(Key.Shift) ? Run : Pace) * Math.Min(1, input.Length());
            if (_goal is { } near) _speed = Math.Min(_speed, near.DistanceTo(_feet) / Math.Max(delta, .001f));
            if (_speed > 0)
            {
                _facing = input.Normalized();
                if (!Slide(_facing * _speed * delta, .35f)) _goal = null;
            }
        }
        Stand(delta);
        var gone = _feet.DistanceTo(before);
        _stride += gone / 1.55f;
        if (!_watched) country.Look(_world.ToGlobal(_feet));
        if (country.Sites.Found(country.MapPoint(_world.ToGlobal(_feet))) is { } found) Hud.Message(found.Recipe.Story);
        March();
        if (_left || _asking || Hunted()) return;
        Arrive();
    }

    // Goes round what stands in the way when it can.
    private bool Slide(Vector3 step, float girth)
    {
        foreach (var turn in new[] { 0f, .5f, -.5f, 1.05f, -1.05f })
        {
            var to = _feet + step.Rotated(Vector3.Up, turn) * Mathf.Cos(turn);
            if (Free(_feet, to, girth))
            {
                _feet = to;
                return true;
            }
        }
        return false;
    }

    private void Drive(Vector3 input, float delta, bool wheel)
    {
        const float fastest = 25, turning = 1.5f;
        float gas, steer;
        if (wheel)
        {
            gas = -input.Z;
            steer = -input.X;
        }
        else if (input == Vector3.Zero)
        {
            gas = 0;
            steer = 0;
        }
        else
        {
            var off = _facing.SignedAngleTo(input.Normalized(), Vector3.Up);
            steer = Math.Clamp(off * 2.5f, -1, 1);
            gas = Math.Abs(off) > 2 ? .25f : 1;
            if (_goal is { } goal && goal.DistanceTo(_feet) < _speed * 1.1f) gas = -.5f;
        }
        var road = _country!.Map.Road[Math.Clamp((int)_country.MapPoint(_world.ToGlobal(_feet)).Y, 0, _country.Map.Height - 1) * _country.Map.Width + Math.Clamp((int)_country.MapPoint(_world.ToGlobal(_feet)).X, 0, _country.Map.Width - 1)];
        _speed = Mathf.MoveToward(_speed, gas * (gas < 0 ? 6 : road < 2.2f ? fastest : fastest * .62f), delta * (gas * _speed < 0 ? 22 : gas == 0 ? 7 : 11));
        _facing = _facing.Rotated(Vector3.Up, steer * turning * delta * Math.Clamp(_speed / 7, -1, 1)).Normalized();
        if (Math.Abs(_speed) > .05f && !Slide(_facing * _speed * delta, 1.1f))
        {
            _speed = 0;
            _goal = null;
        }
        foreach (var turned in _wheels) turned.RotateObjectLocal(Vector3.Right, _speed * delta / .36f);
    }

    // The body, the car and the view follow the feet.
    private void Stand(float delta)
    {
        var scene = _world.ToGlobal(_feet);
        var ground = _country!.Foot(scene).Y;
        if (Standing(_feet, out _) && _world.Outdoors && !_world.Gone) ground = Math.Max(ground, _world.ToGlobal(_world.Relief.Foot(_feet with { Y = 0 })).Y);
        _feet.Y = ground - _world.GlobalPosition.Y;
        _position.Position = _feet;
        _selection.Position = _feet + Vector3.Up * .06f;
        var eyes = _world.Camera.FirstPerson;
        _selection.Visible = !eyes && !_trackedView && _car is null;
        _position.Visible = _car is null && (!eyes && !_trackedView);
        if (_position.Visible)
        {
            _body?.Publish(_speed > 0, _stride % 1, _facing);
            if (_body is not null) _body.Visible = true;
            if (_pose is not null) _pose.Visible = false;
        }
        if (_car is not null)
        {
            var ahead = _world.ToLocal(_country.Foot(_world.ToGlobal(_feet + _facing * 1.6f)));
            var behind = _world.ToLocal(_country.Foot(_world.ToGlobal(_feet - _facing * 1.6f)));
            var side = _facing.Cross(Vector3.Up);
            var right = _world.ToLocal(_country.Foot(_world.ToGlobal(_feet + side)));
            var other = _world.ToLocal(_country.Foot(_world.ToGlobal(_feet - side)));
            var front = (ahead - behind).Normalized();
            var up = (right - other).Normalized().Cross(front).Normalized();
            if (up.Y < 0) up = -up;
            _car.Transform = new Transform3D(Basis.LookingAt(-front, up), _feet);
        }
        if (_trackedView) return;
        if (eyes && _car is null) _world.Camera.FollowPlayer(_feet);
        else if (eyes)
        {
            var back = _feet - _facing * 7.5f + Vector3.Up * 2.9f;
            back.Y = Math.Max(back.Y, _world.ToLocal(_country.Foot(_world.ToGlobal(back))).Y + .6f);
            _world.Camera.Position = back;
            _world.Camera.LookAt(_world.ToGlobal(_feet + _facing * 6 + Vector3.Up * 1.1f), Vector3.Up);
        }
        else _world.Camera.FocusHex(_feet);
        Lattice(!eyes);
    }

    // The hexes of the map go on over the open land around the player.
    private void Lattice(bool shown)
    {
        var limit = _world.Camera.GridDisplay.Limit;
        if (_lattice is not null) _lattice.Visible = shown && limit >= 0;
        if (!shown || limit < 0) return;
        var rings = Math.Clamp(limit, 1, 14);
        var column = Mathf.RoundToInt(-_feet.X / Fo1HexMath.ColumnSpacingMeters);
        var row = Mathf.RoundToInt(_feet.Z + .5f * (column & 1));
        var here = new Vector3(column, rings, row);
        if (here == _latticeAt) return;
        _latticeAt = here;
        var points = new List<Vector3>();
        var marks = new List<Vector2>();
        var order = new List<int>();
        Vector3 Middle(int c, int r) => new(-c * Fo1HexMath.ColumnSpacingMeters, 0, r - .5f * (c & 1));
        var centre = Middle(column, row);
        for (var c = column - rings; c <= column + rings; c++)
            for (var r = row - rings - 1; r <= row + rings + 1; r++)
            {
                var middle = Middle(c, r);
                if (middle.DistanceTo(centre) > rings + .2f) continue;
                var start = points.Count;
                for (var side = 0; side < 6; side++)
                {
                    var corner = middle + Fo1HexMath.CornerOffset(side);
                    var inset = middle.Lerp(corner, .906f);
                    foreach (var point in new[] { corner, inset })
                    {
                        var foot = _world.ToLocal(_country!.Foot(_world.ToGlobal(point)));
                        points.Add(foot + Vector3.Up * .07f);
                    }
                    marks.Add(Vector2.Zero);
                    marks.Add(Vector2.Right);
                    int a = start + side * 2, b = start + (side + 1) % 6 * 2;
                    order.AddRange([a, b, a + 1, b, b + 1, a + 1]);
                }
            }
        using var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = points.ToArray();
        arrays[(int)Mesh.ArrayType.TexUV] = marks.ToArray();
        arrays[(int)Mesh.ArrayType.Index] = order.ToArray();
        var mesh = NativeHold.Keep(new ArrayMesh());
        mesh.AddTriangles(arrays);
        if (_lattice is null)
        {
            _lattice = ClassicHexBlockout.Grid(mesh);
            _lattice.Name = "CountryHexGrid";
            _lattice.Layers = ClassicWorldPreview.PresentationLayer;
            AddChild(_lattice);
        }
        else _lattice.Mesh = mesh;
    }

    // The clock, the car's cells and chance meetings go by the squares of the world map, as they always did.
    private void March()
    {
        var at = _country!.MapPoint(_world.ToGlobal(_feet));
        var off = (at - _counted).Abs();
        if (Math.Max(off.X, off.Y) < Player.Stride) return;
        _counted = at;
        var spot = ((int)Math.Round(at.X), (int)Math.Round(at.Y));
        if (spot == Player.WorldPosition) return;
        ClassicRoadMeeting? meeting;
        try { meeting = Player.March(spot); }
        catch (Exception error) when (Owned(error))
        {
            Hud.Message(error.Message);
            return;
        }
        if (_car is not null && !Player.Progress.Driving)
        {
            _car.Reparent(_country);
            _car = null;
            _wheels = [];
            _speed = 0;
        }
        if (meeting is null) return;
        _speed = 0;
        _goal = null;
        _asking = true;
        if (meeting.Sight is null)
        {
            Meet(meeting);
            return;
        }
        var meet = false;
        var choice = ClassicChoiceScreen.Open(this, _art, () => (Player.Catalog.Said("worldmap", 2999) ?? "Do you wish to encounter:", meeting.Sight, [new("Go there", ""), new("Go round", "")]), index =>
        {
            meet = index == 0;
            return false;
        });
        choice.TreeExited += () =>
        {
            if (!IsInsideTree()) return;
            if (meet) Meet(meeting); else _asking = false;
        };
    }

    // Whoever comes too near to a pack that hunts has to fight it. The timid run away.
    private bool Hunted()
    {
        if (_country!.Wildlife.Pass(_world.ToGlobal(_feet), _car is not null) is not { } beasts || Player.Attacked(beasts) is not { } meeting) return false;
        (_speed, _goal, _asking) = (0, null, true);
        Meet(meeting);
        return true;
    }

    private void Meet(ClassicRoadMeeting meeting)
    {
        try
        {
            _left = true;
            ExitRequested?.Invoke(Player.Meet(meeting));
        }
        catch (Exception error) when (Owned(error))
        {
            _left = _asking = false;
            Hud.Message(error.Message);
        }
    }

    private void Arrive()
    {
        var scene = _world.ToGlobal(_feet);
        var at = _country!.MapPoint(scene);
        // Back into the town that was just left.
        if (_here is { Under: false } && !_world.Gone && _within.Count != 0 && Standing(_feet, out var back) && _within.Contains(back) && Player.Walkable.Contains(back) && Heading(back, _feet))
        {
            _left = true;
            ExitRequested?.Invoke(new(Player.MapPath, Player.Elevation, back, Turned()));
            return;
        }
        if (_ahead is { Place.Under: false } town && Standing(scene, out var tile) && town.Within.Contains(tile) && town.World.Navigation.Walkable.Contains(tile))
        {
            _left = true;
            TownReached?.Invoke(town, tile, _facing);
            return;
        }
        var next = _country.Map.Places.Where(place => !place.AtSea && place != _here).MinBy(place => ClassicCountryMap.Outside(place, at))!;
        if (_here is { Under: true } hole && Mouth(hole, at))
        {
            Enter(hole);
            return;
        }
        if (_here is not null && ClassicCountryMap.Outside(_here, at) > Near * 1.3f) Leave();
        var far = ClassicCountryMap.Outside(next, at);
        if (far > (next.Under ? 60 : _car is null ? Near : Near * 2.2f)) return;
        if (next.Under)
        {
            if (Mouth(next, at)) Enter(next);
            return;
        }
        if (_ahead?.Place == next || _refused == next) return;
        var (over, town_) = Approach?.Invoke(next, far < 12) ?? (true, null);
        if (!over) return;
        _ahead = town_;
        if (_ahead is null) _refused = next; else Leave();
    }
    private ClassicCountryPlace? _refused;
    // The town left behind goes on standing there until its copy for the horizon is ready.
    private void Leave()
    {
        // The ground of a meeting on the road is no place of its own: the hills come back where it lay.
        var town = _here is not null;
        if (town) Behind = _here;
        _here = null;
        if (!_world.Gone && _world.Outdoors) _world.GoOutside(this, vanish: !town);
    }
    internal ClassicCountryPlace? Behind { get; private set; }
    /// <summary>The place whose own map the player is still beside.</summary>
    internal ClassicCountryPlace? Here => _here;
    internal void Vanish()
    {
        if (_world.StillStanding) _world.Vanish(this);
        Behind = null;
    }

    // Who walks away from a town does not mean to enter it.
    private bool Heading(int tile, Vector3 from) => _speed > 0 && _inner >= 0 && (Fo1HexMath.Center(_inner) - from).Dot(_facing) > .2f;
    private static bool Mouth(ClassicCountryPlace place, Vector2 at)
    {
        var off = ClassicCountryMap.Ground(at) - ClassicCountryMap.Ground(place.At);
        return Math.Abs(off.Dot(place.Opens.Orthogonal())) < 2.6f && off.Dot(place.Opens) is < 3.4f and > -4;
    }

    private void Enter(ClassicCountryPlace place)
    {
        if (_refused == place) return;
        try
        {
            if (Player.WayInto(place) is not { } way) throw new InvalidDataException("There is no way in.");
            var exit = way.Resolve(Player.Catalog);
            Player.Reach(way);
            _left = true;
            ExitRequested?.Invoke(exit);
        }
        catch (Exception error) when (Owned(error))
        {
            _left = false;
            _refused = place;
            Hud.Message(error.Message);
        }
    }

    private int Turned() => Enumerable.Range(0, 6).MaxBy(way =>
    {
        var next = Fo1HexMath.TileInDirection(20100, way);
        return (Fo1HexMath.Center(next) - Fo1HexMath.Center(20100)).Dot(_facing);
    });

    /// <summary>Keeps looking the way the player came in.</summary>
    internal void Look(Vector3 facing)
    {
        if (!_trackedView && _world.Camera.FirstPerson) _world.Camera.EnterFirstPerson(PlayerPosition, facing);
    }

    private void CountryClick(Vector3 origin, Vector3 ray)
    {
        // Down the line of sight to where it meets the land.
        float step = .5f, far = 0;
        for (; far < 600; far += step)
        {
            var at = origin + ray * far;
            if (at.Y < _country!.Foot(at).Y) break;
            step = Math.Min(3, step * 1.02f);
        }
        if (far < 600)
        {
            var at = origin + ray * far;
            _goal = _world.ToLocal(_country!.Foot(at));
            _hover.Position = _goal.Value + Vector3.Up * .06f;
            _hover.Visible = !_world.Camera.FirstPerson;
        }
    }
}
