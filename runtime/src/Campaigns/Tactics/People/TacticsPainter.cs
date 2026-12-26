using System.Collections.Concurrent;
using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.People;

/// <summary>A sprite in the colours somebody wears.</summary>
internal sealed record TacticsPaintedLook(string Sprite, TacticsColours Colours);

/// <param name="Steps">How many pictures it shows one after another.</param>
internal sealed record TacticsPaintedCard(ArrayMesh Mesh, float Height, int Steps);

/// <summary>
/// Unpacks the painted movements of people. There are far too many to do that before anybody needs them, so each is done in the background
/// when it is first asked for. Until it is there, people go on with what they were doing.
/// </summary>
internal sealed class TacticsPainter(TacticsInstall install)
{
    private sealed record Opened(TacticsReader File, TacticsSprite Sprite);
    private sealed record Painted(TacticsFigureSheet Sheet, Vector3 Size);

    private readonly ConcurrentDictionary<string, Lazy<Opened>> _sprites = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<(TacticsPaintedLook Look, string Movement), Task<Painted>> _begun = [];
    private readonly Dictionary<(TacticsPaintedLook Look, string Movement), TacticsPaintedCard> _cards = [];

    /// <param name="names">What the movement may be called, the best name first. A star at the end stands for anything.</param>
    internal TacticsPaintedCard? Card(TacticsPaintedLook look, string[] names)
    {
        var key = (look, string.Join(' ', names));
        if (_cards.TryGetValue(key, out var card)) return card;
        if (!_begun.TryGetValue(key, out var work)) _begun[key] = work = Task.Run(() => Paint(look, names));
        if (!work.IsCompleted) return null;
        var painted = work.GetAwaiter().GetResult();
        _begun.Remove(key);
        return _cards[key] = new(TacticsFigures.Card(painted.Sheet, painted.Size), painted.Size.Y, painted.Sheet.Order.Length);
    }

    private Painted Paint(TacticsPaintedLook look, string[] names)
    {
        var opened = _sprites.GetOrAdd(look.Sprite, name => new(() => Open(name))).Value;
        var movement = names.Select(name => Find(opened.Sprite, name)).FirstOrDefault(found => found is not null) ?? opened.Sprite.Sequences[0];
        // Two movements of one sprite would read the same file at the same time.
        lock (opened) return new(TacticsFigureSheet.Paint(opened.Sprite, movement, TacticsSprite.ReadPictures(opened.File, opened.Sprite.Animations[movement.Animation]), look.Colours), TacticsFigures.SizeOf(opened.Sprite));
    }

    private static TacticsSequence? Find(TacticsSprite sprite, string name) => name.EndsWith('*')
        ? sprite.Sequences.FirstOrDefault(sequence => sequence.Name.StartsWith(name[..^1], StringComparison.OrdinalIgnoreCase))
        : sprite.Sequences.FirstOrDefault(sequence => sequence.Name.Equals(name, StringComparison.OrdinalIgnoreCase));

    private Opened Open(string name)
    {
        var file = new TacticsReader(install.Read(name), name);
        return new(file, TacticsSprite.Read(file));
    }
}
