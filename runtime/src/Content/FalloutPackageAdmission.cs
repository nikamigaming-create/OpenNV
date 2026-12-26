namespace OpenNV.Runtime.Content;

/// <summary>Reads a routine through the same owner that a person or a creature uses to take it up. Says nothing about how well it is then carried out.</summary>
internal static class FalloutPackageAdmission
{
    internal static void Read(FalloutPluginStack records, FalloutPluginRecord package, bool creature, IReadOnlyList<FalloutFormKey> actors)
    {
        var source = FalloutScriptPackage.Read(package);
        switch (source.Procedure)
        {
            case 0 when creature && FalloutFindFoodPackage.Qualifies(package):
                _ = FalloutFindFoodPackage.Read(package);
                break;
            case 0 when !creature && FalloutFindPackage.SeeksFurniture(records, package):
                _ = FalloutFindFurniturePackage.Read(package);
                break;
            case 1 or 7:
                _ = Gameplay.State.FalloutFollowContinuation.ReadResident(package);
                break;
            case 2 when !creature:
                _ = FalloutEscortPackage.Read(package);
                break;
            case 3 when !creature || FalloutEatPackage.CreatureEats(package):
                _ = FalloutEatPackage.Read(package, creature);
                break;
            case 4 when !creature:
                _ = FalloutSleepPackage.Read(package);
                break;
            case 5 or 12:
                _ = FalloutSandboxPackage.Read(package);
                break;
            case 6 when !creature && source.LocationType == 3:
                _ = FalloutEditorTravelPackage.Read(package);
                break;
            case var procedure when FalloutTravelPackage.Carries(procedure, creature):
                _ = FalloutTravelPackage.Read(package, !creature);
                break;
            case 13:
                foreach (var actor in actors.Where(actor => !FalloutPatrolRoute.RequiresLinkedStart(package) || FalloutPatrolRoute.Linked(records.GetEffective(actor)) is not null))
                    _ = FalloutPatrolRoute.Read(records, package, actor);
                break;
            case 14:
                _ = FalloutGuardPackage.Read(package);
                break;
            case 15:
                _ = FalloutDialoguePackage.Read(package);
                break;
            default: throw new NotSupportedException($"procedure {source.Procedure} has no owner here.");
        }
    }
}
