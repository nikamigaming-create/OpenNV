using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.People;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Bodies;

/// <summary>
/// Gives everybody and everything in a mission its body: our own model, one of the player's own later game, or the painted picture under a
/// sign that says what is missing. Only for the main thread.
/// </summary>
/// <param name="newVegasRoot">Where the later game lies that lends its people. Without it nearly everything stays painted.</param>
internal sealed class TacticsBodyMaker : IDisposable
{
    private const string Campaign = "fallout-tactics";
    // What people of ours in another shape are built on. Nothing of them is seen.
    private const string Hidden = "OutfitWasteland01";

    private readonly TacticsLooks _looks = TacticsLooks.Read(Godot.FileAccess.GetFileAsBytes("res://" + TacticsLooks.Path));
    private readonly TacticsClothing _clothing;
    private readonly TacticsLikeness _likeness = TacticsLikeness.Read(Godot.FileAccess.GetFileAsBytes("res://" + TacticsLikeness.Path));
    private readonly ClassicOwnedWorldAssets? _assets;
    private readonly TacticsInstall _install;
    private readonly IReadOnlyList<TacticsRace> _races;
    private readonly TacticsThings _things;
    private readonly TacticsPainter _painter;
    private readonly TacticsHandling? _hands;
    private readonly Dictionary<string, TacticsMotions> _motions = [];
    private readonly HashSet<uint> _facesTaken = [];

    internal TacticsBodyMaker(TacticsContent content, string? newVegasRoot)
    {
        _clothing = TacticsClothing.Read(Godot.FileAccess.GetFileAsBytes("res://" + TacticsClothing.Path), _looks);
        _assets = newVegasRoot is null ? null : new(newVegasRoot);
        _install = content.Install;
        _races = content.Tables.Races;
        _things = new(content.Install, _looks, _assets);
        _painter = new(content.Install);
        _hands = _assets is null ? null : new(_looks, _assets);
    }

    /// <summary>What the later game and we ourselves lend. Null without the later game.</summary>
    internal ClassicOwnedWorldAssets? Assets => _assets;

    /// <summary>What was asked for and has no model yet, in words.</summary>
    internal SortedSet<string> StillMissing { get; } = new(StringComparer.Ordinal);

    internal ITacticsBody For(TacticsActor actor)
    {
        var sprite = actor.Placed.Sprite ?? throw new InvalidDataException($"{actor.Placed.Name} {actor.Placed.Slot} has no sprite.");
        var body = Make(actor, sprite, _likeness.Of(actor));
        if (body.Missing is { } what) StillMissing.Add(what);
        return body;
    }

    /// <summary>A thing as it lies on the ground.</summary>
    internal Node3D ForItem(string sprite) => Noted(_things.Of(sprite));

    internal Node3D ForItem(TacticsGear gear) => ForItem(gear.Kind.Sprite);

    /// <summary>Whatever stands around in a mission, vehicles too.</summary>
    internal Node3D ForFixture(TacticsFixture fixture) => fixture.Placed.Sprite is { Length: > 0 } sprite
        ? Noted(_things.Of(sprite, fixture.Placed.Sequence, TacticsColours.Of(fixture.Dyes))) : new Node3D();

    /// <summary>What a door is instead of its painted panel, in a box of this size. Null while nobody has made a model of it.</summary>
    internal Node3D? ForDoor(string sprite, Vector3 box)
    {
        var model = _things.Door(sprite, box);
        if (model is null) StillMissing.Add($"door {TacticsLooks.Plain(sprite)}");
        return model;
    }

    internal void PoseFixtures(double seconds) => _things.Pose(seconds);

    public void Dispose() => _assets?.Dispose();

    private TacticsBody Make(TacticsActor actor, string sprite, TacticsWho who)
    {
        if (!_install.Has(sprite))
        {
            var absent = TacticsThings.Absent(sprite);
            var suit = _looks.SealedSuit(actor.Hands.Armour?.Placed.Sprite, who.Female);
            var equipped = suit is not null && _install.Has(SpriteFile(suit)) ? SpriteFile(suit) : null;
            var resolved = equipped ??
                TacticsRaceSprite.Of(_races, _looks, _install.Has, sprite, actor.Race, actor.Gender, actor.Hands.Armour is not null);
            if (resolved is null) return new TacticsStillBody(TacticsMotions.None, new Node3D(), absent);
            var source = equipped is null ? "race table" : "equipped suit";
            StillMissing.Add($"{absent}. Using {TacticsLooks.Plain(resolved)} from the {source}.");
            sprite = resolved;
        }
        var motions = MotionsOf(sprite);
        switch (_looks.Of(sprite))
        {
            case TacticsPeopleLook when _assets is not null:
            case TacticsRigLook { Rig: TacticsRig.Suit } when _assets is not null:
                return Person(actor, sprite, who, motions);
            case TacticsBeastLook look when _assets is not null:
                return new TacticsBeastBody(motions, _looks, look, _assets, who.Number);
            case TacticsThingLook look when _things.Model(look.Model) is { } model:
                return look.Motion switch
                {
                    TacticsStandingMotion.Still => new TacticsStillBody(motions, model),
                    TacticsStandingMotion.Animated => new TacticsStillBody(motions, model, animate: true),
                    TacticsStandingMotion.Floating => new TacticsFloatingBody(motions, model, new(_things.WithAnimations(sprite))),
                    _ => throw new InvalidDataException($"Unsupported standing motion {look.Motion}."),
                };
            case TacticsRigLook look when !TacticsThings.IsThere(look.Model):
                throw new FileNotFoundException($"Missing Tactics rig for {sprite}.", look.Model);
            case TacticsRigLook { Rig: TacticsRig.Humanoid } look when _assets is not null:
                return new TacticsHumanBody(motions, _hands!, _ => Sculpted(look, who), armour: null, FallsForward(who));
            case TacticsRigLook look when look.Rig is not (TacticsRig.Humanoid or TacticsRig.Suit):
                return new TacticsMachineBody(motions, _things.Model(look.Model)!, who.Number, look);
            case TacticsMissingLook look:
                return Painted(actor, sprite, who, motions, look.What);
            case null:
                return Painted(actor, sprite, who, motions, $"nobody has said what {sprite} looks like");
            default:
                return Painted(actor, sprite, who, motions, "the people of Fallout: New Vegas");
        }
    }

    private TacticsMotions MotionsOf(string sprite)
    {
        var name = TacticsLooks.Plain(sprite);
        return _motions.TryGetValue(name, out var known) ? known : _motions[name] = TacticsMotions.Of(_things.Beginning(sprite));
    }

    private TacticsPaintedBody Painted(TacticsActor actor, string sprite, TacticsWho who, TacticsMotions motions, string what)
    {
        var armour = actor.Hands.Armour?.Placed.Sprite;
        return new(motions, _painter, new(sprite, TacticsColours.Of(actor.Dyes)), what, _things.BoxOf(sprite).Y, other => SpriteFile(_looks.Dressed(sprite, armour, other, who.Female).Sprite));
    }

    private static string SpriteFile(string plain) => "sprites/" + plain;

    private TacticsHumanBody Person(TacticsActor actor, string sprite, TacticsWho who, TacticsMotions motions)
    {
        var armour = actor.Hands.Armour?.Placed.Sprite;
        // Whoever changes their clothes keeps their face, though it is taken by then: by themselves.
        var others = _facesTaken.ToHashSet();
        return new(motions, _hands!, Dress, armour, FallsForward(who));

        ClassicPlayerBody? Dress(string? worn)
        {
            var (dressed, row) = _looks.Dressed(sprite, armour, worn, who.Female);
            var clothing = _looks.Of(dressed);
            if (clothing is TacticsRigLook { Rig: TacticsRig.Suit } suit) return Sculpted(suit, who);
            if (clothing is not TacticsPeopleLook look) return null;
            var binding = BindingOf(look, row, who);
            ClassicPlayerBody body;
            if (who.Known is { } known)
                body = _assets!.Described(binding, who.Number, _hands!.Poses, crowd => Describe(known, crowd, binding, who.Female));
            else
            {
                var taken = others.ToHashSet();
                body = _assets!.Stranger(binding, who.Number, taken, _hands!.Poses, who.HairColor);
                _facesTaken.UnionWith(taken);
            }
            return TacticsDress.Apply(body, _clothing.Of(dressed, worn), actor.Dyes, _assets!);
        }
    }

    private static ClassicHumanBinding BindingOf(TacticsPeopleLook look, TacticsArmourLook? armour, TacticsWho who)
    {
        var outfits = armour?.Outfits ?? (who.Female ? look.Womens ?? look.Outfits : look.Outfits);
        // Only those with skin of their own can have it in more than one colour.
        var descents = look.Cast is "ghoul" ? null : who.Known is { } known ? [known.Descent] : who.Descents;
        return new(look.Sprites, who.Female, outfits[0], FaceDonor: 0, armour?.Remaining ?? look.Remaining ?? "", ShoulderWidth: look.Shoulders, WaistWidth: look.Waist,
            Helmet: armour?.Helmet ?? look.Helmet, VaryResidents: true, Cast: look.Cast, Races: descents, Outfits: outfits, Scale: look.Scale);
    }

    private static ClassicPerson Describe(TacticsKnown known, ClassicLook crowd, ClassicHumanBinding binding, bool female)
    {
        string[] helmet = binding.Helmet is { } hat ? [hat] : [];
        return new(Campaign, known.Names[0], known.Who, Female: female, Face: crowd.Face.ObjectId, Years: known.Years, Features: known.Features, Hair: known.Hair, HairColor: known.HairColor, Eyes: known.Eyes, Beard: known.Beard,
            Wears: [crowd.Outfit, .. helmet, .. known.Also ?? []], Height: known.Height,
            Shoulders: Math.Clamp(known.Shoulders * binding.ShoulderWidth, ClassicHumanoidShape.Narrowest, ClassicHumanoidShape.BroadestShoulders), Waist: Math.Clamp(known.Waist * binding.WaistWidth, ClassicHumanoidShape.Narrowest, ClassicHumanoidShape.BroadestWaist));
    }

    private ClassicPlayerBody Sculpted(TacticsRigLook look, TacticsWho who)
    {
        if (!TacticsThings.IsThere(look.Model)) throw new FileNotFoundException("Missing Tactics sculpture.", look.Model);
        var binding = new ClassicHumanBinding([look.Model], Female: look.Rig == TacticsRig.Suit && who.Female, Hidden, FaceDonor: 0, Remaining: "", VaryResidents: true, Scale: look.Scale);
        var actor = _assets!.Stranger(binding, who.Number, taken: [], _hands!.Poses, sculpture: _assets.OwnModel(look.Model));
        if (look.SpeechFace && actor.SpeaksWith != "face") throw new InvalidDataException($"{look.Model} lost its speaking shapes.");
        return actor;
    }

    private static bool FallsForward(TacticsWho who) => who.Number % 3 == 0;

    private Node3D Noted(Node3D thing)
    {
        if (thing.HasMeta(TacticsThings.Missing)) StillMissing.Add(thing.GetMeta(TacticsThings.Missing).AsString());
        return thing;
    }
}
