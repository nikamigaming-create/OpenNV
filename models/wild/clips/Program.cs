using OpenNV.Runtime.Content; using OpenNV.Runtime.Formats.Gamebryo; using OpenNV.Runtime.Campaigns.Classic.Native;
var root = "D:/SteamLibrary/steamapps/common/Fallout New Vegas/Data";
var library = RuntimeLiveContentSource.Open(root, RuntimeLiveContentSource.FalloutNewVegasGame, activePlugins: RuntimeLiveContentSource.ResolveVanillaPlugins(root), includeImplicitPlugins: false);
var recipe = ClassicCreatureRecipe.Read(File.ReadAllBytes("D:/code/OpenNV/runtime/config/classic-creatures-v1.json"));
foreach (var row in recipe.Bindings.Where(row => row.Animations.Keys.Contains("falls")).DistinctBy(row => row.Skeleton))
{
    var text = row.ArtBase + ":";
    foreach (var (key, path) in row.Animations)
    {
        if (!library.TryRead(path, null, out var bytes, out _)) { text += $" {key}=ABSENT({path})"; continue; }
        try
        {
            var file = FalloutNifFile.Read(bytes);
            var all = file.Roots.Select(file.ReadObject).OfType<FalloutNifControllerSequence>().ToArray();
            var clip = all[ClassicOwnedCreatures.SelectSequence([.. all.Select(one => one.Name)], row.SequenceNames?.GetValueOrDefault(key), path)];
            text += $" {key}={clip.StopTime - clip.StartTime:f1}s/{clip.CycleType}";
        }
        catch (Exception error) { text += $" {key}=BAD({error.Message})"; }
    }
    Console.WriteLine(text);
}
