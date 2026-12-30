using System.Text;
using Godot;

internal sealed class IslandRecords
{
    internal sealed class Item
    {
        public string Id = "", Race = "", Model = "", Head = "", Hair = "";
        public bool Female, Beast, Skin;
        public int Slot, Radius;
        public int ClothingType = -1;
        public readonly HashSet<int> Slots = [];
        public float[] Heights = [1, 1], Widths = [1, 1];
        public readonly List<string> Gear = [];
        public readonly Dictionary<int, string> MaleParts = [], FemaleParts = [];
        public readonly List<string> Orders = [];
    }
    internal sealed record Grid(Vector3[] Points, int[][] Neighbors);
    public readonly Dictionary<string, Item> Npcs = new(StringComparer.OrdinalIgnoreCase);
    public readonly Dictionary<string, Item> Races = new(StringComparer.OrdinalIgnoreCase);
    public readonly Dictionary<string, Item> Clothes = new(StringComparer.OrdinalIgnoreCase);
    public readonly Dictionary<string, Item> Armor = new(StringComparer.OrdinalIgnoreCase);
    public readonly Dictionary<string, Item> Body = new(StringComparer.OrdinalIgnoreCase);
    public readonly Dictionary<(int, int), Grid> Grids = [];

    internal readonly Dictionary<string, (string File, int Volume)> Effects = new(StringComparer.OrdinalIgnoreCase);
    internal readonly Dictionary<string, List<(string Id, int Weight)>> RegionalSounds = new(StringComparer.OrdinalIgnoreCase);
    // INDX also reserves a body slot when neither sex supplies a model.
    // Long garments cover additional joints under the visible mesh.
    internal void Dress(Item npc, Dictionary<int, string> outfit)
    {
        var garments = new List<(int Priority, Item Item)>();
        foreach (var id in npc.Gear)
        {
            if (Armor.TryGetValue(id, out var armor)) garments.Add((1, armor));
            if (Clothes.TryGetValue(id, out var garment)) garments.Add((garment.ClothingType switch { 4 => 3, 7 => 2, _ => 0 }, garment));
        }
        foreach (var (_, item) in garments.OrderBy(g => g.Priority))
        {
            if (item.ClothingType == 4)
            {
                foreach (int slot in new[] { 3, 4, 5, 11, 12, 13, 14, 19, 20, 21, 22 }) outfit.Remove(slot);
            }
            if (item.ClothingType == 7)
            {
                outfit.Remove(4); outfit.Remove(21); outfit.Remove(22);
            }
            foreach (int slot in item.Slots)
            {
                if (slot is 10 or 25) continue;
                if (slot == 0) outfit.Remove(1);
                string? model = npc.Female ? item.FemaleParts.GetValueOrDefault(slot) : null;
                if (string.IsNullOrWhiteSpace(model)) model = item.MaleParts.GetValueOrDefault(slot);
                if (string.IsNullOrWhiteSpace(model)) outfit.Remove(slot);
                else outfit[slot] = model;
            }
        }
        bool Covered(int slot) => outfit.TryGetValue(slot, out var id) && Body.TryGetValue(id, out var body) && !body.Skin;
        bool robe = garments.Any(g => g.Item.ClothingType == 4);
        if (!outfit.ContainsKey(3) || (npc.Female || robe) && !Covered(3) || !robe && !Covered(4) && !Covered(5))
            throw new NotSupportedException("Unresolved clothing");
    }

    public void Read(string tag, byte[] data)
    {
        Item item = new();
        List<(string, int)> sounds = [];
        (int X, int Y) cell = default;
        Vector3[] points = [];
        int[][] paths = [];
        int slot = 0;
        for (int p = 0; p < data.Length;)
        {
            string key = Encoding.ASCII.GetString(data, p, 4);
            int size = BitConverter.ToInt32(data, p + 4);
            var field = data.AsSpan(p + 8, size);
            p += 8 + size;
            static string Value(ReadOnlySpan<byte> bytes)
            {
                int zero = bytes.IndexOf((byte)0);
                return Encoding.Latin1.GetString(zero < 0 ? bytes : bytes[..zero]);
            }
            if (key == "NAME") item.Id = Value(field);
            if (tag == "REGN" && key == "SNAM")
            {
                if (size != 33) throw new InvalidDataException("Regional sound weight");
                sounds.Add((Value(field[..32]), field[32]));
            }
            if (tag == "SOUN")
            {
                if (key == "FNAM") item.Model = Value(field);
                if (key == "DATA" && size == 3) item.Slot = field[0];
            }
            if (key == "MODL") item.Model = Value(field);
            if (key == "AI_W" && size == 14) item.Radius = BitConverter.ToInt16(field);
            if (key.StartsWith("AI_")) item.Orders.Add(key);
            if (tag == "NPC_")
            {
                if (key == "RNAM") item.Race = Value(field);
                if (key == "BNAM") item.Head = Value(field);
                if (key == "KNAM") item.Hair = Value(field);
                if (key == "FLAG") item.Female = (field[0] & 1) != 0;
                if (key == "NPCO" && size == 36 && BitConverter.ToInt32(field) != 0) item.Gear.Add(Value(field[4..]));
            }
            if (tag == "RACE" && key == "RADT" && size == 140)
            {
                item.Heights = [BitConverter.ToSingle(field[120..]), BitConverter.ToSingle(field[124..])];
                item.Widths = [BitConverter.ToSingle(field[128..]), BitConverter.ToSingle(field[132..])];
                item.Beast = (field[136] & 2) != 0;
            }
            if (tag == "BODY")
            {
                if (key == "FNAM") item.Race = Value(field);
                if (key == "BYDT" && size == 4)
                {
                    item.Slot = field[0];
                    item.Female = (field[2] & 1) != 0;
                    item.Skin = field[1] == 0 && field[3] == 0 && !item.Id.EndsWith("1st", StringComparison.OrdinalIgnoreCase);
                }
            }
            if (tag is "ARMO" or "CLOT")
            {
                if (tag == "CLOT" && key == "CTDT")
                {
                    if (size != 12) throw new InvalidDataException("CLOT data extent");
                    item.ClothingType = BitConverter.ToInt32(field);
                }
                if (key == "INDX")
                {
                    if (size != 1 || field[0] > 26) throw new InvalidDataException("Body part index");
                    item.Slots.Add(slot = field[0]);
                }
                if (key == "BNAM") item.MaleParts[slot] = Value(field);
                if (key == "CNAM") item.FemaleParts[slot] = Value(field);
            }
            if (tag != "PGRD") continue;
            if (key == "DATA") cell = (BitConverter.ToInt32(field), BitConverter.ToInt32(field[4..]));
            if (key == "PGRP" && size % 16 == 0)
            {
                points = new Vector3[size / 16];
                paths = new int[points.Length][];
                for (int i = 0; i < points.Length; i++)
                {
                    var v = field[(i * 16)..];
                    points[i] = new(BitConverter.ToInt32(v) + 8192 * cell.X, BitConverter.ToInt32(v[4..]) + 8192 * cell.Y, BitConverter.ToInt32(v[8..]));
                    paths[i] = new int[v[13]];
                }
            }
            if (key == "PGRC")
            {
                int at = 0;
                foreach (var edges in paths)
                    for (int i = 0; i < edges.Length; i++, at += 4)
                        edges[i] = BitConverter.ToInt32(field[at..]);
            }
        }
        switch (tag)
        {
            case "REGN": RegionalSounds[item.Id] = sounds; break;
            case "SOUN": Effects[item.Id] = (item.Model, item.Slot); break;
            case "BODY": Body[item.Id] = item; break;
            case "CLOT": Clothes[item.Id] = item; break;
            case "ARMO": Armor[item.Id] = item; break;
            case "NPC_": Npcs[item.Id] = item; break;
            case "RACE": Races[item.Id] = item; break;
            case "PGRD" when points.Length > 0 && cell != (0, 0): Grids[cell] = new(points, paths); break;
        }
    }
}
