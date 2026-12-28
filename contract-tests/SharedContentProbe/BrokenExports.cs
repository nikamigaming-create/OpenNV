using System.Text.Json.Nodes;
using OpenNV.Runtime.SharedContent;
using OpenNV.SharedContent;

namespace OpenNV.SharedContentProbe;

/// <summary>Damages copies of the fixture, each in one way, and expects the check to say so.</summary>
internal sealed class BrokenExports(Scratch scratch, string fixture)
{
    private const string Described = "people/described.json", Rifle = "models/props/hunting_rifle.glb";

    internal static void Check(Scratch scratch, string fixture)
    {
        var broken = new BrokenExports(scratch, fixture);
        broken.Files();
        broken.Origins();
        broken.Documents();
        broken.Identities();
        broken.Scenes();
    }

    private void Files()
    {
        Refused("is missing.", folder => File.Delete(Path.Combine(folder, Described)));
        Refused("is not the file that was exported.", folder => File.AppendAllText(Path.Combine(folder, Rifle), " "));
        Refused("belongs to nothing.", folder => File.WriteAllText(Path.Combine(folder, "people", "left.json"), "{}"));
        Refused("is listed as two different files.", folder => EditManifest(folder, manifest => manifest with { Models = [.. manifest.Models, manifest.Models[0] with { Bytes = 1 }] }));
        Refused("The module people is listed twice.", folder => EditManifest(folder, manifest => manifest with { Modules = [.. manifest.Modules, manifest.Modules[0]] }));
        Refused($"names {Rifle}, which is not in the export.", folder =>
        {
            File.Delete(Path.Combine(folder, Rifle));
            EditManifest(folder, manifest => manifest with { Models = [.. manifest.Models.Where(file => file.Path != Rifle)] });
        });
        Refused("was never exported.", folder => EditModule(folder, "people", module => module with { Missing = ["looks"] }));
    }

    private void Origins()
    {
        void IsLocal(string folder) => EditPart(folder, Described, part => part with { Files = [part.Files[0] with { Origin = SharedOrigin.Local }] });
        Expect.None(Complaints(IsLocal), "A local file on the player's own computer");
        Refused("may not be in a package.", IsLocal, forPackage: true);
        Refused("was made from the player's own games.", folder =>
            EditPart(folder, Described, part => part with { MadeFrom = [new(SharedStore.Game, "maps/somewhere.map", new string('0', 64))] }));
    }

    private void Documents()
    {
        Refused(".Who is missing.", folder => EditPeople(folder, people => people[0]!.AsObject().Remove("Who")));
        Refused(".Shoes must not be there.", folder => EditPeople(folder, people => people[0]!["Shoes"] = "brown"));
        Refused(".Height is not of type", folder => EditPeople(folder, people => people[0]!["Height"] = "tall"));
        Refused("has the unknown schema", folder => EditDocument(folder, Described, document => document["Schema"] = "opennv-shared/people.described/v2.0"));
        Refused("is listed as.", folder => EditDocument(folder, Described, document => document.ReplaceWith(SharedDocument.Parse(File.ReadAllBytes(Path.Combine(folder, "people/moves.json"))))));
        Refused("cannot be read", folder => Rewrite(folder, Described, "{"u8.ToArray()));
    }

    private void Identities()
    {
        Refused($"is in {Described} and in", folder => EditPeople(folder, people => people.Add(people[0]!.DeepClone())));
        Refused("belongs to another game.", folder => EditPeople(folder, people => people[0]!["Id"] = "fallout-2/person/killian"));
        Refused("who is not there.", folder => EditPeople(folder, people => people[0]!["Who"] = "fallout-1/person/nobody"));

        var shared = scratch.CopyOf(KeptFiles.Shared);
        var first = SharedDocument.Read<OpenNV.SharedContent.People.DescribedPeople>(File.ReadAllBytes(Path.Combine(fixture, Described))).People[0].Id;
        File.WriteAllBytes(Path.Combine(shared, "retired.json"), SharedDocument.Write(new RetiredIdentities([new(first, "A try.")])));
        var complaints = new ExportCheck(fixture, shared).Run();
        Expect.That(complaints is [var only] && only.Contains("was retired"), "A retired identity came back unnoticed.");
    }

    private void Scenes()
    {
        const string room = "world/maps/sample.json", film = "films/sample.json";
        Refused("asks for more than", folder => EditDocument(folder, room, map => map["Scene"]!["Places"]!["Count"] = 1000));
        Refused(".Ground is missing.", folder => EditDocument(folder, room, map => map["Floors"]![0]!.AsObject().Remove("Ground")));
        Refused("speaks of fallout-1/map/nowhere, who is not there.", folder => EditDocument(folder, room, map => map["Floors"]![0]!["Ways"]![1]!["To"]!["Map"] = "fallout-1/map/nowhere"));
        Refused(".Keys is missing.", folder => EditDocument(folder, film, scene => scene["Nodes"]![1]!["At"]!.AsObject().Remove("Keys")));
        Refused("which is not in the export.", folder => EditDocument(folder, film, scene => scene["Samples"]!["File"] = "films/elsewhere.bin"));
    }

    private void Refused(string complaint, Action<string> damage, bool forPackage = false)
    {
        var complaints = Complaints(damage, forPackage);
        Expect.That(complaints.Any(said => said.Contains(complaint, StringComparison.Ordinal)),
            $"The check should have said '{complaint}', but said: {string.Join(' ', complaints)}");
    }

    private IReadOnlyList<string> Complaints(Action<string> damage, bool forPackage = false)
    {
        var folder = scratch.CopyOf(fixture);
        damage(folder);
        var complaints = new ExportCheck(folder, KeptFiles.Shared).Run(forPackage: forPackage);
        Directory.Delete(folder, recursive: true); // the models are large
        return complaints;
    }

    private static void EditPeople(string folder, Action<JsonArray> edit) => EditDocument(folder, Described, document => edit(document["People"]!.AsArray()));

    /// <summary>Changes a document and lists it as it is now, so that only the change itself is wrong.</summary>
    private static void EditDocument(string folder, string path, Action<JsonNode> edit)
    {
        var holder = new JsonArray(SharedDocument.Parse(File.ReadAllBytes(Path.Combine(folder, path))));
        edit(holder[0]!);
        Rewrite(folder, path, System.Text.Encoding.UTF8.GetBytes(holder[0]!.ToJsonString()));
    }

    private static void Rewrite(string folder, string path, byte[] content)
    {
        var place = Path.Combine(folder, path);
        File.WriteAllBytes(place, content);
        EditPart(folder, path, part => part with
        {
            Files = [.. part.Files.Select(file => file.Path == path ? ExportedFile.Describe(place, path, file.Origin, file.Schema) : file)],
        });
    }

    private static void EditPart(string folder, string path, Func<ExportedPart, ExportedPart> edit) => EditModule(folder, path.Split('/')[0], module => module with
    {
        Parts = [.. module.Parts.Select(part => part.Files.Any(file => file.Path == path) ? edit(part) : part)],
    });

    private static void EditModule(string folder, string name, Func<ExportedModule, ExportedModule> edit) => EditManifest(folder, manifest => manifest with
    {
        Modules = [.. manifest.Modules.Select(module => module.Name == name ? edit(module) : module)],
    });

    private static void EditManifest(string folder, Func<ExportManifest, ExportManifest> edit) => edit(ExportManifest.Read(folder)).Write(folder);
}
