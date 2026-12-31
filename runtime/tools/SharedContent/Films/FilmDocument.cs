using System.ComponentModel;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

[Description("One film as it is staged in 3D, from the first to the last moment. Nothing in it depends on how OpenNV builds the scene: whoever puts up the nodes and moves them " +
    "along their tracks sees the film.")]
[SharedDocument("films.film")]
internal sealed record Film(
    string Id,
    [property: Description("What makes the game show the film, in words.")] string[] StartedBy,
    [property: Description("How long it is. The original's sound goes on for exactly as long.")] float Seconds,
    [property: Description("The seconds that all tracks count by. The Keys of a track are numbers of these samples, and each has a row in Values. Between two keys the " +
        "value goes evenly from one to the other, unless Steps says that it stays until the next key. Before the first and after the last key it does not change.")]
    SharedArray Samples,
    [property: Description("The seconds at which something jumps instead of moving: the camera to another place, or what a screen in it shows. Each falls on a sample, with one " +
        "right before it.")] float[] Cuts,
    FilmOriginal Original,
    FilmBounds Bounds,
    FilmNode[] Nodes,
    FilmAir[] Airs,
    FilmSurface[] Surfaces,
    SharedScene Scene,
    [property: Description("Which of the Airs there is.")] FilmTrack? Air = null,
    [property: Description("Red, green and blue that lie over the finished picture, and how solid they are.")] FilmTrack? Shade = null,
    [property: Description("How solid the last picture before the cut still lies over the new one.")] FilmTrack? Melt = null,
    FilmView[]? Views = null,
    FilmLand? Land = null);

[Description("What of the original film goes with the scene. All paths are those inside the player's own game.")]
internal sealed record FilmOriginal(
    [property: Description("The film itself, whose sound is heard.")] string File,
    string? Subtitles = null,
    string? Fades = null,
    [property: Description("Heard in place of the film's sound, which such a film does not have.")] string? Music = null);

[Description("How far a track may lie beside what was seen, at every sample.")]
internal sealed record FilmBounds(
    float Metres,
    [property: Description("For the four numbers of a turn. Half of that is the angle in radians.")] float Turn,
    [property: Description("For everything that has no unit: colours, strengths, sizes, shares of a face.")] float Share);

/// <summary>A value over time. Samples of the film says how to read it.</summary>
internal sealed record FilmTrack(SharedArray Keys, SharedArray Values, bool Steps = false);

[Description("Something in the scene. Its place is told within its parent: first it is sized, then turned, then moved.")]
internal sealed record FilmNode(
    string Name,
    FilmTrack At,
    FilmTrack Turn,
    FilmTrack Size,
    [property: Description("The number of another node, or nothing for the scene itself.")] int? Parent = null,
    [property: Description("The number of the view in whose world it stands, for nodes without a parent. The film's own world has none.")] int? View = null,
    [property: Description("The bone of the parent's body that it hangs on.")] int? Bone = null,
    [property: Description("1 while it is shown. What hangs on something that is not shown is not shown either.")] FilmTrack? Seen = null,
    int? Shape = null,
    FilmBody? Body = null,
    FilmSkin? Skin = null,
    FilmFace[]? Face = null,
    FilmLight? Light = null,
    FilmCamera? Camera = null,
    FilmEffect? Effect = null,
    [property: Description("Who it is: a person of the game, \"player\" for the player's own character, or our name for an extra.")] string? Plays = null);

[Description("The bones of a body.")]
internal sealed record FilmBody(FilmBone[] Bones);

[Description("A bone within its parent, or within the body where it has none. Tracks that are not there stay at 0, at no turn and at the size 1.")]
internal sealed record FilmBone(string Name, int? Parent = null, FilmTrack? At = null, FilmTrack? Turn = null, FilmTrack? Size = null);

[Description("The shape of this node bends with the bones of a body. The Bones of its pieces are rows of this list: a corner goes to body x bone (in the body) x Rests x corner, by " +
    "the shares that its bones have in it.")]
internal sealed record FilmSkin(
    [property: Description("The number of the node with the body.")] int Body,
    [property: Description("Numbers of bones.")] int[] Bones,
    [property: Description("For each of them the place that takes a corner to the bone, as in the scene's Places.")] SharedArray Rests);

[Description("One of the ways a face can be drawn. Weight says how far, and Moves how far each corner goes at a weight of 1.")]
internal sealed record FilmFace(
    string Name,
    FilmTrack Weight,
    [property: Description("One list for each layer of the node's shape.")] SharedArray[] Moves);

[Description("A lamp or the sun at the place of its node. The words are those of a map's lights.")]
internal sealed record FilmLight(string Kind, bool Shadows, FilmTrack Colour, FilmTrack Energy, FilmTrack? Range = null, float? Fade = null, float? Angle = null);

[Description("The eye. It looks along the -Z of its node.")]
internal sealed record FilmCamera(
    [property: Description("From the lower to the upper edge of the picture.")] FilmTrack Angle,
    float Near,
    float Far);

[Description("Many small things that come and go. Words says how, and Values with which numbers.")]
internal sealed record FilmEffect(
    string Words,
    SortedDictionary<string, float[]> Values,
    [property: Description("1 from when they begin.")] FilmTrack On,
    [property: Description("What each of them looks like.")] int? Shape = null);

[Description("Another world, with nodes, light and air of its own, that the camera in it takes a picture of.")]
internal sealed record FilmView(
    [property: Description("The number of the scene's picture that shows it, as it is at that moment. Surfaces may use it like any other.")] int Picture,
    FilmTrack? Air = null,
    [property: Description("How solid it lies over the whole picture of the film.")] FilmTrack? Over = null);

[Description("What fills the space, as named rows of numbers over time.")]
internal sealed record FilmAir(SortedDictionary<string, FilmTrack> Values);

[Description("A surface of the scene that changes while the film goes on. Each named value replaces the one the surface has. For one that is a picture it is the number of the " +
    "scene's picture, or -1 for none; yes and no are 1 and 0.")]
internal sealed record FilmSurface(int Surface, SortedDictionary<string, FilmTrack> Values);

[Description("The film is played on the open land that world/land holds.")]
internal sealed record FilmLand(
    [property: Description("Where the point 0, 0 of the land lies in the scene.")] FilmTrack At,
    FilmTrack? Seen = null);
