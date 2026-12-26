using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Presentation.Ui;

internal sealed partial class NativeOwnedPipBoyMenu
{
    private void AskOwnMarker(FalloutOwnMarker wanted)
    {
        if (_references.OwnMarker is null) Ask(Setting("sSetMarkerQuestion"), [Setting("sYes"), Setting("sNo")], choice =>
        {
            if (choice == 0) Mark(wanted);
        });
        else Ask(Setting("sMoveMarkerQuestion"), [Setting("sMoveMarker"), Setting("sRemoveMarker"), Setting("sLeaveMarker")], choice =>
        {
            if (choice == 0) Mark(wanted); else if (choice == 1) Mark(null);
        });
        void Mark(FalloutOwnMarker? marker)
        {
            _references.SetOwnMarker(marker);
            Refresh();
        }
    }

    private void Ask(string text, IReadOnlyList<string> choices, Action<int> chosen)
    {
        NativeOwnedMessageMenu? message = null;
        message = new(new(default, "", text, true, choices), _records, choice =>
        {
            message!.QueueFree();
            RunAction(() => chosen(choice));
        }, Fail)
        { Size = Size, MouseFilter = MouseFilterEnum.Stop };
        AddChild(message);
    }
}
