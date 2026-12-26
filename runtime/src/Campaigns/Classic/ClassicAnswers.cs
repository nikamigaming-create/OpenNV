using System.Collections;
using System.Diagnostics.CodeAnalysis;

namespace OpenNV.Runtime.Campaigns.Classic;

/// <summary>Values worked out only when a script asks for one. A map holds thousands and an event reads a handful.</summary>
internal sealed class ClassicAnswers<TKey>(Func<TKey, int?> answer) : IReadOnlyDictionary<TKey, int> where TKey : notnull
{
    public bool TryGetValue(TKey key, [MaybeNullWhen(false)] out int value)
    {
        var found = answer(key);
        value = found ?? 0;
        return found is not null;
    }
    public bool ContainsKey(TKey key) => answer(key) is not null;
    public int this[TKey key] => answer(key) ?? throw new KeyNotFoundException($"Nothing answers {key}.");
    public IEnumerable<TKey> Keys => throw new NotSupportedException("These values can only be asked for one at a time.");
    public IEnumerable<int> Values => throw new NotSupportedException("These values can only be asked for one at a time.");
    public int Count => throw new NotSupportedException("These values can only be asked for one at a time.");
    public IEnumerator<KeyValuePair<TKey, int>> GetEnumerator() => throw new NotSupportedException("These values can only be asked for one at a time.");
    IEnumerator IEnumerable.GetEnumerator() => GetEnumerator();
}
