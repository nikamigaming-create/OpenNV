using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent.Items;

/// <summary>Weapons, ammunition, armour and things. Our models and how they work are one part, what the owned game says of each thing another.</summary>
internal sealed class ItemsModule : IContentModule
{
    private const string Weapons = "weapons", Catalog = "catalog", Sounds = "sounds";

    public string Name => "items";

    public int Version => 1;

    public IReadOnlyList<string> Parts(ExportJob job) => [Weapons, Catalog, Sounds];

    public void Write(ExportJob job, IReadOnlyList<string> parts)
    {
        foreach (var name in parts)
        {
            var part = job.Begin(this, name);
            switch (name)
            {
                case Weapons:
                    part.Document(Weapons, new WeaponWriter(job, part).Write(), SharedOrigin.Authored);
                    break;
                case Catalog:
                    part.Document(Catalog, new CatalogWriter(job, part).Write(), SharedOrigin.Local);
                    break;
                case Sounds:
                    using (var samples = part.Arrays(Sounds, SharedOrigin.Local))
                        part.Document(Sounds, new WeaponSounds(job.OpenGame(part)).Write(samples), SharedOrigin.Local);
                    break;
            }
            part.Finish();
        }
    }
}
