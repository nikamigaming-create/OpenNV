using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.World.Cells;

internal sealed partial class RuntimeNativeShotEffects
{
    // How long pieces lie about and how hard they fly is not in the files.
    private const double PiecesLast = 20;
    private const float PieceSpeed = 3.5f, PieceRadius = .05f;
    private const int MostPieces = 40;
    private readonly Dictionary<string, RuntimeNativeNifPrototype> _pieces = new(StringComparer.OrdinalIgnoreCase);
    private int _flyingPieces;

    /// <summary>Throws the pieces of something that broke or burst out from a spot.</summary>
    internal void Pieces(FalloutFormKey debris, int count, float scale, Vector3 point)
    {
        var source = FalloutDebris.Read(_records, debris);
        for (var piece = 0; piece < count && _flyingPieces < MostPieces; piece++)
        {
            if (source.Pick(_random.NextSingle()) is not { } model) return;
            if (!_pieces.TryGetValue(model, out var prototype)) _pieces.Add(model, prototype = new(ReadBytes(model), _units));
            var root = prototype.Instantiate();
            try
            {
                var out_ = new Vector3(Signed(), .35f + _random.NextSingle(), Signed()).Normalized();
                var bodies = root.FindChildren("*", "", true, false).OfType<RigidBody3D>().ToArray();
                // Some are only a shape to look at; those get something to bounce on.
                if (bodies.Length == 0)
                {
                    var carrier = new RigidBody3D { Mass = 1 };
                    carrier.AddChild(new CollisionShape3D { Shape = NativeHold.Keep(new SphereShape3D { Radius = PieceRadius }) });
                    carrier.AddChild(root);
                    root = carrier;
                    bodies = [carrier];
                }
                if (scale is > 0 and not 1) foreach (var shape in bodies.SelectMany(body => body.GetChildren().OfType<Node3D>())) shape.Scale *= scale;
                foreach (var body in bodies)
                {
                    body.CollisionLayer = 0;
                    body.CollisionMask = _worldMask;
                    body.Freeze = false;
                }
                root.Position = point + out_ * .1f;
                AddChild(root);
                foreach (var body in bodies)
                {
                    body.LinearVelocity = out_ * PieceSpeed * (.5f + _random.NextSingle());
                    body.AngularVelocity = new Vector3(Signed(), Signed(), Signed()) * 9;
                }
                _flyingPieces++;
                root.TreeExited += () => _flyingPieces--;
                _effects.Add(new(root, PiecesLast, null));
            }
            catch
            {
                root.Free();
                throw;
            }
        }
    }

    private void ForgetPieces()
    {
        foreach (var piece in _pieces.Values) piece.Scene.Root.Free();
        _pieces.Clear();
    }
}
