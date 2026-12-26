using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.FaceGen;
using OpenNV.Runtime.Presentation.Speech;

namespace OpenNV.Runtime.World.Actors;

/// <summary>
/// What people say of their own accord: a hello in passing, a shout in a fight, a word about what they see. Nobody waits for it to end, it is not kept
/// in a save, and it gives way to every real conversation.
/// </summary>
internal partial class RuntimeNativeSpeech
{
    private sealed class Shouted(FalloutDialogueInfo info, FalloutDialogueSpeaker identity, FalloutFormKey subject, Node3D body, int weight)
    {
        internal readonly FalloutDialogueInfo Info = info;
        internal readonly FalloutDialogueSpeaker Identity = identity;
        internal readonly FalloutFormKey Subject = subject;
        internal readonly Node3D Body = body;
        internal readonly RuntimeNativeNpc? Face = body as RuntimeNativeNpc;
        internal readonly int Weight = weight;
        internal int Response = -1;
        internal bool Ended = true;
        internal SpatialSpeech? Sound;
        internal FaceGenLipAnimation? Lip;
        internal float[] Weights = [];
    }

    // The topics that the games keep for each occasion.
    private static readonly string[] Occasions =
    [
        "HELLO", "IdleChatter", "ObserveCombat", "Corpse", "GuardTrespass", "TrespassNoCrime", "Attack", "PowerAttack", "Hit", "Flee", "Death", "DeathResponse", "Assault", "Murder", "Steal", "Pickpocket", "FireExplosive",
        "NormalToCombat", "AlertToCombat", "NormalToAlert", "AlertToNormal", "CombatToNormal", "CombatToLost", "LostToNormal", "LostToCombat", "AlertIdle", "LostIdle", "StartCombatResponse",
        "HealthHalf", "HealthQuarter", "Crippled", "KnockedBack", "NoAmmo", "WeaponBroke"
    ];
    // How many are heard at once, and how far off somebody is still worth hearing. Both are our own.
    private const int MostAtOnce = 6;
    private const float Earshot = 45;
    private readonly Dictionary<FalloutFormKey, Shouted> _shouted = [];
    private readonly HashSet<string> _shoutsRefused = [];
    private System.Threading.Tasks.Task<Dictionary<string, FalloutDialogueTopic>>? _occasions;
    private ulong _lastChosen;
    internal long ShoutsHeard { get; private set; }

    // There are thousands of these lines, so they are read while the player is still arriving.
    private void ReadOccasions()
    {
        var stack = _stack;
        _occasions = System.Threading.Tasks.Task.Run(() =>
        {
            var wanted = Occasions.ToHashSet(StringComparer.OrdinalIgnoreCase);
            var found = new Dictionary<string, FalloutDialogueTopic>(StringComparer.OrdinalIgnoreCase);
            foreach (var record in stack.EffectiveRecords("DIAL"))
                if (record.ReadSubrecords().FirstOrDefault(field => field.Signature == "EDID").Data is { Length: > 1 } name && FalloutDialogueTopic.Text(name.Span) is var id && wanted.Contains(id))
                    found[id] = FalloutDialogueTopic.ForSelection(stack, record.FormKey);
            Console.WriteLine($"OPENNV_OCCASIONS topics={found.Count} lines={found.Values.Sum(topic => topic.Infos.Count)} greeting={stack.NumericSettings.Float("fAIMinGreetingDistance")}/{stack.NumericSettings.Float("fAIGreetingTimer")} " +
                $"cry={stack.NumericSettings.Float("fCombatDialogueAttackMinElapsedTime")}-{stack.NumericSettings.Float("fCombatDialogueAttackMaxElapsedTime")}");
            return found;
        });
    }

    /// <summary>Whether what somebody is doing lets them greet a passer-by.</summary>
    internal bool Greets(FalloutFormKey speaker) => _currentPackage?.Invoke(speaker) is { } package && (FalloutPackageData.Read(_stack.GetEffective(package)).BehaviorFlags & 1) != 0;

    /// <summary>Why somebody says nothing, for tools.</summary>
    internal string WhySilent(FalloutFormKey speaker, string occasion)
    {
        var package = _currentPackage?.Invoke(speaker);
        var data = package is { } named ? FalloutPackageData.Read(_stack.GetEffective(named)) : default;
        var topic = _occasions!.Result.GetValueOrDefault(occasion);
        string chosen;
        try
        {
            chosen = topic is null ? "no topic" : SelectSpeechInfo(topic, speaker, _stack.RuntimeFormKey(0x14), true)?.Record.FormKey.ToString() ?? "no line";
        }
        catch (Exception error)
        {
            chosen = error.Message;
        }
        return $"busy={IsDialogueBusy(speaker)} package={package} behaviour={data.BehaviorFlags:x} chosen={chosen}";
    }

    /// <summary>Has somebody say what they have to say about an occasion, if anything. A weightier word cuts a lighter one short.</summary>
    internal bool Shout(FalloutFormKey speaker, string occasion, FalloutFormKey? target, int weight)
    {
        if (Error is not null || _occasions is not { IsCompletedSuccessfully: true } read || !read.Result.TryGetValue(occasion, out var topic) || topic.Infos.Count == 0) return false;
        if (IsDialogueBusy(speaker) || _shouted.TryGetValue(speaker, out var before) && before.Weight >= weight) return false;
        // To choose a line takes a while where there are thousands: one person at a time, unless it cannot wait.
        var frame = Engine.GetProcessFrames();
        if (weight < 3 && frame == _lastChosen) return false;
        if (weight < 3 && _shouted.Count >= MostAtOnce) return false;
        try
        {
            if (_presentation?.Invoke(speaker) is not { } body || body is not RuntimeNativeNpc && body is not RuntimeNativeCreature || !body.IsVisibleInTree() ||
                ListenerPosition?.Invoke() is { } listener && listener.DistanceSquaredTo(body.GlobalPosition) > Earshot * Earshot) return false;
            var source = _references!.Get(speaker);
            if (!FalloutDialogueSpeaker.HasConversationVoice(_stack, source.Base, source.Templates)) return false;
            var asked = occasion switch { "HELLO" => 1, "ObserveCombat" => 4, "Corpse" => 8, "IdleChatter" => 0x80, _ => 0 };
            if (asked != 0 && (_currentPackage?.Invoke(speaker) is not { } package || (FalloutPackageData.Read(_stack.GetEffective(package)).BehaviorFlags & asked) == 0)) return false;
            _lastChosen = frame;
            if (SelectSpeechInfo(topic, speaker, target, npcConversation: true) is not { } info) return false;
            if (_shouted.Remove(speaker, out var cut)) Hush(cut);
            var shouted = new Shouted(info, SpeakerIdentity(speaker), DialogueSubject(speaker), body, weight);
            if (!NextWords(shouted)) return false;
            _shouted.Add(speaker, shouted);
            ++ShoutsHeard;
            if (info.IsLimited) _said.Add(info.Record.FormKey);
            RunResults(info, shouted.Subject, true);
            if ((info.Flags & 8) != 0) RunResults(info, shouted.Subject, false);
            GD.Print($"OPENNV_SHOUT speaker={speaker} occasion={occasion} info={info.Record.FormKey} target={target} says={info.Responses[0].Text}");
            return true;
        }
        catch (Exception error) when (error is NotSupportedException or InvalidDataException or KeyNotFoundException or FileNotFoundException or InvalidOperationException)
        {
            if (_shoutsRefused.Count < 256 && _shoutsRefused.Add(error.Message)) GD.PushError($"OPENNV_SHOUT_UNBOUND speaker={speaker} occasion={occasion} {error.Message}");
            return false;
        }
    }

    // Goes on to the next recorded words of a line. Where nothing was recorded for this voice, nothing is said.
    private bool NextWords(Shouted shouted)
    {
        while (++shouted.Response < shouted.Info.Responses.Count)
        {
            if (shouted.Info.Responses[shouted.Response].Sound is not null) continue;
            _voiceIndex ??= (RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Owned source is absent.")).Voices;
            if (_voiceIndex.ResolveOrUnrecorded(shouted.Identity, shouted.Info, shouted.Response) is not { } words) continue;
            shouted.Lip = null;
            if (shouted.Face is not null && RuntimeLiveContentSource.Current!.TryRead(words.LipPath, null, out var lip, out _))
            {
                shouted.Lip = FaceGenLipAnimation.Read(lip, _lipConfiguration);
                shouted.Weights = new float[shouted.Lip.TargetNames.Count];
                shouted.Face.ValidateSpeechFace(_lipConfiguration);
            }
            var body = shouted.Body;
            shouted.Ended = false;
            shouted.Sound = SpatialSpeech.Recorded(this, NativeOwnedMediaLoader.LoadAudio(words.AudioPath),
                () => !IsInstanceValid(body) || !body.IsInsideTree() ? null : (body as RuntimeNativeNpc)?.HeadTargetPoint ?? body.GlobalPosition + Vector3.Up * 1.55f, 0);
            shouted.Sound.Completed += () => shouted.Ended = true;
            return true;
        }
        return false;
    }

    private void AdvanceShouts()
    {
        if (_shouted.Count == 0) return;
        foreach (var (speaker, shouted) in _shouted.ToArray())
        {
            if (!IsInstanceValid(shouted.Body) || !shouted.Body.IsInsideTree() || IsDialogueBusy(speaker))
            {
                _shouted.Remove(speaker);
                Hush(shouted);
                continue;
            }
            if (!shouted.Ended)
            {
                if (shouted.Lip is null || !IsInstanceValid(shouted.Face)) continue;
                shouted.Lip.Sample(shouted.Sound!.Seconds, shouted.Weights);
                shouted.Face!.ApplySpeechFace(_lipConfiguration, shouted.Weights);
                continue;
            }
            try
            {
                if (NextWords(shouted)) continue;
                _shouted.Remove(speaker);
                Hush(shouted);
                if ((shouted.Info.Flags & 8) == 0) RunResults(shouted.Info, shouted.Subject, false);
            }
            catch (Exception error) when (error is NotSupportedException or InvalidDataException or KeyNotFoundException or FileNotFoundException or InvalidOperationException)
            {
                _shouted.Remove(speaker);
                Hush(shouted);
                if (_shoutsRefused.Count < 256 && _shoutsRefused.Add(error.Message)) GD.PushError($"OPENNV_SHOUT_UNBOUND speaker={speaker} info={shouted.Info.Record.FormKey} {error.Message}");
            }
        }
    }

    private static void Hush(Shouted shouted)
    {
        shouted.Sound?.Cancel();
        shouted.Sound = null;
        if (IsInstanceValid(shouted.Face)) shouted.Face!.ClearSpeechFace();
    }

    private FalloutSpeechSubtitle? ShoutSubtitle()
    {
        if (_shouted.Count == 0 || ListenerPosition?.Invoke() is not { } listener) return null;
        var (speaker, nearest) = _shouted.Where(row => !row.Value.Ended && IsInstanceValid(row.Value.Body)).OrderByDescending(row => row.Value.Weight)
            .ThenBy(row => row.Value.Body.GlobalPosition.DistanceSquaredTo(listener)).FirstOrDefault();
        return nearest is null ? null : new(speaker, nearest.Info.Record.FormKey, nearest.Info.Record.FormKey, nearest.Info.Responses[nearest.Response].Text, false);
    }
}
