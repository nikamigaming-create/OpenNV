using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation.Ui;

namespace OpenNV.Runtime.Campaigns.NewVegas.Opening;

internal partial class RuntimeNativeOpeningStageDriver
{
    /// <summary>Shows pages of the game's own help over a table that has just been opened, each of them once in a life.</summary>
    private void ShowHelpOnce(Control table, params string[] names)
    {
        try
        {
            var known = _pluginStack.EffectiveRecords("MESG").Select(record => (record, Name: record.ReadSubrecords().FirstOrDefault(field => field.Signature == "EDID").Data))
                .Where(row => !row.Name.IsEmpty).ToLookup(row => FalloutDialogueTopic.Text(row.Name.Span), row => row.record, StringComparer.OrdinalIgnoreCase);
            var pages = new Queue<FalloutSourceMessage>(names.SelectMany(name => known[name].Take(1)).Where(record => !_scripts.HelpShown.Contains(record.FormKey)).Select(FalloutSourceMessage.Read));
            if (pages.Count == 0) return;
            var mode = table.ProcessMode;
            var focus = table.GetViewport().GuiGetFocusOwner();
            var layer = table.GetParent();
            // The table below must not hear the keys that turn the pages.
            table.ProcessMode = ProcessModeEnum.Disabled;
            Next();

            void Next()
            {
                if (!pages.TryDequeue(out var page))
                {
                    Done();
                    return;
                }
                NativeOwnedMessageMenu? open = null;
                try
                {
                    open = new(page, _pluginStack, _ =>
                    {
                        open!.QueueFree();
                        Next();
                    }, error =>
                    {
                        open?.QueueFree();
                        Refuse(error);
                    });
                    layer.AddChild(open);
                    _scripts.HelpShown.Add(page.Form);
                    GD.Print($"OPENNV_HELP_SHOWN page={page.Form}");
                }
                catch (Exception error) when (error is NotSupportedException or InvalidDataException or InvalidOperationException or IOException)
                {
                    open?.QueueFree();
                    Refuse(error);
                }
            }
            void Refuse(Exception error)
            {
                GD.PushWarning("OPENNV_HELP_UNBOUND " + error.Message);
                pages.Clear();
                Done();
            }
            void Done()
            {
                if (!IsInstanceValid(table)) return;
                table.ProcessMode = mode;
                if (focus is not null && IsInstanceValid(focus) && focus.IsInsideTree()) focus.GrabFocus();
            }
        }
        catch (Exception error) when (error is NotSupportedException or InvalidDataException)
        {
            GD.PushWarning("OPENNV_HELP_UNBOUND " + error.Message);
        }
    }
}
