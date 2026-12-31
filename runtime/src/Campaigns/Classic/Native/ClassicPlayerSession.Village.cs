namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>What the second game's home village does as the days go by: it calls out in four dreams, and then it is gone.</summary>
internal sealed partial class ClassicPlayerSession
{
    private const int VillageTurnsAwayFilm = 4, TimeIsUpFilm = 8, FirstDreamFilm = 12, LastDreamFilm = 15;
    private const int DaysBetweenDreams = 90;
    // Thirteen years from 25 July 2241, three leap days among them.
    private const int DaysGiven = 13 * 365 + 3;
    private const int Village = 0, RuinedVillage = 22;
    // From here on the story has reached Vault 13, or has a ship to sail on.
    private const int StoryBeyondVillage = 3;

    private bool VillageLost => Progress.Areas.GetValueOrDefault("0:" + RuinedVillage) != 0;

    private void VillageCalls(long today, long after)
    {
        while (today < after && !Finished)
        {
            today++;
            if (Fact("ENEMY_ARROYO") != 0) EndWith(VillageTurnsAwayFilm);
            else if (today >= DaysGiven) EndWith(TimeIsUpFilm);
            else if (!VillageLost && today % DaysBetweenDreams == 0) Dream(FirstDreamFilm + (int)(today / DaysBetweenDreams) - 1);
        }
    }

    // Whoever turned against the village does not get far, and who has found what it needed comes too late.
    private void LeaveForTheRoad()
    {
        if (First || Finished) return;
        if (Fact("ENEMY_ARROYO") != 0) EndWith(VillageTurnsAwayFilm);
        else if (!VillageLost && Fact("FALLOUT_2") >= StoryBeyondVillage) Dream(LastDreamFilm);
    }

    private void Dream(int film)
    {
        // A campaign older than the dreams wakes up from the last one.
        film = Math.Min(film, LastDreamFilm);
        PendingFilms.Enqueue(film);
        if (film == LastDreamFilm)
            Progress = Progress with { Areas = Merge(Progress.Areas, [("0:" + Village, 0), ("0:" + RuinedVillage, 1)]) };
    }

    private void EndWith(int film)
    {
        PendingFilms.Enqueue(film);
        Finished = true;
    }
}
