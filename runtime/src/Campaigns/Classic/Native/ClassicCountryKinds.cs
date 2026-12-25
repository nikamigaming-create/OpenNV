namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Where on the open land something stands of its own accord.</summary>
internal enum ClassicCountryGround
{
    /// <summary>Wherever a tuft finds earth; grass is only there round whoever looks.</summary>
    Grass,
    /// <summary>On open ground, most of all where water has been.</summary>
    Open,
    /// <summary>On rough ground and at the foot of slopes.</summary>
    Slope,
    /// <summary>Beside a road, where somebody left it.</summary>
    Side,
    /// <summary>A little way off the road, where somebody lived.</summary>
    Ruin
}

/// <summary>One kind of thing the open land is strewn with.</summary>
/// <param name="Model">Its model among those of the later games, or "own:" and the name of one of ours.</param>
/// <param name="Every">One chance in each square of so many metres.</param>
/// <param name="Least">The smallest it gets, as a share of its model.</param>
/// <param name="Most">The largest it gets, as a share of its model.</param>
/// <param name="Solid">The radius nobody walks through at its full size, or nought.</param>
internal sealed record ClassicCountryKind(string Model, ClassicCountryGround Ground, float Every, float Least, float Most, float Solid)
{
    internal bool Rock => Model.Contains("rocks/", StringComparison.Ordinal);
    /// <summary>A board beside the road, which looks along it.</summary>
    internal bool Board => Model.StartsWith("own:ad_", StringComparison.Ordinal);
    /// <summary>It stands straight up however the ground slopes.</summary>
    internal bool Upright => Ground is ClassicCountryGround.Side or ClassicCountryGround.Ruin || Model.Contains("/trees/", StringComparison.Ordinal);
    /// <summary>How deep it sits in the ground, in metres.</summary>
    internal float Sunk => Ground == ClassicCountryGround.Slope ? Rock ? 1.4f : .2f : .05f;

    /// <summary>Everything the land is strewn with. The kinds of one row share its chances among them.</summary>
    internal static readonly ClassicCountryKind[] All =
    [
        .. Many(ClassicCountryGround.Grass, .95f, .8f, 1.35f, 0, "landscape/grass/grasswasteland01", "landscape/grass/grasswasteland03", "landscape/grass/grasswasteland05", "landscape/grass/grasswasteland07"),
        .. Many(ClassicCountryGround.Open, 6.2f, .55f, 1.75f, 0, "trees/wastelandshrub01#WastelandShrub01Foliage.dds#171677", "trees/wastelandshrub01#WastelandShrub01Foliage.dds#4711", "trees/wastelandshrub01#WastelandShrub01Foliage.dds#90210"),
        .. Many(ClassicCountryGround.Open, 11, .75f, 1.3f, 0, "landscape/plants/nvsagebrush", "trees/barrel_cactus/nv_barrelcactus02", "trees/prickly_pear_cactus/nv_pricklypearcactus02"),
        .. Many(ClassicCountryGround.Open, 17, .85f, 1.3f, 0, "landscape/trees/yuccaanv", "landscape/trees/yuccabnv", "landscape/trees/yuccacnv"),
        .. Many(ClassicCountryGround.Open, 26, .8f, 1.3f, .35f, "landscape/trees/treejoshanv", "landscape/trees/treejoshbnv", "landscape/trees/treejoshcnv", "landscape/trees/treejoshdnv"),
        .. Many(ClassicCountryGround.Open, 150, .7f, 1, .4f, "landscape/trees/treedead01", "landscape/trees/nvsassafrasdead01", "landscape/trees/nvhoneymesquitewithered"),
        .. Many(ClassicCountryGround.Open, 15, .8f, 1.5f, .5f, "landscape/nv_rocks/nvn_rockcanyon12", "landscape/nv_rocks/nvn_rockcanyon06", "landscape/nv_rocks/nvn_rockcanyon13"),
        .. Many(ClassicCountryGround.Slope, 13, .6f, 1.4f, 0, "landscape/rocks/pebblepilenv", "landscape/nv_rocks/nvn_rockcanyonrubblepile05", "landscape/nv_rocks/nvn_rockcanyonrubblepile01"),
        .. Many(ClassicCountryGround.Slope, 12, .9f, 2.1f, .8f, "landscape/nv_rocks/nvn_rockcanyon12", "landscape/nv_rocks/nvn_rockcanyon06", "landscape/nv_rocks/nvn_rockcanyon13", "landscape/nv_rocks/nvn_rockcanyon19"),
        .. Many(ClassicCountryGround.Slope, 19, .7f, 2.3f, 2, "landscape/nv_rocks/nvn_rockcanyon01", "landscape/nv_rocks/nvn_rockcanyon03", "landscape/nv_rocks/nvn_rockcanyon07", "landscape/nv_rocks/nvn_rockcanyon08", "landscape/nv_rocks/nvn_rockcanyon14"),
        .. Many(ClassicCountryGround.Side, 95, 1, 1, 1.5f, "vehicles/carhulk01", "vehicles/carhulk02", "vehicles/carhulk03", "vehicles/truckhulk01", "vehicles/car10hulk", "vehicles/motorcycle01hulk"),
        .. Many(ClassicCountryGround.Side, 340, 1, 1, .6f, "own:ad_nuka", "own:ad_vault_future", "own:ad_highwayman", "own:ad_poseidon", "own:ad_bonds", "own:ad_diner"),
        .. Many(ClassicCountryGround.Ruin, 420, 1, 1, 5, "architecture/suburban/houseruined01", "architecture/suburban/houseruined02", "architecture/suburban/houseruined03", "vehicles/camper01", "vehicles/wreckage/bushulkbackstatic01"),
    ];

    private static IEnumerable<ClassicCountryKind> Many(ClassicCountryGround ground, float every, float least, float most, float solid, params string[] models) =>
        models.Select(model => new ClassicCountryKind(model, ground, every * MathF.Sqrt(models.Length), least, most, solid));
}
