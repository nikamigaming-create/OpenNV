using Godot;
using OpenNV.Runtime.Campaigns.Classic.Films;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>What the player can do from lists, and everything a script asks the screen for: journeys, trade, fades and endings.</summary>
internal sealed partial class ClassicPlayerController
{
    internal static readonly int[] UsableSkills = [ClassicPlayerSession.Sneak, 9, ClassicPlayerSession.Steal, ClassicPlayerSession.Traps, ClassicPlayerSession.FirstAid, ClassicPlayerSession.Doctor, 12, 13];
    // A skill or a carried item waiting for its target.
    private (int Skill, string? Item)? _applying;
    private (ClassicWorldPick Target, int Skill, string? Item)? _pendingUse;
    private ColorRect? _shade;
    private bool _dark;
    private float _covered;
    private ClassicChoiceScreen? _list;

    private bool Waiting => _list is not null && IsInstanceValid(_list) && !_list.IsQueuedForDeletion();
    private void List(Func<(string, string, ClassicChoice[])> read, Func<int, bool> choose)
    {
        if (Waiting || _talk is not null) return;
        _list = ClassicChoiceScreen.Open(this, _art, read, index =>
        {
            try { return choose(index); }
            catch (Exception error) when (Owned(error))
            {
                Hud.Message(error.Message);
                return false;
            }
        });
    }
    private static bool Owned(Exception error) => error is InvalidDataException or InvalidOperationException or NotSupportedException or FileNotFoundException or OverflowException;
    // A list closes before the next one opens.
    private void Next(Action open) => Callable.From(open).CallDeferred();

    private void ChooseSkill()
    {
        var names = Content.ClassicCharacterProfile.SkillNames;
        List(() => ("Skills", "Choose a skill, then click what to use it on.", [.. UsableSkills.Select(skill => new ClassicChoice(names[skill] + (skill == ClassicPlayerSession.Sneak && Player.Sneaking ? " (sneaking)" : ""), Player.SkillOf(skill) + "%"))]),
            index =>
            {
                var skill = UsableSkills[index];
                if (skill == ClassicPlayerSession.Sneak)
                {
                    Say(Player.ApplySkill(skill, 0));
                    return false;
                }
                if (skill is ClassicPlayerSession.FirstAid or ClassicPlayerSession.Doctor)
                {
                    Next(() => TreatWhom(skill));
                    return false;
                }
                _applying = (skill, null);
                Hud.Message($"{names[skill]}: click a target. Escape cancels.");
                return false;
            });
    }

    private void TreatWhom(int skill) => List(() => (Content.ClassicCharacterProfile.SkillNames[skill], "", [new("Yourself", $"{Player.HitPoints}/{Player.Stats.HitPoints}"), new("Somebody else")]), index =>
    {
        if (index == 0)
        {
            Say(Player.ApplySkill(skill, int.MaxValue));
            PublishMessages();
            return false;
        }
        _applying = (skill, null);
        Hud.Message("Click who to treat. Escape cancels.");
        return false;
    });

    private void ChooseItem()
    {
        var items = Player.Inventory.Carried;
        List(() => ("Use an item", "Choose an item, then click what to use it on.", [.. items.Select(row => new ClassicChoice(row.Definition.Name, row.Amount.ToString(System.Globalization.CultureInfo.InvariantCulture)))]), index =>
        {
            var item = items[index];
            if (ClassicPlayerSession.IsExplosive(item.Object.Pid))
            {
                Next(() => SetTimer(item.Id));
                return false;
            }
            _applying = (-1, item.Id);
            Hud.Message($"{item.Definition.Name}: click a target, or yourself. Escape cancels.");
            return false;
        });
    }

    private void SetTimer(string id)
    {
        int[] times = [10, 20, 30, 60, 90, 120, 180];
        List(() => ("Set the timer", "Then drop it, or use it on what should go.", [.. times.Select(row => new ClassicChoice($"{row / 60}:{row % 60:00}")), new("Use it unlit")]), index =>
        {
            if (index == times.Length)
            {
                _applying = (-1, id);
                Hud.Message("Click a target. Escape cancels.");
                return false;
            }
            Player.Light(id, times[index]);
            PublishMessages();
            return false;
        });
    }

    private void Improve()
    {
        var names = Content.ClassicCharacterProfile.SkillNames;
        List(() => ("Skills", $"{Player.Progress.UnspentSkillPoints} points to spend. {(Player.OwedPerks > 0 ? "A perk is waiting." : "")}",
            [new("Choose a perk", Player.OwedPerks.ToString(System.Globalization.CultureInfo.InvariantCulture), Player.OwedPerks > 0), .. names.Select((name, skill) => new ClassicChoice(name, Player.SkillOf(skill) + "%", Player.Progress.UnspentSkillPoints > 0))]), index =>
        {
            if (index == 0)
            {
                Next(ChoosePerk);
                return false;
            }
            _ = Player.SpendSkillPoint(index - 1);
            return true;
        });
    }

    private void ChoosePerk()
    {
        var texts = ClassicItemDefinitions.Messages(Player.Catalog.Read("text/english/game/perk.msg", out _));
        var perks = Player.PerkChoices();
        List(() => ("Perks", perks.Count == 0 ? "Nothing suits you yet." : "Choose one.", [.. perks.Select(row => new ClassicChoice(texts.GetValueOrDefault(101 + row.Id, "Perk " + row.Id), row.Ranks > 1 ? $"{Player.Progress.Perks.GetValueOrDefault(row.Id)} of {row.Ranks}" : ""))]), index =>
        {
            if (Player.TakePerk(perks[index].Id)) Hud.Message("You gain " + texts.GetValueOrDefault(101 + perks[index].Id, "a perk") + ".");
            return false;
        });
    }

    private void PipBoy() => List(() =>
    {
        var time = Player.Doors.CurrentGameTime ?? 0;
        return ("Pip-Boy", $"Day {time / 864000 + 1}, {time / 36000 % 24:00}:{time / 600 % 60:00}.  Level {Player.ExperienceLevel}, {Player.Experience} experience.", [new("Quests"), new("Rest"), new("Skills and perks")]);
    }, index =>
    {
        Next(index switch { 0 => Quests, 1 => Rest, _ => Improve });
        return false;
    });

    private void Quests()
    {
        var globals = Player.Doors.Globals;
        var known = ClassicJournal.Read(Player.Catalog).Where(row => globals.GetValueOrDefault(row.Variable) >= row.Shown)
            .Select(row => (row, Done: globals.GetValueOrDefault(row.Variable) >= row.Done)).OrderBy(row => row.Done).ToArray();
        List(() => ("Quests", known.Length == 0 ? "Nobody has asked anything of you yet." : $"{known.Count(row => row.Done)} of {known.Length} finished.",
            [.. known.Select(row => new ClassicChoice(row.row.Name, row.Done ? "done" : "", !row.Done))]), _ => true);
    }

    private void Rest()
    {
        var time = Player.Doors.CurrentGameTime ?? 0;
        var minutes = (int)(time / 600 % 1440);
        int Until(int hour) => (hour * 60 - minutes + 1439) % 1440 + 1;
        (string Label, int Minutes)[] offers = [("Ten minutes", 10), ("Half an hour", 30), ("One hour", 60), ("Three hours", 180), ("Six hours", 360), ("Until morning", Until(6)), ("Until noon", Until(12)), ("Until evening", Until(18)), ("Until midnight", Until(0))];
        List(() => ("Rest", $"{Player.HitPoints}/{Player.Stats.HitPoints} hit points.", [.. offers.Select(row => new ClassicChoice(row.Label))]), index =>
        {
            Player.Rest(offers[index].Minutes);
            Hud.Message("You rest.");
            PublishMessages();
            return false;
        });
    }

    private void Say(string? message)
    {
        if (message is not null) Hud.Message(message);
        PublishMessages();
    }

    /// <summary>Clicking while something waits for a target. The player walks up to it first.</summary>
    private bool Aim(ClassicWorldPick? target, int tile)
    {
        if (_applying is not { } use) return false;
        _applying = null;
        if (target is null && tile == Player.Tile && use.Item is { } own)
        {
            Player.Inventory.Use(own);
            PublishMessages();
            return true;
        }
        if (target?.Serial is not { } serial)
        {
            Hud.Message("There is nothing to use that on.");
            return true;
        }
        var thing = Player.Level.Objects.TopLevelObjects.Single(row => row.Serial == serial);
        if (!Player.Moving && Player.ActorMotion.Apart(Player.Tile, thing) <= 1)
        {
            Apply(serial, use.Skill, use.Item);
            return true;
        }
        var from = Player.Moving ? Player.NextTile : Player.Tile;
        var way = Player.ActorMotion.Beside(thing).Append(Player.ActorMotion.CurrentTile(thing)).Where(Player.Walkable.Contains).Select(to => (To: to, Path: ClassicHexGrid.Path(from, to, Player.Walkable)))
            .Where(row => row.Path.Length > 0 || row.To == from).OrderBy(row => row.Path.Length).ToArray();
        if (way.Length == 0)
        {
            Hud.Message("That cannot be reached.");
            return true;
        }
        _pendingUse = (target, use.Skill, use.Item);
        _pendingLoot = null;
        Player.RequestMove(way[0].To);
        if (!Player.Moving)
        {
            _pendingUse = null;
            Apply(serial, use.Skill, use.Item);
        }
        return true;
    }

    private void Apply(int serial, int skill, string? item)
    {
        try
        {
            if (item is not null)
            {
                Player.Combat.RequireExploration();
                if (!Player.Inventory.UseOn(item, serial)) Hud.Message("That does nothing.");
                PublishMessages();
            }
            else if (skill == ClassicPlayerSession.Steal && Player.Combat.IsLivingTarget(serial))
            {
                if (Player.UseSkillOn(skill, serial + 1))
                {
                    PublishMessages();
                    return;
                }
                Next(() => PickPockets(serial));
            }
            else Say(Player.ApplySkill(skill, serial + 1));
        }
        catch (Exception error) when (Owned(error)) { Hud.Message(error.Message); }
    }

    private void PickPockets(int serial)
    {
        IReadOnlyList<ClassicInventoryEntry> Theirs() => Player.Pockets(serial);
        List(() => ("Steal from " + Player.Inventory.HostName(serial), "", [.. Theirs().Select(row => new ClassicChoice(row.Definition.Name, row.Amount.ToString(System.Globalization.CultureInfo.InvariantCulture))), new("Slip something in")]), index =>
        {
            var pockets = Theirs();
            if (index == pockets.Count)
            {
                Next(() => Plant(serial));
                return false;
            }
            var taken = Player.PickPocket(serial, pockets[index].Id, pockets[index].Amount);
            PublishMessages();
            return taken;
        });
    }

    private void Plant(int serial) => List(() => ("Slip in", "", [.. Player.Inventory.Carried.Select(row => new ClassicChoice(row.Definition.Name, row.Amount.ToString(System.Globalization.CultureInfo.InvariantCulture)))]), index =>
    {
        var slipped = Player.PickPocket(serial, Player.Inventory.Carried[index].Id, 1, plant: true);
        PublishMessages();
        return slipped;
    });

    // ------------------------------------------------ what scripts ask of the screen

    private void BindRequests()
    {
        Player.Faded += Fade;
        Player.CameraMoved += Look;
        Player.Exploded += Burst;
        Player.LightChanged += Relit;
        TreeExiting += () =>
        {
            Player.Faded -= Fade;
            Player.CameraMoved -= Look;
            Player.Exploded -= Burst;
            Player.LightChanged -= Relit;
        };
    }

    private void Fade(IReadOnlyList<bool> fades)
    {
        if (_shade is null)
        {
            var layer = new CanvasLayer { Name = "ClassicFade", Layer = 4 };
            AddChild(layer);
            _shade = new ColorRect { Color = Colors.Transparent, MouseFilter = Control.MouseFilterEnum.Ignore };
            _shade.SetAnchorsPreset(Control.LayoutPreset.FullRect);
            layer.AddChild(_shade);
        }
        // Out and in again in one event still shows as a blink.
        if (fades.Contains(true)) _covered = 1;
        _dark = fades[^1];
    }

    private void Look(int tile)
    {
        if (!_trackedView && !_world.Camera.FirstPerson) _world.Camera.FocusHex(_world.Relief.Foot(Fo1HexMath.Center(tile)));
    }
    private void Relit(int serial) => RefreshItems();

    private void Burst(ClassicIntExplosion blast)
    {
        if (blast.Elevation != Player.Elevation || blast.Tile < 0) return;
        var light = new OmniLight3D { Position = _world.Relief.Foot(Fo1HexMath.Center(blast.Tile)) + Vector3.Up, LightColor = new("ffb35c"), LightEnergy = 12, OmniRange = 14 };
        var fire = new GpuParticles3D
        {
            Position = light.Position,
            Amount = 48,
            Lifetime = .7,
            OneShot = true,
            Explosiveness = .95f,
            Emitting = true,
            DrawPass1 = NativeHold.Keep(new SphereMesh { Radius = .22f, Height = .44f, RadialSegments = 6, Rings = 3, Material = NativeHold.Keep(new StandardMaterial3D { ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded, AlbedoColor = new("ff9a3a") }) }),
            ProcessMaterial = NativeHold.Keep(new ParticleProcessMaterial { Direction = Vector3.Up, Spread = 90, InitialVelocityMin = 3, InitialVelocityMax = 8, ScaleMin = .4f, ScaleMax = 1.4f, Gravity = new(0, -4, 0) }),
        };
        AddChild(light);
        AddChild(fire);
        var fade = CreateTween();
        fade.TweenProperty(light, "light_energy", 0, .6);
        fade.TweenCallback(Callable.From(light.QueueFree));
        fade.TweenInterval(.4);
        fade.TweenCallback(Callable.From(fire.QueueFree));
    }

    /// <summary>Everything an event left for the screen to do, one thing at a time.</summary>
    private const double SecondsToFall = 2.5;
    private double _fallen;
    private bool _deathTold;
    private void TellDeath(double delta)
    {
        _fallen += delta;
        if (_deathTold || _fallen < SecondsToFall) return;
        _deathTold = true;
        ClassicEndingScreen.Open(this, _art, Player, [ClassicDeaths.Choose(Player, Random.Shared)], () => MenuRequested?.Invoke());
    }

    private void AnswerRequests(double delta)
    {
        if (_shade is not null)
        {
            _covered = Mathf.MoveToward(_covered, _dark ? 1 : 0, (float)delta * 1.5f);
            _shade.Color = new(0, 0, 0, _covered);
        }
        if (_talk is not null || Waiting) return;
        // A film that ends the story comes before its closing pictures, and both before the menu.
        if (Player.PendingFilms.Count != 0)
        {
            FilmsRequested?.Invoke(Player.TakeFilms());
            return;
        }
        if (Player.Concluded && !Player.EndingShown)
        {
            Player.EndingShown = true;
            ClassicEndingScreen.Open(this, _art, Player, ClassicEndings.Choose(Player), () => { });
            return;
        }
        if (Player.CreditsDue)
        {
            Player.CreditsShown = true;
            ClassicCreditsScreen.Show(this, Player.Catalog, Player.Choice.Campaign == "fallout-1" ? LastWalk : TimeSpan.Zero, () => { });
            return;
        }
        if (Player.Finished)
        {
            MenuRequested?.Invoke();
            return;
        }
        if (Player.Combat.Phase == ClassicCombatPhase.Defeated)
        {
            TellDeath(delta);
            return;
        }
        if (Player.Moving) return;
        if (Player.TakeTravel() is { } exit)
        {
            ExitRequested?.Invoke(exit);
            return;
        }
        if (Player.TakeWorldMap())
            try
            {
                if (!StepOutside()) OpenWorldMap();
            }
            catch (Exception error) when (Owned(error)) { Hud.Message(error.Message); }
        if (Player.Progress.UnspentSkillPoints > _announced) Hud.Message("You can improve your skills. Press L.");
        _announced = Player.Progress.UnspentSkillPoints;
    }
    private int _announced = int.MaxValue;
    // How long the first game's last film is, and with it how far the song has come.
    private static readonly TimeSpan LastWalk = TimeSpan.FromSeconds(35.4);

    private void OpenTrade()
    {
        if (Player.Merchant is { } merchant && _talk is not null) ClassicTradeScreen.Open(this, _art, Player, merchant);
    }
}
