using Godot;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.World.Cells;

internal partial class RuntimeNativePlayer
{
    internal Func<bool>? HexInterior { get; init; }
    internal bool ResumeHexProjection { get; init; }
    internal Func<CharacterBody3D?>? HexSpeaker { get; set; }
    private static readonly StringName CutPlane = "opennv_tactical_cut";
    private static readonly StringName CutSubject = "opennv_tactical_subject";
    private static readonly StringName CutPartner = "opennv_tactical_partner";
    private Vector3? _previousHexOrigin;
    private CharacterBody3D? _scenePartner;
    private bool _composingScene;
    private bool _manualSceneCamera;
    private float? _shotYaw;
    private float _panelOffset;

    private void CheckHexOrigin()
    {
        var at = GlobalPosition;
        if (_previousHexOrigin is { } previous && previous.DistanceSquaredTo(at) > 49)
        {
            // A scripted relocation can stay inside the same loaded cell. A
            // pan from the old room would put the entire next scene off screen.
            ResetHexFocus();
            _talkBlend = 0;
            _scenePartner = null;
            _manualSceneCamera = false;
        }
        _previousHexOrigin = at;
    }

    private bool NearbyPartner(CharacterBody3D? actor, float maxDistance)
    {
        if (!IsInstanceValid(actor) || !actor!.IsVisibleInTree() || actor == this) return false;
        var offset = actor.GlobalPosition - GlobalPosition;
        return Math.Abs(offset.Y) < 1.35f && offset.LengthSquared() <= maxDistance * maxDistance;
    }

    private Vector3? ScenePoint()
    {
        if (_movementEnabled || FurnitureActive || _sourceCamera is not null)
        {
            _manualSceneCamera = false;
            _scenePartner = null;
            return null;
        }
        if (_manualSceneCamera) return null;
        var partner = HexSpeaker?.Invoke();
        if (!NearbyPartner(partner, 4.8f))
        {
            // Keep the shot through gaps in the same exchange. A distant
            // radio, PA, or voice behind another floor cannot pull the camera.
            partner = _scenePartner;
            if (!NearbyPartner(partner, 4.8f))
            {
                partner = null;
                var nearest = 3.2f;
                if (HexActors is not null)
                    foreach (var actor in HexActors())
                        if (NearbyPartner(actor, nearest))
                        {
                            nearest = GlobalPosition.DistanceTo(actor.GlobalPosition);
                            partner = actor;
                        }
            }
        }
        if (_scenePartner != partner) _talkYaw = null;
        _scenePartner = partner;
        return partner switch
        {
            RuntimeNativeNpc npc => npc.HeadTargetPoint ?? npc.GlobalPosition + Vector3.Up * 1.5f,
            RuntimeNativeCreature creature => creature.Combat?.DialogueTargetPoint ?? creature.GlobalPosition + Vector3.Up,
            _ => null
        };
    }

    private void ComposeHexShot(ref Basis basis, ref Vector3 pivot, ref float distance)
    {
        var panel = _dialogueViewPoint.HasValue;
        var focus = _dialogueViewPoint ?? ScenePoint();
        var delta = Math.Min(.075f, (float)GetProcessDeltaTime());
        if (focus is { } target)
        {
            if (_composingScene == panel) _talkYaw = null;
            _composingScene = !panel;
            _talkPoint = _talkBlend <= 0 ? target : _talkPoint.Lerp(target, 1 - Mathf.Exp(-delta * 7));
        }
        else if (_talkBlend <= 0)
        {
            _talkYaw = _shotYaw = null;
            return;
        }
        _talkBlend = Mathf.MoveToward(_talkBlend, focus.HasValue ? 1 : 0, delta * 2.8f);
        _panelOffset = Mathf.MoveToward(_panelOffset, panel ? .137f : 0, delta * .44f);
        float blend = Mathf.SmoothStep(0, 1, _talkBlend);
        var feet = GlobalPosition;
        var between = _talkPoint - feet;
        between.Y = 0;
        var span = between.Length();
        var yaw = _hexYaw;
        if (span > .05f)
        {
            var side = between.Normalized().Cross(Vector3.Up);
            if (side.Dot(basis.Z) < 0) side = -side;
            yaw = Mathf.Atan2(side.X, side.Z);
        }
        float pitch = _composingScene ? .55f : .69f;
        var separation = _composingScene ? Math.Max(3.6f, 2.6f + span * .84f) : Math.Max(4.7f, 2.8f + span * 1.18f);
        var center = feet + between * .5f + Vector3.Up * Mathf.Clamp((_talkPoint.Y - feet.Y) * .54f, .45f, 1.25f);
        _talkYaw ??= ChooseConversationSide(yaw, center, separation, pitch, panel ? .137f : 0);
        _shotYaw = _shotYaw is { } old ? Mathf.LerpAngle(old, _talkYaw.Value, 1 - Mathf.Exp(-delta * 5)) : _talkYaw;
        var angle = new Basis(Vector3.Up, _shotYaw.Value) * new Basis(Vector3.Right, -pitch);
        var composition = center - angle.Y * separation * _panelOffset;
        if (!_composingScene && _hexCamera is { } observer)
        {
            var size = observer.GetViewport().GetVisibleRect().Size;
            (composition, separation) = FitHexConversation(angle, center, feet, PhysicalHeight,
                _talkPoint, separation, observer.Fov, size.X / Math.Max(1, size.Y), _panelOffset);
        }
        pivot = pivot.Lerp(composition, blend);
        basis = basis.Slerp(angle, blend);
        distance = Mathf.Lerp(distance, separation, blend);
    }

    // Project both subjects into the part of the view above the reply
    // panel. A fixed offset misses tall, elevated or hovering speakers.
    // For each point y in camera space, constrain (y - shift)/(d - z)
    // between the slopes to the top and bottom safe screen edges.
    internal static (Vector3 Pivot, float Distance) FitHexConversation(Basis angle, Vector3 center,
        Vector3 feet, float height, Vector3 speaker, float distance, float fov, float aspect, float panelOffset)
    {
        var tangent = Mathf.Tan(Mathf.DegToRad(fov) * .5f);
        var horizontal = tangent * Math.Max(.3f, aspect) * .87f;
        var top = tangent * .89f;
        var bottom = tangent * -.15f;
        var upper = float.NegativeInfinity;
        var lower = float.PositiveInfinity;
        var required = distance;
        void Include(Vector3 point)
        {
            var relative = point - center;
            var z = angle.Z.Dot(relative);
            var y = angle.Y.Dot(relative);
            upper = Math.Max(upper, y + z * top);
            lower = Math.Min(lower, y + z * bottom);
            required = Math.Max(required, z + (Math.Abs(angle.X.Dot(relative)) + .36f) / horizontal);
        }
        Include(feet);
        Include(feet + Vector3.Up * (height + .12f));
        Include(speaker + Vector3.Up * .39f);
        Include(speaker - Vector3.Up * .44f);
        required = Math.Max(required, (upper - lower) / (top - bottom) + .01f);
        float shift = Math.Clamp(-panelOffset * required, upper - top * required, lower - bottom * required);
        return (center + angle.Y * shift, required);
    }

    private Vector3 _cutEye;
    private Vector4 _cutBody, _cutOther;

    // Match NativeNifMaterialEnvironment. A wall removed from the tactical
    // camera must not eat clicks. Gameplay line of sight uses normal physics.
    internal bool HexFragmentHidden(Vector3 point) => _hexCutPublished &&
        (HiddenAt(point, _cutEye, _cutBody) || HiddenAt(point, _cutEye, _cutOther));

    internal static bool HiddenAt(Vector3 point, Vector3 eye, Vector4 body)
    {
        var h = point.Y - body.Y;
        if (body.W <= 0 || h <= .08f || point.Y >= eye.Y) return false;
        var rise = Math.Max(eye.Y - body.Y, .001f);
        var toward = new Vector2(eye.X - body.X, eye.Z - body.Z);
        var foot = toward * ((h - .08f) / Math.Max(rise - .08f, .001f));
        var head = toward * (Math.Max(h - body.W, 0) / Math.Max(rise - body.W, .001f));
        var delta = new Vector2(point.X - body.X, point.Z - body.Z);
        var span = foot - head;
        var t = Math.Clamp((delta - head).Dot(span) / Math.Max(span.LengthSquared(), .0001f), 0, 1);
        var radius = Math.Clamp(body.W * .68f, .65f, 1.32f);
        return (h > body.W || delta.Dot(toward) > 0) && (delta - (head + span * t)).Length() < radius;
    }

    private void PublishHexCutaway(Vector3 eye)
    {
        var feet = GlobalPosition;
        RenderingServer.GlobalShaderParameterSet(CutPlane, new Vector4(eye.X, eye.Y, eye.Z, CutHeight));
        _cutEye = eye;
        _cutBody = new Vector4(feet.X, feet.Y, feet.Z, PhysicalHeight);
        RenderingServer.GlobalShaderParameterSet(CutSubject, _cutBody);
        var speaker = _talkBlend > 0 ? _talkPoint : HexSpeaker?.Invoke() is { } actor && NearbyPartner(actor, 6)
            ? actor.GlobalPosition + Vector3.Up * 1.65f : (Vector3?)null;
        _cutOther = speaker is { } head
            ? new Vector4(head.X, feet.Y, head.Z, Mathf.Clamp(head.Y - feet.Y + .2f, .55f, 2.2f)) : Vector4.Zero;
        RenderingServer.GlobalShaderParameterSet(CutPartner, _cutOther);
        _hexCutPublished = true;
    }
}
