using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Actors;

internal partial class RuntimeNativeSpeech
{
    /// <summary>Whether somebody has anything to answer now when the player says this to them.</summary>
    internal bool Answers(FalloutFormKey speaker, FalloutFormKey topic)
    {
        if (Error is not null) return false;
        try
        {
            return SelectSpeechInfo(FalloutDialogueTopic.ForSelection(_stack, topic), speaker, _stack.RuntimeFormKey(0x14), npcConversation: false) is not null;
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException or KeyNotFoundException)
        {
            Refuse(error);
            return false;
        }
    }
}
