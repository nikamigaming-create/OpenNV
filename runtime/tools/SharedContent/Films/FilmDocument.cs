using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>
/// One film as it is staged in 3D, from the first to the last moment. Nothing in it depends on how OpenNV builds the scene:
/// whoever puts up the nodes and moves them along their tracks sees the film.
/// </summary>
/// <param name="StartedBy">What makes the game show the film, in words.</param>
/// <param name="Seconds">How long it is. The original's sound goes on for exactly as long.</param>
/// <param name="Samples">The seconds that the keys of all tracks count by.</param>
/// <param name="Cuts">The seconds at which something jumps instead of moving: the camera to another place, or what a screen in it shows. Each falls on a sample, with one right before it.</param>
/// <param name="Air">Which of the Airs there is.</param>
/// <param name="Shade">Red, green and blue that lie over the finished picture, and how solid they are.</param>
/// <param name="Melt">How solid the last picture before the cut still lies over the new one.</param>
[SharedDocument("films.film")]
internal sealed record Film(string Id, string[] StartedBy, float Seconds, SharedArray Samples, float[] Cuts, FilmOriginal Original, FilmBounds Bounds,
    FilmNode[] Nodes, FilmAir[] Airs, FilmSurface[] Surfaces, SharedScene Scene, FilmTrack? Air = null, FilmTrack? Shade = null, FilmTrack? Melt = null,
    FilmView[]? Views = null, FilmLand? Land = null);

/// <summary>What of the original film goes with the scene. All paths are those inside the player's own game.</summary>
/// <param name="File">The film itself, whose sound is heard.</param>
/// <param name="Music">Heard in place of the film's sound, which such a film does not have.</param>
internal sealed record FilmOriginal(string File, string? Subtitles = null, string? Fades = null, string? Music = null);

/// <summary>How far a track may lie beside what was seen, at every sample.</summary>
/// <param name="Turn">For the four numbers of a turn. Half of that is the angle in radians.</param>
/// <param name="Share">For everything that has no unit: colours, strengths, sizes, shares of a face.</param>
internal sealed record FilmBounds(float Metres, float Turn, float Share);

/// <summary>
/// A value over time. Keys are numbers of samples, and each has a row in Values. Between two keys the value goes evenly from one
/// to the other, unless Steps says that it stays until the next key. Before the first and after the last key it does not change.
/// </summary>
internal sealed record FilmTrack(SharedArray Keys, SharedArray Values, bool Steps = false);

/// <summary>Something in the scene. Its place is told within its parent: first it is sized, then turned, then moved.</summary>
/// <param name="Parent">The number of another node, or nothing for the scene itself.</param>
/// <param name="View">The number of the view in whose world it stands, for nodes without a parent. The film's own world has none.</param>
/// <param name="Bone">The bone of the parent's body that it hangs on.</param>
/// <param name="Seen">1 while it is shown. What hangs on something that is not shown is not shown either.</param>
/// <param name="Plays">Who it is: a person of the game, "player" for the player's own character, or our name for an extra.</param>
internal sealed record FilmNode(string Name, FilmTrack At, FilmTrack Turn, FilmTrack Size, int? Parent = null, int? View = null, int? Bone = null, FilmTrack? Seen = null,
    int? Shape = null, FilmBody? Body = null, FilmSkin? Skin = null, FilmFace[]? Face = null, FilmLight? Light = null, FilmCamera? Camera = null,
    FilmEffect? Effect = null, string? Plays = null);

/// <summary>The bones of a body.</summary>
internal sealed record FilmBody(FilmBone[] Bones);

/// <summary>A bone within its parent, or within the body where it has none. Tracks that are not there stay at 0, at no turn and at the size 1.</summary>
internal sealed record FilmBone(string Name, int? Parent = null, FilmTrack? At = null, FilmTrack? Turn = null, FilmTrack? Size = null);

/// <summary>
/// The shape of this node bends with the bones of a body. The Bones of its pieces are rows of this list: a corner goes to
/// body x bone (in the body) x Rests x corner, by the shares that its bones have in it.
/// </summary>
/// <param name="Body">The number of the node with the body.</param>
/// <param name="Bones">Numbers of bones.</param>
/// <param name="Rests">For each of them the place that takes a corner to the bone, as in the scene's Places.</param>
internal sealed record FilmSkin(int Body, int[] Bones, SharedArray Rests);

/// <summary>One of the ways a face can be drawn. Weight says how far, and Moves how far each corner goes at a weight of 1.</summary>
/// <param name="Moves">One list for each layer of the node's shape.</param>
internal sealed record FilmFace(string Name, FilmTrack Weight, SharedArray[] Moves);

/// <summary>A lamp or the sun at the place of its node. The words are those of a map's lights.</summary>
internal sealed record FilmLight(string Kind, bool Shadows, FilmTrack Colour, FilmTrack Energy, FilmTrack? Range = null, float? Fade = null, float? Angle = null);

/// <summary>The eye. It looks along the -Z of its node.</summary>
/// <param name="Angle">From the lower to the upper edge of the picture.</param>
internal sealed record FilmCamera(FilmTrack Angle, float Near, float Far);

/// <summary>Many small things that come and go. Words says how, and Values with which numbers.</summary>
/// <param name="Shape">What each of them looks like.</param>
/// <param name="On">1 from when they begin.</param>
internal sealed record FilmEffect(string Words, SortedDictionary<string, float[]> Values, FilmTrack On, int? Shape = null);

/// <summary>Another world, with nodes, light and air of its own, that the camera in it takes a picture of.</summary>
/// <param name="Picture">The number of the scene's picture that shows it, as it is at that moment. Surfaces may use it like any other.</param>
/// <param name="Over">How solid it lies over the whole picture of the film.</param>
internal sealed record FilmView(int Picture, FilmTrack? Air = null, FilmTrack? Over = null);

/// <summary>What fills the space, as named rows of numbers over time.</summary>
internal sealed record FilmAir(SortedDictionary<string, FilmTrack> Values);

/// <summary>
/// A surface of the scene that changes while the film goes on. Each named value replaces the one the surface has. For one that is a
/// picture it is the number of the scene's picture, or -1 for none; yes and no are 1 and 0.
/// </summary>
internal sealed record FilmSurface(int Surface, SortedDictionary<string, FilmTrack> Values);

/// <summary>The film is played on the open land that world/land holds.</summary>
/// <param name="At">Where the point 0, 0 of the land lies in the scene.</param>
internal sealed record FilmLand(FilmTrack At, FilmTrack? Seen = null);
