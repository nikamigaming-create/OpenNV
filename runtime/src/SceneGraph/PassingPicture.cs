using Godot;

namespace OpenNV.Runtime.SceneGraph;

/// <summary>
/// A picture on its way to the card from whatever thread made it. The card takes it in later, on the main thread, while we may still be busy with
/// it here. So it is shared for as long as that takes, and we let go of it behind the card in the queue and never beside it.
/// </summary>
internal sealed class PassingPicture(Image image) : IDisposable
{
    internal Image Image { get; } = NativeShare.Share(image);

    public void Dispose() => RenderingServer.CallOnRenderThread(Callable.From(() => { Image.Unreference(); Image.Dispose(); }));
}
