using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation.Speech;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed partial class ClassicPlayerController
{
    private readonly Dictionary<int, SpatialSpeech> _speaking = [];

    private IClassicSpeaker? SpeakerBody(int serial) => _world.GetChildren()
        .FirstOrDefault(body => body is IClassicSpeaker && body.HasMeta("source_serial") && body.GetMeta("source_serial").AsInt32() == serial) as IClassicSpeaker;

    /// <summary>How long words take to say when nobody knows before they are said.</summary>
    private const double LettersPerSecond = 14;

    /// <summary>Lets a body say what is heard: by the movements that were made for a recording, or else by how loud it is.</summary>
    private static void Embody(SpatialSpeech speech, IClassicSpeaker speaker, ClassicRecordedLine? recording, double length)
    {
        speech.Follow(seconds =>
        {
            if (!IsInstanceValid(speaker as Node)) return;
            speaker.Say(seconds, length);
            if (speaker is IClassicPortraitActor portrait) portrait.MouthPicture = seconds is { } at && recording is not null ? recording.PictureAt(at) : null;
            if (recording is not null) speaker.Shape(seconds is { } now ? recording.MouthAt(now) : default);
        });
        if (recording is null) speech.BindFace(voice =>
        {
            if (IsInstanceValid(speaker as Node)) speaker.Shape(voice.Mouth());
        });
    }

    private void InterruptSpeaker(int handle)
    {
        if (_speaking.Remove(handle, out var old)) old.Cancel();
    }

    private void Speak(int handle, ClassicMessageLine line, string source)
    {
        var map = Player.MapPath;
        var elevation = Player.Elevation;
        Fallout1NativeMapObject? actor = null;
        if (handle != int.MaxValue)
        {
            actor = Player.Level.Objects.TopLevelObjects.SingleOrDefault(row => row.Serial == handle - 1);
            // Float messages on switches, signs, doors etc. are not actors.
            if (actor is null || actor.Prototype.ObjectType != 1 || actor.Elevation != elevation) return;
        }
        InterruptSpeaker(handle);
        var body = actor is null ? _body : SpeakerBody(actor.Serial);
        Vector3? Anchor()
        {
            if (Player.MapPath != map || Player.Elevation != elevation) return null;
            if (actor is not null && !Player.ActorMotion.Visible(actor)) return null;
            if (body is Node3D node && IsInstanceValid(node) && node.IsInsideTree()) return body.FacePosition;
            if (actor is null) return _position.GlobalPosition + Vector3.Up * 1.57f;
            var point = Fo1HexMath.Center(Player.ActorMotion.Tile(map, actor));
            return _world.ToGlobal(_world.Relief.Foot(point) + Vector3.Up * 1.55f);
        }
        try
        {
            var settings = Player.Catalog.SpeechSettings;
            if (!settings.Enabled || settings.Master == 0 || settings.Effects == 0) return;
            SpatialSpeech? speech;
            var sound = Player.Catalog.Speech.Decode(line);
            if (sound is not null)
            {
                var stream = NativeHold.Keep(new AudioStreamWav
                {
                    Format = AudioStreamWav.FormatEnum.Format16Bits,
                    MixRate = sound.SampleRate,
                    Data = sound.Pcm,
                });
                try { speech = SpatialSpeech.Recorded(this, stream, Anchor, settings.Decibels, ownsStream: true); }
                catch
                {
                    stream.Dispose();
                    throw;
                }
            }
            else
            {
                if (!line.Text.Any(char.IsLetterOrDigit)) return;
                var studio = RuntimeVoiceStudio.Find(this);
                if (studio is null) return;
                var role = actor is null
                    ? VoiceCasting.For($"{Player.Choice.Campaign}/player/{Player.Choice.PremadeId}", Player.Choice.Character.Female)
                    : Casting(actor);
                speech = studio.Speak(this, role, line.Text, Anchor, settings.Decibels);
                if (speech is null) return;
            }
            if (body is not null) Embody(speech, body, sound, sound?.Seconds ?? line.Text.Length / LettersPerSecond);
            _speaking.Add(handle, speech);
            speech.Completed += () => _speaking.Remove(handle);
            GD.Print($"OPENNV_CLASSIC_SPEECH map={map} handle={handle} line={source} recorded={sound is not null} lip={sound?.Tracked > 0} spatial=true speaks={body?.SpeaksWith ?? "nothing"} tracked={sound?.Tracked ?? 0} clips={sound?.Clips ?? 0}");
        }
        catch (Exception e) when (e is NotSupportedException or InvalidOperationException or InvalidDataException or
            IOException or UnauthorizedAccessException or OverflowException)
        {
            GD.PushWarning($"OPENNV_CLASSIC_SPEECH_UNBOUND map={map} handle={handle} line={source} reason={e.Message}");
        }
    }

    private VoiceCasting Casting(Fallout1NativeMapObject actor) =>
        ClassicVoices.For(Player.Catalog.Campaign, Player.Catalog.People.Who(Player.Level, actor));
}
