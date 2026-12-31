extern alias Native;
using Godot;
using Native::OpenNV.Runtime.Content;
using Native::OpenNV.Runtime.Formats.Gamebryo;
using System.Buffers.Binary;
using System.Text.Json;

/// <summary>Diagnostic only. No script source, compiler identity or bytecode is logged or retained.</summary>
internal sealed class ScriptInventory
{
    private readonly Dictionary<string, int> owners = new();
    private readonly HashSet<string> classes = new(StringComparer.OrdinalIgnoreCase);
    private int records, programs, missingBody, mismatchedLength, embedded, links;
    private int sections, scripts, properties, remaining, invalid, empty, absent, badHeader, headers;
    private long bytes;

    internal void Read(string tag, ReadOnlySpan<byte> data, bool old)
    {
        if (tag != "SCPT" && (old ? data.IndexOf("SCRI"u8) < 0 :
            data.IndexOf("VMAD"u8) < 0 && data.IndexOf("SCRI"u8) < 0 && data.IndexOf("SCHR"u8) < 0)) return;
        int? declared = null;
        int length = 0;
        int? extended = null;
        while (!data.IsEmpty)
        {
            int header = old ? 8 : 6;
            if (data.Length < header) throw new InvalidDataException($"Short field in {tag}");
            var key = data[..4];
            int size = old ? BinaryPrimitives.ReadInt32LittleEndian(data[4..]) :
                extended ?? BinaryPrimitives.ReadUInt16LittleEndian(data[4..]);
            extended = null;
            data = data[header..];
            if ((uint)size > (uint)data.Length) throw new InvalidDataException($"Field overruns {tag}");
            var field = data[..size];
            data = data[size..];
            if (!old && key.SequenceEqual("XXXX"u8))
            {
                if (size != 4) throw new InvalidDataException($"Bad extended size in {tag}");
                extended = BinaryPrimitives.ReadInt32LittleEndian(field);
            }
            else if (key.SequenceEqual("SCRI"u8)) ++links;
            else if (!old && key.SequenceEqual("VMAD"u8)) Section(tag, field);
            else if (key.SequenceEqual(old ? "SCHD"u8 : "SCHR"u8))
            {
                if (tag != "SCPT") ++embedded;
                else if (size >= (old ? 48 : 12)) declared = BinaryPrimitives.ReadInt32LittleEndian(field[(old ? 44 : 8)..]);
            }
            else if (tag == "SCPT" && key.SequenceEqual(old ? "SCDT"u8 : "SCDA"u8)) length += size;
        }
        if (extended.HasValue) throw new InvalidDataException($"Unconsumed extended size in {tag}");
        if (tag != "SCPT") return;
        ++records;
        if (length == 0) ++missingBody;
        else { ++programs; bytes += length; }
        if (declared != length) ++mismatchedLength;
    }

    private void Section(string tag, ReadOnlySpan<byte> field)
    {
        ++sections;
        owners[tag] = owners.GetValueOrDefault(tag) + 1;
        try
        {
            var attached = PapyrusSource.Attachments(field);
            if (attached.Remaining > 0) ++remaining;
            foreach (var script in attached.Scripts)
            {
                ++scripts;
                properties += script.Properties;
                if (string.IsNullOrWhiteSpace(script.Name)) ++empty;
                else classes.Add(script.Name);
            }
        }
        catch (InvalidDataException) { ++invalid; }
    }

    private void Resolve(string path)
    {
        if (classes.Count == 0) return;
        using var archive = new Archives(path);
        var root = Path.GetDirectoryName(Path.GetFullPath(path))!;
        bool fallout = string.Equals(Path.GetFileName(path), "Fallout4.esm", StringComparison.OrdinalIgnoreCase);
        foreach (string name in classes)
        {
            string[] parts = name.Split(':');
            if (parts.Any(p => p.Length == 0 || p is "." or ".." || p.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0))
            {
                ++absent;
                continue;
            }
            string key = @"scripts\" + string.Join('\\', parts) + ".pex";
            string loose = Path.Combine(root, key);
            bool file = File.Exists(loose);
            if (!file && !archive.Contains(key)) { ++absent; continue; }
            try
            {
                if (file && new FileInfo(loose).Length > 128 << 20) throw new InvalidDataException("Oversize PEX");
                var header = PapyrusSource.Header(file ? File.ReadAllBytes(loose) : archive.Read(key));
                if (header.Game != (fallout ? 2 : 1)) ++badHeader;
                else ++headers;
            }
            catch (Exception failure) when (failure is InvalidDataException or IOException)
            {
                ++badHeader;
            }
        }
    }

    internal void Audit(string path, FalloutPluginStack? stack, string? owner, bool expansions)
    {
        if (stack == null)
        {
            Landscape.Read(path, expansions: expansions, inventory: this);
            Resolve(path);
        }
        else
        {
            foreach (var record in stack.EffectiveRecords())
            {
                if (owner != null && !record.Plugin.Name.Equals(owner, StringComparison.OrdinalIgnoreCase)) continue;
                if (record.Signature == "SCPT" || record.MayHold("SCHR") || record.MayHold("SCRI"))
                    Read(record.Signature, record.ReadUncachedData(), false);
            }
        }
        GD.Print("Scripts " + JsonSerializer.Serialize(new
        {
            file = owner ?? Path.GetFileName(path),
            records,
            programs,
            bytes,
            missingBody,
            mismatchedLength,
            embedded,
            links,
            sections,
            owners,
            scripts,
            properties,
            fragmentOrOtherTails = remaining,
            invalid,
            empty,
            distinctClasses = classes.Count,
            headers,
            absent,
            badHeader,
            executed = false
        }));
    }

    internal static void Fixture()
    {
        byte[] attached = [5, 0, 2, 0, 1, 0, 1, 0, 65, 0, 1, 0, 1, 0, 66, 13, 1, 1, 0, 0, 0, 33, 0, 0, 0, 7];
        var section = PapyrusSource.Attachments(attached);
        if (section.Scripts.Single() != new PapyrusSource.Attached("A", 1) || section.Remaining != 1)
            throw new InvalidDataException("VMAD array boundary");
        foreach (bool little in new[] { true, false })
        {
            var pex = new byte[29];
            (little ? new byte[] { 0xde, 0xc0, 0x57, 0xfa, 3, 9, 2, 0 } :
                [0xfa, 0x57, 0xc0, 0xde, 3, 2, 0, 1]).CopyTo(pex, 0);
            if (PapyrusSource.Header(pex).Game != (little ? 2 : 1)) throw new InvalidDataException("PEX byte order");
            foreach (int cut in Enumerable.Range(0, pex.Length))
            {
                try { PapyrusSource.Header(pex.AsSpan(0, cut)); }
                catch (InvalidDataException) { continue; }
                throw new InvalidDataException("Accepted a truncated PEX header");
            }
        }
        for (int cut = 0; cut < attached.Length - 1; ++cut)
        {
            try { PapyrusSource.Attachments(attached.AsSpan(0, cut)); }
            catch (InvalidDataException) { continue; }
            throw new InvalidDataException("Accepted a truncated VMAD array");
        }
    }
}
