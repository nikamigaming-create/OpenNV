using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.NewVegas.Opening;

internal partial class RuntimeNativeOpeningStageDriver
{
    private NativeOwnedMusicPlayer? _scriptMusic;
    /// <summary>Whether a script has chosen what plays, so that the world keeps its own music to itself.</summary>
    internal bool PlaysScriptMusic => _scriptMusic?.Playing == true;
    private NativeOwnedMusicPlayer MusicPlayer
    {
        get
        {
            if (_scriptMusic is null)
            {
                _scriptMusic = new(_pluginStack) { Name = "OwnedScriptMusic" };
                AddChild(_scriptMusic);
            }
            return _scriptMusic;
        }
    }
}
