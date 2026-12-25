using System.Buffers.Binary;
using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation.Speech;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed partial class ClassicPlayerController
{
    private readonly Dictionary<int, SpatialSpeech> _speaking = [];

    private ClassicPlayerBody? SpeakerBody(int serial) => _world.GetChildren().OfType<ClassicPlayerBody>()
        .FirstOrDefault(body => body.HasMeta("source_serial") && body.GetMeta("source_serial").AsInt32() == serial);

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
            if (IsInstanceValid(body) && body!.IsInsideTree())
                return body.Actor.HeadTargetPoint ?? body.GlobalPosition + Vector3.Up * (1.55f * body.Scale.Y);
            if (actor is null) return _position.GlobalPosition + Vector3.Up * 1.57f;
            var point = Fo1HexMath.Center(Player.ActorMotion.Tile(map, actor));
            return _world.ToGlobal(_world.Relief.Foot(point) + Vector3.Up * 1.55f);
        }
        try
        {
            var settings = Player.Catalog.SpeechSettings;
            if (!settings.Enabled || settings.Master == 0 || settings.Effects == 0) return;
            SpatialSpeech? speech;
            byte[]? pcm = null;
            if (line.VoiceCue is { } cue)
            {
                var sound = Player.Catalog.Speech.Decode(cue);
                pcm = sound.Pcm;
                var stream = NativeHold.Keep(new AudioStreamWav
                {
                    Format = AudioStreamWav.FormatEnum.Format16Bits,
                    MixRate = sound.SampleRate,
                    Data = sound.Pcm,
                });
                try { speech = SpatialSpeech.Recorded(this, stream, Anchor, settings.Decibels, ownsStream: true); }
                catch { stream.Dispose(); throw; }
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
            if (body?.Actor is { HasSpeechShapes: true } face)
                speech.BindFace(shape => { if (IsInstanceValid(face)) face.AnimateSpeechEnvelope(shape); }, pcm);
            _speaking.Add(handle, speech);
            speech.Completed += () => _speaking.Remove(handle);
            GD.Print($"OPENNV_CLASSIC_SPEECH map={map} handle={handle} line={source} recorded={line.VoiceCue is not null} spatial=true face={speech.Articulate is not null}");
        }
        catch (Exception e) when (e is NotSupportedException or InvalidOperationException or InvalidDataException or
            IOException or UnauthorizedAccessException or OverflowException)
        {
            GD.PushWarning($"OPENNV_CLASSIC_SPEECH_UNBOUND map={map} handle={handle} line={source} reason={e.Message}");
        }
    }

    private VoiceCasting Casting(Fallout1NativeMapObject actor)
    {
        var bytes = Player.Catalog.Read(actor.Prototype.LogicalPath!, out _);
        if (bytes.Length is not (412 or 416)) throw new InvalidDataException("Unknown speaker prototype layout.");
        int Stat(int index) => checked(BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(48 + index * 4)) +
            BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(188 + index * 4)));
        var female = Stat(34) switch { 0 => false, 1 => true, _ => throw new InvalidDataException("Unknown actor sex.") };
        var role = Stat(33) switch { > 0 and < 22 => "young", >= 60 => "senior", _ => "adult" };
        return VoiceCasting.For($"{Player.Choice.Campaign}/{actor.Pid}/{actor.ObjectId}", female, role);
    }
}
