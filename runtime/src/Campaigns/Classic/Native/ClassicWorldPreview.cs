using OpenNV.Runtime.Presentation.Rendering;
using System.Text.Json;
using Godot;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed record ClassicBlockoutPolicy(string Schema, float PixelsPerMeter, float MinimumWallHeight,
    float MaximumWallHeight, string StoneColor, float AmbientEnergy, float CameraDistance, float CameraPitch,
    float CameraFieldOfView, int FloorTexturePixels, float RoofHeight = 3.5f, float WallCutawayRadius = 1.25f,
    float SourceLightEnergy = 0.8f, float FixtureLightHeight = 2.4f, float FireLightHeight = 0.45f,
    float FloorRelief = 0.12f, float AmbientOcclusionRadius = 1.25f,
    float CameraMaximumDistance = 320, float CameraFramePadding = 1.15f,
    float VaultWallThickness = 0.18f, float WallBaselineTolerancePixels = 1.5f,
    float VaultWallHeight = 2.5f, float WallJoinTolerance = 0.025f, float CameraMinimumDistance = 1.25f, float RoofSoffit = 2.45f)
{
    internal const string Path = "config/classic-blockout-v1.json";

    internal static ClassicBlockoutPolicy Read(ReadOnlySpan<byte> bytes)
    {
        var policy = JsonSerializer.Deserialize<ClassicBlockoutPolicy>(bytes) ?? throw new InvalidDataException("Classic blockout presentation policy is absent.");
        if (policy.Schema != "opennv-classic-blockout/v1" || policy.PixelsPerMeter <= 0 ||
            policy.MinimumWallHeight <= 0 || policy.MaximumWallHeight < policy.MinimumWallHeight)
            throw new InvalidDataException("Classic blockout presentation policy is invalid.");
        return policy;
    }
}

/// <summary>
/// Source MAP/PRO/FRM presentation for any owned Fallout 1 map/elevation.
/// An optional classic player consumes this presentation; map scripts remain unbound.
/// </summary>
internal sealed partial class ClassicWorldPreview : Node3D
{
    private readonly List<string> _unresolved = [];
    private readonly Dictionary<string, int> _spriteGaps = new(StringComparer.OrdinalIgnoreCase);
    /// <summary>Walls made solid from their own picture, because no finished model is bound to them.</summary>
    private readonly Dictionary<string, int> _drawnWalls = new(StringComparer.OrdinalIgnoreCase);
    /// <summary>Objects made solid from their own picture for the same reason.</summary>
    private readonly Dictionary<string, int> _drawnProps = new(StringComparer.OrdinalIgnoreCase);
    internal int DrawnObjects => _drawnWalls.Values.Sum() + _drawnProps.Values.Sum();
    private ClassicOwnedWorldAssets? _assets;
    private bool _ownsAssets;
    internal MeshInstance3D? Contours { get; private set; }
    private ClassicAuthoredScenery? _authored;
    private ClassicInteriorKit? _interior;
    private bool _ownsAuthored;
    private ClassicRoofPresentation? _roofs;
    private readonly List<ShaderMaterial> _wallMaterials = [];
    // The faces of everybody who lives here, so that no two are alike.
    private readonly HashSet<uint> _faces = [];
    private (bool Shown, Vector3 Player, Vector3 Eye, int Walls)? _opened;
    private Vector3? _playerPosition;
    private MeshInstance3D? _grid;
    private int _gridLimit = -1, _gridPlayer = -1;
    internal Camera3D? BoardObserver { get; set; }
    private ReflectionProbe? _roomReflection;
    private ClassicRoomLighting? _roomLighting;
    private const uint StaticReflectionLayer = 16;
    internal int PresentedObjects { get; private set; }
    internal int WallHexes { get; private set; }
    internal int VisibleWallObjects { get; private set; }
    internal string SourceSha256 { get; private set; } = "";
    internal string MapName { get; private set; } = "";
    internal int MapElevation { get; private set; }
    internal IReadOnlyList<string> Unresolved => _unresolved;
    internal int SpriteFallbackObjects => _spriteGaps.Values.Sum();
    internal int MissingModels => SpriteFallbackObjects + _groundVisuals.Values.Count(row => row.Model is null) + (_playerModelMissing ? 1 : 0);
    private bool _playerModelMissing;
    internal void PlayerModelMissing(bool missing)
    {
        _playerModelMissing = missing;
        RepresentationChanged?.Invoke();
    }
    internal ClassicWorldCamera Camera { get; private set; } = null!;
    internal ClassicBlockoutPolicy Policy { get; private set; } = null!;
    internal Label Caption { get; private set; } = null!;
    internal ClassicGroundRelief Relief { get; } = new();
    private string[] _stepMaterials = [];
    internal string StepMaterial(int tile) => _stepMaterials[Fo1HexMath.FloorIndex(tile)];
    internal ClassicMapNavigation Navigation { get; private set; } = null!;
    internal Aabb LevelBounds { get; private set; }
    private readonly List<(Node3D Sprite, Node3D Model)> _analogs = [];
    internal bool ShowModels => _assets?.Prefer3D ?? true;
    internal const uint SharedLayer = 1, ModelLayer = 2, SpriteLayer = 4, CaveCeilingLayer = 8;
    // No pick, collision, contact map, shadow or reflection may consume
    // distant scenery or the clip-space outline as physical geometry.
    internal const uint PresentationLayer = 32, ModelView = ModelLayer | PresentationLayer;
    /// <summary>What stands in the world, without the screen effects drawn over it.</summary>
    internal uint ObjectMask => SharedLayer | (ShowModels ? ModelLayer : SpriteLayer);
    internal uint BoardMask => SharedLayer | (ShowModels ? ModelView : SpriteLayer);
    internal uint EyeMask => BoardMask | (ShowModels ? CaveCeilingLayer : 0u);
    private readonly List<(int Serial, Vector3 Position, string Art)> _actors = [];
    private int _actorIndex = -1;
    private readonly List<(int Serial, Vector3 Position)> _items = [];
    private int _itemIndex = -1;
    internal void InspectNextItem()
    {
        for (var attempt = 0; attempt < _items.Count; attempt++)
        {
            _itemIndex = (_itemIndex + 1) % _items.Count;
            var item = _items[_itemIndex];
            var node = GetChildren().OfType<Node3D>().FirstOrDefault(node => node.Name == $"SourceObject_{item.Serial}");
            if (node is null || !node.IsVisibleInTree()) continue;
            var bounds = node is Sprite3D ? new Aabb(item.Position, Vector3.One) : ClassicSceneryPlacement.Bounds(node);
            Camera.StopShot();
            Camera.Focus = bounds.GetCenter();
            Camera.SubjectHeight = Math.Max(0.5f, bounds.Size.Length() * 0.5f);
            Camera.Distance = Math.Clamp(bounds.Size.Length() * 2.5f, 3, 10);
            Camera.Pitch = 0.85f;
            Camera.SaveView();
            GD.Print($"OPENNV_CLASSIC_INSPECT_ITEM map={MapName} serial={item.Serial}");
            return;
        }
    }
    internal void InspectNextActor()
    {
        if (_actors.Count == 0) return;
        _actorIndex = (_actorIndex + 1) % _actors.Count;
        var actor = _actors[_actorIndex];
        var creature = GetChildren().OfType<ClassicCreatureBody>().FirstOrDefault(node => node.GetMeta("source_serial").AsInt32() == actor.Serial);
        var height = creature?.PresentationHeight ?? 1.875f;
        Camera.StopShot();
        Camera.Focus = actor.Position + Vector3.Up * height * 0.4f;
        Camera.SubjectHeight = height;
        Camera.Distance = Math.Clamp(height * 4, 3, 9);
        Camera.Pitch = 0.62f;
        Camera.SaveView();
        GD.Print($"OPENNV_CLASSIC_INSPECT_ACTOR map={MapName} serial={actor.Serial} art={actor.Art}");
    }
    internal event Action? RepresentationChanged;
    internal event Action<bool>? PresentationChromeChanged;
    private bool _captionBeforeHide;
    internal void ShowPresentationChrome(bool visible)
    {
        if (!visible)
        {
            _captionBeforeHide = Caption.Visible;
            Caption.Visible = false;
        }
        else Caption.Visible = _captionBeforeHide;
        PresentationChromeChanged?.Invoke(visible);
    }
    internal ClassicPlayerBody? PlayerAnalog(string path, ClassicCharacterDraft choice, ClassicInventoryEntry? equipped = null) => _assets?.Humanoid(path, choice, equipped: equipped);
    internal void RemovePair(Node3D sprite) => _analogs.RemoveAll(pair => pair.Sprite == sprite);
    internal void ToggleRepresentation()
    {
        if (_assets is null) return;
        _assets.Prefer3D = !_assets.Prefer3D;
        Camera.CullMask = SharedLayer | (ShowModels ? ModelView : SpriteLayer);
        if (Camera.FirstPerson) Camera.CullMask = EyeMask;
        RepresentationChanged?.Invoke();
        GD.Print($"OPENNV_CLASSIC_REPRESENTATION map={MapName} models={ShowModels} pairs={_analogs.Count} remaining={SpriteFallbackObjects}");
    }

    // A source node may be needed by the skeleton or a controller even
    // though it has no render pass. Never opt it into either camera.
    internal static void Layer(Node node, uint layer)
    {
        if (node is VisualInstance3D { Layers: not 0 } visual) visual.Layers = layer;
        foreach (var child in node.GetChildren()) Layer(child, layer);
    }

    internal void RegisterPair(Node3D sprite, Node3D model)
    {
        Layer(sprite, SpriteLayer);
        Layer(model, model is ClassicInteriorAssembly { HasMotion: false } ? ModelLayer | StaticReflectionLayer : ModelLayer);
        _analogs.Add((sprite, model));
    }

    // A script may belong to an animated slice of a multipart facade.
    // Resolve after all the actual assemblies have been built, regardless
    // of the iteration order of objects in the map.
    private readonly List<(ClassicScenerySprite Sprite, string Path, string Whole, Vector3 Anchor)> _animatedSlices = [];

    private void BindSlices(float reach)
    {
        foreach (var (sprite, path, whole, anchor) in _animatedSlices)
        {
            try
            {
                sprite.BindLights(CompoundParent(whole, anchor, reach), Policy.PixelsPerMeter);
                Layer(sprite, SpriteLayer);
            }
            catch (Exception error) when (error is NotSupportedException or InvalidDataException)
            {
                sprite.Layers = SharedLayer;
                _spriteGaps[path] = _spriteGaps.GetValueOrDefault(path) + 1;
                _unresolved.Add($"Animated slice {path} of {whole}: {error.Message}");
            }
        }
        _animatedSlices.Clear();
    }

    private Sprite3D PairOriginal(Node3D model, ClassicArtCache art, Fallout1NativeMapObject placed,
        string path, int frame, Vector3 anchor)
    {
        var decoded = art.Frame(path, placed.Rotation, frame);
        Sprite3D sprite = placed.Prototype.ObjectType == 1 ? new ClassicSourceActorSprite() : new ClassicScenerySprite();
        sprite.Name = $"Original_{placed.Serial}";
        sprite.Texture = decoded.Texture;
        sprite.PixelSize = 1 / Policy.PixelsPerMeter;
        sprite.Position = anchor + Vector3.Up * 0.02f;
        sprite.Offset = new(decoded.Frame.DirectionX + decoded.Frame.FrameX, decoded.Frame.Height / 2f - decoded.Frame.DirectionY - decoded.Frame.FrameY);
        sprite.Billboard = BaseMaterial3D.BillboardModeEnum.Enabled;
        sprite.Shaded = false;
        sprite.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
        sprite.AlphaCut = SpriteBase3D.AlphaCutMode.OpaquePrepass;
        sprite.TextureFilter = BaseMaterial3D.TextureFilterEnum.Nearest;
        foreach (var node in new Node3D[] { model, sprite })
        {
            node.SetMeta("source_serial", placed.Serial);
            node.SetMeta("source_tile", placed.Tile);
            node.SetMeta("source_fid", placed.Fid.ToString("x8"));
            node.SetMeta("source_pid", placed.Pid);
            node.SetMeta("source_script", placed.ScriptId.ToString("x8"));
            node.SetMeta("source_art", path);
        }
        AddChild(sprite);
        if (sprite is ClassicSourceActorSprite actor)
        {
            actor.Configure(art, this, placed, path, frame);
            actor.BindAnalog(model);
        }
        if (sprite is ClassicScenerySprite scenery)
        {
            scenery.Configure(art, path, placed);
            if (model is ClassicDrawnProp solid)
            {
                scenery.BindSolid(solid);
                RegisterPair(sprite, model);
                return sprite;
            }
            if (model is ClassicInteriorAssembly { HasMotion: true } mechanism)
            {
                scenery.BindAssembly(mechanism);
                RegisterPair(sprite, model);
                return sprite;
            }
            if (model.HasMeta("matched_prop") && !model.HasMeta("source_animated_overlay"))
            {
                scenery.BindMoving(model);
                RegisterPair(sprite, model);
                return sprite;
            }
            if (placed.ScriptId != uint.MaxValue && !ClassicDoorWorld.IsDoor(placed) && decoded.Frame.FramesPerDirection > 1)
            {
                if (decoded.Frame.FramesPerDirection == 2 && ClassicOwnedWorldAssets.PartOf(path) is { } whole)
                {
                    _animatedSlices.Add((scenery, path, whole, anchor));
                    RegisterPair(sprite, model);
                    return sprite;
                }
                if (model.HasMeta("source_animated_overlay"))
                {
                    try
                    {
                        scenery.BindAnimatedOverlay(model);
                        RegisterPair(sprite, model);
                        return sprite;
                    }
                    catch (NotSupportedException error) { _unresolved.Add(error.Message); }
                }
                // A static analog cannot stand in for a source-owned animated
                // surface. Keep the live original visible until a 3D adapter
                // consumes this same pose; do not count a cold prop as fire.
                model.Visible = false;
                sprite.Layers = SharedLayer;
                _spriteGaps[path] = _spriteGaps.GetValueOrDefault(path) + 1;
                _unresolved.Add($"Animated scenery {placed.Serial}: source frames retained; 3D animation binding unavailable ({path}).");
                return sprite;
            }
        }
        RegisterPair(sprite, model);
        return sprite;
    }

    private bool PresentActor(ClassicArtCache art, Fallout1NativeMapObject placed, string path, int frame, Vector3 anchor, Func<Fallout1NativeMapObject, ClassicIdentity>? who)
    {
        if (_assets is null) return false;
        _drawnActors ??= new(art, Policy);
        Node3D? model = null;
        try
        {
            var identity = who?.Invoke(placed);
            model = _assets.Creature(path, art, placed, Policy, identity);
            if (model is null)
                model = _assets.Humanoid(path, placed: placed, taken: _faces, who: identity);
        }
        catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException)
        {
            // A pose without a model is shaped from its own pictures. Anything else stays listed.
            if (error is not NotSupportedException) _unresolved.Add($"serial={placed.Serial} 3D body unavailable; shaped from original art: {error.Message}");
        }
        if (model is null)
        {
            model = DrawnActor();
            _drawnPeople[path] = _drawnPeople.GetValueOrDefault(path) + 1;
        }
        model.Name = $"SourceCreature_{placed.Serial}";
        model.Position = Relief.Foot(anchor);
        try
        {
            if (model is ClassicPlayerBody { Station.Length: > 0 } body && !_assets.Seat(body)) _interior!.BindStation(body, body.Station);
            ClassicGroundContact.Follow(model);
            AddChild(model);
            PairOriginal(model, art, placed, path, frame, anchor);
        }
        catch
        {
            model.Free();
            throw;
        }
        PresentedObjects++;
        return true;
    }

    internal void PresentResidents(ClassicPlayerSession player, ClassicArtCache art)
    {
        var original = player.Catalog.Load(player.MapPath);
        foreach (var actor in player.Level.Objects.TopLevelObjects.Where(row =>
            row.Prototype.ObjectType == 1 && row.Elevation == player.Elevation && row.Tile >= 0 && (row.Flags & 1) == 0))
        {
            if (_actors.Any(entry => entry.Serial == actor.Serial) || original.Objects.TopLevelObjects.Any(row =>
                row.Serial == actor.Serial && (row.Flags & 1) == 0)) continue;
            var (path, frame) = art.Critter(actor.Fid, actor.Frame);
            var offset = ClassicMapProjection.World(4816 + actor.PixelX, 11 + actor.PixelY);
            var anchor = Fo1HexMath.Center(actor.Tile) + new Vector3((float)offset.X, 0, (float)offset.Z);
            if (!PresentActor(art, actor, path, frame, anchor, critter => player.Catalog.People.Who(player.Level, critter)))
                throw new NotSupportedException($"Resident {actor.Serial} has no bound body for {path}.");
            ClassicSourceLighting.Add(this, actor, path, Policy);
            _actors.Add((actor.Serial, anchor, path));
            GD.Print($"OPENNV_CLASSIC_RESIDENT map={player.MapPath} serial={actor.Serial} elevation={actor.Elevation} tile={actor.Tile} inventory={actor.Inventory.Count} model=true");
        }
    }

    private readonly Dictionary<int, (Node3D[] Nodes, Fallout1NativeMapObject Object)> _created = [];
    private ClassicMapLevel? _drawnLevel;

    /// <summary>Draws the scenery and walls that scripts put on this floor or revealed, and clears what they took away again.</summary>
    internal void PresentCreated(ClassicPlayerSession player, ClassicArtCache art)
    {
        if (ReferenceEquals(_drawnLevel, player.Level)) return;
        _drawnLevel = player.Level;
        var original = player.Catalog.Load(player.MapPath).Objects.TopLevelObjects.Where(row => (row.Flags & 1) == 0 && row.Elevation == player.Elevation)
            .Select(row => row.Serial).ToHashSet();
        var here = player.Level.Objects.TopLevelObjects.Where(row => row.Prototype.ObjectType is 2 or 3 or 4 && row.Elevation == player.Elevation && row.Tile >= 0 &&
            (row.Flags & 1) == 0 && !original.Contains(row.Serial)).ToDictionary(row => row.Serial);
        foreach (var (serial, drawn) in _created.ToArray())
        {
            if (here.TryGetValue(serial, out var now) && (now.Tile, now.Fid, now.Frame, now.Rotation) == (drawn.Object.Tile, drawn.Object.Fid, drawn.Object.Frame, drawn.Object.Rotation)) continue;
            foreach (var node in drawn.Nodes.Where(IsInstanceValid))
            {
                RemovePair(node);
                RemoveChild(node);
                node.QueueFree();
            }
            _created.Remove(serial);
        }
        foreach (var placed in here.Values.Where(row => !_created.ContainsKey(row.Serial) && !ClassicDoorWorld.IsDoor(row)))
        {
            try { _created.Add(placed.Serial, (PresentScenery(player, art, placed), placed)); }
            catch (Exception error) when (error is FileNotFoundException or InvalidDataException or NotSupportedException)
            { ReportPresentationFailure($"serial={placed.Serial} fid={placed.Fid:x8}: {error.Message}"); }
        }
    }

    private readonly SortedDictionary<string, int> _drawnPeople = new(StringComparer.OrdinalIgnoreCase);
    private ClassicDrawnActors? _drawnActors;
    internal ClassicDrawnActor DrawnActor()
    {
        var actor = new ClassicDrawnActor { Name = "DrawnActor" };
        actor.Configure(_drawnActors ?? throw new InvalidOperationException("The world has no original art."));
        return actor;
    }

    /// <summary>Whether this map belongs to Fallout 2, where some pictures of the first game stand for something else.</summary>
    internal bool SecondGame { get; private set; }
    private ClassicDrawnProps? _drawnShapes;
    private Node3D DrawnProp(ClassicArtCache art, string path, Fallout1NativeMapObject placed, Vector3 anchor)
    {
        if (ClassicWallPaint.Is(path)) return WallPaint(art, path, placed, anchor);
        var solid = new ClassicDrawnProp { Name = $"SourceObject_{placed.Serial}", Position = Relief.Foot(anchor) };
        solid.Configure(_drawnShapes ??= new(art, Policy, _assets, SecondGame), path, placed.Rotation, placed.Frame, placed.Flags);
        _drawnProps[path] = _drawnProps.GetValueOrDefault(path) + 1;
        // A door stands in its own opening. Anything else that is flat hangs on the wall behind it.
        if (placed.Prototype is not { ObjectType: 2, Subtype: 0 }) if (_paintable is null) _hangings.Add((solid, anchor, placed.Frame)); else solid.Hang(_paintable, anchor, placed.Frame);
        AddChild(solid);
        return solid;
    }

    private readonly List<(ClassicDrawnProp Thing, Vector3 Anchor, int Frame)> _hangings = [];
    private readonly List<(Node3D Model, Vector3 Anchor)> _boards = [];
    // A sign, a window or a vent that has its own model goes flat against the wall it was painted on.
    private void HangModel(Node3D model, Vector3 anchor)
    {
        if (!model.HasMeta("hangs")) return;
        if (_paintable is null)
        {
            _boards.Add((model, anchor));
            return;
        }
        var place = model.GetMeta("hangs").AsVector3();
        var wide = place.Z > 0;
        var size = ClassicSceneryPlacement.Bounds(model).Size;
        ClassicDrawnProp.Hang(model, new(wide, wide ? place.Y : place.X, wide ? place.X : place.Y, true,
            (wide ? size.X : size.Z) / 2, wide ? size.Z : size.X), _paintable, anchor);
    }
    // A frame is a little lower than the opening that was drawn for it. A board in the thickness of the wall closes the slit.
    private void CloseOverDoors(List<Node3D> doors, List<(Vector2 From, Vector2 To, float Height)> walls)
    {
        var material = NativeHold.Keep(new StandardMaterial3D { AlbedoColor = new Color(.16f, .12f, .09f), Roughness = .95f });
        foreach (var door in doors)
        {
            var box = ClassicSceneryPlacement.Bounds(door);
            if (box.Size.Y is < 1.2f or > 3.2f) continue;
            var heart = box.GetCenter();
            var wide = box.Size.X >= box.Size.Z;
            var spot = new Vector2(heart.X, heart.Z);
            var over = walls.Where(wall => wall.Height > box.End.Y + .08f && Math.Abs(wall.From.X - wall.To.X) >= Math.Abs(wall.From.Y - wall.To.Y) == wide && Geometry2D.GetClosestPointToSegment(spot, wall.From, wall.To).DistanceTo(spot) < .45f).ToArray();
            if (over.Length == 0) continue;
            var wall = over.MinBy(row => Geometry2D.GetClosestPointToSegment(spot, row.From, row.To).DistanceTo(spot));
            var foot = Geometry2D.GetClosestPointToSegment(spot, wall.From, wall.To);
            var long_ = (wide ? box.Size.X : box.Size.Z) - .02f;
            var top = Math.Min(wall.Height - .02f, box.End.Y + .24f);
            var low = box.End.Y - .06f;
            AddChild(new MeshInstance3D { Name = "OverDoor", Mesh = NativeHold.Keep(new BoxMesh { Size = wide ? new(long_, top - low, .07f) : new(.07f, top - low, long_) }), MaterialOverride = material, Layers = ModelLayer, Position = wide ? new(heart.X, (top + low) / 2, foot.Y) : new(foot.X, (top + low) / 2, heart.Z) });
        }
    }

    private readonly List<ClassicWallPaint> _paints = [];
    private readonly SortedDictionary<string, int> _wallPaint = new(StringComparer.OrdinalIgnoreCase);
    private ClassicDrawnWall? _paintable;
    private ClassicWallPaint WallPaint(ClassicArtCache art, string path, Fallout1NativeMapObject placed, Vector3 anchor)
    {
        var picture = art.Frame(path, placed.Rotation, placed.Frame);
        var paint = new ClassicWallPaint { Name = $"SourceObject_{placed.Serial}" };
        paint.Configure(path, picture.Texture, picture.Frame, anchor, Policy.PixelsPerMeter);
        if (_paintable is null) _paints.Add(paint); else paint.Settle(_paintable);
        _wallPaint[path] = _wallPaint.GetValueOrDefault(path) + 1;
        AddChild(paint);
        return paint;
    }

    private Node3D[] PresentScenery(ClassicPlayerSession player, ClassicArtCache art, Fallout1NativeMapObject placed)
    {
        var path = Fallout1NativePrototypeReader.ResolveArt(player.Catalog, placed.Fid);
        var decoded = art.Frame(path, placed.Rotation, placed.Frame);
        if (!decoded.Frame.PaletteIndexes.Any(index => index != 0)) return [];
        var shift = ClassicMapProjection.World(4816 + placed.PixelX, 11 + placed.PixelY);
        var anchor = Fo1HexMath.Center(placed.Tile) + new Vector3((float)shift.X, 0, (float)shift.Z);
        if (ClassicOwnedWorldAssets.NeverShown(path) || art.Placeholder(path)) return [];
        Node3D? prop = null;
        var turn = art.Turn(path, placed.Rotation);
        if (placed.Prototype.ObjectType == 2)
            try
            {
                prop = _authored?.Prop(path, art, decoded.Frame, Policy.PixelsPerMeter, _assets, turn, null, placed.Frame)
                    ?? _assets?.Prop(path, decoded.Frame, Policy.PixelsPerMeter, turn, placed.Pid, player.Choice.Campaign);
            }
            catch (Exception error) when (error is FileNotFoundException or InvalidDataException or NotSupportedException)
            { _unresolved.Add($"serial={placed.Serial} 3D prop unavailable; original FRM retained: {error.Message}"); }
        if (prop is not null)
        {
            prop.Name = $"SourceObject_{placed.Serial}";
            prop.Rotation = new(0, -turn * Mathf.Pi / 3, 0);
            prop.Position = Relief.Place(prop, anchor + ClassicSceneryPlacement.ArtOffset(prop, decoded.Frame, Policy.PixelsPerMeter));
            HangModel(prop, anchor);
            AddChild(prop);
            return [prop, PairOriginal(prop, art, placed, path, placed.Frame, anchor)];
        }
        if (_assets is not null)
        {
            var solid = DrawnProp(art, path, placed, anchor);
            return [solid, PairOriginal(solid, art, placed, path, placed.Frame, anchor)];
        }
        var sprite = new ClassicScenerySprite
        {
            Name = $"SourceObject_{placed.Serial}",
            Texture = decoded.Texture,
            PixelSize = 1f / Policy.PixelsPerMeter,
            Position = Relief.Foot(anchor) + Vector3.Up * 0.02f,
            Offset = new(decoded.Frame.DirectionX + decoded.Frame.FrameX, decoded.Frame.Height / 2f - decoded.Frame.DirectionY - decoded.Frame.FrameY),
            Billboard = BaseMaterial3D.BillboardModeEnum.Enabled,
            Shaded = false,
            Layers = SharedLayer,
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            AlphaCut = SpriteBase3D.AlphaCutMode.OpaquePrepass,
            TextureFilter = BaseMaterial3D.TextureFilterEnum.Nearest,
        };
        sprite.SetMeta("source_serial", placed.Serial);
        sprite.SetMeta("source_tile", placed.Tile);
        sprite.SetMeta("source_art", path);
        sprite.SetMeta("presentation", "source-sprite-reference; 3D-replacement-missing");
        _spriteGaps[path] = _spriteGaps.GetValueOrDefault(path) + 1;
        AddChild(sprite);
        sprite.Configure(art, path, placed);
        sprite.BindOwner(player.Animations);
        return [sprite];
    }

    internal void ReportPresentationFailure(string failure)
    {
        if (_unresolved.Contains(failure)) return;
        _unresolved.Add(failure);
        SetMeta("runtime_presentation_failures", _unresolved.ToArray());
        if (_unresolved.Count == 1) Caption.Text += "\n1 unresolved presentation bindings";
        else Caption.Text = Caption.Text.Replace($"{_unresolved.Count - 1} unresolved presentation bindings",
            $"{_unresolved.Count} unresolved presentation bindings", StringComparison.Ordinal);
        const string animationWarning = "\nSource animation unavailable; see reported source identity.";
        if (!Caption.Text.Contains(animationWarning, StringComparison.Ordinal)) Caption.Text += animationWarning;
        GD.Print("OPENNV_CLASSIC_PRESENTATION_UNBOUND " + failure);
    }

    /// <summary>Whether a map lies under the ground, by the walls and floors most of it is made of.</summary>
    internal static bool Enclosed(ClassicMapCatalog catalog, ClassicArtCache art, ClassicOwnedWorldAssets assets, string path)
    {
        var level = catalog.Load(path);
        var names = Fallout1NativeLists.Read(art.Read("art/tiles/tiles.lst"));
        var floors = level.Map.Elevations[level.Map.EnteringElevation].Select(value => (int)(value & 0xfff)).Where(id => id != 1 && id < names.Count).GroupBy(id => id).ToDictionary(kind => kind.Key, kind => kind.Count());
        if (floors.Where(kind => assets.GroundBinding(names[kind.Key])?.Enclosed == true).Sum(kind => kind.Value) > floors.Values.Sum() / 2) return true;
        int walls = 0, cave = 0;
        foreach (var row in level.Objects.TopLevelObjects.Where(row => row.Elevation == level.Map.EnteringElevation && row.Prototype.ObjectType == 3 && row.Tile >= 0 && (row.Flags & 1) == 0))
            try
            {
                var picture = Fallout1NativePrototypeReader.ResolveArt(catalog, row.Fid);
                if (!art.Frame(picture, row.Rotation, row.Frame).Frame.PaletteIndexes.Any(index => index != 0)) continue;
                walls++;
                if (assets.IsCaveWall(picture)) cave++;
            }
            catch (Exception error) when (error is FileNotFoundException or InvalidDataException or NotSupportedException) { }
        return cave > walls / 2;
    }

    private WorldEnvironment? _air;
    private DirectionalLight3D? _sun;
    private Vector3 _soil;
    /// <summary>The map lies under the open sky, with the land going on around it.</summary>
    internal bool Outdoors { get; private set; }

    /// <summary>Puts the real country around the map in place of a painted one.</summary>
    internal ClassicGorge? Gorge { get; private set; }
    internal void JoinCountry(ClassicCountry country, ClassicCountryPlace? place, Vector2 at)
    {
        country.Visible = Outdoors;
        country.ProcessMode = Outdoors ? ProcessModeEnum.Inherit : ProcessModeEnum.Disabled;
        if (!Outdoors) return;
        Unpaint();
        country.Lay(place, at, true, _yard);
        Wear(country, country.Position);
        if (_air?.Environment is { } air) ClassicCountrySky.Haze(air);
        Camera.Far = 9000;
    }

    private bool[] _covered = [];
    /// <summary>Whether a hex lies under a roof.</summary>
    internal bool Covered(int tile) => _covered[ClassicHexGrid.FloorIndex(tile)];
    private ClassicCountryYard? _yard;
    private List<ShaderMaterial> _dressed = [];
    private ClassicCountry? _worn;
    private Vector3 _wornAt;
    private Vector3 _townOrigin;
    internal ClassicCountryYard? Yard => _yard;
    /// <summary>Ground that nobody made looks like the land the map lies on, wherever that lies now.</summary>
    internal void Wear(ClassicCountry? country, Vector3 from)
    {
        if (Gorge is not null)
        {
            if (country != _worn) ReleaseCut();
            country?.Land.Cut(Gorge, !_gone || _standing ? Position - from : null);
        }
        if (_yard is null || country == _worn && from == _wornAt && Position == _townOrigin) return;
        foreach (var floor in _dressed)
        {
            if (country != _worn)
            {
                floor.SetShaderParameter("in_country", country is not null);
                if (country is not null)
                {
                    country.Land.Lend(floor);
                    floor.SetShaderParameter("made_ground", _yard.Made);
                }
            }
            floor.SetShaderParameter("land_from", from);
            floor.SetShaderParameter("town_origin", Position);
        }
        _worn = country;
        _wornAt = from;
        _townOrigin = Position;
    }

    /// <summary>The map is gone from sight: under the ground, or too far behind. Its player and view go on in the open.</summary>
    internal void GoOutside(Node3D player, bool vanish = true)
    {
        _standing = !vanish;
        if (vanish) Vanish(player);
        if (_air is not null) _air.Environment = ClassicCountrySky.Air();
        if (_sun is not null)
        {
            using var light = ClassicCountrySky.Sun();
            _sun.Transform = light.Transform;
            _sun.LightColor = light.LightColor;
            _sun.LightEnergy = light.LightEnergy;
            _sun.ShadowBias = light.ShadowBias;
            _sun.ShadowNormalBias = light.ShadowNormalBias;
            ClassicCountrySky.ShadeAll(_sun);
            _sun.Visible = true;
            light.Free();
        }
        _roomLighting = null;
        Camera.Far = 9000;
        _gone = true;
    }
    /// <summary>Takes the map itself away from around its player.</summary>
    internal void Vanish(Node3D player)
    {
        _standing = false;
        ReleaseCut();
        foreach (var child in GetChildren().OfType<Node3D>()) if (child != player && child != Camera && child != _sun) child.Visible = false;
    }
    private bool _standing;
    /// <summary>The player is long out of the map, which is still there to be seen until something takes its place.</summary>
    internal bool StillStanding => _standing;
    private bool _gone, _quietGrid;
    internal bool Gone => _gone;
    internal void QuietGrid(bool quiet) { _quietGrid = quiet; }

    /// <summary>The map stays standing as scenery while its player is out in the country.</summary>
    /// <summary>The town as it is seen from far away: without its painted surroundings, its small things and the light of its lamps.</summary>
    internal void Distant()
    {
        Unpaint();
        foreach (var child in GetChildren().OfType<Node3D>())
        {
            foreach (var light in child.FindChildren("*", "Light3D", true, false).OfType<Light3D>().Append(child as Light3D))
                if (light is OmniLight3D or SpotLight3D) (light.DistanceFadeEnabled, light.DistanceFadeBegin, light.DistanceFadeLength, light.DistanceFadeShadow) = (true, 45, 15, 13);
            // People are what makes it a town: they are seen as far off as the houses are.
            if (!child.HasMeta("source_serial") || (child.GetMeta("source_fid", "").AsString() is { Length: 8 } art && art[1] == '1')) continue;
            var drawn = child.FindChildren("*", "GeometryInstance3D", true, false).OfType<GeometryInstance3D>().ToList();
            if (child is GeometryInstance3D one) drawn.Add(one);
            if (drawn.Count == 0) continue;
            var size = drawn.Max(part => part.GetAabb().Size.Length());
            if (size > 9) continue;
            foreach (var part in drawn) if (part.VisibilityRangeEnd == 0) part.VisibilityRangeEnd = 90 + size * 70;
        }
    }
    private void Unpaint()
    {
        foreach (var name in new[] { "DistantRelief", "GroundBeyond" }) if (GetNodeOrNull<Node>(name) is { } painted)
        {
            RemoveChild(painted);
            painted.QueueFree();
        }
    }

    internal void Rest(bool resting)
    {
        foreach (var layer in GetChildren().OfType<CanvasLayer>()) layer.Visible = !resting;
        if (_air is not null)
        {
            if (resting && _air.GetParent() == this) RemoveChild(_air); else if (!resting && _air.GetParent() is null) AddChild(_air);
        }
        if (_sun is not null) _sun.Visible = !resting;
        Camera.ProcessMode = resting ? ProcessModeEnum.Disabled : ProcessModeEnum.Inherit;
        Camera.SetProcessUnhandledInput(!resting);
        if (resting) Camera.Contour(false);
        if (!resting) Camera.MakeCurrent();
    }

    internal static ClassicWorldPreview Build(Node parent, IFalloutClassicOwnedSource source,
        string mapPath = "maps/v13ent.map", int? selectedElevation = null, string? appearanceRoot = null,
        ClassicOwnedWorldAssets? sharedAssets = null, ClassicAuthoredScenery? sharedAuthored = null)
    {
        var made = new ClassicWorldPreview?[1];
        try
        {
            foreach (var _ in Stages(made, parent, Tracked(parent), source, mapPath, selectedElevation, appearanceRoot, sharedAssets, sharedAuthored)) { }
            return made[0]!;
        }
        catch
        {
            if (made[0] is { } half)
            {
                parent.RemoveChild(half);
                half.Free();
            }
            throw;
        }
    }

    internal static bool Tracked(Node near) => near.GetViewport().UseXR || (XRServer.PrimaryInterface?.IsInitialized() ?? false);

    /// <summary>Builds a map on whatever thread asks, outside the tree and from its own copy of the assets. Null when nobody wants it any more.</summary>
    internal static ClassicWorldPreview? BuildAside(bool tracked, IFalloutClassicOwnedSource source, string mapPath, int elevation, ClassicOwnedWorldAssets? assets, CancellationToken over)
    {
        var clock = System.Diagnostics.Stopwatch.StartNew();
        var made = new ClassicWorldPreview?[1];
        var own = assets?.Again();
        var authored = new ClassicAuthoredScenery();
        var whole = false;
        try
        {
            foreach (var _ in Stages(made, null, tracked, source, mapPath, elevation, null, own, authored)) if (over.IsCancellationRequested) return null;
            GD.Print($"OPENNV_CLASSIC_COUNTRY_BUILT map={mapPath} ms={clock.ElapsedMilliseconds}");
            whole = true;
            made[0]!._ownsAssets = made[0]!._ownsAuthored = true;
            return made[0];
        }
        finally
        {
            if (!whole)
            {
                made[0]?.Discard();
                own?.Dispose();
                authored.Dispose();
            }
        }
    }

    internal static ClassicBlockoutPolicy ReadPolicy() =>
        ClassicBlockoutPolicy.Read(Godot.FileAccess.GetFileAsBytes("res://" + ClassicBlockoutPolicy.Path));

    private static IEnumerable<bool> Stages(ClassicWorldPreview?[] made, Node? parent, bool tracked, IFalloutClassicOwnedSource source,
        string mapPath, int? selectedElevation, string? appearanceRoot, ClassicOwnedWorldAssets? sharedAssets, ClassicAuthoredScenery? sharedAuthored)
    {
        var aside = parent is null;
        var policy = ReadPolicy();
        var catalog = source as ClassicMapCatalog;
        var level = catalog?.Load(mapPath);
        Func<Fallout1NativeMapObject, ClassicIdentity>? who = level is null ? null : critter => catalog!.People.Who(level, critter);
        var resource = level is null ? source.Read(mapPath, out _) : null;
        var map = level?.Map ?? Fallout1NativeMapReader.Read(resource!);
        var doors = new List<Node3D>();
        var mounted = new List<(Node3D Part, Fallout1NativeFrmFrame Frame, bool Held)>();
        var graph = level?.Objects ?? Fallout1NativeObjectGraphReader.Read(resource!, map, source);
        var elevation = selectedElevation ?? map.EnteringElevation;
        if (!map.Elevations.TryGetValue(elevation, out var tiles))
            throw new InvalidDataException($"{map.Name} has no source elevation {elevation}.");
        tiles = ClassicOpenBacks.Of(map, graph, elevation).Roofed(tiles);
        var result = new ClassicWorldPreview
        {
            Name = "ClassicOwnedWorld",
            MapName = map.Name,
            MapElevation = elevation,
            SourceSha256 = level?.Sha256 ?? ClassicPremadeReader.Hash(resource!),
            Policy = policy,
            Navigation = new(map, graph, elevation)
        };
        result.SecondGame = map.Version >= 20;
        result.Visible = !aside;
        parent?.AddChild(result);
        made[0] = result;
        yield return true;
        {
            var art = new ClassicArtCache(path => source.Read(path, out _));
            result._ownsAuthored = sharedAuthored is null;
            result._authored = sharedAuthored ?? new ClassicAuthoredScenery();
            result._ownsAssets = sharedAssets is null && !string.IsNullOrWhiteSpace(appearanceRoot);
            result._assets = sharedAssets ?? (result._ownsAssets ? new ClassicOwnedWorldAssets(appearanceRoot) : null);
            var assets = result._assets;
            if (assets is not null) assets.Picture = path =>
            {
                try
                {
                    return NativeHold.Keep(art.Frame(path).Texture.GetImage());
                }
                catch (Exception error) when (error is FileNotFoundException or InvalidDataException)
                {
                    return null;
                }
            };
            if (assets is not null) result._interior = new ClassicInteriorKit(assets, result._wallMaterials);
            Aabb? levelBounds = null;
            void Include(Vector3 point) => levelBounds = levelBounds?.Expand(point) ?? new Aabb(point, Vector3.Zero);
            foreach (var tile in result.Navigation.FloorBacked)
                foreach (var corner in Fo1HexMath.Corners(tile)) Include(corner);
            var floorBounds = levelBounds;
            levelBounds = null;
            var caveWalls = new Dictionary<int, float>();
            Material WallMaterial(StandardMaterial3D sourceMaterial, bool sourceUv = false)
            {
                var material = ClassicWallCutaway.From(sourceMaterial, policy.WallCutawayRadius, sourceUv);
                result._wallMaterials.Add(material);
                return material;
            }
            var drawn = new ClassicDrawnWall(policy, WallMaterial, assets is null ? null : new ClassicFinishes(assets, assets.Recipe.WallFinishes), (source as ClassicMapCatalog)?.Campaign);
            var vaultMaterial = assets is null ? null : WallMaterial(assets.Material(assets.Recipe.VaultWall));
            var wallFaces = new Dictionary<string, Material>(StringComparer.OrdinalIgnoreCase);
            var vaultShells = new List<Aabb>();
            var levelWalls = graph.TopLevelObjects.Where(row => row.Elevation == elevation && row.Prototype.ObjectType == 3).ToArray();
            bool CaveWall(Fallout1NativeMapObject row)
            {
                try { return assets!.IsCaveWall(Fallout1NativePrototypeReader.ResolveArt(source, row.Fid)); }
                catch (Exception error) when (error is FileNotFoundException or InvalidDataException or NotSupportedException)
                { return false; } // The source placement loop below reports the exact unresolved FID.
            }
            var barriers = new HashSet<int>();
            bool VisibleWall(Fallout1NativeMapObject row)
            {
                if (row.Tile < 0 || (row.Flags & 1) != 0) return false;
                try
                {
                    var path = Fallout1NativePrototypeReader.ResolveArt(source, row.Fid);
                    var painted = art.Frame(path, row.Rotation, row.Frame).Frame.PaletteIndexes.Any(index => index != 0);
                    if (!painted && (row.Flags & 0x10) == 0) barriers.Add(row.Tile);
                    return painted;
                }
                catch (Exception error) when (error is FileNotFoundException or InvalidDataException or NotSupportedException)
                { return false; }
            }
            // Transparent collision markers such as block.frm are part of
            // navigation, not the room's visible material population.
            var visibleWalls = levelWalls.Where(VisibleWall).ToArray();
            // One confirmed collision marker can continue the material of its two
            // neighbours. Never infer a barrier from a missing frame, door or exit.
            barriers.ExceptWith(visibleWalls.Select(row => row.Tile));
            barriers.ExceptWith(graph.TopLevelObjects.Where(row => row.Elevation == elevation &&
                (row.Prototype.ObjectType == 2 || Fallout1NativeObjectGraphReader.IsExitGrid(row.Prototype))).Select(row => row.Tile));
            result.VisibleWallObjects = visibleWalls.Length;
            var tileNames = Fallout1NativeLists.Read(art.Read("art/tiles/tiles.lst"));
            var floorIds = tiles.Select(value => (int)(value & 0xfff)).ToArray();
            // What was only painted black, since nobody could look behind the building, is ground like any other.
            if (assets is not null && ClassicFinishedHall.Of(map.Name, elevation) is { } behind)
                for (var square = 0; square < floorIds.Length; square++) if (behind.Holds(square) && behind.Covers(tileNames[floorIds[square]])) floorIds[square] = 1;
            // Squares that say "unused art" take the floor beside them.
            var unmade = floorIds.Where(id => id > 1 && id < tileNames.Count).Distinct().Where(id => art.Placeholder($"art/tiles/{tileNames[id]}")).ToHashSet();
            for (var again = unmade.Count != 0; again;)
            {
                again = false;
                var before = floorIds.ToArray();
                for (var square = 0; square < floorIds.Length; square++)
                {
                    if (!unmade.Contains(before[square])) continue;
                    var beside = new[] { square % 100 > 0 ? square - 1 : -1, square % 100 < 99 ? square + 1 : -1, square - 100, square + 100 }
                        .Where(next => next >= 0 && next < before.Length && before[next] != 1 && !unmade.Contains(before[next])).Select(next => before[next]).FirstOrDefault(1);
                    if (beside != 1)
                    {
                        floorIds[square] = beside;
                        again = true;
                    }
                }
            }
            if (assets is not null) for (var square = 0; square < floorIds.Length; square++) if (unmade.Contains(floorIds[square])) floorIds[square] = 1;
            var floorProfiles = floorIds.Where(id => id != 1 && id < tileNames.Count).Distinct()
                .ToDictionary(id => id, id => assets?.GroundBinding(tileNames[id]));
            // Mixed interiors may contain many more built walls than cave faces.
            // Determine enclosure before choosing the sky, light and eye ceiling.
            var caveGround = assets is not null && (visibleWalls.Count(CaveWall) > visibleWalls.Length / 2 ||
                floorIds.Count(id => floorProfiles.GetValueOrDefault(id)?.Enclosed == true) > floorIds.Count(id => id != 1) / 2);
            // One flat colour marks where a map ends; it is not a floor anybody laid.
            bool Plain(int id) => id != 1 && id < tileNames.Count && art.Frame($"art/tiles/{tileNames[id]}").Frame.PaletteIndexes.Where(index => index != 0)
                .GroupBy(index => index).Select(row => row.Count()).Order().Reverse().ToArray() is { Length: > 0 } shades && shades.Take(3).Sum() > shades.Sum() * .78;
            var gorge = assets is null ? null : result.Gorge = ClassicGorge.Find(assets.Recipe.Gorge, floorIds, tileNames, art, result.Navigation);
            result.Relief.Gorge = gorge;
            // Open country goes on where the drawn floor stops. The added ground is scenery: nobody can walk on it.
            var drawnFloor = floorIds.Select(id => id != 1).ToArray();
            var openCountry = assets is not null && !caveGround && ClassicGroundRelief.Extend(floorIds, floorProfiles, Plain);
            if (assets is not null && !openCountry) ClassicGroundRelief.Fill(floorIds, result.Navigation);
            // A shaft goes down through the floor, and from a high tower the land lies far below.
            var landDepth = 0f;
            var shafts = new List<Vector4>();
            var high = new List<Vector4>();
            if (assets is not null)
                foreach (var placed in graph.TopLevelObjects.Where(row => row.Elevation == elevation && row.Tile >= 0 && row.Prototype.ObjectType == 2 && (row.Flags & 1) == 0))
                {
                    string shaft;
                    try { shaft = Fallout1NativePrototypeReader.ResolveArt(source, placed.Fid); }
                    catch (Exception error) when (error is IOException or InvalidDataException) { continue; }
                    var (hole, below, up) = ClassicOwnedWorldAssets.Depth(shaft);
                    landDepth = Math.Min(landDepth, below);
                    var from = Fo1HexMath.Center(placed.Tile);
                    if (up is { Length: 4 }) high.Add(new(from.X + up[0], from.Z + up[1], from.X + up[2], from.Z + up[3]));
                    if (hole is not { Length: 4 }) continue;
                    shafts.Add(new(from.X + hole[0], from.Z + hole[1], from.X + hole[2], from.Z + hole[3]));
                    for (var square = 0; square < floorIds.Length; square++)
                    {
                        var middle = Fo1HexMath.FloorPatchCenter(square) - from;
                        if (middle.X > hole[0] && middle.X < hole[2] && middle.Z > hole[1] && middle.Z < hole[3]) floorIds[square] = 1;
                    }
                }
            if (landDepth < 0)
            {
                // Only the tower's own floor is up here. Paving beyond its walls stands for the land below.
                for (var square = 0; square < floorIds.Length; square++)
                {
                    var middle = Fo1HexMath.FloorPatchCenter(square);
                    if (!high.Any(top => middle.X > top.X && middle.Z > top.Y && middle.X < top.Z && middle.Z < top.W)) drawnFloor[square] = false;
                }
            }
            var stone = assets is null ? null : assets.Material(caveGround || assets.Recipe.OutdoorStone is null
                ? assets.Recipe.CaveWall : assets.Recipe.OutdoorStone);
            var surfaceDetail = new ClassicSurfaceDetail();
            result._roofs = new ClassicRoofPresentation();
            result.AddChild(result._roofs);
            var covered = new bool[floorIds.Length];
            result._covered = covered;
            var hall = assets is null ? null : ClassicFinishedHall.Of(map.Name, elevation);
            result._roofs.Build(tiles, tileNames, art, policy, assets, covered, hall, (source as ClassicMapCatalog)?.Campaign);
            if (assets is not null) result.Relief.Load(result, assets, tileNames, floorIds);
            var corbels = new Dictionary<int, float>();
            var dressedFloors = new List<ShaderMaterial>();
            var drops = result._interior?.BuildRecesses(result, source,
                graph.TopLevelObjects.Where(row => row.Elevation == elevation), tileNames, floorIds);
            var substrate = result.Relief.Substrate(floorIds, floorProfiles);
            result._stepMaterials = substrate.Select(id => floorProfiles.GetValueOrDefault(id) switch
            {
                { Metallic: > .4f } => "metal_solid",
                { GravelDensity: > 0 } or { Enclosed: true } or { Paved: true } => "gravel",
                _ => "dirt"
            }).ToArray();
            var groundPalette = assets is not null && floorIds.Distinct().Any(id => id < tileNames.Count && assets.HasGround(tileNames[id]))
                ? ClassicGroundLayers.Palette(art, tileNames, substrate, 48) : null;
            if (openCountry && groundPalette is not null)
            {
                bool Roofed(int square) => square >= 0 && square < tiles.Length && ((tiles[square] >> 16) & 0xfff) != 1;
                // The floor of a cave out under the sky is only soil, and nothing grows under a roof.
                var wild = substrate.Select((id, square) => floorProfiles.GetValueOrDefault(id) is { } kind && (kind.Wild && !Roofed(square) || kind.Enclosed && !new[] { 0, 1, -1, 100, -100 }.Any(step => Roofed(square + step)))).ToArray();
                var built = new bool[floorIds.Length];
                foreach (var row in graph.TopLevelObjects.Where(row => row.Elevation == elevation && row.Tile >= 0 && row.Prototype.ObjectType is 0 or 2 or 3 && (row.Flags & 1) == 0)) built[ClassicHexGrid.FloorIndex(row.Tile)] = true;
                for (var square = 0; square < tiles.Length; square++) if (Roofed(square)) built[square] = true;
                result._yard = ClassicCountryYard.Of(wild, built, result.Navigation.Walkable, result.Gorge, [.. Enumerable.Range(0, tiles.Length).Select(Roofed)]);
                result._dressed = dressedFloors;
            }
            foreach (var group in Enumerable.Range(0, floorIds.Length).Where(index => floorIds[index] != 1)
                         .GroupBy(index => (Id: floorIds[index], Lowered: drops?.ContainsKey(index) == true)))
            {
                if (group.Key.Id >= tileNames.Count) throw new InvalidDataException("Floor art index exceeds tiles.lst.");
                var floorPath = $"art/tiles/{tileNames[group.Key.Id]}";
                var tileFrame = art.Frame(floorPath).Frame;
                if (!tileFrame.PaletteIndexes.Any(color => color != 0)) continue;
                var indices = group.ToArray();
                var marker = tileFrame is { Width: 42, Height: 18 };
                if (marker) result._unresolved.Add($"Floor art marker {floorPath} covers {indices.Length} square(s). Missing finished surface.");
                var soilPath = "art/tiles/" + tileNames[substrate[indices[0]]];
                var layered = groundPalette is null ? null : assets?.Ground(soilPath, groundPalette);
                // A carpet in a courtyard does not supply its own ceiling.
                // Exterior roofs are owned by the upper half of the MAP tile.
                var overhead = caveGround ? floorProfiles[group.Key.Id] : null;
                if (group.Key.Lowered && assets is not null)
                {
                    // Carry the dominant surrounding finish over this opening,
                    // leaving gameplay elevation and floor visibility untouched.
                    overhead = indices.SelectMany(index => new[] { index + 1, index - 1, index + 100, index - 100 })
                        .Where(index => index >= 0 && index < floorIds.Length && !drops!.ContainsKey(index))
                        .Select(index => floorProfiles.GetValueOrDefault(floorIds[index]))
                        .Where(row => row is { CeilingHeight: > 0 }).GroupBy(row => row)
                        .MaxBy(row => row.Count())?.Key;
                    var bed = (StandardMaterial3D)assets.Material(assets.Recipe.CaveFloor).Duplicate();
                    bed.AlbedoColor = new Color("695042");
                    bed.Roughness = .33f;
                    layered = bed;
                }
                if (layered is ShaderMaterial dressed)
                {
                    dressedFloors.Add(dressed);
                    if (gorge is not null)
                    {
                        dressed.SetShaderParameter("gorge", gorge.Mask);
                        dressed.SetShaderParameter("gorge_origin", ClassicGorge.Origin);
                        dressed.SetShaderParameter("gorge_width", ClassicGorge.MaskWidth);
                    }
                }
                if (overhead is { Corbelled: true, CeilingHeight: > 0 } vaulted && assets is not null)
                {
                    foreach (var index in indices) corbels.Add(index, vaulted.CeilingHeight);
                }
                else if (overhead is { CeilingHeight: > 0 } roof && assets is not null)
                {
                    var canopy = NativeHold.Keep(new MultiMesh
                    {
                        TransformFormat = MultiMesh.TransformFormatEnum.Transform3D,
                        Mesh = ClassicHexBlockout.FloorPatch(assets.Material(roof.CeilingSurface ?? roof.Surface)),
                        InstanceCount = indices.Length
                    });
                    for (var i = 0; i < indices.Length; i++)
                    {
                        covered[indices[i]] = true;
                        canopy.SetInstanceTransform(i, new Transform3D(new Basis(Vector3.Right, Mathf.Pi),
                            Fo1HexMath.FloorPatchCenter(indices[i]) + Vector3.Up * roof.CeilingHeight));
                    }
                    result.AddChild(new MultiMeshInstance3D
                    {
                        Name = $"SourceCeiling_{group.Key.Id}",
                        Multimesh = canopy,
                        Layers = CaveCeilingLayer,
                        CastShadow = GeometryInstance3D.ShadowCastingSetting.Off
                    });
                }
                if (floorProfiles[substrate[indices[0]]] is { GravelDensity: > 0 } ground)
                    surfaceDetail.AddSoil([.. indices.Where(index => drawnFloor[index])], ground.GravelDensity);
                var instances = NativeHold.Keep(new MultiMesh
                {
                    TransformFormat = MultiMesh.TransformFormatEnum.Transform3D,
                    UseCustomData = groundPalette is not null,
                    Mesh = ClassicHexBlockout.FloorPatch(layered ?? NativeHold.Keep(new StandardMaterial3D
                    {
                        AlbedoTexture = art.Floor(floorPath, policy.FloorTexturePixels),
                        Transparency = marker ? BaseMaterial3D.TransparencyEnum.AlphaScissor : BaseMaterial3D.TransparencyEnum.Disabled,
                        Roughness = 0.95f,
                        NormalEnabled = !marker,
                        NormalTexture = marker ? null : art.FloorNormal(floorPath, policy.FloorTexturePixels),
                        NormalScale = policy.FloorRelief,
                        MetallicSpecular = 0.15f,
                        CullMode = BaseMaterial3D.CullModeEnum.Back,
                        TextureFilter = BaseMaterial3D.TextureFilterEnum.LinearWithMipmapsAnisotropic,
                    })),
                    InstanceCount = indices.Length,
                });
                for (var index = 0; index < indices.Length; index++)
                {
                    instances.SetInstanceTransform(index, new Transform3D(Basis.Identity, Fo1HexMath.FloorPatchCenter(indices[index]) +
                        Vector3.Up * ((drops?.GetValueOrDefault(indices[index]) ?? 0) + (drawnFloor[indices[index]] ? 0 : landDepth))));
                    if (groundPalette is not null)
                    {
                        var side = (int)Math.Sqrt(floorIds.Length);
                        instances.SetInstanceCustomData(index, new Color((indices[index] % side) / (float)side, (indices[index] / side) / (float)side, 1f / side, 1f / side));
                    }
                }
                var floor = new MultiMeshInstance3D { Name = group.Key.Lowered ? $"Recess_{group.Key.Id}" : $"Floor_{group.Key.Id}", Multimesh = instances };
                floor.SetMeta("source_art", floorPath);
                floor.SetMeta("source_squares", indices);
                result.AddChild(floor);
                if (openCountry && groundPalette is not null) ClassicHorizon.Surround(result, instances.Mesh, indices, landDepth);
            }

            // Things the original cut into slices are whole here: the first slice brings the model and the others stay away.
            // A slice whose whole stands nowhere near (a map that uses only the end of a long picture) is drawn by itself.
            const float longest = 19.5f;
            var wholes = graph.TopLevelObjects.Where(row => row.Elevation == elevation && row.Tile >= 0 && row.Prototype.ObjectType is 2 or 3).Select(row =>
            {
                try
                {
                    return (At: Fo1HexMath.Center(row.Tile), Art: Path.GetFileNameWithoutExtension(Fallout1NativePrototypeReader.ResolveArt(source, row.Fid).Replace('\\', '/')).ToLowerInvariant());
                }
                catch (Exception error) when (error is IOException or InvalidDataException) { return (At: Vector3.Zero, Art: ""); }
            }).ToLookup(row => row.Art, row => row.At, StringComparer.OrdinalIgnoreCase);
            foreach (var placed in graph.TopLevelObjects.Where(row => row.Elevation == elevation && row.Tile >= 0))
            {
                yield return true;
                if (placed.Prototype.ObjectType == 5 || (placed.Flags & 1) != 0) continue;
                // The painted rocks and railings of the chasm are there for real.
                if (gorge is not null && placed.Prototype.ObjectType is 2 or 3 && gorge.Covers(Fo1HexMath.Center(placed.Tile))) { continue; }
                try
                {
                    var path = placed.Prototype.ObjectType == 1
                        ? art.Critter(placed.Fid, placed.Frame)
                        : (Fallout1NativePrototypeReader.ResolveArt(source, placed.Fid), placed.Frame);
                    var decoded = art.Frame(path.Item1, placed.Rotation, path.Item2);
                    ClassicSourceLighting.Add(result, placed, path.Item1, policy);
                    if (!decoded.Frame.PaletteIndexes.Any(index => index != 0)) continue;
                    var sourceOffset = ClassicMapProjection.World(4816 + placed.PixelX, 11 + placed.PixelY);
                    if (placed.Prototype.ObjectType is 0 or 2 && (ClassicOwnedWorldAssets.NeverShown(path.Item1) || art.Placeholder(path.Item1)))
                    {
                        result.PresentedObjects++;
                        continue;
                    }
                    if (result._assets is not null && ClassicDoorWorld.IsDoor(placed) &&
                        ClassicOwnedWorldAssets.Hinge(path.Item1) is { } hinge)
                    {
                        var parentArt = ClassicOwnedWorldAssets.PartOf(path.Item1)
                            ?? throw new InvalidDataException("A fitted door has no parent art.");
                        var point = Fo1HexMath.Center(placed.Tile) + new Vector3((float)sourceOffset.X, 0, (float)sourceOffset.Z);
                        var leaf = result.Entrance(hinge, parentArt, point, path.Item2, decoded.Frame.FramesPerDirection);
                        leaf.Name = $"SourceFitting_{placed.Serial}";
                        result.AddChild(leaf);
                        var original = (ClassicScenerySprite)result.PairOriginal(leaf, art, placed, path.Item1, path.Item2, point);
                        result._entranceDoors.Add(placed.Serial, (original, leaf));
                        result.PresentedObjects++;
                        continue;
                    }
                    if (result._assets is not null && placed.Prototype.ObjectType is 2 or 3 && ClassicOwnedWorldAssets.PartOf(path.Item1) is { } whole && wholes[whole].Any(at => at.DistanceTo(Fo1HexMath.Center(placed.Tile)) < longest))
                    {
                        // The classic picture still shows its own slice.
                        var slice = new Node3D { Name = $"SourceSlice_{placed.Serial}" };
                        result.AddChild(slice);
                        result.PairOriginal(slice, art, placed, path.Item1, path.Item2, Fo1HexMath.Center(placed.Tile) + new Vector3((float)sourceOffset.X, 0, (float)sourceOffset.Z));
                        result.PresentedObjects++;
                        continue;
                    }
                    var anchor = Fo1HexMath.Center(placed.Tile) + new Vector3((float)sourceOffset.X, 0, (float)sourceOffset.Z);
                    if (placed.Prototype.ObjectType == 1) result._actors.Add((placed.Serial, anchor, path.Item1));
                    if (placed.Prototype.ObjectType == 0) result._items.Add((placed.Serial, anchor));
                    Include(anchor);
                    Include(anchor + Vector3.Up * Math.Min(policy.MaximumWallHeight, decoded.Frame.Height / policy.PixelsPerMeter));
                    if (placed.Prototype.ObjectType == 1 && assets is not null)
                    {
                        try
                        {
                            if (result.PresentActor(art, placed, path.Item1, path.Item2, anchor, who)) continue;
                        }
                        catch (Exception error) when (error is FileNotFoundException or InvalidDataException or NotSupportedException)
                        { result._unresolved.Add($"serial={placed.Serial} 3D creature unavailable; original FRM retained: {error.Message}"); }
                    }
                    if (result._interior?.Binding(placed.Prototype.ObjectType, path.Item1) is { } fitted)
                    {
                        var part = result._interior.Build(fitted, decoded.Frame, path.Item2, anchor, placed.Tile, decoded.Texture);
                        if (ClassicDoorWorld.IsDoor(placed)) doors.Add(part);
                        part.Name = $"SourceFitting_{placed.Serial}";
                        if (placed.Prototype.ObjectType == 3) part.SetMeta("wall_piece", true);
                        if (placed.Prototype.ObjectType is 2 or 3 && placed.ScriptId == uint.MaxValue && !ClassicDoorWorld.IsDoor(placed))
                            part.SetMeta("static_ground_contact", true);
                        result.AddChild(part);
                        if (fitted.Back is null && fitted.Follows is null && !ClassicDoorWorld.IsDoor(placed) && placed.Prototype is { ObjectType: 2 } or { ObjectType: 0, Subtype: 1 } && part.GetChildCount() > 0)
                            ClassicSceneryPlacement.Match(part, part.GetChild<Node3D>(0), decoded.Frame, policy.PixelsPerMeter);
                        if (!fitted.OnTable && !fitted.Water && !ClassicDoorWorld.IsDoor(placed) && placed.Prototype.ObjectType is 0 or 2 && part.GetChildCount() > 0) mounted.Add((part, decoded.Frame, fitted.Back is not null || fitted.Follows is not null));
                        result.PairOriginal(part, art, placed, path.Item1, path.Item2, anchor);
                        result.PresentedObjects++;
                        continue;
                    }
                    if (placed.Prototype.ObjectType == 3 && assets is not null && assets.IsCaveWall(path.Item1))
                    {
                        caveWalls[placed.Tile] = Math.Max(caveWalls.GetValueOrDefault(placed.Tile),
                            Math.Clamp(decoded.Frame.Height / policy.PixelsPerMeter, policy.MinimumWallHeight, policy.MaximumWallHeight));
                    }
                    else
                    {
                        Node3D? prop = null;
                        var turn = art.Turn(path.Item1, placed.Rotation);
                        var vaultDoor = placed.Prototype.ObjectType == 2 && placed.Prototype.Subtype == 0 &&
                            Path.GetFileName(path.Item1).StartsWith('v');
                        var vaultFrame = placed.Prototype.ObjectType is 2 or 3 && assets is not null && assets.IsVaultFrame(path.Item1);
                        if (assets is not null && (placed.Prototype.ObjectType == 3 && assets.IsVaultWall(path.Item1) || vaultDoor || vaultFrame))
                        {
                            var authoredWall = result._authored.Prop(path.Item1, art, decoded.Frame, policy.PixelsPerMeter,
                                assets, placed.Rotation, stone, path.Item2);
                            if (authoredWall is not null)
                            {
                                authoredWall.Position = anchor;
                                authoredWall.Name = $"SourceWall_{placed.Serial}";
                                result.AddChild(authoredWall);
                                result.PairOriginal(authoredWall, art, placed, path.Item1, path.Item2, anchor);
                                result.PresentedObjects++;
                                continue;
                            }
                            var key = $"{path.Item1}:{placed.Rotation}:{path.Item2}";
                            if (!wallFaces.TryGetValue(key, out var face))
                                wallFaces.Add(key, face = WallMaterial(NativeHold.Keep(new StandardMaterial3D
                                { AlbedoTexture = decoded.Texture, Roughness = 0.85f }), true));
                            var wall = vaultFrame || vaultDoor ? ClassicArtExtrusion.Build(decoded.Frame, anchor, policy, vaultMaterial!, face,
                                vaultDoor ? art.Frame(path.Item1, placed.Rotation, 0).Frame : null) :
                                ClassicSourceWall.Build(decoded.Frame, anchor, policy, vaultMaterial!, face,
                                    vaultShells, false);
                            if (wall is not null)
                            {
                                wall.Name = $"SourceWall_{placed.Serial}";
                                wall.SetMeta("source_serial", placed.Serial);
                                wall.SetMeta("source_tile", placed.Tile);
                                wall.SetMeta("source_art", path.Item1);
                                result.AddChild(wall);
                                result.PairOriginal(wall, art, placed, path.Item1, path.Item2, anchor);
                                result.PresentedObjects++;
                                continue;
                            }
                            result._unresolved.Add($"serial={placed.Serial} wall contour requires geometry; original FRM retained: {path.Item1}");
                        }
                        try
                        {
                            if (placed.Prototype.ObjectType is 0 or 2 || placed.Prototype.ObjectType == 3 && ClassicOwnedWorldAssets.Fixture(path.Item1))
                                prop = result._authored.Prop(path.Item1, art, decoded.Frame, policy.PixelsPerMeter, assets, turn, stone, path.Item2)
                                    ?? assets?.Prop(path.Item1, decoded.Frame, policy.PixelsPerMeter, turn, placed.Pid, (source as ClassicMapCatalog)?.Campaign);
                        }
                        catch (Exception error) when (error is FileNotFoundException or InvalidDataException or NotSupportedException)
                        {
                            // An unavailable donor does not erase the original
                            // source object. Keep its FRM and report the gap.
                            result._unresolved.Add($"serial={placed.Serial} 3D donor unavailable; original FRM retained: {error.Message}");
                        }
                        if (prop is not null)
                        {
                            prop.Name = $"SourceObject_{placed.Serial}";
                            prop.Rotation = new(0, -turn * Mathf.Pi / 3, 0);
                            prop.Position = result.Relief.Place(prop,
                                anchor + ClassicSceneryPlacement.ArtOffset(prop, decoded.Frame, policy.PixelsPerMeter));
                            prop.SetMeta("source_serial", placed.Serial);
                            prop.SetMeta("source_tile", placed.Tile);
                            prop.SetMeta("source_fid", placed.Fid.ToString("x8"));
                            prop.SetMeta("source_script", placed.ScriptId.ToString("x8"));
                            result.HangModel(prop, anchor);
                            result.AddChild(prop);
                            result.PairOriginal(prop, art, placed, path.Item1, path.Item2, anchor);
                            result.PresentedObjects++;
                            continue;
                        }
                        if (assets is not null && placed.Prototype.ObjectType == 3 &&
                            drawn.Add($"{path.Item1}:{placed.Rotation}:{path.Item2}", decoded.Frame, decoded.Texture, anchor, solid =>
                            {
                                solid.Name = $"SourceWall_{placed.Serial}";
                                result.AddChild(solid);
                                result.PairOriginal(solid, art, placed, path.Item1, path.Item2, anchor);
                            }))
                        {
                            result._drawnWalls[path.Item1] = result._drawnWalls.GetValueOrDefault(path.Item1) + 1;
                            result.PresentedObjects++;
                            continue;
                        }
                        if (assets is not null && placed.Prototype.ObjectType is 0 or 2)
                        {
                            result.PairOriginal(result.DrawnProp(art, path.Item1, placed with { Frame = path.Item2 }, anchor), art, placed, path.Item1, path.Item2, anchor);
                            result.PresentedObjects++;
                            continue;
                        }
                        Sprite3D sprite = placed.Prototype.ObjectType == 1 ? new ClassicSourceActorSprite() : new ClassicScenerySprite();
                        sprite.Name = $"SourceObject_{placed.Serial}";
                        sprite.Texture = decoded.Texture;
                        sprite.PixelSize = 1f / policy.PixelsPerMeter;
                        sprite.Position = anchor + Vector3.Up * 0.02f;
                        sprite.Offset = new(decoded.Frame.DirectionX + decoded.Frame.FrameX,
                            -(decoded.Frame.DirectionY + decoded.Frame.FrameY) + decoded.Frame.Height / 2f);
                        sprite.Billboard = BaseMaterial3D.BillboardModeEnum.Enabled;
                        sprite.Shaded = false;
                        sprite.Layers = SharedLayer;
                        sprite.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
                        sprite.AlphaCut = SpriteBase3D.AlphaCutMode.OpaquePrepass;
                        sprite.TextureFilter = BaseMaterial3D.TextureFilterEnum.Nearest;
                        sprite.SetMeta("source_serial", placed.Serial);
                        sprite.SetMeta("source_tile", placed.Tile);
                        sprite.SetMeta("source_fid", placed.Fid.ToString("x8"));
                        sprite.SetMeta("source_script", placed.ScriptId.ToString("x8"));
                        sprite.SetMeta("source_art", path.Item1);
                        sprite.SetMeta("presentation", "source-sprite-reference; 3D-replacement-missing");
                        result._spriteGaps[path.Item1] = result._spriteGaps.GetValueOrDefault(path.Item1) + 1;
                        result.AddChild(sprite);
                        if (sprite is ClassicSourceActorSprite actor) actor.Configure(art, result, placed, path.Item1, path.Item2);
                        if (sprite is ClassicScenerySprite scenery) scenery.Configure(art, path.Item1, placed);
                    }
                    result.PresentedObjects++;
                }
                catch (Exception error) when (error is FileNotFoundException or InvalidDataException or NotSupportedException)
                {
                    result._unresolved.Add($"serial={placed.Serial} fid={placed.Fid:x8}: {error.Message}");
                }
            }
            result.BindSlices(longest);
            drawn.Build();
            if (drawn.BuiltRuns > 0) GD.Print($"OPENNV_CLASSIC_TOWN_WALLS built={drawn.BuiltRuns}");
            var roofHeight = result._interior?.Cover(result, corbels, surfaceDetail, drops?.Keys) ?? 0;
            result.WallHexes = levelWalls.Select(row => row.Tile).Where(tile => tile >= 0).Distinct().Count();
            MeshInstance3D? cavernRoof = null;
            if (stone is not null)
            {
                surfaceDetail.AddFractures(caveWalls);
                surfaceDetail.Attach(result, stone, caveWalls.Count > 0 ? WallMaterial(assets!.Material(assets.Recipe.CaveWall)) : null);
            }
            if (caveGround && caveWalls.Count > 0)
            {
                // A rough overhead surface must clear the underside of the
                // built ceilings, even at wall cells and noisy low points.
                var soffit = floorProfiles.Values.Select(row => row?.CeilingHeight ?? 0f).DefaultIfEmpty().Max();
                var clearance = Math.Max(policy.MinimumWallHeight, Math.Max(soffit, roofHeight) + .42f);
                var ceiling = ClassicHexBlockout.CaveCeiling(result.Navigation.FloorBacked, caveWalls,
                    assets!.Material(assets.Recipe.CaveWall), clearance, Math.Max(clearance, policy.RoofHeight));
                ceiling.Layers = CaveCeilingLayer;
                result.AddChild(ceiling);
                cavernRoof = ceiling;
            }
            if (caveWalls.Count > 0) result.AddChild(ClassicHexBlockout.Build(caveWalls, new Color(policy.StoneColor), assets!.Recipe.WallShape,
                WallMaterial(assets.Material(assets.Recipe.CaveWall)), cavernRoof));
            if (vaultShells.Count > 0)
            {
                var joins = ClassicWallJoiner.Build(vaultShells, vaultMaterial!, policy.WallJoinTolerance);
                result.AddChild(joins);
                foreach (var mesh in joins.FindChildren("*", "", true, false).OfType<VisualInstance3D>()) mesh.Layers = ModelLayer;
                if (joins is VisualInstance3D visual) visual.Layers = ModelLayer;
            }
            result._interior?.Join(result, levelWalls.Where(row => (row.Flags & 0x11) == 0).Select(row => row.Tile).ToHashSet());
            foreach (var wall in result.GetChildren().OfType<Node3D>().Where(node => node is not Sprite3D && (node.HasMeta("wall_piece") || node.HasMeta("source_art") && node.GetMeta("source_art").AsString().Contains("walls", StringComparison.OrdinalIgnoreCase) && !node.HasMeta("hangs"))))
                if (!wall.Name.ToString().StartsWith("SourceWall_", StringComparison.Ordinal) && ClassicSceneryPlacement.Extent(wall) is { } room) drawn.Stand(room);
            result._paintable = drawn;
            drawn.Fasten(result._roofs!.Settle(drawn.Tops));
            foreach (var paint in result._paints) paint.Settle(drawn);
            foreach (var (thing, anchor, frame) in result._hangings) thing.Hang(drawn, anchor, frame);
            result.CloseOverDoors(doors, drawn.Tops);
            foreach (var (model, anchor) in result._boards) result.HangModel(model, anchor);
            result._paints.Clear();
            result._hangings.Clear();
            result._boards.Clear();
            IReadOnlyList<ClassicWallClosure.Leg> standing = [];
            if (assets is not null)
            {
                var kinds = graph.TopLevelObjects.Where(row => row.Elevation == elevation && row.Prototype.ObjectType == 3 && !ClassicDoorWorld.IsDoor(row)).Select(row => row.Serial).ToHashSet();
                var upright = result.GetChildren().OfType<Node3D>().Where(node => node is not Sprite3D && node.HasMeta("source_serial") && node.HasMeta("source_tile") && kinds.Contains(node.GetMeta("source_serial").AsInt32()))
                    .Select(node => (node, node.GetMeta("source_tile").AsInt32())).ToArray();
                standing = ClassicWallClosure.Close(result, upright, ModelLayer, [.. (result.GetNodeOrNull("SourceMasonryJoints")?.GetChildren() ?? []).OfType<Node3D>().Select(node => (node, node.GetMeta("from_tile").AsInt32()))], barriers);
                if (hall is not null) standing = [.. standing, .. ClassicWallClosure.Finish(result, standing, hall, ModelLayer)];
                standing = [.. standing, .. ClassicWallClosure.Back(result, standing, ClassicOpenBacks.Of(map, graph, elevation).Sides, ModelLayer)];
            }
            ClassicSourceLighting.BindFixtures(result);
            result._interior?.MountEquipment(result, tile => floorProfiles.GetValueOrDefault(floorIds[Fo1HexMath.FloorIndex(tile)]),
                result._unresolved.Add, standing);
            foreach (var (part, frame, held) in mounted)
            {
                yield return true;
                ClassicSceneryPlacement.Align(part, part.GetChild<Node3D>(0), frame, policy.PixelsPerMeter, held);
            }
            if (standing.Count > 0)
            {
                var loose = graph.TopLevelObjects.Where(row => row.Elevation == elevation && row.Prototype.ObjectType is 0 or 2 && !ClassicDoorWorld.IsDoor(row)).Select(row => row.Serial).ToHashSet();
                ClassicPropClearance.Clear(result.GetChildren().OfType<Node3D>().Where(node => node is not Sprite3D and not Light3D && node.HasMeta("source_serial") && loose.Contains(node.GetMeta("source_serial").AsInt32())), standing);
            }
            result._interior?.SeatInserts(result, result._unresolved.Add);
            // Neighbouring pieces of one wall overlap at their tops too. Their faces have been set apart where the walls were closed.
            foreach (var wall in result.GetChildren().OfType<Node3D>().Where(node => node is not Sprite3D and not Light3D && node.HasMeta("source_tile") && (node.HasMeta("wall_piece") || node.HasMeta("source_art") && node.GetMeta("source_art").AsString().Contains("walls", StringComparison.OrdinalIgnoreCase))))
            {
                var tile = wall.GetMeta("source_tile").AsInt32();
                var turn = (tile % 200 + tile / 200 * 2) % 5;
                var nudge = standing.Count > 0 ? 0 : (turn - 2) * .0022f;
                wall.Position += new Vector3(nudge, turn * -.002f, nudge);
                // Pieces painted all black only fill the back of the wall before them, and keep behind it.
                if (Path.GetFileName(wall.GetMeta("source_art", "").AsString().Replace('\\', '/')).StartsWith("black", StringComparison.OrdinalIgnoreCase)) wall.Position += new Vector3(.03f, -.03f, -.03f);
            }
            result.BindEntrances(longest);
            var shadows = new ClassicTownShadows();
            result.AddChild(shadows);
            shadows.Join([.. result.GetChildren().OfType<Node3D>().Where(node => node is not Sprite3D and not Light3D && (node.HasMeta("wall_piece") || node.HasMeta("source_art") && node.GetMeta("source_art").AsString().Contains("walls", StringComparison.OrdinalIgnoreCase)))], ModelLayer);
            result.SetMeta("joined_shadows", shadows.Joined);
            ClassicSourceLighting.BindEmission(result);
            ClassicGroundContact.Bake(result, dressedFloors, caveWalls.Keys);
            result.SetMeta("interior_wall_models", result._interior?.Walls ?? 0);
            result.SetMeta("interior_fixtures", result._interior?.Fixtures ?? 0);

            var hasRooms = covered.Contains(true);
            var masonry = corbels.Count > 0;
            var desktopLighting = RenderingServer.GetCurrentRenderingMethod() == "forward_plus" &&
                !tracked;
            var environment = new Godot.Environment
            {
                BackgroundMode = Godot.Environment.BGMode.Color,
                BackgroundColor = new Color("111516"),
                AmbientLightSource = Godot.Environment.AmbientSource.Color,
                AmbientLightSkyContribution = 0,
                AmbientLightColor = new Color(caveGround ? "c8d6f6" : "bfcee0"),
                AmbientLightEnergy = policy.AmbientEnergy * (masonry ? .57f : caveGround ? .83f : 1),
                TonemapMode = Godot.Environment.ToneMapper.Filmic,
                TonemapExposure = !caveGround ? 1.14f : masonry ? 1.86f : 2.16f,
                GlowEnabled = true,
                GlowBlendMode = Godot.Environment.GlowBlendModeEnum.Additive,
                GlowIntensity = caveGround ? .38f : .17f,
                GlowBloom = .02f,
                GlowHdrThreshold = 1.2f,
                TonemapWhite = 3.25f,
                AdjustmentEnabled = !caveGround,
                AdjustmentSaturation = .84f,
                AdjustmentContrast = 1.03f,
                SsilEnabled = desktopLighting && (hasRooms || masonry),
                SsilRadius = 2.15f,
                SsilIntensity = .83f,
                SsilSharpness = .72f,
                SsrEnabled = desktopLighting && caveGround,
                SsrMaxSteps = 36,
                SsrDepthTolerance = .12f,
                SsaoEnabled = true,
                SsaoRadius = policy.AmbientOcclusionRadius,
                SsaoIntensity = 2.32f,
                SsaoPower = 1.66f,
                SsaoLightAffect = 0.54f,
                VolumetricFogEnabled = true,
                VolumetricFogDensity = caveGround ? 0.017f : 0.004f,
                VolumetricFogAlbedo = new Color(caveGround ? "758eab" : "d3b891"),
                VolumetricFogLength = 90,
                VolumetricFogAmbientInject = 0.14f,
                VolumetricFogAnisotropy = 0.45f,
            };

            result._air = new WorldEnvironment { Environment = environment };
            if (!aside) result.AddChild(result._air);
            // A room-sized reflection supplements direct light. Include the
            // physical ceiling even in overhead view. Exclude actors, swinging
            // doors and billboards so a frozen pose cannot appear in a floor.
            if (caveGround && assets is not null && DisplayServer.GetName() != "headless")
            {
                result._roomReflection = new ReflectionProbe
                {
                    Name = "RoomReflection",
                    Interior = true,
                    BoxProjection = true,
                    Size = new Vector3(21, masonry ? 5.1f : 8f, 21),
                    AmbientMode = ReflectionProbe.AmbientModeEnum.Disabled,
                    EnableShadows = desktopLighting,
                    Intensity = .83f,
                    MaxDistance = 22,
                    BlendDistance = 2.8f,
                    CullMask = SharedLayer | StaticReflectionLayer | CaveCeilingLayer,
                    ReflectionMask = SharedLayer | ModelLayer | CaveCeilingLayer,
                    UpdateMode = ReflectionProbe.UpdateModeEnum.Once,
                    Position = Fo1HexMath.Center(map.EnteringTile) + Vector3.Up * 1.35f
                };
                result.AddChild(result._roomReflection);
            }
            var sun = new DirectionalLight3D
            {
                RotationDegrees = caveGround ? new(-32, -56, 0) : new(-36, -62, 0),
                LightColor = new Color(caveGround ? "c9daf3" : "ffe9cb"),
                LightEnergy = masonry ? .29f : caveGround ? .71f : 1.52f,
                ShadowEnabled = true,
                DirectionalShadowMode = DirectionalLight3D.ShadowMode.Parallel4Splits,
                DirectionalShadowMaxDistance = 65,
                ShadowBias = 0.02f,
                ShadowNormalBias = 0.26f,
                LightAngularDistance = 0f,
                ShadowBlur = 1.45f
            };
            result.AddChild(sun);
            result._sun = sun;
            result.Outdoors = assets is not null && !caveGround && stone is not null && groundPalette is not null;
            if (result.Outdoors) ClassicCountrySky.ShadeAll(sun);
            if (assets is not null && !result.Outdoors)
                result.SetMeta("ways_out", ClassicWayOut.Build(result, [.. graph.TopLevelObjects.Where(row => row.Elevation == elevation && (row.Flags & 1) == 0 && Fallout1NativeObjectGraphReader.IsExitGrid(row.Prototype))],
                    levelWalls.Select(row => row.Tile).ToHashSet(), caveGround, WallMaterial(assets.Material(caveGround ? assets.Recipe.CaveWall : assets.Recipe.VaultWall)), WallMaterial(assets.Material(caveGround ? assets.Recipe.CaveFloor : assets.Recipe.VaultWall))));
            if (result.Outdoors) result._soil = ClassicHorizon.Soil(groundPalette!);
            gorge?.Build(result, assets!, assets!.Recipe.Gorge!, result._soil == default ? new(.12f, .09f, .06f) : result._soil);
            if (groundPalette is not null && !caveGround && stone is not null && DisplayServer.GetName() != "headless")
                ClassicHorizon.AddTo(result, environment, sun, stone, groundPalette, landDepth, shafts);
            // Broad, low grazing light represents diffuse bounce on the
            // sheltered side. No additional source object or gameplay light.
            if (caveGround)
            {
                var bounce = new DirectionalLight3D
                {
                    Name = "EnclosureBounce",
                    RotationDegrees = new(-18, 128, 0),
                    LightColor = new Color("ffd2a0"),
                    LightEnergy = masonry ? .16f : .29f,
                    LightSpecular = .23f,
                    LightVolumetricFogEnergy = 0,
                    ShadowEnabled = false
                };
                result.AddChild(bounce);
                if (hasRooms)
                    result._roomLighting = new ClassicRoomLighting(covered, environment, sun, bounce,
                        result._roomReflection, policy.AmbientEnergy, masonry);
            }
            else if (hasRooms)
                result._roomLighting = new ClassicRoomLighting(covered, environment, sun, null,
                    null, policy.AmbientEnergy, false);
            result.Camera = new ClassicWorldCamera
            {
                Name = "ClassicWorldCamera",
                Current = !aside,
                Focus = result.Relief.Foot(Fo1HexMath.Center(map.EnteringTile)),
                Distance = policy.CameraDistance,
                Pitch = policy.CameraPitch,
                Fov = policy.CameraFieldOfView,
                MaximumDistance = policy.CameraMaximumDistance,
                MinimumDistance = policy.CameraMinimumDistance,
                FramePadding = policy.CameraFramePadding,
                ShadowLight = result.Outdoors ? null : sun,
            };
            result.Camera.ToggleRoofs += result._roofs.Toggle;
            result.AddChild(result.Camera);
            if (assets is not null && DisplayServer.GetName() != "headless")
                result.Contours = Presentation.Rendering.Illustration.AddTo(result.Camera, PresentationLayer);
            result.LevelBounds = levelBounds ?? floorBounds ?? new Aabb(Fo1HexMath.Center(map.EnteringTile), Vector3.Zero);
            if (elevation != map.EnteringElevation || !result.Navigation.FloorBacked.Contains(map.EnteringTile))
                result.FrameLevel();
            var ui = new CanvasLayer();
            result.AddChild(ui);
            result.Caption = new Label
            {
                Position = new(20, 44),
                Text = $"FALLOUT  /  {map.Name} · Map inspection\n" +
                    "WASD pan · right-drag orbit · wheel zoom · G grid · Ctrl+wheel radius · R roofs" +
                    (result.Unresolved.Count == 0 ? "" : $"\n{result.Unresolved.Count} unresolved presentation bindings"),
                MouseFilter = Control.MouseFilterEnum.Ignore,
            };
            ui.AddChild(result.Caption);
            result.Camera.CullMask = SharedLayer | (result.ShowModels ? ModelView : SpriteLayer);
            var presentation = new ClassicPresentationControls();
            result.AddChild(presentation);
            presentation.Configure(result);
            result.SetMeta("source_map", mapPath);
            result.SetMeta("source_elevation", elevation);
            result.SetMeta("script_execution", "unimplemented");
            result.SetMeta("unresolved_objects", result.Unresolved.Count);
            result.SetMeta("sprite_reference_objects", result.SpriteFallbackObjects);
            result.SetMeta("sprite_replacements_missing", JsonSerializer.Serialize(result._spriteGaps));
            var authored = result.GetChildren().OfType<Node3D>().Where(node => node.HasMeta("authored_model"))
                .GroupBy(node => node.GetMeta("authored_model").AsString()).ToDictionary(group => group.Key, group => group.Count());
            var creatures = result.GetChildren().OfType<ClassicCreatureBody>().ToArray();
            var instanceShaders = result.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>()
                .SelectMany(mesh => Enumerable.Range(0, mesh.Mesh.GetSurfaceCount()).Select(mesh.GetActiveMaterial))
                .OfType<ShaderMaterial>().Where(material => material.Shader.Code.Contains("instance uniform", StringComparison.Ordinal))
                .GroupBy(material => material.ResourceName).ToDictionary(group => group.Key, group => group.Count());
            GD.Print($"OPENNV_CLASSIC_MODELS map={map.Name} elevation={elevation} authored={JsonSerializer.Serialize(authored)} " +
                $"creatures={creatures.Length} spriteReferences={result.SpriteFallbackObjects} instanceShaderSurfaces={JsonSerializer.Serialize(instanceShaders)}");
            if (result._drawnWalls.Count != 0)
                GD.Print($"OPENNV_CLASSIC_DRAWN_WALLS map={map.Name} elevation={elevation} assets={JsonSerializer.Serialize(result._drawnWalls)}");
            if (result._drawnProps.Count != 0)
                GD.Print($"OPENNV_CLASSIC_DRAWN_PROPS map={map.Name} elevation={elevation} assets={JsonSerializer.Serialize(result._drawnProps)}");
            if (result._drawnPeople.Count != 0)
                GD.Print($"OPENNV_CLASSIC_DRAWN_ACTORS map={map.Name} elevation={elevation} assets={JsonSerializer.Serialize(result._drawnPeople)}");
            if (result._spriteGaps.Count != 0)
                GD.Print($"OPENNV_CLASSIC_3D_GAPS map={map.Name} elevation={elevation} assets={JsonSerializer.Serialize(result._spriteGaps)}");
            GD.Print($"OPENNV_FO1_WORLD_PREVIEW map={map.Name} elevation={elevation} objects={result.PresentedObjects} " +
                $"wallHexes={result.WallHexes} structural={result._interior?.Walls ?? 0} unmodeled={result.MissingModels} unresolved={result.Unresolved.Count} scriptPrograms={map.LiveScripts.Count} gameplay=unimplemented");
            foreach (var failure in result.Unresolved) GD.Print($"OPENNV_FO1_WORLD_UNRESOLVED {failure}");
            if (aside) result.Rest(true);
        }
    }

    private void ReleaseCut()
    {
        if (Gorge is not null && _worn is not null && IsInstanceValid(_worn.Land))
            _worn.Land.Cut(Gorge, null);
    }

    public override void _ExitTree() => Release();
    /// <summary>Does away with a map that never came into the scene.</summary>
    internal void Discard()
    {
        Release();
        Free();
    }
    private bool _released;
    private void Release()
    {
        if (_released) return;
        _released = true;
        ReleaseCut();
        if (_air is not null && _air.GetParent() is null) _air.Free();
        _interior?.Dispose();
        if (_ownsAssets) _assets?.Dispose();
        if (_ownsAuthored) _authored?.Dispose();
    }

    internal void FrameLevel() => Camera.FrameLevel(LevelBounds);

    private ClassicMapNavigation? _passages;
    private HashSet<int>? _reachable;
    private int _gridSeed = -1;

    internal void RevealPlayer(Vector3 position, int tile, ClassicMapNavigation passages)
    {
        _playerPosition = position;
        _gridPlayer = tile;
        if (_passages == passages && (_gridSeed == tile || _reachable?.Contains(tile) == true)) return;
        _passages = passages;
        _reachable = ClassicHexGrid.ConnectedFloor(tile, passages.Walkable);
        _gridSeed = -1;
        GD.Print($"OPENNV_CLASSIC_GRID map={MapName} connected={_reachable.Count} passages={passages.Walkable.Count} floors={passages.FloorBacked.Count}");
    }

    public override void _Process(double delta)
    {
        if (Camera is null) return;
        if (GetViewport().GetCamera3D() is { } looking) ClassicScenerySprite.Look(looking.CullMask);
        var observer = BoardObserver ?? Camera;
        var board = observer.Current && (BoardObserver is not null || !Camera.FirstPerson);
        var limit = Camera.GridDisplay.Limit;
        if (board && limit >= 0 && _reachable is not null &&
            (_gridLimit != limit || _gridSeed == -1 || _gridSeed != _gridPlayer && limit != int.MaxValue))
        {
            _gridSeed = _gridPlayer;
            _gridLimit = limit;
            var visible = limit == int.MaxValue ? _reachable :
                ClassicHexGrid.ConnectedFloor(_gridPlayer, _reachable, limit);
            var mesh = ClassicHexBlockout.GridMesh(visible, Relief);
            if (_grid is null)
            {
                _grid = ClassicHexBlockout.Grid(mesh);
                AddChild(_grid);
            }
            else _grid.Mesh = mesh;
            _grid.SetMeta("opennv_grid_tiles", visible.Count);
        }
        if (_grid is not null) _grid.Visible = !_quietGrid && board && limit >= 0 && _playerPosition.HasValue;
        var focus = _playerPosition ?? Camera.Focus;
        // Only over somebody who is watched from above; a town looked at from outside keeps all its roofs.
        _roofs?.Reveal(board && _playerPosition is { } under && !Presentation.FreeFlight.Active ? under : null);
        LampShadows.Advance(GetViewport(), delta);
        _roomLighting?.Update(focus);
        if (_roomReflection is { } probe && new Vector2(probe.Position.X - focus.X, probe.Position.Z - focus.Z).LengthSquared() > 36)
            probe.Position = new Vector3(focus.X, 1.35f, focus.Z);
        // Telling a material anything has it sent to the card again, so that is done only when there is something new to tell.
        var opened = (_playerPosition.HasValue && board, board ? focus + Vector3.Up : Vector3.Zero, board ? observer.GlobalPosition : Vector3.Zero, _wallMaterials.Count);
        if (_opened != opened)
        {
            _opened = opened;
            foreach (var material in _wallMaterials)
            {
                material.SetShaderParameter("reveal_player", _playerPosition.HasValue && board);
                material.SetShaderParameter("player_world", (_playerPosition ?? Camera.Focus) + Vector3.Up);
                material.SetShaderParameter("camera_world", observer.GlobalPosition);
            }
        }
    }
}
