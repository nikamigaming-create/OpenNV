using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// Perspective solve at the brow. The target is a ray, not a rotation in the XY plane of the
/// screen. Work in the actual lens axes so that a nod in a three-quarter view also turns the head.
/// </summary>
internal readonly record struct ClassicPortraitDirection(float Focal, float Stand, Vector3 Eye, float Depth)
{
    // Lift both shoulder tips by rotating about the sternoclavicular joints.
    // The two skeleton conventions need not give "Left" the same X sign.
    internal static Basis Clavicle(Skeleton3D bones, int bone, Basis chest, float shrug)
    {
        if (shrug == 0) return chest;
        var offset = bones.GetBoneGlobalRest(bone).Origin - bones.GetBoneGlobalRest(bones.GetBoneParent(bone)).Origin;
        return chest * new Basis(Vector3.Back, Mathf.DegToRad(shrug) * Math.Sign(offset.X));
    }

    internal static Basis Neck(Basis chest, Basis attitude, float bend, float share) =>
        (chest * new Basis(Vector3.Right, -Mathf.DegToRad(bend))).Slerp(attitude, share);

    internal static ClassicPortraitDirection At(ClassicFraming frame, float stand)
    {
        var rise = Mathf.DegToRad(frame.Elevation);
        return new(ClassicTalkingHead.FocalLength(frame), stand, new(-frame.Right,
            -frame.Up - .1f * MathF.Cos(rise) / stand + .02f * MathF.Cos(rise),
            -1.12f - (.1f / stand - .02f) * MathF.Sin(rise)), frame.BrowDepth);
    }

    // Solve the change of distance independently at the collar and brow.
    // The coat is attached to the thorax. A speaker can lean in from the neck
    // without bringing the whole collar as close as the tip of the nose.
    internal Vector3 Lean(ClassicPortraitStep step, Vector3 hip, Vector3 thorax, Vector3 neck)
    {
        var grow = step.Head.Approach;
        if (Math.Abs(grow) < .027f || grow * step.Chest.Approach <= 0 || Math.Abs(step.Chest.Approach) < .009f)
            return Vector3.Zero;
        var reach = new Vector2(hip.Y, hip.Z).Length();
        if (reach < .1f) return Vector3.Zero;
        // All joints are in the lens basis relative to the unbent occiput.
        // The three components are absolute pitch of the lower back, rib cage
        // and neck above the seated pose. The joints keep their bone lengths.
        var focal = Focal;
        var depth = -Eye.Z - Depth;
        var level = 100 - ClassicPortraitPlate.Collar;
        var pin = new Vector3(0, level * depth / focal, -depth);
        var collar = pin - Eye;
        var target = depth * grow / (1 + grow);
        var chest = step.Chest;
        static Vector3 Turn(Vector3 v, float angle) => new Basis(Vector3.Right, angle) * v;
        Vector3 Miss(Vector3 tilt)
        {
            var upper = hip + Turn(thorax - hip, tilt.X);
            var crown = upper + Turn(neck - thorax, tilt.Y) + Turn(-neck, tilt.Z);
            var part = upper + Turn(collar - thorax, tilt.Y) + pin - collar;
            // Compare error in metres at the original focal plane. Fitting
            // projected height prevents a badge on the near side pitching away.
            var vertical = (part.Y * depth / -part.Z - pin.Y + chest.Y * depth / focal);
            return new(crown.Z - target, (part.Z - pin.Z - depth * chest.Approach / (1 + chest.Approach)) * .79f, vertical);
        }

        var angles = Vector3.Zero;
        const float h = .001f;
        for (var pass = 0; pass < 7; pass++)
        {
            var residual = Miss(angles);
            var jacobian = new Basis(
                (Miss(angles + Vector3.Right * h) - residual) / h,
                (Miss(angles + Vector3.Up * h) - residual) / h,
                (Miss(angles + Vector3.Back * h) - residual) / h);
            var transpose = jacobian.Transposed();
            var normal = transpose * jacobian;
            // A short neck cannot produce an arbitrary translation. Bound the
            // angles and regularise the solve as adjacent axes become parallel.
            var damp = new Vector3(.00062f, .00047f, .00053f);
            var fit = new Basis(normal.X + Vector3.Right * damp.X, normal.Y + Vector3.Up * damp.Y, normal.Z + Vector3.Back * damp.Z);
            var correction = fit.Inverse() * (transpose * residual + damp * angles);
            angles -= correction.LimitLength(.24f);
            angles = angles.Clamp(new Vector3(-.4f, -.34f, -.56f), new Vector3(.55f, .55f, .69f));
            angles.Y = angles.X + Math.Clamp(angles.Y - angles.X, -.36f, .36f);
            angles.Z = angles.Y + Math.Clamp(angles.Z - angles.Y, -.51f, .51f);
            if (correction.LengthSquared() < 1e-8f) break;
        }
        return angles;
    }

    // Hold vertical framing at the collar while the spine pivots. An apparent
    // enlargement at the eye cannot tell us whether the entire body descended.
    // The coat has its own vertical track. Back-project it to the moved joint.
    internal Vector3 Framed(ClassicPortraitFlow coat, Vector3 travel)
    {
        if (Math.Abs(travel.Z) < .001f || coat.Samples < 18) return travel;
        var baseLine = -Eye.Y * Focal / -Eye.Z;
        var rise = coat.Y + (baseLine + 100 - ClassicPortraitPlate.Collar) * coat.Approach;
        var y = -(baseLine + rise) * (-Eye.Z - travel.Z) / Focal - Eye.Y;
        // The operator can follow a small rise or dip but cannot absorb a whole nod.
        return travel with { Y = travel.Y + Math.Clamp(y - travel.Y, -.038f, .038f) };
    }

    internal Basis Head(ClassicPortraitFlow flow, Vector3 travel)
    {
        if (Math.Abs(flow.X) + Math.Abs(flow.Y) + Math.Abs(flow.Roll) < .03f && travel.IsZeroApprox())
            return Basis.Identity;
        var focal = Focal;
        var depth = -Eye.Z - Depth;
        var brow = new Vector3(0, (100 - ClassicPortraitPlate.Brow) * depth / focal, -depth);
        var goal = new Vector3(flow.X, flow.Y, Mathf.DegToRad(flow.Roll) * 40);
        var start = brow - Eye;
        var moved = Eye + travel;
        Vector2 Frame(Vector3 p) => new(-p.X * focal / p.Z, p.Y * focal / p.Z);
        Vector3 Observe(Vector3 angles)
        {
            var rotation = Basis.FromEuler(angles);
            var point = moved + rotation * start;
            var edge = rotation.X * .036f;
            var slope = Frame(point + edge) - Frame(point - edge);
            var displacement = Frame(point) - Frame(brow);
            return new(displacement.X, displacement.Y, MathF.Atan2(slope.Y, slope.X) * 40);
        }

        var angles = Vector3.Zero;
        const float h = .0008f;
        for (var pass = 0; pass < 5; pass++)
        {
            var observed = Observe(angles);
            var error = goal - observed;
            if (error.LengthSquared() < .0001f) break;
            var jacobian = new Basis(
                (Observe(angles + Vector3.Right * h) - observed) / h,
                (Observe(angles + Vector3.Up * h) - observed) / h,
                (Observe(angles + Vector3.Back * h) - observed) / h);
            if (MathF.Abs(jacobian.Determinant()) < .1f) break;
            angles += (jacobian.Inverse() * error).LimitLength(.16f);
            angles = angles.Clamp(new Vector3(-.52f, -.68f, -.51f), new Vector3(.52f, .68f, .51f));
        }
        return Basis.FromEuler(angles);
    }
}
