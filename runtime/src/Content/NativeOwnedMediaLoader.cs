using Godot;
using OpenNV.Runtime.Presentation.Rendering;

namespace OpenNV.Runtime.Content;

internal static class NativeOwnedMediaLoader
{
    private const string WavExtension = ".wav";
    private const string OggExtension = ".ogg";
    private const int AsciiDigitThree = 0x33;
    private static readonly string Mp3Extension = string.Concat(
        ".mp", char.ConvertFromUtf32(AsciiDigitThree));

    internal static Texture2D LoadTexture(
        string logicalPath,
        string? preferredArchive = null)
    {
        var payload = Read(logicalPath, preferredArchive, out var source);
        return NativeDdsTexture.LoadCached(RuntimeLiveContentSource.Current!, payload, source, logicalPath: logicalPath);
    }

    /// <summary>
    /// A ground picture. The games name a few they never shipped (burnt ground); there the installation's own default ground lies instead.
    /// </summary>
    internal static Texture2D LoadGround(string logicalPath)
    {
        var owned = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Live media loading requires a selected retail Data folder.");
        if (!owned.TryRead(logicalPath, null, out _, out _))
        {
            var settings = FalloutInstallationSettings.Read(owned); var normal = Path.GetFileNameWithoutExtension(logicalPath).EndsWith("_n", StringComparison.OrdinalIgnoreCase);
            var instead = normal ? FalloutLandscapeTransportResolver.ReadDefaultTexture(settings).NormalPath! : FalloutLandscapeTransportResolver.ReadDefaultTexture(settings).DiffusePath;
            GD.PushWarning($"OPENNV_GROUND_PICTURE_MISSING {logicalPath} instead={instead}"); return LoadTexture(instead);
        }
        return LoadTexture(logicalPath);
    }

    internal static AudioStream LoadAudio(
        string logicalPath,
        string? preferredArchive = null)
    {
        var payload = Read(logicalPath, preferredArchive, out var source);
        var extension = Path.GetExtension(logicalPath).ToLowerInvariant();
        AudioStream? stream;
        if (extension == WavExtension)
            stream = LoadWav(payload);
        else if (extension == Mp3Extension)
            stream = LoadMp3(payload);
        else if (extension == OggExtension)
            stream = LoadOgg(payload);
        else
        {
            throw new InvalidDataException(
                $"Unsupported owned audio extension: {logicalPath}");
        }
        if (stream is null) throw new InvalidDataException($"Godot rejected owned audio data from {source}");
        stream.SetMeta("opennv_owned_media_source", source);
        stream.SetMeta("opennv_owned_media_path", logicalPath);
        stream.SetMeta("opennv_owned_media_sha256", Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(payload)));
        if (extension == OggExtension)
        {
            var format = NativeOwnedMediaFormat.OggFormat(payload);
            stream.SetMeta("opennv_owned_media_rate", format.Rate);
            stream.SetMeta("opennv_owned_media_channels", format.Channels);
        }
        return stream;
    }

    private static AudioStreamWav? LoadWav(byte[] payload)
    {
        NativeOwnedMediaFormat.ValidateWav(payload);
        return AudioStreamWav.LoadFromBuffer(
            payload, new Godot.Collections.Dictionary());
    }

    private static AudioStreamMP3? LoadMp3(byte[] payload)
    {
        NativeOwnedMediaFormat.ValidateMp3(payload);
        return AudioStreamMP3.LoadFromBuffer(payload);
    }

    private static AudioStreamOggVorbis? LoadOgg(byte[] payload)
    {
        _ = NativeOwnedMediaFormat.OggFormat(payload);
        return AudioStreamOggVorbis.LoadFromBuffer(payload);
    }

    private static byte[] Read(
        string logicalPath,
        string? preferredArchive,
        out string source)
    {
        var owned = RuntimeLiveContentSource.Current ??
            throw new InvalidOperationException(
                "Live media loading requires a selected retail Data folder.");
        if (!owned.TryRead(logicalPath, preferredArchive, out var payload, out source))
            throw new FileNotFoundException(
                $"Owned media resource is missing: {logicalPath}", logicalPath);
        return payload;
    }
}
