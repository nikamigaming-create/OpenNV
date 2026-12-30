extern alias Native;
using Godot;
using Native::OpenNV.Runtime.Content;
using System.Text;
using Native::OpenNV.Runtime.Formats.Gamebryo;

internal static class PaintAudit
{
    private static void Require(bool ok, string detail)
    {
        if (!ok) throw new InvalidDataException(detail);
    }

    private static void CheckOutfits()
    {
        var owner = new IslandRecords();
        owner.Body["skin"] = new() { Skin = true };
        owner.Body["robe"] = new();
        owner.Body["pants"] = new();
        owner.Clothes["garment"] = new() { ClothingType = 4, Slots = { 3, 6 }, MaleParts = { [3] = "robe" } };
        owner.Clothes["legs"] = new() { ClothingType = 2, Slots = { 4 }, MaleParts = { [4] = "pants" } };
        var male = new IslandRecords.Item { Gear = { "legs" } };
        var body = new Dictionary<int, string> { { 3, "skin" }, { 4, "skin" }, { 6, "skin" }, { 22, "skin" } };
        owner.Dress(male, body);
        Require(body[4] == "pants" && body[3] == "skin", "Trousers require real lower-body coverage");
        var woman = new IslandRecords.Item { Female = true, Gear = { "garment", "legs" } };
        owner.Dress(woman, body);
        Require(body.Count == 1 && body[3] == "robe", "Robe and explicit empty slots must suppress covered parts");
        bool rejected = false;
        try { owner.Dress(male, new() { { 3, "skin" } }); } catch (NotSupportedException) { rejected = true; }
        Require(!rejected, "Trousers must supply their own slot");
    }

    private static void CheckPaths()
    {
        byte[] shift = [255, 255, 0, 18, 12, 0, 0, 0];
        Require(!OblivionSchedule.InWindow(shift, 17.5) && OblivionSchedule.InWindow(shift, 18) &&
            OblivionSchedule.InWindow(shift, 5.999) && !OblivionSchedule.InWindow(shift, 6), "Overnight package boundaries");
        static byte[] Node(float x, byte links)
        {
            byte[] bytes = new byte[16];
            BitConverter.GetBytes(x).CopyTo(bytes, 0);
            bytes[12] = links;
            return bytes;
        }
        var world = new Landscape();
        world.CellForms[(0, 0)] = 10;
        world.CellForms[(1, 0)] = 11;
        var west = new OblivionRecords.Row(1, "PGRD");
        west.Add(new("DATA", BitConverter.GetBytes((ushort)2)));
        west.Add(new("PGRP", new byte[][] { Node(4000, 1), Node(4050, 0) }.SelectMany(x => x).ToArray()));
        west.Add(new("PGRR", BitConverter.GetBytes((ushort)1)));
        byte[] link = new byte[16];
        link[0] = 1;
        link[2] = 0xfa;
        BitConverter.GetBytes(4100f).CopyTo(link, 4);
        west.Add(new("PGRI", link));
        world.PathGrids[10] = west;
        var east = new OblivionRecords.Row(2, "PGRD");
        east.Add(new("DATA", BitConverter.GetBytes((ushort)1)));
        east.Add(new("PGRP", Node(4100, 1)));
        east.Add(new("PGRR", BitConverter.GetBytes(ushort.MaxValue)));
        world.PathGrids[11] = east;
        var paths = new OblivionPaths(world);
        var first = paths.Closest(new(4000, 0, 0));
        var edge = paths.Steps(first).Single();
        var target = paths.Steps(edge).Single();
        Require(target.Cell == 11 && paths.Route(first, target).Count == 2 && paths.Steps(target).Count == 0,
            "Foreign point must match the exact position, without inventing a reverse link");
        bool rejected = false;
        try { paths.Route(target, first); } catch (InvalidDataException) { rejected = true; }
        Require(rejected, "An unreachable destination cannot fall back to a straight line");
    }

    internal static void Fixtures()
    {
        LandGrid.Verify();
        CheckOutfits();
        CheckPaths();
        var parent = new Landscape { Side = 33, Tiles = { [(2, -1)] = [9] }, BaseLayers = { [(2, -1)] = [17, 0, 0, 0] } };
        var inherited = new Landscape
        {
            Side = 33,
            ParentFlags = 5,
            Tiles = { [(2, -1)] = [1] },
            VertexColors = { [(2, -1)] = [77] },
            CellForms = { [(2, -1)] = 211 },
            Overlays = { [(2, -1)] = [new(7, 0, 1, [])] }
        };
        inherited.BindTerrain(parent);
        Require(inherited.Tiles[(2, -1)][0] == 9 && inherited.CellForms[(2, -1)] == 211 &&
            inherited.VertexColors.Count == 0 && inherited.Overlays.Count == 0 &&
            inherited.BaseLayers[(2, -1)][0] == 17, "Inherited terrain is one sample under child references");
        var own = new Landscape { Side = 33, ParentFlags = 4, Tiles = { [(2, -1)] = [2] } };
        own.BindTerrain(parent);
        Require(own.Tiles[(2, -1)][0] == 2 && own.InheritedTiles == 0, "Independent terrain keeps child LAND");
        var archives = Archives.ArchiveNames(["[Other]","sResourceArchiveList=ignored.bsa","[Archive]",
            "sResourceStartUpArchiveList=Main.ba2, Interface.ba2","sResourceArchiveList=MAIN.ba2, Art.ba2 ; files",
            "SMasterMeshesArchiveFileName=Meshes.bsa","[Display]","sResourceArchiveList=ignored.ba2"]);
        Require(archives.SequenceEqual(["Main.ba2", "Interface.ba2", "Art.ba2", "Meshes.bsa"]), "Installed resource order");
        Require(FalloutNpcAppearanceMorph.IsForeignArmorTable("armor", "a.bsa::jacket.nif", "b.bsa::jacket.egm", 300, 180, false) &&
            !FalloutNpcAppearanceMorph.IsForeignArmorTable("armor", "a.bsa::jacket.nif", "A.bsa::jacket.egm", 300, 180, false) &&
            !FalloutNpcAppearanceMorph.IsForeignArmorTable("head", "a::face.nif", "b::face.egm", 300, 180, false) &&
            !FalloutNpcAppearanceMorph.IsForeignArmorTable("armor-addon", "a::hat.nif", "b::hat.egm", 300, 180, true), "Optional armor morph scope");
        Require(IslandSurface.Sample([new(0, 0, 0, 1), new(1, 1, 1, 0)], .5f, 0) == .5f &&
            new IslandSurface.Control(8, 1, 0, 2, 5).At(6) == 3, "UV motion");
        using var bytes = new MemoryStream();
        using var writer = new BinaryWriter(bytes, Encoding.Latin1, true);
        writer.Write("BGSM"u8);
        writer.Write(2);
        writer.Write(new byte[54]);
        writer.Write(true);
        void PathName(string path)
        {
            writer.Write(path.Length + 1);
            writer.Write(Encoding.Latin1.GetBytes(path));
            writer.Write((byte)0);
        }
        for (int i = 0; i < 9; i++) PathName(i switch { 0 => "mask.dds", 3 => "gradient.dds", _ => "" });
        writer.Write(new byte[64]);
        PathName("root.bgsm");
        writer.Write(false);
        writer.Write(true);
        writer.Write(new byte[64]);
        writer.Write(.75f);
        writer.Write(false);
        byte[] fixture = bytes.ToArray();
        var read = Fallout4Material.Read(fixture);
        Require(read is { Diffuse: "mask.dds", Palette: "gradient.dds", PaletteRow: .75f }, "BGSM gradient layout");
        foreach (int n in new int[] { 0, 60, 67, fixture.Length - 1 })
        {
            bool invalid = false;
            try { _ = Fallout4Material.Read(fixture[..n]); }
            catch (Exception ex) when (ex is InvalidDataException or EndOfStreamException) { invalid = true; }
            Require(invalid, "Truncated BGSM accepted");
        }
        var palette = new byte[] { 1, 2, 3, 255, 4, 5, 6, 255, 7, 8, 9, 255, 10, 11, 12, 255 };
        byte[] mask = [255, 0, 255, 11, 200, 255, 200, 21];
        var second = mask.ToArray();
        Fallout4Material.ApplyPalette(mask, palette, 2, 2, 0);
        Fallout4Material.ApplyPalette(second, palette, 2, 2, read.PaletteRow);
        Require(mask.AsSpan().SequenceEqual(new byte[] { 1, 2, 3, 11, 4, 5, 6, 21 }) &&
            second.AsSpan().SequenceEqual(new byte[] { 7, 8, 9, 11, 10, 11, 12, 21 }), "Palette sampling or alpha");
        var paints = new SurfacePaint();
        paints.Read(1, "STAT", "MODS", BitConverter.GetBytes(2u));
        paints.Read(1, "STAT", "MODC", BitConverter.GetBytes(.25f));
        paints.Read(3, "REFR", "XMSP", BitConverter.GetBytes(4u));
        void Swap(uint id, string target, string source = "brick.bgsm")
        {
            bytes.SetLength(0);
            void Field(string name, byte[] data)
            {
                writer.Write(Encoding.Latin1.GetBytes(name));
                writer.Write((ushort)data.Length);
                writer.Write(data);
            }
            Field("BNAM", Encoding.Latin1.GetBytes(source + "\0"));
            Field("SNAM", Encoding.Latin1.GetBytes(target));
            if (id == 4) Field("CNAM", BitConverter.GetBytes(.5f));
            paints.ReadSwap(id, bytes.ToArray());
        }
        Swap(2, "brickA.bgsm");
        Swap(4, "brickB.bgsm");
        var model = paints.Select(new(3, 1, 0, 1, default, default), "body.nif");
        var basic = paints.Select(new(5, 1, 0, 1, default, default), "body.nif");
        Require(paints.Resolve(model, @"C:\art\Materials\Brick.BGSM") == new SurfacePaint.Rule(@"materials\brickB.bgsm", .5f) &&
                paints.Resolve(basic, "brick.bgsm") == new SurfacePaint.Rule(@"materials\brickA.bgsm", .25f),
            "Reference and base material provenance");
        Swap(6, @"ground\coast*rough*.bgsm", @"ground\dirt*decal*.bgsm");
        var coast = model with { Swap = 6 };
        Require(paints.Resolve(coast, "Ground/Dirt01Decal_B.BGSM") == new SurfacePaint.Rule(@"materials\ground\coast01rough_B.bgsm", .25f) &&
            paints.Resolve(coast, "Ground/DirtDecal.bgsm").Target == @"materials\ground\coastrough.bgsm" &&
            paints.Resolve(coast, "ground/dirt/rock/decal.bgsm").Target == @"materials\ground\dirt\rock\decal.bgsm",
            "MSWP captures stay within the path component");
        Swap(7, "fixed.bgsm", "stone*.bgsm");
        Require(paints.Resolve(model with { Swap = 7 }, "Stone07.BGSM").Target == @"materials\fixed.bgsm", "Many variants to one material");
    }

    internal static void Owned(string master, bool inventory)
    {
        using var archive = new Archives(master);
        int total = 0, ramps = 0, resolved = 0;
        foreach (string key in archive.MaterialKeys)
        {
            var material = archive.ReadMaterial(key);
            total++;
            if (material.Palette.Length == 0) continue;
            ramps++;
            if (archive.Contains(Archives.Key("textures", material.Palette)) &&
               archive.Contains(Archives.Key("textures", material.Diffuse))) resolved++;
            else GD.Print($"Unresolved paint {key} mask={material.Diffuse} palette={material.Palette}");
        }
        GD.Print($"BGSM audit: {total} materials, {ramps} palettes, {resolved} mask and palette pairs located");
        GD.Print($"Texture chains {archive.ArchivePyramids}, cubemaps {archive.ArchiveCubes}, missing paint pairs {ramps - resolved}");
        Require(total > 0 && ramps > 0 && archive.ArchivePyramids > 0, "Missing source for paint");
        if (!inventory) Require(resolved == ramps, "Incomplete paint inventory");
    }
}
