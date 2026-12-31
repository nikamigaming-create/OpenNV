using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>Everything there is to know about one of the squad, and the place where they get better at something.</summary>
internal sealed partial class TacticsCharacter : TacticsPane
{
    private enum Page { Perks, Status, Kills }

    private const int SkillTall = 10, PhotosInRow = 2;
    private static readonly Vector2 FirstPhoto = new(626, 35), PhotoStep = new(80, 131), SliderAt = new(553, 58);

    private readonly TacticsPlay _play;
    private readonly Func<string, string> _nameOf;
    private readonly Func<int> _reputation;
    private readonly Action<string, IReadOnlyList<TacticsTopic>, Action<TacticsTopic>> _ask;
    private readonly TacticsLine _name, _age, _sex, _race;
    private readonly TacticsPrimaries _primaries;
    private readonly TacticsRows _health, _derived, _level, _skills, _page;
    private readonly TacticsWheels _points;
    private readonly TacticsParchment _parchment;
    private readonly Control _slider;
    private readonly TextureRect _tabs;
    private readonly (TacticsSoldier Soldier, TacticsPhoto Photo)[] _photos;
    // How many times each of them got better at something since the window was opened. That can still be taken back.
    private readonly Dictionary<(TacticsSoldier Soldier, TacticsSkill Skill), int> _improved = [];
    private readonly HashSet<TacticsSoldier> _asked = [];
    private TacticsSoldier _soldier;
    private TacticsSkill _skill;
    private Page _open = Page.Status;
    // What the window was written from. It is written anew when any of it has changed.
    private (TacticsSoldier, TacticsSheet, int, TacticsGear?) _written;

    /// <param name="reputation">What the squad has earned so far.</param>
    /// <param name="ask">Lets the player pick one of several things, under a title.</param>
    /// <param name="perform">Does what a button asks for, by the name the game has for it.</param>
    internal TacticsCharacter(TacticsPieces pieces, TacticsPlay play, TacticsSoldier soldier, Func<string, string> nameOf, Func<int> reputation,
        Action<string, IReadOnlyList<TacticsTopic>, Action<TacticsTopic>> ask, Action<string> perform, Action done) : base(pieces, "back/CharReview", 0, 0, done)
    {
        (_play, _soldier, _nameOf, _reputation, _ask) = (play, soldier, nameOf, reputation, ask);
        (_name, _age, _sex, _race) = (Headline(0, 134), Headline(134, 81), Headline(215, 82), Headline(297, 205));
        _parchment = Put(new TacticsParchment(pieces, new(305, 258)));
        _primaries = Put(new TacticsPrimaries(pieces, new(10, 38), _parchment.Explain));
        _health = Put(new TacticsRows(pieces, new(171, 47, 118, 100), 11, 0, _parchment.Explain));
        _derived = Put(new TacticsRows(pieces, new(170, 174, 120, 134), 11, 87, _parchment.Explain));
        _level = Put(new TacticsRows(pieces, new(22, 275, 124, 34), 11, 0, _parchment.Explain));
        _tabs = Put(pieces.Picture("btn/statustab2", 5, 317));
        AddTab(Page.Perks, "perks", 3, 98);
        AddTab(Page.Status, "status", 101, 89);
        AddTab(Page.Kills, "kills", 190, 97);
        _page = Put(new TacticsRows(pieces, new(16, 361, 268, 96), 12, 0, _parchment.Explain));
        var large = pieces.Art.Type(TacticsFace.Large);
        Put(new TacticsLine(large, new(325, 38, 150, 28), TacticsInks.Plate) { Text = pieces.Text("stat", "name_skills").ToUpperInvariant() });
        Put(new TacticsLine(large, new(530, 38, 50, 28), TacticsInks.Plate) { Text = pieces.Text("stat", "short_skillPoints").ToUpperInvariant() });
        _points = Put(new TacticsWheels(pieces.Art, "spin_large", new(493, 40), 2, 15));
        _skills = Put(new TacticsRows(pieces, new(340, 68, 240, SkillTall * TacticsAttributes.Skills.Length), SkillTall, 200, ChooseSkill));
        _slider = Put(Slider());
        Put(pieces.Knob("small", 318, 441, pieces.Text("genericGui_done"), done));
        Put(pieces.Knob("small", 450, 441, pieces.Text("genericGui_cancel"), Cancel));
        Put(pieces.Knob("small", 640, 441, pieces.Text("options"), () => perform("characterOptions")));
        _photos = [.. play.Command.Members.Select((member, number) => (member, Photo(member, number)))];
        _parchment.Explain(new("stat", "status"));
    }

    private TacticsLine Headline(float left, float wide) => Put(new TacticsLine(Pieces.Art.Type(TacticsFace.Large), new(left, 2, wide, 28), TacticsInks.Plate, HorizontalAlignment.Center));

    private TacticsPhoto Photo(TacticsSoldier member, int number)
    {
        var photo = Put(new TacticsPhoto(Pieces.Art, FirstPhoto + PhotoStep * new Vector2(number % PhotosInRow, number / PhotosInRow), member.Sheet.Name));
        photo.Pressed += () => _play.Command.Choose([member]);
        return photo;
    }

    private void AddTab(Page page, string topic, float left, float wide)
    {
        _tabs.AddChild(new TacticsLine(Pieces.Art.Type(TacticsFace.Large), new(left, 5, wide, 28), TacticsInks.Plate, HorizontalAlignment.Center) { Text = Pieces.Text("stat", "name_" + topic).ToUpperInvariant() });
        var tab = Put(new TextureButton { IgnoreTextureSize = true, FocusMode = FocusModeEnum.None, Position = new(5 + left, 317), Size = new(wide, 36) });
        tab.Pressed += () =>
        {
            Pieces.Clicks.Click("Text");
            _open = page;
            _tabs.Texture = Pieces.Art.Picture($"btn/statustab{1 + (int)page}");
            _parchment.Explain(new("stat", topic));
            Write();
            if (page == Page.Perks) OfferPerks();
        };
    }

    /// <summary>The fork that points at a skill, with a button for more and one for less.</summary>
    private TextureRect Slider()
    {
        var fork = Pieces.Picture("btn/sk_slider", SliderAt.X, SliderAt.Y);
        fork.MouseFilter = MouseFilterEnum.Ignore;
        fork.AddChild(Pieces.Button("splus", 25, 4, "Number", Improve));
        fork.AddChild(Pieces.Button("sminus", 25, 15, "Number", TakeBack));
        return fork;
    }

    public override void _Process(double delta)
    {
        if (_play.Command.Chosen is [var first, ..]) _soldier = first;
        if (_written == Current) return;
        Write();
        if (_asked.Add(_soldier)) OfferPerks();
    }

    private (TacticsSoldier, TacticsSheet, int, TacticsGear?) Current => (_soldier, _soldier.Sheet, _soldier.HitPoints, _soldier.Armour);

    private void ChooseSkill(TacticsTopic topic)
    {
        _skill = (TacticsSkill)Array.IndexOf(TacticsAttributes.Skills, topic.Key);
        _slider.Position = SliderAt + new Vector2(0, SkillTall * (int)_skill);
        _parchment.Explain(topic);
    }

    private void Improve()
    {
        if (_play.Growth.Improve(_soldier, _skill)) _improved[(_soldier, _skill)] = _improved.GetValueOrDefault((_soldier, _skill)) + 1;
    }

    private void TakeBack()
    {
        if (_improved.GetValueOrDefault((_soldier, _skill)) is not (> 0 and var times)) return;
        _improved[(_soldier, _skill)] = times - 1;
        _play.Growth.TakeBack(_soldier, _skill);
    }

    /// <summary>Leaves everybody's skills as they were.</summary>
    private void Cancel()
    {
        foreach (var ((soldier, skill), times) in _improved)
            for (var time = 0; time < times; time++) _play.Growth.TakeBack(soldier, skill);
        Done();
    }

    private void OfferPerks()
    {
        var soldier = _soldier;
        if (soldier.Sheet.PerksToTake == 0 || TacticsPerks.For(soldier.Sheet) is not { Count: > 0 } perks) return;
        _ask(Pieces.Text("char_pickPerk"), [.. perks.Select(perk => new TacticsTopic("perk", perk.Name))], topic =>
        {
            KeepSkills(soldier);
            _play.Growth.Take(soldier, perks.First(perk => perk.Name == topic.Key));
            if (soldier.Sheet.Numbers["tagsAvailable"] > 0) OfferTag(soldier);
        });
    }

    private void OfferTag(TacticsSoldier soldier)
    {
        var untagged = TacticsAttributes.Skills.Where(skill => !soldier.Sheet.Numbers.IsTagged(skill));
        _ask(Pieces.Text("char_pickTag"), [.. untagged.Select(skill => new TacticsTopic("skill", skill))], topic =>
        {
            KeepSkills(soldier);
            _play.Growth.Tag(soldier, (TacticsSkill)Array.IndexOf(TacticsAttributes.Skills, topic.Key));
        });
    }

    /// <summary>A perk may ask for the skills as they are now and change what a step of them is, so they cannot be taken back any more.</summary>
    private void KeepSkills(TacticsSoldier soldier)
    {
        foreach (var improved in _improved.Keys.Where(improved => improved.Soldier == soldier).ToArray()) _improved.Remove(improved);
    }

    private void Write()
    {
        _written = Current;
        var sheet = _soldier.Sheet;
        _name.Text = _nameOf(sheet.Name).ToUpperInvariant();
        _age.Text = $"{Pieces.Text("stat", "name_age")} {sheet.Numbers["age"]}".ToUpperInvariant();
        _sex.Text = Pieces.Text("stat", sheet.Female ? "trait_female" : "trait_male").ToUpperInvariant();
        _race.Text = _nameOf(sheet.Race).ToUpperInvariant();
        _primaries.Show(sheet);
        _points.Show(sheet.SkillPoints);
        _health.Show([Stat("maxHitPoints", $" {_soldier.HitPoints}/{sheet.MostHitPoints}")]);
        _level.Show([Stat("level", $": {sheet.Level}"), Stat("experience", $": {sheet.Learned}"), Stat("nextLevel", $": {TacticsLevels.BeginningOf(sheet.Level + 1)}")]);
        _derived.Show(Derived(sheet));
        _skills.Show([.. TacticsAttributes.Skills.Select((skill, number) => new TacticsRow(new("skill", skill), Pieces.Text("skill", "name_" + skill), $"{sheet.Skill((TacticsSkill)number)}%", sheet.Numbers.IsTagged(skill)))]);
        _page.Show(_open switch
        {
            Page.Perks => Perks(sheet),
            Page.Status => [Stat("rank", ": " + Pieces.Text("misc", "name_" + sheet.Standing)), Stat("reputation", ": " + Pieces.Text("misc", "name_" + TacticsRepute.Of(_reputation())))],
            _ => [Stat("kills", $": {_soldier.Kills}")],
        });
        foreach (var (soldier, photo) in _photos) photo.Mark(soldier == _soldier);
    }

    private TacticsRow Stat(string key, string rest) => new(new("stat", key), Pieces.Text("stat", "name_" + key) + rest);

    /// <summary>What follows from the seven numbers. What is worn changes some of it, and stands out then.</summary>
    private TacticsRow[] Derived(TacticsSheet sheet)
    {
        TacticsRow Row(string key, int number, string unit = "", int? bare = null) => new(new("stat", key), Pieces.Text("stat", "short_" + key), $"{number}{unit}", bare is { } without && without != number);
        return
        [
            Row("armorClass", _soldier.ArmorClass, bare: sheet.ArmorClass),
            Row("meleeDamage", sheet.MeleeDamage),
            Row("bonusDamage", sheet.Numbers["bonusDamage"], "%"),
            Row("normalResist", _soldier.ResistAgainst(TacticsHarm.Normal), "%", sheet.ResistAgainst(TacticsHarm.Normal)),
            Row("poisonResist", sheet.PoisonResist, "%"),
            Row("radiationResist", sheet.RadiationResist, "%"),
            Row("maxActionPoints", sheet.MostActionPoints),
            Row("maxCarryWeight", sheet.MostWeight),
            Row("healRate", sheet.HealRate),
            Row("criticalChance", sheet.CriticalChance),
            Row("skillPerLevel", TacticsLevels.SkillPointsEachLevel(sheet)),
            Row("levelsPerPerk", TacticsLevels.LevelsEachPerk(sheet) ?? 0),
        ];
    }

    private TacticsRow[] Perks(TacticsSheet sheet) =>
        [new(null, Pieces.Text("stat", "name_sttraits")), .. Learned(sheet, "trait", TacticsAttributes.Traits), new(null, Pieces.Text("stat", "name_stperks")), .. Learned(sheet, "perk", TacticsAttributes.Perks)];

    private IEnumerable<TacticsRow> Learned(TacticsSheet sheet, string file, string[] names) =>
        names.Where(name => sheet.Rank(name) > 0).Select(name => new TacticsRow(new(file, name), Pieces.Text(file, "name_" + name) + (sheet.Rank(name) > 1 ? $" ({sheet.Rank(name)})" : "")));
}
