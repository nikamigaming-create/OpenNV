using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

internal partial class RuntimeNativeNpc
{
    // The one to follow is nowhere to be found: they stay where they are, and look again from time to time.
    private bool FollowsNobody => _followPackage is null && _packageIdleSource is { Procedure: 1 or 7 };

    private void FollowNobody(FalloutPluginRecord package)
    {
        FalloutPackageParts.Report(package.FormKey, "following somebody who is not there");
        _aiPackage = package;
        _packageEvents!.Change(_packageIdleSource);
    }

    private bool EndedUnseen(FalloutPluginRecord package) => _aiReferenceState is { } state && FalloutPackageEnding.EndedUnseen(_aiStack!, _aiWorld!, state, package, _packageEvents);
}
