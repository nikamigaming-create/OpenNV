using System.Buffers.Binary;
using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

// The six short ACM effects live in the installed interface sound set.
// Decode them once, before the optional companion archive is closed.
internal sealed class ClassicSwitchSounds
{
    private readonly Dictionary<(int Size, bool Down), AudioStreamWav> _cues = [];

    internal ClassicSwitchSounds(ClassicArtCache art)
    {
        for (int size = 1; size <= 3; ++size)
        {
            foreach (var down in new[] { true, false })
            {
                var file = $"sound/sfx/ib{size}{(down ? "p1xx1" : "lu1x1")}.acm";
                try
                {
                    var source = new ClassicAcmDecoder(art.Read(file));
                    var info = source.Header;
                    if (info.Samples <= 0 || info.Samples > info.SampleRate || info.SampleRate > 96000)
                        throw new InvalidDataException("Invalid switch sound length.");
                    var pcm = new byte[checked(info.Samples * 2)];
                    var buffer = new short[2048];
                    int written = 0;
                    for (int count = source.Read(buffer); count > 0; count = source.Read(buffer))
                        for (int index = 0; index < count; index++, written += 2)
                            BinaryPrimitives.WriteInt16LittleEndian(pcm.AsSpan(written), buffer[index]);
                    if (written != pcm.Length) throw new InvalidDataException("Incomplete switch sound.");
                    _cues.Add((size, down), NativeHold.Keep(new AudioStreamWav
                    {
                        Format = AudioStreamWav.FormatEnum.Format16Bits,
                        MixRate = info.SampleRate,
                        Stereo = false,
                        Data = pcm,
                    }));
                }
                catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException)
                {
                    GD.PushWarning($"OPENNV_SWITCH_SOUND path={file} error={error.Message}");
                }
            }
        }
    }

    internal void Play(Node owner, int size, bool down)
    {
        if (!owner.IsInsideTree() || !_cues.TryGetValue((size, down), out var clip)) return;
        var voice = new AudioStreamPlayer
        {
            Name = "SwitchCue",
            ProcessMode = Node.ProcessModeEnum.Always,
            Stream = clip,
            VolumeDb = -9f,
        };
        owner.AddChild(voice);
        voice.Finished += voice.QueueFree;
        voice.Play();
    }
}
