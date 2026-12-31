extern alias Native;
using Native::OpenNV.Runtime.Content;
using System.Text;
using static System.Buffers.Binary.BinaryPrimitives;

internal sealed class OblivionRecords
{
    internal sealed class Row(uint id, string signature) : List<FalloutPluginSubrecord>
    {
        internal uint Id => id;
        internal string Type => signature;

        internal ReadOnlySpan<byte> Data(string key, int length = -1)
        {
            var value = this.SingleOrDefault(f => f.Signature == key).Data.Span;
            if (length >= 0 && value.Length != length)
                throw new InvalidDataException($"{Type} {Id:x8} {key} length {value.Length}, expected {length}");
            return value;
        }

        internal uint Form(string key) => ReadUInt32LittleEndian(Data(key, 4));
        internal string Text(string key) => Encoding.Latin1.GetString(Data(key)).TrimEnd('\0');
        internal string Name => Text("EDID");
        internal IEnumerable<uint> List(string key) => this.Where(f => f.Signature == key).Select(f =>
            f.Data.Length == 4 ? ReadUInt32LittleEndian(f.Data.Span) :
                throw new InvalidDataException($"Invalid {Type}.{key} link"));
    }

    internal readonly Dictionary<uint, Row> Data = [];
    private readonly Dictionary<string, float> globals = new(StringComparer.OrdinalIgnoreCase);
    internal readonly Dictionary<uint, short> Stages = [];
    internal static bool Uses(string type) => type is "GLOB" or "QUST" or "NPC_" or "CREA" or "RACE" or "CLOT" or
        "ARMO" or "HAIR" or "EYES" or "PGRD" or "PACK" or "LVLI" or "WEAP";

    internal void Add(Row record)
    {
        if (record.Type == "GLOB")
        {
            globals.Add(record.Name, ReadSingleLittleEndian(record.Data("FLTV", 4)));
            return;
        }
        if (record.Type == "QUST")
        {
            // As in FalloutQuestState, a new game has not entered any quest stages.
            // This is an initial state. Scripts and imported saves are separate owners.
            Stages.Add(record.Id, 0);
            return;
        }
        Data.Add(record.Id, record);
    }

    internal Row Require(uint id, string signature) => Data.TryGetValue(id, out var row) && row.Type == signature
        ? row : throw new InvalidDataException($"Missing {signature} {id:x8}");

    internal float Global(string key) => globals.TryGetValue(key, out var value) && float.IsFinite(value)
        ? value : throw new InvalidDataException($"Missing or invalid global {key}");

    internal sealed class Part
    {
        internal string Model = "", Texture = "";
    }

    internal sealed class Appearance
    {
        internal readonly Dictionary<int, Part> Face = [];
        internal readonly Dictionary<int, Part> Body = [];
        internal readonly Dictionary<int, string> Skin = [];
        internal readonly List<(string Model, ushort Mask)> Worn = [];
        internal readonly List<string> Issues = [];
        internal readonly Row Person, Race;
        internal readonly bool Female;
        internal readonly float Height, Weight;
        internal readonly uint HairTint;
        internal readonly float HairLength;
        internal readonly Part? Hair;

        internal Appearance(OblivionRecords records, Row npc)
        {
            Person = npc;
            Race = records.Require(npc.Form("RNAM"), "RACE");
            Female = (ReadUInt32LittleEndian(npc.Data("ACBS", 16)) & 1) != 0;
            var values = Race.Data("DATA", 36);
            Height = ReadSingleLittleEndian(values[(Female ? 20 : 16)..]);
            Weight = ReadSingleLittleEndian(values[(Female ? 28 : 24)..]);
            if (!(Height > 0 && Weight > 0 && float.IsFinite(Height) && float.IsFinite(Weight)))
                throw new InvalidDataException("Invalid race dimensions");

            Part? part = null;
            bool face = false, selected = false;
            foreach (var field in Race)
            {
                var bytes = field.Data.Span;
                switch (field.Signature)
                {
                    case "NAM0": face = true; selected = true; part = null; break;
                    case "NAM1": face = false; selected = false; part = null; break;
                    case "MNAM": selected = !Female; part = null; break;
                    case "FNAM": selected = Female; part = null; break;
                    case "INDX" when selected:
                        if (bytes.Length != 4) throw new InvalidDataException("Race part index width");
                        (face ? Face : Body).Add(ReadInt32LittleEndian(bytes), part = new());
                        break;
                    case "MODL" when part != null: part.Model = Encoding.Latin1.GetString(bytes).TrimEnd('\0'); break;
                    case "ICON" when part != null: part.Texture = Encoding.Latin1.GetString(bytes).TrimEnd('\0'); break;
                }
            }
            foreach (var (index, skin) in Body)
                if (skin.Texture.Length != 0) Skin.Add(index, skin.Texture);
            if (npc.Data("ENAM").Length > 0)
            {
                var eyes = records.Require(npc.Form("ENAM"), "EYES");
                foreach (int index in new[] { 7, 8 }) if (Face.TryGetValue(index, out var eye)) eye.Texture = eyes.Text("ICON");
            }

            var equipment = new List<Row>();
            foreach (var field in npc.Where(f => f.Signature == "CNTO"))
            {
                if (field.Data.Length != 8) throw new InvalidDataException("NPC inventory length");
                uint item = ReadUInt32LittleEndian(field.Data.Span);
                if (!records.Data.TryGetValue(item, out var row)) continue;
                if (row.Type == "LVLI") { Issues.Add($"leveled inventory {row.Name}"); continue; }
                if (row.Type is not ("ARMO" or "CLOT")) continue;
                if (ReadInt32LittleEndian(field.Data.Span[4..]) <= 0)
                    throw new NotSupportedException($"Restocking wearable {row.Name}");
                equipment.Add(row);
            }
            ushort mask = 0;
            foreach (var item in equipment.OrderBy(e => e.Type == "CLOT"))
            {
                ushort slots = ReadUInt16LittleEndian(item.Data("BMDT", 4));
                if ((mask & slots) != 0)
                {
                    Issues.Add($"conflicting slots {item.Name}");
                    continue;
                }
                string path = Female ? item.Text("MOD3") : "";
                if (path.Length == 0) path = item.Text("MODL");
                if (path.Length == 0)
                {
                    Issues.Add($"no body model {item.Name}");
                    continue;
                }
                Worn.Add((path, slots));
                mask |= slots;
            }
            // Slot bits are part of BMDT. The race's body entries supply skin textures.
            // A helmet in the hair slot leaves the race face attached.
            string[] parts = ["upperbody", "lowerbody", "hand", "foot"];
            for (int i = 0; i < parts.Length; i++)
            {
                if ((mask & (4 << i)) != 0) Body.Remove(i);
                else if (Body.TryGetValue(i, out var body) && body.Model.Length == 0)
                    body.Model = @"Characters\_Male\" + (Female ? "female" : "") + parts[i] + ".nif";
            }
            if ((mask & 1) != 0) Face.Clear();
            if ((mask & 2) == 0 && npc.Data("HNAM").Length > 0)
            {
                var hair = records.Require(npc.Form("HNAM"), "HAIR");
                Hair = new() { Model = hair.Text("MODL"), Texture = hair.Text("ICON") };
                HairTint = npc.Form("HCLR");
                HairLength = ReadSingleLittleEndian(npc.Data("LNAM", 4));
            }
        }
    }
}
