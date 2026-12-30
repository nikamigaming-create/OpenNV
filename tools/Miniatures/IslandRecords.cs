using System.Text;
using Godot;

internal sealed class IslandRecords
{
    internal sealed class Item
    {
        public string Id = "", Race = "", Model = "", Head = "", Hair = "";
        public bool Female, Beast, Skin;
        public int Slot, Radius;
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

    public void Read(string tag, byte[] data)
    {
        Item item = new();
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
                if (key == "INDX") slot = field[0];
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
            case "BODY": Body[item.Id] = item; break;
            case "CLOT": Clothes[item.Id] = item; break;
            case "ARMO": Armor[item.Id] = item; break;
            case "NPC_": Npcs[item.Id] = item; break;
            case "RACE": Races[item.Id] = item; break;
            case "PGRD" when points.Length > 0 && cell != (0, 0): Grids[cell] = new(points, paths); break;
        }
    }
}
