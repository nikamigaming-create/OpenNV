using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

// Examine the occupancy and gravity line of a placed wall separately from the geometry it generates.
internal static class ClassicOutlineProbe
{
    private static void Window(ClassicMapCatalog catalog, string name, int tile)
    {
        var level = catalog.Load($"maps/{name}.map");
        var centre = ClassicMapProjection.HexScreen(tile);
        var palette = catalog.Read("color.pal", out _);
        const int w = 442, h = 312;
        var p = new byte[w*h*3];
        Array.Fill(p,(byte)108);
        var items = level.Objects.TopLevelObjects.Where(o => o.Elevation == 0 && (o.Flags & 1) == 0 && (o.Prototype.ObjectType is 2 or 3));
        foreach (var o in items.OrderBy(o => ClassicMapProjection.HexScreen(o.Tile).Y).ThenBy(o => o.Serial))
        {
            var pos = ClassicMapProjection.HexScreen(o.Tile);
            int x = (int)(pos.X - centre.X) + w/2, y = (int)(pos.Y - centre.Y) + h/2 + 36;
            if (x < -132 || x > w + 132 || y < -132 || y > h + 132) continue;
            var path = Fallout1NativePrototypeReader.ResolveArt(catalog, o.Fid);
            var data = catalog.Read(path, out _);
            var f = Fallout1NativeFrmReader.ReadFrame(data, o.Rotation, o.Frame);
            if (Math.Abs(x-w/2)<222 && Math.Abs(y-h/2-36)<146 && f.PaletteIndexes.Any(i=>i!=0))
                Console.WriteLine($"{o.Tile} #{o.Serial} {Path.GetFileName(path.Replace('\\','/'))} {f.Width}x{f.Height} off={f.DirectionX+f.FrameX},{f.DirectionY+f.FrameY}");
            x+=f.DirectionX+f.FrameX-f.Width/2; y+=f.DirectionY+f.FrameY-f.Height;
            for(int a=0;a<f.Width;a++) for(int b=0;b<f.Height;b++)
            {
                var i=f.PaletteIndexes[b*f.Width+a];
                if(i==0 || x+a<0 || y+b<0 || x+a>=w || y+b>=h)continue;
                for(int c=0;c<3;c++) p[((y+b)*w+x+a)*3+c]=(byte)Math.Min(palette[i*3+c]*4,255);
            }
        }
        File.WriteAllBytes("../head-studio/land/working.rgb",p);
    }
    private static void InspectLights(ClassicMapCatalog catalog, string path)
    {
        var data = catalog.Read(path, out _);
        var original = Fallout1NativeFrmReader.ReadFrame(data, 0, 0);
        var palette = catalog.Read("color.pal", out _);
        Console.WriteLine($"{path} frames {original.FramesPerDirection} rate {original.StoredFps}");
        if (original.FramesPerDirection == 2)
        {
            var signal = new ClassicSignFrames(original, Fallout1NativeFrmReader.ReadFrame(data, 0, 1), palette);
            var matching = signal.Match([.. signal.Pulses.Select(l => l.At)]);
            if (!matching.SequenceEqual(signal.Pulses.Select(l => l.Phase)))
                throw new InvalidDataException("Spot matching did not preserve the source phase.");
            Console.WriteLine($"lamps={matching.Length} first={matching.Count(p => p == 1)} second={matching.Count(p => p == -1)}");
        }
        for (var i = 0; i < original.FramesPerDirection; ++i)
        {
            var f = Fallout1NativeFrmReader.ReadFrame(data, 0, i);
            var hot = new int[13];
            int count = 0, diff = 0, white = 0;
            var low = (int)f.Height;
            var high = -1;
            long luma = 0;
            for (int k = 0; k < f.PaletteIndexes.Length; ++k)
            {
                var p = f.PaletteIndexes[k];
                if (p == 0) continue;
                ++count;
                var value = palette[p * 3] + palette[p * 3 + 1] + palette[p * 3 + 2];
                luma += value;
                if (value > 118) ++white;
                if (k >= original.PaletteIndexes.Length || original.PaletteIndexes[k] != p)
                {
                    ++diff;
                    var row = k / f.Width;
                    low = Math.Min(low, row);
                    high = Math.Max(high, row);
                    ++hot[(k % f.Width) * hot.Length / f.Width];
                }
            }
            Console.WriteLine($"frame {i} {f.Width}x{f.Height} offset={f.DirectionX + f.FrameX},{f.DirectionY + f.FrameY} opaque={count} white={white} light={luma} changed={diff} y={low}..{high} bins={string.Join(',', hot)}");
        }
    }

    internal static void Run(string[] args)
    {
        if (args.Length < 4 || args[1] is not ("1" or "2")) throw new ArgumentException("Expected a campaign number, install folder and wall names.");
        using var catalog = new ClassicMapCatalog(args[1] == "1" ? Fallout1OwnedContentSource.LoadInstall(args[2]) : Fo2NativeOwnedSource.LoadInstall(args[2]), "fallout-" + args[1]);
        if (args[3] == "lights")
        {
            foreach (var key in args.Skip(4))
            {
                if (key.Length == 0 || key.Any(c => !char.IsAsciiLetterOrDigit(c) && c != '_'))
                    throw new ArgumentException("Expected a scenery stem.");
                InspectLights(catalog, $"art/scenery/{key}.frm");
            }
            return;
        }
        if (args[3].StartsWith("map=") && args.Length==5)
        {
            Window(catalog,args[3][4..],int.Parse(args[4]));
            return;
        }
        foreach (var key in args.Skip(3))
        {
            if (key.Length == 0 || key.Any(c => !char.IsAsciiLetterOrDigit(c) && c != '_')) throw new ArgumentException("Expected a wall stem.");
            var frame = Fallout1NativeFrmReader.ReadFrame(catalog.Read($"art/walls/{key}.frm", out _), 0, 0);
            Console.WriteLine($"{key} {frame.Width}x{frame.Height} offset {frame.DirectionX + frame.FrameX},{frame.DirectionY + frame.FrameY}");
            var step = Math.Max(1, (frame.Width + 63) / 64);
            for (var y = 0; y < frame.Height; y += step * 2)
            {
                var row = new System.Text.StringBuilder();
                for (var x = 0; x < frame.Width; x += step)
                {
                    int count = 0, filled = 0;
                    for (var b = y; b < Math.Min(y + step * 2, frame.Height); b++)
                        for (var a = x; a < Math.Min(x + step, frame.Width); a++)
                        {
                            count++;
                            if (frame.PaletteIndexes[b * frame.Width + a] != 0) filled++;
                        }
                    row.Append(filled == 0 ? ' ' : filled == count ? '#' : 2 * filled < count ? '.' : '+');
                }
                Console.WriteLine(row.ToString().TrimEnd());
            }
        }
    }
}
