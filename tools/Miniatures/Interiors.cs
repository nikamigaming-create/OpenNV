extern alias Native;
using Godot;
using Native::OpenNV.Runtime.Tools;
using Native::OpenNV.Runtime.World.Actors;
using Native::OpenNV.Runtime.Content;
using Native::OpenNV.Runtime.Formats.Gamebryo;
using Native::OpenNV.Runtime.Presentation.Rendering;

// Resolve the room through the placed actor. The same stack and reference world
// provide the room's light, collision, doors, furnishings and other occupants.
public partial class Atlas
{
    private FalloutCellScene? interior;
    private Vector3? indoorEye;

    private void OpenInterior(string[] args)
    {
        if (records == null) throw new NotSupportedException("Interior observation requires the native Fallout stack");
        var name = args.Single(s => s.StartsWith("--speaker="))[10..];
        var key = records.EffectiveRecords("ACHR").Single(record => record.FormKey.ToString().Equals(name, StringComparison.OrdinalIgnoreCase)).FormKey;
        BeginResidents(args[0]);
        var id = state!.Get(key).Cell;
        interior = FalloutCellSceneReader.Read(records, id);
        state.LoadCell(interior);
        scenes.Add(id, interior);
        var subjectRef = interior.References.Single(p => p.FormKey == key);
        country = current = Landscape.FromRoom(records, interior, subjectRef);
        library = new Archives(args[0]);
        catalog = [country];
        var stop = country.Places.Single();
        stops.Add(stop);
        focus = center = Placement(subjectRef).Origin / mapScale;
        cells = country.References.ToLookup(o => new Vector2I(Mathf.FloorToInt(o.Position.X / 4096), Mathf.FloorToInt(o.Position.Y / 4096)));
        SetUpRoom();
        Page(new(stop.Value.X, stop.Value.Y));
        MakeMenu();
        SetUpView(country.Name);
        BeginObservation(args);
        if (DisplayServer.GetName() == "headless" && !testing) GetTree().Quit();
    }

    private void SetUpRoom()
    {
        var source = interior!.Cell.Lighting ?? throw new InvalidDataException("No owned room lighting");
        var room = new RuntimeNativeCellLighting();
        room.Configure(source, Units);
        AddChild(room);
        static Color Rgb(byte[] v) => new(v[0] / 255f, v[1] / 255f, v[2] / 255f);
        exteriorAmbient = Rgb(source.AmbientRgb);
        AddChild(new WorldEnvironment
        {
            Environment = atmosphere = new Godot.Environment
            {
                BackgroundMode = Godot.Environment.BGMode.Color,
                BackgroundColor = Colors.Black,
                AmbientLightSource = Godot.Environment.AmbientSource.Color,
                AmbientLightColor = exteriorAmbient,
                TonemapExposure = 1.42f,
                AmbientLightEnergy = 1
            }
        });
        if (source.DirectionalRgb.Any(c => c != 0))
            AddChild(atlasSun = new DirectionalLight3D
            {
                Basis = RetailLighting.DirectionalLightBasis(RetailLighting.SurfaceToLightFromXcllDegrees(source.DirectionalXDegrees, source.DirectionalZDegrees)),
                LightColor = RetailLighting.GodotLightColor(Rgb(source.DirectionalRgb)),
                LightEnergy = source.DirectionalFade
            });
        int lights = 0;
        foreach (var p in interior.References)
        {
            var item = interior.BaseObjects[p.Base];
            if (item.Light == null || !state!.IsEnabled(p.FormKey)) continue;
            try
            {
                population!.AddChild(RuntimeNativePlacedLightBuilder.Build(p, item, Placement(p), Units, 1, 0, true, records));
                lights++;
            }
            catch (Exception e) when (e is NotSupportedException or InvalidDataException)
            {
                GD.Print($"Unsupported light {p.FormKey} {e.Message}");
            }
        }
        GD.Print($"Interior {interior.Cell.FormKey} {interior.Cell.EditorId} ambient={exteriorAmbient} lights={lights}");
    }

    private readonly Godot.Collections.Array<Rid> cameraExclusions = new();
    private float? interviewAngle;

    private void FrameSpeaker(string[] args)
    {
        cameraExclusions.Clear();
        interviewAngle = null;
        if (args.SingleOrDefault(s => s.StartsWith("--angle=")) is { } angle)
        {
            if (!float.TryParse(angle[8..], System.Globalization.CultureInfo.InvariantCulture, out float value) ||
                !float.IsFinite(value) || Math.Abs(value) > 55) throw new ArgumentException("Expected interview angle between -55 and 55 degrees.");
            interviewAngle = Mathf.DegToRad(value);
        }
        if (requestedSubject is not RuntimeNativeNpc actor) return;
        cameraExclusions.Add(actor.GetRid());
        foreach (var contact in actor.FindChildren("*", "CollisionObject3D", true, false).OfType<CollisionObject3D>())
            cameraExclusions.Add(contact.GetRid());
    }

    private static Vector3 Head(Node3D actor, float height)
    {
        if (actor is not RuntimeNativeNpc person) return actor.GlobalPosition + Vector3.Up * height * .89f;
        if (person.HeadTargetPoint is { } point) return point;
        var sk = person.Skeleton;
        var index = sk.BoneIndex(FalloutNpcFaceAttachment.HeadBone);
        if (index < 0) throw new InvalidDataException("Resident has no head bone to frame");
        return sk.Node.GlobalTransform * sk.Node.GetBoneGlobalPose(index).Origin;
    }

    private bool ClearFace(Vector3 eye, Vector3 head)
    {
        var side = (eye - head).Cross(Vector3.Up).Normalized() * .09f;
        return ClearShot(eye, head) && ClearShot(eye, head + side + Vector3.Up * .1f)
            && ClearShot(eye, head - side + Vector3.Up * .1f);
    }

    private bool FaceInView(Node3D speaker)
    {
        var head = Head(speaker, bodySize[speaker].X);
        var viewport = GetViewport().GetVisibleRect();
        foreach (var p in new[] { head + Vector3.Up * .23f, head - Vector3.Up * .13f })
        {
            if (!camera.IsPositionInFrustum(p)) return false;
            var screen = (camera.UnprojectPosition(p) - viewport.Position) / viewport.Size;
            if (screen.X < .06f || screen.X > .94f || screen.Y < .04f || screen.Y > .96f) return false;
        }
        return ClearFace(camera.GlobalPosition, head);
    }

    private bool ClearShot(Vector3 eye, Vector3 at)
    {
        using var line = PhysicsRayQueryParameters3D.Create(at.MoveToward(eye, .05f), eye, 3, cameraExclusions);
        line.CollideWithAreas = true;
        line.HitFromInside = true;
        if (GetWorld3D().DirectSpaceState.IntersectRay(line).Count != 0) return false;
        (line.From, line.To) = (line.To, line.From);
        return GetWorld3D().DirectSpaceState.IntersectRay(line).Count == 0;
    }

    private WildlifeView CloseView()
    {
        var body = requestedSubject ?? throw new InvalidOperationException("No resident in view");
        var feet = body.GlobalPosition;
        if (!bodySize.ContainsKey(body)) _ = ((IWildlifeCountry)this).Around(feet);
        float height = bodySize[body].X;
        var head = Head(body, height);
        var aim = head - Vector3.Up * .065f;
        if (indoorEye == null)
        {
            var forward = -body.GlobalBasis.Z.Slide(Vector3.Up).Normalized();
            bool Open(Vector3 eye, Vector3 point)
            {
                var direction = (eye - feet).Slide(Vector3.Up).Normalized();
                if (interviewAngle is { } angle && direction.Dot(forward.Rotated(Vector3.Up, angle)) < .973f) return false;
                return direction.Dot(forward) > .49f && ClearShot(eye, point) && ClearFace(eye, head);
            }
            float Ground(Vector3 p) => interior == null ? Math.Max(feet.Y, SurfaceFloor(p, feet.Y)) : feet.Y;
            var hide = new WildlifeHide(p => Ground(p) + Math.Max(0, head.Y - feet.Y - 1.15f), Open, _ => true, ((IWildlifeCountry)this).Sun);
            var place = hide.Find([aim], [aim + forward * .12f], 1, [], .20f, portrait: true);
            if (place == null || place.Clear < .99f) throw new InvalidDataException("No clear view of the speaker");
            indoorEye = place.Eye;
            GD.Print($"Interview camera eye={indoorEye} toward={aim} head={head.Y - feet.Y:F2} bounds={height:F2} distance={place.Eye.DistanceTo(aim):F2}");
        }
        var t = Mathf.SmoothStep(0, interior == null ? 4 : 6, elapsed);
        float finish = Mathf.SmoothStep((float)InterviewEnd - chapterOffset - .22f, (float)InterviewEnd - chapterOffset + 3.8f, elapsed);
        float breath = Mathf.SmoothStep(6, Math.Max(7, (float)InterviewEnd - chapterOffset), elapsed);
        var high = Mathf.Lerp(interior == null ? 1.27f : height * 1.12f, 1.08f, t) - breath * .15f + finish * .7f;
        var target = aim - Vector3.Up * ((interior == null ? .06f : .22f) * (1 - t) + .14f * finish - .023f * breath);
        // Keep the head anchor when requesting an editorial close-up. Scaling
        // the field alone would crop the eyes off a wide establishing pose.
        if (frameScale != 1)
        {
            target = aim.Lerp(target, Math.Min(1, frameScale));
            high *= frameScale;
        }
        return new(indoorEye.Value, target, high, .27f);
    }
}
