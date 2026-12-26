using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>Something to read in the Pip-Boy.</summary>
internal sealed record TacticsArticle(string Title, string Text);

/// <summary>Everything the Pip-Boy has stored.</summary>
/// <param name="Map">The mission from above. Null where nobody drew one.</param>
/// <param name="Marks">What is known of places on that map.</param>
/// <param name="Films">The files of the films that have been shown.</param>
internal sealed record TacticsRecord(IReadOnlyList<TacticsArticle> Briefings, IReadOnlyList<TacticsArticle> Talks, Texture2D? Map, IReadOnlyList<TacticsMark> Marks, IReadOnlyList<string> Films);
