using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>Retains immutable image resources, not per-surface material or animation state.</summary>
internal sealed class NativeDdsTextureCache(long budgetBytes, int maximumEntries = 4096)
{
    internal readonly record struct Key(string Source, bool Normal, bool Holes, string? LogicalPath);
    private sealed record Entry(Key Key, WeakReference<byte[]> Payload, Texture2D Texture, long Bytes);
    private readonly object _gate = new();
    private readonly Dictionary<Key, LinkedListNode<Entry>> _entries = [];
    private readonly LinkedList<Entry> _lru = [];
    // No longer kept for anybody new, but perhaps still on a model somewhere.
    private readonly Queue<(Texture2D Texture, long Unused)> _leaving = new();
    private const int LookedOver = 4;
    private long _bytes, _hits, _misses;
    private const long MillisecondsUnused = 5000;
    private bool _retired;

    internal object State
    {
        get
        {
            lock (_gate) return new { bytes = _bytes, budgetBytes, entries = _entries.Count, hits = _hits, misses = _misses, leaving = _leaving.Count, retired = _retired };
        }
    }

    internal Texture2D Get(Key key, byte[] payload, Func<(Texture2D Texture, long Bytes)> create)
    {
        if (budgetBytes < 1 || maximumEntries < 1) throw new ArgumentOutOfRangeException(nameof(budgetBytes));
        lock (_gate)
        {
            ObjectDisposedException.ThrowIf(_retired, this);
            if (_entries.TryGetValue(key, out var found))
            {
                if (found.Value.Payload.TryGetTarget(out var prior) && ReferenceEquals(prior, payload) &&
                    GodotObject.IsInstanceValid(found.Value.Texture))
                {
                    ++_hits;
                    _lru.Remove(found);
                    _lru.AddLast(found);
                    return found.Value.Texture;
                }
                Remove(found);
            }
            ++_misses;
            LetGo();
            var (texture, bytes) = create();
            if (bytes <= 0) throw new InvalidDataException("Texture cache requires its complete uploaded data extent.");
            if (bytes > budgetBytes) return texture;
            while ((_bytes + bytes > budgetBytes || _entries.Count >= maximumEntries) && _lru.First is { } oldest) Remove(oldest);
            var entry = new Entry(key, new(payload), NativeShare.Share(texture), bytes);
            _entries.Add(key, _lru.AddLast(entry));
            _bytes += bytes;
            return texture;
        }
    }

    private void Remove(LinkedListNode<Entry> entry)
    {
        _entries.Remove(entry.Value.Key);
        _lru.Remove(entry);
        _bytes -= entry.Value.Bytes;
        _leaving.Enqueue((entry.Value.Texture, 0));
    }

    // A texture goes once no model has used it for a while. Whoever was handed it just before it left has long put it on something by then, or
    // is a menu, which keeps it for itself and may go on doing so.
    private void LetGo()
    {
        for (var turn = Math.Min(LookedOver, _leaving.Count); turn > 0; turn--)
        {
            var (texture, unused) = _leaving.Dequeue();
            var now = System.Environment.TickCount64;
            if (!NativeShare.IsUnused(texture)) unused = 0;
            else if (unused == 0) unused = now;
            else if (now - unused > MillisecondsUnused)
            {
                NativeShare.TakeBack(texture);
                continue;
            }
            _leaving.Enqueue((texture, unused));
        }
    }

    internal void Retire()
    {
        lock (_gate)
        {
            _retired = true;
            foreach (var texture in _lru.Select(entry => entry.Texture).Concat(_leaving.Select(left => left.Texture)))
                NativeShare.TakeBack(texture);
            _entries.Clear();
            _lru.Clear();
            _leaving.Clear();
            _bytes = 0;
        }
    }
}
