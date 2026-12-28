exec(open('D:/code/OpenNV/local/wild/e3.py').read())
import os
save('runtime/tools/FlightAudit/WildlifeWatch.cs',open('local/wild/draft/WildlifeWatch.cs',encoding='utf8').read().replace("""        if (_subject is null) Cruise(around, delta); else""","""        // No time went by: only the picture is set up again on whoever moved meanwhile.
        if (delta == 0 && _subject is { } still && _swooped >= _swoop) (_look, _high) = Frame(still, around);
        else if (_subject is null) Cruise(around, delta); else"""))
f=open('local/wild/draft/FlightAudit.Wildlife.cs',encoding='utf8').read()
f=f.replace("Dictionary<FalloutFormKey, (float Tall, float Long)> _sizes","Dictionary<FalloutFormKey, (string Kind, float Tall, float Long)> _known")
f=f.replace("""            if (!_sizes.TryGetValue(one.Key, out var size)) _sizes[one.Key] = size = SizeOf(one.Body);
            return new WildlifeSighting(one.Key, one.Kind, one.Body.GlobalPosition, size.Tall, size.Long,""","""            if (!_known.TryGetValue(one.Key, out var known))
            {
                var (tall, length) = SizeOf(one.Body);
                _known[one.Key] = known = (_game.KindOf(one.Key), tall, length);
            }
            return new WildlifeSighting(one.Key, known.Kind, one.Body.GlobalPosition, known.Tall, known.Long,""")
save('runtime/tools/FlightAudit/FlightAudit.Wildlife.cs',f)
if os.path.exists('runtime/tools/FlightAudit/WildlifeCamera.cs'):
    os.remove('runtime/tools/FlightAudit/WildlifeCamera.cs')
    if os.path.exists('runtime/tools/FlightAudit/WildlifeCamera.cs.uid'): os.remove('runtime/tools/FlightAudit/WildlifeCamera.cs.uid')
p='runtime/src/RuntimeCoordinator.Flight.cs'
s=open(p,encoding='utf8').read()
i=s.index("    /// <summary>A living or dead animal of the land around.</summary>"); j=s.index("    /// <summary>What a person is made of and where each piece")
s=s[:i]+'''    /// <summary>Somebody or something alive in the land around, or dead: a person or a creature, and whom it fights.</summary>
    internal readonly record struct Being(FalloutFormKey Key, Node3D Body, bool Person, FalloutFormKey? Foe, bool Dead);
    internal IEnumerable<Being> Living()
    {
        if (_nativeReferencePresentation is not { } shown || _nativeReferences is not { } world) yield break;
        foreach (var (key, node) in shown.Nodes)
        {
            if (!IsInstanceValid(node) || node is not (World.Actors.RuntimeNativeCreature or World.Actors.RuntimeNativeNpc) || !node.IsVisibleInTree()) continue;
            var state = world.Get(key);
            yield return new(key, node, node is World.Actors.RuntimeNativeNpc, state.Engagement?.Target, state.Injury?.Dead == true);
        }
    }

    internal FalloutFormKey PlayerKey => NativePlayerReference;

    /// <summary>What the records call the kind of somebody or something.</summary>
    internal string KindOf(FalloutFormKey key) =>
        _nativePluginStack!.GetEffective(_nativeReferences!.Get(key).Base).ReadSubrecords().FirstOrDefault(field => field.Signature == "EDID") is { } name ? FalloutDialogueTopic.Text(name.Data.Span) : key.ToString();

    /// <summary>Every loaded thing that can be seen and nobody is: plants, stones, fences, walls.</summary>
    internal IEnumerable<(FalloutFormKey Key, Node3D Body)> Things() => _nativeReferencePresentation is not { } shown ? [] :
        shown.Nodes.Where(pair => IsInstanceValid(pair.Value) && pair.Value is not (World.Actors.RuntimeNativeCreature or World.Actors.RuntimeNativeNpc) && pair.Value.IsVisibleInTree()).Select(pair => (pair.Key, pair.Value));

'''+s[j:]
save(p,s)
