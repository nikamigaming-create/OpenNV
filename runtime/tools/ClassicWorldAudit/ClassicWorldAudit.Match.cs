using System.Text.Json;
using Godot;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Tools;

public sealed partial class ClassicWorldAudit
{
    private sealed record Wanted(string Art, int Wide, int Tall, float Zoom, bool[] Mask, float[] Light, Vector3 Colour, Vector2 Middle, float Lift, float Floor, int[] Size);
    private sealed record Trial(int Art, string Model, float Yaw, Vector3 Size)
    {
        public float Score, Overlap;
        public Vector2 Shift;
        public Vector3 Colour;
    }

    /// <summary>
    /// Puts back together a thing that the original cut into several pictures. The name is "map:art,art,...": the pieces are taken from
    /// where that map has them, next to the first one.
    /// </summary>
    private static (ImageTexture, Fallout1NativeFrmFrame) Compose(IFalloutClassicOwnedSource source, ClassicArtCache art, string name)
    {
        var parts = name.Split(':');
        var names = parts[1].Split(',');
        var bytes = source.Read($"maps/{parts[0]}.map", out _);
        var map = Fallout1NativeMapReader.Read(bytes);
        var all = Fallout1NativeObjectGraphReader.Read(bytes, map, source).TopLevelObjects.Where(placed => placed.Prototype?.ObjectType is 0 or 2 or 3 or 4).Select(placed =>
        {
            string path;
            try
            {
                path = Fallout1NativePrototypeReader.ResolveArt(source, placed.Fid);
            }
            catch (Exception error) when (error is IOException or InvalidDataException)
            {
                return default;
            }
            var shift = ClassicMapProjection.World(4816 + placed.PixelX, 11 + placed.PixelY);
            var at = Fo1HexMath.Center(placed.Tile) + new Vector3((float)shift.X, 0, (float)shift.Z);
            return (Name: Path.GetFileNameWithoutExtension(path.Replace('\\', '/')).ToLowerInvariant(), Path: path, Placed: placed, At: at);
        }).Where(row => row.Name is not null && names.Contains(row.Name)).ToArray();
        var seed = all.FirstOrDefault(row => row.Name == names[0]);
        if (seed.Name is null) throw new IOException("Absent: " + name);
        var pieces = names.Select(wanted => all.Where(row => row.Name == wanted && row.Placed.Elevation == seed.Placed.Elevation).OrderBy(row => row.At.DistanceSquaredTo(seed.At)).FirstOrDefault()).Where(row => row.Name is not null).OrderBy(row => row.Placed.Tile).ToArray();
        var laid = pieces.Select(row =>
        {
            var (texture, frame) = art.Frame(row.Path, row.Placed.Rotation, row.Placed.Frame);
            var away = row.At - seed.At;
            var x = MathF.Round(27.7128f * away.X + 16 * away.Z - frame.Width / 2f + frame.DirectionX + frame.FrameX);
            var y = MathF.Round(-6.9282f * away.X + 12 * away.Z - frame.Height + frame.DirectionY + frame.FrameY);
            return (Texture: texture, Frame: frame, X: (int)x, Y: (int)y);
        }).ToArray();
        int left = laid.Min(row => row.X), top = laid.Min(row => row.Y), right = laid.Max(row => row.X + row.Frame.Width), low = laid.Max(row => row.Y + row.Frame.Height);
        int wide = right - left + (right - left) % 2, tall = low - top;
        var indexes = new byte[wide * tall];
        var sheet = Image.CreateEmpty(wide, tall, false, Image.Format.Rgba8);
        foreach (var piece in laid)
        {
            using var image = piece.Texture.GetImage();
            image.ClearMipmaps();
            image.Convert(Image.Format.Rgba8);
            for (var y = 0; y < piece.Frame.Height; y++) for (var x = 0; x < piece.Frame.Width; x++)
            {
                var index = piece.Frame.PaletteIndexes[y * piece.Frame.Width + x];
                if (index == 0) continue;
                indexes[(piece.Y - top + y) * wide + piece.X - left + x] = index;
                sheet.SetPixel(piece.X - left + x, piece.Y - top + y, image.GetPixel(x, y));
            }
        }
        GD.Print($"OPENNV_MATCH group {names[0]} pieces={pieces.Length}/{names.Length} size={wide}x{tall}");
        return (ImageTexture.CreateFromImage(sheet), laid[0].Frame with { Width = (ushort)wide, Height = (ushort)tall, PaletteIndexes = indexes, DirectionX = (short)(left + wide / 2), DirectionY = (short)(top + tall), FrameX = 0, FrameY = 0 });
    }

    /// <summary>
    /// Finds the model, turn and size whose outline and shading in the original view come closest to each picture. Every
    /// trial is drawn and compared pixel by pixel; the best few of each picture are then refined.
    /// </summary>
    private async Task Match(IFalloutClassicOwnedSource source, string assetsRoot, string candidates, string output)
    {
        const int cell = 192, across = 21, side = cell * across, room = 132;
        var wish = JsonSerializer.Deserialize<Dictionary<string, string[]>>(File.ReadAllText(candidates))!;
        using var assets = new ClassicOwnedWorldAssets(assetsRoot);
        var policy = JsonSerializer.Deserialize<ClassicBlockoutPolicy>(Godot.FileAccess.GetFileAsString("res://config/classic-blockout-v1.json"))!;
        var art = new ClassicArtCache(path => source.Read(path, out _));
        var arts = new List<Wanted>();
        var trials = new List<Trial>();
        var random = new Random(7);
        var missing = new HashSet<string>();
        var boxes = new Dictionary<string, Aabb>();
        Aabb? Box(string model)
        {
            if (missing.Contains(model)) return null;
            if (boxes.TryGetValue(model, out var box)) return box;
            try { return boxes[model] = ClassicSceneryPlacement.Bounds(assets.Assembly(model).Root); }
            catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException or KeyNotFoundException)
            {
                missing.Add(model);
                GD.Print($"OPENNV_MATCH unusable {model}: {error.Message.Split('\n')[0]}");
                return null;
            }
        }
        foreach (var (name, models) in wish)
        {
            (ImageTexture Texture, Fallout1NativeFrmFrame Frame) picture;
            var group = name.StartsWith("group:", StringComparison.Ordinal);
            try
            {
                picture = group ? Compose(source, art, name[6..]) : art.Frame($"art/{(name.Contains('/') ? name : "scenery/" + name)}.frm");
            }
            catch (IOException)
            {
                continue;
            }
            if (group)
            {
                using var shown = picture.Texture.GetImage();
                shown.SavePng(Path.Combine(Path.GetDirectoryName(output)!, "grp_" + name.Split(':')[2].Split(',')[0] + ".png"));
            }
            var frame = picture.Frame;
            var mask = ClassicDrawnProps.Unshadowed(picture.Texture, frame);
            int left = frame.Width, right = -1, top = frame.Height, low = -1;
            for (var y = 0; y < frame.Height; y++) for (var x = 0; x < frame.Width; x++)
                if (mask[y * frame.Width + x])
                {
                    left = Math.Min(left, x);
                    right = Math.Max(right, x);
                    top = Math.Min(top, y);
                    low = Math.Max(low, y);
                }
            if (right < 0) continue;
            int wide = right - left + 1, tall = low - top + 1;
            var cut = new bool[wide * tall];
            var light = new float[wide * tall];
            var sum = Vector3.Zero;
            var count = 0;
            using var image = picture.Texture.GetImage();
            image.ClearMipmaps();
            image.Convert(Image.Format.Rgba8);
            var data = image.GetData();
            for (var y = 0; y < tall; y++) for (var x = 0; x < wide; x++)
            {
                var from = (y + top) * frame.Width + x + left;
                if (!mask[from]) continue;
                var colour = new Vector3(data[from * 4], data[from * 4 + 1], data[from * 4 + 2]) / 255;
                cut[y * wide + x] = true;
                light[y * wide + x] = colour.X * .3f + colour.Y * .59f + colour.Z * .11f;
                sum += colour;
                count++;
            }
            var middle = new Vector2(-frame.Width / 2f + frame.DirectionX + frame.FrameX + (left + right + 1) / 2f, -frame.Height + frame.DirectionY + frame.FrameY + (top + low + 1) / 2f);
            var foot = -frame.Height + frame.DirectionY + frame.FrameY + low + 1;
            var lift = foot < -40 ? -foot / policy.PixelsPerMeter : 0;
            arts.Add(new(name, wide, tall, Math.Min(6, room / (float)Math.Max(wide, tall)), cut, light, sum / count, middle, lift, foot, [frame.Width, frame.Height]));
            foreach (var choice in models)
            {
                // "model|0,270" allows only those turns.
                var bar = choice.IndexOf('|');
                var model = bar < 0 ? choice : choice[..bar];
                int[]? turns = bar < 0 ? null : [.. choice[(bar + 1)..].Split(',').Select(int.Parse)];
                if (Box(model) is not { } box) continue;
                var loose = System.Text.RegularExpressions.Regex.IsMatch(model, "rock|rubble|trash|pile|plant|tree|grave|bone|skelet|corpse|campfire|egg");
                for (var yaw = 0; yaw < 360; yaw += loose ? 30 : 90)
                {
                    if (turns is not null && !turns.Contains(yaw)) continue;
                    var turned = yaw % 180 == 0 ? new Vector2(box.Size.X, box.Size.Z) : yaw % 90 == 0 ? new Vector2(box.Size.Z, box.Size.X) : new Vector2(box.Size.X + box.Size.Z, box.Size.X + box.Size.Z) * .55f;
                    var level = wide / (27.7f * turned.X + 16 * turned.Y);
                    var stand = (tall - level * (6.93f * turned.X + 12 * turned.Y)) / (policy.PixelsPerMeter * box.Size.Y);
                    trials.Add(new(arts.Count - 1, model, yaw, new(level, Math.Clamp(stand, level * .86f, level * 1.17f), level)));
                    var even = Math.Min(level, tall / (6.93f * turned.X + 12 * turned.Y + policy.PixelsPerMeter * box.Size.Y));
                    trials.Add(new(arts.Count - 1, model, yaw, Vector3.One * even));
                }
            }
        }
        GD.Print($"OPENNV_MATCH pictures={arts.Count} models={boxes.Count} trials={trials.Count}");
        var view = new SubViewport { Size = new(side, side), TransparentBg = true, OwnWorld3D = true, RenderTargetUpdateMode = SubViewport.UpdateMode.Always, Msaa3D = Viewport.Msaa.Disabled };
        AddChild(view);
        var right0 = ClassicSceneryPlacement.ScreenX.Normalized();
        var down = new Vector3(-4 * MathF.Sqrt(3), 0, 12).Normalized();
        var tilt = MathF.Asin(ClassicSceneryPlacement.ScreenY(0).Length() / ClassicSceneryPlacement.ScreenX.Length());
        var toward = down * MathF.Cos(tilt) + Vector3.Up * MathF.Sin(tilt);
        var facing = new Basis(right0, toward.Cross(right0), toward);
        var stretch = policy.PixelsPerMeter / (ClassicSceneryPlacement.ScreenX.Length() * MathF.Cos(tilt));
        var width = side / 32f;
        view.AddChild(new WorldEnvironment { Environment = new() { BackgroundMode = Godot.Environment.BGMode.ClearColor, AmbientLightSource = Godot.Environment.AmbientSource.Color, AmbientLightColor = Colors.White, AmbientLightEnergy = .55f, TonemapMode = Godot.Environment.ToneMapper.Linear } });
        view.AddChild(new DirectionalLight3D { Basis = Basis.LookingAt(new Vector3(.75f, -1, -.35f)), LightEnergy = 1.1f });
        view.AddChild(new Camera3D { Projection = Camera3D.ProjectionType.Orthogonal, Size = width, Far = 400, Current = true, Basis = facing, Position = facing.Z * 150 });
        var stage = new Node3D();
        view.AddChild(stage);
        async Task Draw(List<Trial> some)
        {
            for (var first = 0; first < some.Count; first += across * across)
            {
                var page = some.Skip(first).Take(across * across).ToArray();
                var live = new List<Node3D>();
                for (var index = 0; index < page.Length; index++)
                {
                    var trial = page[index];
                    var zoom = arts[trial.Art].Zoom;
                    var (root, moving) = assets.Assembly(trial.Model);
                    if (moving)
                    {
                        missing.Add(trial.Model);
                        continue;
                    }
                    var holder = new Node3D { Position = facing.X * ((index % across + .5f) * cell / 32f - width / 2) - facing.Y * ((index / across + .72f) * cell / 32f - width / 2), Scale = new(zoom, zoom * stretch, zoom) };
                    var held = new Node3D { Transform = new(Basis.FromScale(trial.Size) * new Basis(Vector3.Up, Mathf.DegToRad(trial.Yaw)), Vector3.Zero) };
                    held.AddChild(ClassicDonorPresentation.CloneStatic(root));
                    holder.AddChild(held);
                    stage.AddChild(holder);
                    live.Add(holder);
                }
                for (var wait = 0; wait < 3; wait++) await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                using var image = view.GetTexture().GetImage();
                image.Convert(Image.Format.Rgba8);
                var data = image.GetData();
                Parallel.For(0, page.Length, index => Compare(page[index], arts[page[index].Art], data, index % across * cell, index / across * cell));
                foreach (var node in live) node.Free();
            }
        }
        void Compare(Trial trial, Wanted wanted, byte[] data, int x0, int y0)
        {
            int left = cell, right = -1, top = cell, low = -1;
            for (var y = 0; y < cell; y++) for (var x = 0; x < cell; x++)
                if (data[((y0 + y) * side + x0 + x) * 4 + 3] > 96)
                {
                    left = Math.Min(left, x);
                    right = Math.Max(right, x);
                    top = Math.Min(top, y);
                    low = Math.Max(low, y);
                }
            if (right < 0) return;
            float midX = (left + right + 1) / 2f, midY = (top + low + 1) / 2f;
            int both = 0, either = 0, near = 0, all = 0;
            double a = 0, b = 0, aa = 0, bb = 0, ab = 0;
            var colour = Vector3.Zero;
            // Thin things such as poles and ropes seldom cover the very same dots, so a near miss counts for something too.
            bool Drawn(int x, int y) => x >= 0 && y >= 0 && x < cell && y < cell && data[((y0 + y) * side + x0 + x) * 4 + 3] > 96;
            bool Meant(int x, int y)
            {
                int px = (int)MathF.Floor((x + .5f - midX) / wanted.Zoom + wanted.Wide / 2f), py = (int)MathF.Floor((y + .5f - midY) / wanted.Zoom + wanted.Tall / 2f);
                return px >= 0 && py >= 0 && px < wanted.Wide && py < wanted.Tall && wanted.Mask[py * wanted.Wide + px];
            }
            bool Close(Func<int, int, bool> there, int x, int y)
            {
                for (var v = -2; v <= 2; v++) for (var u = -2; u <= 2; u++) if (there(x + u, y + v)) return true;
                return false;
            }
            for (var y = 0; y < cell; y++) for (var x = 0; x < cell; x++)
            {
                bool one = Drawn(x, y), two = Meant(x, y);
                if (!one && !two) continue;
                if (one)
                {
                    all++;
                    if (two || Close(Meant, x, y)) near++;
                }
                if (two)
                {
                    all++;
                    if (one || Close(Drawn, x, y)) near++;
                }
            }
            for (var y = 0; y < cell; y++) for (var x = 0; x < cell; x++)
            {
                var at = ((y0 + y) * side + x0 + x) * 4;
                var drawn = data[at + 3] > 96;
                int px = (int)MathF.Floor((x + .5f - midX) / wanted.Zoom + wanted.Wide / 2f), py = (int)MathF.Floor((y + .5f - midY) / wanted.Zoom + wanted.Tall / 2f);
                var meant = px >= 0 && py >= 0 && px < wanted.Wide && py < wanted.Tall && wanted.Mask[py * wanted.Wide + px];
                if (drawn || meant) either++;
                if (!drawn || !meant) continue;
                both++;
                var seen = new Vector3(data[at], data[at + 1], data[at + 2]) / 255;
                colour += seen;
                double one = seen.X * .3f + seen.Y * .59f + seen.Z * .11f, two = wanted.Light[py * wanted.Wide + px];
                a += one;
                b += two;
                aa += one * one;
                bb += two * two;
                ab += one * two;
            }
            if (both == 0) return;
            var spread = Math.Sqrt(Math.Max(1e-9, (aa - a * a / both) * (bb - b * b / both)));
            var alike = (float)((ab - a * b / both) / spread);
            trial.Overlap = .5f * both / either + .5f * near / all;
            trial.Colour = colour / both;
            trial.Shift = new Vector2(midX - cell * .5f, midY - cell * .72f) / wanted.Zoom;
            var own = trial.Model.StartsWith("own:", StringComparison.Ordinal);
            var bent = MathF.Log(Math.Max(trial.Size.X, Math.Max(trial.Size.Y, trial.Size.Z)) / Math.Min(trial.Size.X, Math.Min(trial.Size.Y, trial.Size.Z)));
            trial.Score = trial.Overlap + .35f * alike - .16f * bent - 1f * MathF.Abs(MathF.Log((low - top + 1) / (wanted.Tall * wanted.Zoom))) - .4f * MathF.Abs(MathF.Log((right - left + 1) / (wanted.Wide * wanted.Zoom)));
        }
        await Draw(trials);
        Trial[][] Best() => [.. trials.GroupBy(trial => trial.Art).OrderBy(group => group.Key).Select(group => group.OrderByDescending(trial => trial.Score).DistinctBy(trial => (trial.Model, MathF.Round(trial.Yaw / 45))).Take(3).ToArray())];
        // The outline alone cannot tell depth from height. A model is made to real measures, so it may grow or shrink but hardly bend.
        static Vector3 True(Vector3 size)
        {
            var even = MathF.Pow(size.X * size.Y * size.Z, 1 / 3f);
            return size.Clamp(Vector3.One * even * .92f, Vector3.One * even * 1.09f);
        }
        for (var round = 0; round < 6; round++)
        {
            var reach = .16f * MathF.Pow(.68f, round);
            var next = new List<Trial>();
            float Off() => (float)(random.NextDouble() * 2 - 1) * reach;
            foreach (var best in Best())
                foreach (var trial in best.Take(round < 2 ? 3 : 1))
                    for (var step = 0; step < (round < 2 ? 6 : 12); step++)
                    {
                        var together = Off();
                        var turned = trial.Yaw % 90 != 0 ? trial.Yaw + Off() * 90 : trial.Yaw;
                        next.Add(trial with { Yaw = turned, Size = True(trial.Size * new Vector3(MathF.Exp(together + Off()), MathF.Exp(together + Off()), MathF.Exp(together + Off()))) });
                    }
            await Draw(next);
            trials.AddRange(next);
        }
        var rows = Best().Where(best => best.Length != 0 && best[0].Score > 0).Select(best =>
        {
            var trial = best[0];
            var wanted = arts[trial.Art];
            var move = wanted.Middle - trial.Shift;
            move.Y += wanted.Lift * policy.PixelsPerMeter;
            var place = ClassicMapProjection.World(4816 + move.X, 11 + move.Y);
            var ratio = wanted.Colour / trial.Colour.Max(new Vector3(.02f, .02f, .02f));
            // Our own models already have their true colours. They only lean towards the picture's.
            var (power, least, most) = trial.Model.StartsWith("own:", StringComparison.Ordinal) ? (.4f, .7f, 1.4f) : (.8f, .3f, 2f);
            float Round(double value, int digits = 3) => (float)Math.Round(value, digits);
            return new
            {
                wanted.Art,
                wanted.Size,
                trial.Model,
                Yaw = Round(trial.Yaw, 1),
                Scale = new[] { Round(trial.Size.X), Round(trial.Size.Y), Round(trial.Size.Z) },
                At = new[] { Round(place.X), Round(wanted.Lift), Round(place.Z) },
                Dye = new[] { Round(Math.Clamp(MathF.Pow(ratio.X, power), least, most), 2), Round(Math.Clamp(MathF.Pow(ratio.Y, power), least, most), 2), Round(Math.Clamp(MathF.Pow(ratio.Z, power), least, most), 2) },
                Match = Round(trial.Overlap, 2),
                Score = Round(trial.Score, 2),
                Next = best.Length > 1 ? $"{best[1].Model}:{best[1].Yaw}:{best[1].Score:0.00}" : "",
            };
        }).ToArray();
        File.WriteAllText(output, JsonSerializer.Serialize(rows, new JsonSerializerOptions { WriteIndented = false }));
        GD.Print($"OPENNV_MATCH done rows={rows.Length} mean={rows.Average(row => row.Match):0.00}");
    }
}
