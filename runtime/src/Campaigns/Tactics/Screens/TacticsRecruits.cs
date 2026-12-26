using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The people who wait in a bunker on the left, the squad on the right, and one of them all in the middle to be moved from one side to the other.</summary>
internal sealed partial class TacticsRecruits : TacticsPane
{
    /// <summary>Somebody who can be moved to the other side.</summary>
    private sealed record Candidate(TacticsSheet Sheet, Action Move);

    private const int PoolInRow = 4, SquadInRow = 2;
    private static readonly Rect2 Pool = new(40, 100, 330, 336);
    private static readonly Vector2 PoolStep = new(75, 100), FirstOfSquad = new(626, 91), SquadStep = new(80, 131);

    private readonly TacticsPlay _play;
    private readonly TacticsJourney _journey;
    private readonly Func<string, string> _nameOf;
    private readonly Control _pool, _squad;
    private readonly TacticsArrows _arrows;
    private readonly TacticsPortrait _face;
    private readonly TacticsLine _name;
    private readonly TacticsScroll _story;
    private Candidate[] _waiting = [], _going = [];
    private Candidate? _shown;

    internal TacticsRecruits(TacticsPieces pieces, TacticsPlay play, TacticsJourney journey, Func<string, string> nameOf, Action done) : base(pieces, "back/RecruitSingle", 0, 0, done)
    {
        (_play, _journey, _nameOf) = (play, journey, nameOf);
        Put(new TacticsLine(pieces.Art.Type(TacticsFace.Large), new(220, 14, 360, 28), TacticsInks.Plate, HorizontalAlignment.Center) { Text = pieces.Text("singleMenu_recruit") });
        _pool = Put(new Control { Position = Pool.Position, Size = Pool.Size, ClipContents = true, MouseFilter = MouseFilterEnum.Pass });
        _arrows = Put(new TacticsArrows(pieces, Pool.End.X - TacticsArrows.One.X, Pool.Size.Y, 1, ShowFaces));
        _arrows.Position += new Vector2(0, Pool.Position.Y);
        _squad = Put(new Control { MouseFilter = MouseFilterEnum.Ignore });
        _face = Put(new TacticsPortrait(pieces.Art, new(463, 91), new(75, 100)));
        var monitor = pieces.Art.Type(TacticsFace.Monitor);
        _name = Put(new TacticsLine(monitor, new(427, 200, 150, 10), TacticsInks.Screen));
        Put(new ColorRect { Color = TacticsInks.Screen, Position = new(427, 211), Size = new(150, 1), MouseFilter = MouseFilterEnum.Ignore });
        _story = Put(new TacticsScroll(pieces, new(428, 213, 138, 231)));
        Put(pieces.Button("ArrowR", 416, 100, "Arrow", () => Move(_waiting)));
        Put(pieces.Button("ArrowL", 416, 146, "Arrow", () => Move(_going)));
        Put(pieces.Knob("small", 650, 543, pieces.Text("genericGui_done"), done));
        Deal();
    }

    /// <summary>Moves whoever is shown, if they are on the side the arrow leads away from.</summary>
    private void Move(Candidate[] from)
    {
        if (_shown is null || !from.Contains(_shown) || (from == _waiting && !_journey.HasRoom(_play))) return;
        _shown.Move();
        Deal();
    }

    /// <summary>Looks anew who is on which side.</summary>
    private void Deal()
    {
        var shown = _shown?.Sheet;
        _waiting = [.. _journey.Recruits(_play).Select(recruit => new Candidate(recruit.Sheet, () => _journey.Enlist(recruit)))];
        _going =
        [
            .. _play.Command.Members.Where(member => member.IsHere).Select(member => new Candidate(member.Sheet, () => _journey.Leave(_play, member))),
            .. _journey.Newcomers.Select(newcomer => new Candidate(newcomer.Sheet, () => _journey.Refuse(newcomer))),
        ];
        _arrows.Fit((_waiting.Length + PoolInRow - 1) / PoolInRow, (int)(Pool.Size.Y / PoolStep.Y));
        var all = _waiting.Concat(_going).ToArray();
        Show(all.FirstOrDefault(one => one.Sheet == shown) ?? all.FirstOrDefault());
    }

    private void Show(Candidate? one)
    {
        _shown = one;
        _face.Show(one?.Sheet.Name);
        _name.Text = one is null ? "" : _nameOf(one.Sheet.Name);
        _story.Write(one is null ? "" : Pieces.Text("characters", "desc_" + one.Sheet.Name));
        ShowFaces();
    }

    private void ShowFaces()
    {
        Hang(_pool, _waiting.Skip(_arrows.First * PoolInRow), Vector2.Zero, PoolStep, PoolInRow);
        Hang(_squad, _going, FirstOfSquad, SquadStep, SquadInRow);
    }

    private void Hang(Control wall, IEnumerable<Candidate> people, Vector2 first, Vector2 step, int inRow)
    {
        foreach (var old in wall.GetChildren()) old.QueueFree();
        foreach (var (number, one) in people.Index())
        {
            var photo = new TacticsPhoto(Pieces.Art, first + step * new Vector2(number % inRow, number / inRow), one.Sheet.Name);
            photo.Mark(one == _shown);
            photo.Pressed += () =>
            {
                Pieces.Clicks.Click("Text");
                Show(one);
            };
            wall.AddChild(photo);
        }
    }

    public override void _GuiInput(InputEvent happening)
    {
        if (Pool.HasPoint(GetLocalMousePosition()) && _arrows.Turn(happening)) AcceptEvent();
    }
}
