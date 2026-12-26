using System.ComponentModel;
using System.Diagnostics;
using System.Globalization;
using System.Reflection.PortableExecutable;
using System.Security.Cryptography;
using System.Text;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Compatibility.NativePlugins;

// C# owns each process generation, request, callback, fault and retirement.
// Gameplay execution remains disabled. An isolated NVSE query does not grant
// a module handle, registration rights, game objects or plugin persistence.
internal sealed partial class NativePluginExecutionDomain : IDisposable
{
    internal sealed record QueryResult(bool Accepted, uint Format, string Name, uint Version,
        bool? LoadAccepted, bool Subscribed, uint MessagesDelivered, uint UnsupportedCalls, uint[] MissingInterfaces,
        uint CommandsRegistered, uint TableRequests, uint UnboundOpcode, uint DataCalls, uint MissingDataKind,
        uint MissingDataId, uint ConsoleCalls, string[] ConsoleOutput);

    internal enum NvseStage { Query, Load, PostLoad }

    private static void WriteReferenceLayout(BinaryWriter writer, string? referencePath)
    {
        if (referencePath is null)
        {
            writer.Write(0);
            return;
        }
        using var stream = File.OpenRead(referencePath);
        using var image = new PEReader(stream);
        VerifyPe(image, dll: false);
        var headers = image.PEHeaders;
        var sections = headers.SectionHeaders;
        if (sections.Length is < 1 or > 96) throw new InvalidDataException("Invalid reference section count.");
        writer.Write(sections.Length);
        foreach (var section in sections)
        {
            writer.Write(checked((uint)headers.PEHeader!.ImageBase + (uint)section.VirtualAddress));
            writer.Write(checked((uint)(section.VirtualSize == 0 ? section.SizeOfRawData : section.VirtualSize)));
            writer.Write(section.SectionCharacteristics.HasFlag(SectionCharacteristics.MemExecute) ? 2 :
                section.SectionCharacteristics.HasFlag(SectionCharacteristics.MemWrite) ? 1 : 0);
        }
    }

    internal static QueryResult QueryNvse(string companion, string path, string expectedSha256,
        NvseStage stage = NvseStage.Query, string? referencePath = null, NvseInputState? input = null)
    {
        var operation = stage switch
        {
            NvseStage.Query => NativePluginDomainOperation.QueryNvse,
            NvseStage.Load => NativePluginDomainOperation.InitializeNvse,
            NvseStage.PostLoad => NativePluginDomainOperation.PostLoadNvse,
            _ => throw new ArgumentOutOfRangeException(nameof(stage)),
        };
        var fullPath = Path.GetFullPath(path);
        if (!Path.GetExtension(fullPath).Equals(".dll", StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("An NVSE query requires a DLL.");
        using var source = new FileStream(fullPath, FileMode.Open, FileAccess.Read, FileShare.Read);
        using (var pe = new PEReader(source, PEStreamOptions.LeaveOpen)) VerifyPe(pe, dll: true);
        source.Position = 0;
        if (!Convert.ToHexString(SHA256.HashData(source)).Equals(expectedSha256, StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("NVSE plugin identity changed before query.");
        using var domain = new NativePluginExecutionDomain(companion);
        input ??= new NvseInputState();
        using var reader = domain.Exchange(operation, Payload(writer =>
        {
            WriteText(writer, fullPath);
            var definitions = FalloutCompiledScriptCommands.ScriptDefinitions;
            writer.Write(definitions.Length);
            foreach (var definition in definitions)
            {
                writer.Write(definition.Opcode);
                WriteText(writer, definition.Name);
                WriteText(writer, definition.ShortName);
            }
            WriteReferenceLayout(writer, referencePath);
            input.Write(writer);
        }));
        var accepted = reader.ReadUInt32();
        var format = reader.ReadUInt32();
        var name = ReadText(reader);
        var version = reader.ReadUInt32();
        var loaded = reader.ReadUInt32();
        var subscribed = reader.ReadUInt32();
        var delivered = reader.ReadUInt32();
        var unsupported = reader.ReadUInt32();
        var count = reader.ReadUInt32();
        if (accepted > 1 || loaded > 2 || loaded != 2 && (stage == NvseStage.Query || accepted == 0) ||
            subscribed > 1 || delivered > 2 || delivered != 0 && (stage != NvseStage.PostLoad || loaded != 1 || subscribed == 0) ||
            stage == NvseStage.PostLoad && loaded == 1 && subscribed == 1 && unsupported == 0 && delivered != 2 ||
            accepted == 1 && (format != 1 || string.IsNullOrWhiteSpace(name)) ||
            name.Length > 255 || name.Any(char.IsControl) || unsupported > 2047 || count > 64)
            throw new InvalidDataException("Invalid NVSE query metadata.");
        var missing = new uint[count];
        for (var i = 0; i < missing.Length; ++i) missing[i] = reader.ReadUInt32();
        var registrations = reader.ReadUInt32();
        var requests = reader.ReadUInt32();
        var unbound = reader.ReadUInt32();
        if (registrations > 0x6000 || registrations != 0 && loaded == 2 || unbound != 0 && (unsupported & 8) == 0)
            throw new InvalidDataException("Inconsistent NVSE command ownership.");
        var dataCalls = reader.ReadUInt32();
        var kind = reader.ReadUInt32();
        var id = reader.ReadUInt32();
        var consoleCalls = reader.ReadUInt32();
        var lines = reader.ReadUInt32();
        if (kind > 4 || (kind != 0) != ((unsupported & 256) != 0) || kind == 0 && id != 0 ||
            kind != 0 && dataCalls == 0 || lines > 64 || lines > consoleCalls ||
            (unsupported & 512) != 0 && consoleCalls == 0)
            throw new InvalidDataException("Inconsistent NVSE startup service receipt.");
        var output = new string[lines];
        for (var i = 0; i < output.Length; ++i) output[i] = ReadText(reader);
        input.ReadControls(reader);
        Finish(reader);
        return new(accepted == 1, format, name, version, loaded == 2 ? null : loaded == 1,
            subscribed == 1, delivered, unsupported, missing, registrations, requests, unbound,
            dataCalls, kind, id, consoleCalls, output);
    }

    private static long _generationSequence = RandomNumberGenerator.GetInt32(1, int.MaxValue);
    private readonly int _thread = Environment.CurrentManagedThreadId;
    private readonly object _faultGate = new();
    private readonly Process _process;
    private readonly TimeSpan _timeout;
    private readonly int _maximumDepth, _maximumCallbacks;
    private readonly Task _diagnosticDrain;
    private readonly StringBuilder _diagnostics = new();
    private readonly Dictionary<ulong, NativePluginFunction> _functions = [];
    private NativePluginDomainFault? _fault;
    private bool _diagnosticsTruncated, _disposed, _retired, _childExited;
    private FileStream? _moduleSource;
    private NativePluginModule? _module;
    private Func<NativePluginCallback, uint>? _callback;
    private CancellationTokenSource? _transaction;
    private CancellationTokenRegistration _watchdog;
    private int _exchangeDepth, _callDepth, _callbackCount;
    private ulong _nextRequest, _lastCallback, _callbackOwner, _currentCall;
    private string _operation = "startup";
    internal ulong Generation { get; }
    internal int ProcessId { get; }
    internal uint NativeThread { get; private set; }
    internal bool NaturallyRetired => _retired;
    internal bool ChildExited { get => Volatile.Read(ref _childExited); private set => Volatile.Write(ref _childExited, value); }
    internal NativePluginDomainFault? Fault { get { lock (_faultGate) return CurrentFault(); } }
    internal Func<NativePluginCallback, uint>? Callback
    {
        get => _callback;
        set
        {
            VerifyOwner();
            if (_callDepth != 0) throw new InvalidOperationException("An active callback/call owns its callback registration.");
            _callback = value;
        }
    }

    internal NativePluginExecutionDomain(string companion, TimeSpan? timeout = null, int maximumDepth = 8, int maximumCallbacks = 32)
    {
        if (!OperatingSystem.IsWindows()) throw new PlatformNotSupportedException("The native execution domain requires Windows.");
        ArgumentOutOfRangeException.ThrowIfLessThan(maximumDepth, 1);
        ArgumentOutOfRangeException.ThrowIfGreaterThan(maximumDepth, NativeMaximumDepth);
        ArgumentOutOfRangeException.ThrowIfLessThan(maximumCallbacks, 1);
        ArgumentOutOfRangeException.ThrowIfGreaterThan(maximumCallbacks, 64);
        _timeout = timeout ?? TimeSpan.FromSeconds(5);
        if (_timeout < TimeSpan.FromMilliseconds(50) || _timeout > TimeSpan.FromMinutes(1))
            throw new ArgumentOutOfRangeException(nameof(timeout));
        _maximumDepth = maximumDepth;
        _maximumCallbacks = maximumCallbacks;
        var executable = Path.GetFullPath(companion);
        if (!File.Exists(executable)) throw new FileNotFoundException("Native x86 companion is absent.", executable);
        VerifyPe(executable, dll: false);
        Generation = checked((ulong)Interlocked.Increment(ref _generationSequence));
        var start = new ProcessStartInfo(executable)
        {
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardInput = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            WorkingDirectory = Path.GetDirectoryName(executable)!,
        };
        start.ArgumentList.Add("--generation");
        start.ArgumentList.Add(Generation.ToString(CultureInfo.InvariantCulture));
        _process = Process.Start(start) ?? throw new InvalidOperationException("Native x86 companion did not start.");
        ProcessId = _process.Id;
        _diagnosticDrain = DrainDiagnostics();
        try
        {
            using var reader = Exchange(NativePluginDomainOperation.Hello, []);
            if (reader.ReadUInt32() != checked((uint)ProcessId)) throw new InvalidDataException("Native companion process identity drifted.");
            NativeThread = reader.ReadUInt32();
            if (NativeThread == 0 || reader.ReadUInt32() != 32 || reader.ReadUInt32() != MaximumPayload || reader.ReadUInt32() != NativeMaximumDepth)
                throw new InvalidDataException("Native companion pointer width or protocol capability drifted.");
            Finish(reader);
        }
        catch (Exception error)
        {
            MarkFault(error, null);
            StopOwnedChild();
            DrainAfterExit();
            if (ChildExited)
            {
                _process.Dispose();
                _disposed = true;
            }
            throw FaultException(error);
        }
    }

    internal NativePluginModule LoadAuthoredModule(string path, string expectedSha256)
    {
        VerifyOwner();
        if (_callDepth != 0 || _module is not null) throw new InvalidOperationException("Authored module admission requires an empty call/module owner.");
        var fullPath = Path.GetFullPath(path);
        var source = new FileStream(fullPath, FileMode.Open, FileAccess.Read, FileShare.Read);
        var admissionStarted = false;
        try
        {
            using (var pe = new PEReader(source, PEStreamOptions.LeaveOpen)) VerifyPe(pe, dll: true);
            source.Position = 0;
            if (!string.Equals(Convert.ToHexString(SHA256.HashData(source)), expectedSha256, StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("Authored native module identity drifted before admission.");
            admissionStarted = true;
            using var reader = Exchange(NativePluginDomainOperation.LoadAuthored, Payload(writer => WriteText(writer, fullPath)));
            var module = new NativePluginModule(Generation, reader.ReadUInt64(), reader.ReadUInt32(), reader.ReadUInt32(), ReadLifetime(reader), reader.ReadUInt32());
            Finish(reader);
            if (module.Handle == 0 || module.GuestBase == 0 || module.ExportCount == 0 || module.Entry.TlsAttach != 1 ||
                module.Entry.DllAttach != 1 || module.Entry.TlsOrder == 0 || module.Entry.TlsOrder >= module.Entry.DllOrder)
                throw new InvalidDataException("Native module lacks its actual loader-entry receipt.");
            VerifyOwner();
            _module = module;
            _moduleSource = source;
            return module;
        }
        catch (NativePluginDomainRefusal)
        {
            source.Dispose();
            throw;
        }
        catch (Exception error)
        {
            source.Dispose();
            if (!admissionStarted) throw;
            throw Fatal(error);
        }
    }

    internal NativePluginFunction Resolve(NativePluginModule module, string export, NativePluginAbi abi)
    {
        VerifyModule(module);
        if (_callDepth != 0) throw new InvalidOperationException("Export resolution cannot change a callback-owned call table.");
        if (abi is not (NativePluginAbi.Cdecl or NativePluginAbi.Stdcall or NativePluginAbi.Thiscall)) throw new ArgumentOutOfRangeException(nameof(abi));
        if (export.Length is 0 or > 255 || export.Any(character => character is < (char)0x21 or > (char)0x7e))
            throw new ArgumentException("Native export names require nonempty ASCII without spaces or NUL.", nameof(export));
        try
        {
            using var reader = Exchange(NativePluginDomainOperation.Resolve, Payload(writer =>
            {
                writer.Write(module.Handle);
                writer.Write((uint)abi);
                WriteText(writer, export);
            }));
            var function = new NativePluginFunction(Generation, module.Handle, reader.ReadUInt64(), abi, export, reader.ReadUInt32());
            Finish(reader);
            if (function.Handle == 0 || function.GuestAddress == 0 || !_functions.TryAdd(function.Handle, function))
                throw new InvalidDataException("Native function identity drifted.");
            VerifyOwner();
            return function;
        }
        catch (NativePluginDomainRefusal) { throw; }
        catch (Exception error) { throw Fatal(error); }
    }

    internal NativePluginCallReceipt Call(NativePluginFunction function, uint first, uint second)
    {
        VerifyOwner();
        if (_module is null || function.Generation != Generation || function.Module != _module.Handle ||
            !_functions.TryGetValue(function.Handle, out var owned) || !ReferenceEquals(owned, function))
            throw new InvalidOperationException("Native function belongs to a stale module/process generation.");
        if (_callDepth >= _maximumDepth) throw Fatal(new InvalidOperationException("Native reentrant call depth exceeded its owner budget."));
        ++_callDepth;
        try
        {
            using var reader = Exchange(NativePluginDomainOperation.Call, Payload(writer =>
            {
                writer.Write(function.Module);
                writer.Write(function.Handle);
                writer.Write(first);
                writer.Write(second);
            }));
            var receipt = new NativePluginCallReceipt(reader.ReadUInt32(), reader.ReadInt32(), reader.ReadUInt32(), reader.ReadUInt32(), reader.ReadUInt32(), reader.ReadUInt32());
            Finish(reader);
            if (receipt.StackDelta != 0 || receipt.PreservedRegisters != 7 || receipt.ExceptionCode != 0)
                throw new InvalidDataException("Native ABI receipt did not retain a clean call boundary.");
            VerifyOwner();
            return receipt;
        }
        catch (NativePluginDomainRefusal) { throw; }
        catch (Exception error) { throw Fatal(error); }
        finally { --_callDepth; }
    }

    internal NativePluginUnloadReceipt Unload(NativePluginModule module)
    {
        VerifyModule(module);
        if (_callDepth != 0) throw new InvalidOperationException("A native call/callback still owns the module.");
        try
        {
            using var reader = Exchange(NativePluginDomainOperation.Unload, Payload(writer => writer.Write(module.Handle)));
            var receipt = new NativePluginUnloadReceipt(ReadLifetime(reader), reader.ReadUInt32() != 0);
            Finish(reader);
            if (receipt.Lifetime.TlsDetach != 1 || receipt.Lifetime.DllDetach != 1 || receipt.MappingPresent)
                throw new InvalidDataException("Native module retirement retains its image or lacks TLS/DllMain detach.");
            VerifyOwner();
            _module = null;
            _functions.Clear();
            _moduleSource!.Dispose();
            _moduleSource = null;
            return receipt;
        }
        catch (NativePluginDomainRefusal) { throw; }
        catch (Exception error) { throw Fatal(error); }
    }

    public void Dispose()
    {
        VerifyThread();
        if (_disposed && ChildExited) return;
        if (_callDepth != 0) throw new InvalidOperationException("A native call/callback prevents retirement of its process generation.");
        Exception? failure = null;
        try
        {
            if (Fault is null)
            {
                if (_module is not null) Unload(_module);
                using var reader = Exchange(NativePluginDomainOperation.Retire, []);
                Finish(reader);
                _process.StandardInput.Close();
                if (!_process.WaitForExit(checked((int)_timeout.TotalMilliseconds))) throw new TimeoutException("Native retirement acknowledgement did not produce process exit.");
                DrainAfterExit();
                if (_process.ExitCode != 0 || _diagnosticsTruncated || _diagnostics.Length != 0)
                    throw new InvalidDataException("Native retirement exited with a failure or unowned diagnostic output.");
                _retired = true;
                ChildExited = true;
            }
        }
        catch (Exception error)
        {
            MarkFault(error, null);
            failure = error;
        }
        finally
        {
            if (!_retired) StopOwnedChild();
            DrainAfterExit();
            _moduleSource?.Dispose();
            _moduleSource = null;
            _module = null;
            _functions.Clear();
            if (ChildExited) _process.Dispose();
            else
            {
                MarkFault(new TimeoutException("The owned native child has not exited after bounded retirement."), null);
                failure ??= new TimeoutException("Owned child remains alive.");
            }
            _disposed = true;
        }
        if (failure is not null) throw FaultException(failure);
    }

    private BinaryReader Exchange(NativePluginDomainOperation operation, byte[] payload)
    {
        VerifyOwner();
        var root = _exchangeDepth++ == 0;
        var previousOperation = _operation;
        var previousCall = _currentCall;
        var request = ++_nextRequest;
        lock (_faultGate)
        {
            _operation = operation.ToString();
            _currentCall = request;
        }
        if (root)
        {
            _callbackCount = 0;
            _transaction = new CancellationTokenSource();
            _watchdog = _transaction.Token.Register(() =>
            {
                MarkFault(new TimeoutException("Native transaction exceeded its complete call/callback deadline."), null);
                StopOwnedChild();
            });
            _transaction.CancelAfter(_timeout);
        }
        try
        {
            WriteFrame(new(NativePluginDomainMessage.Request, (uint)operation, Generation, request, _callbackOwner, payload));
            for (; ; )
            {
                var frame = ReadFrame();
                if (frame.Generation != Generation) throw new InvalidDataException("Native reply belongs to a foreign process generation.");
                if (frame.Kind == NativePluginDomainMessage.Fault)
                {
                    if (frame.Id != request || frame.Parent != _callbackOwner || frame.Operation != (uint)operation)
                        throw new InvalidDataException("Native fault does not belong to its waiting call frame.");
                    using var fault = Reader(frame.Payload);
                    var code = fault.ReadUInt32();
                    var reason = ReadText(fault);
                    Finish(fault);
                    if (code == 0 || reason.Length == 0)
                        throw new InvalidDataException("Native fault lacks a failure code or reason.");
                    MarkFault(new InvalidDataException(reason), code);
                    throw FaultException();
                }
                if (frame.Kind == NativePluginDomainMessage.Callback)
                {
                    DispatchCallback(frame, request);
                    continue;
                }
                if (frame.Kind != NativePluginDomainMessage.Reply || frame.Id != request || frame.Parent != _callbackOwner || frame.Operation != (uint)operation)
                    throw new InvalidDataException("Native reply does not belong to its waiting call frame.");
                var reader = Reader(frame.Payload);
                try
                {
                    var status = reader.ReadUInt32();
                    var liveModules = reader.ReadUInt32();
                    var reason = ReadText(reader);
                    var expectedModules = operation switch
                    {
                        NativePluginDomainOperation.LoadAuthored => status == 0 ? 1U : 0U,
                        NativePluginDomainOperation.Unload => status == 0 ? 0U : 1U,
                        NativePluginDomainOperation.Resolve or NativePluginDomainOperation.Call => 1U,
                        _ => 0U,
                    };
                    if (liveModules != expectedModules) throw new InvalidDataException("Native module lifetime drifted across its request.");
                    if (status != 0)
                    {
                        Finish(reader);
                        throw new NativePluginDomainRefusal(status, liveModules, reason);
                    }
                    if (reason.Length != 0) throw new InvalidDataException("Native success reply carries an unowned diagnostic.");
                    return reader;
                }
                catch
                {
                    reader.Dispose();
                    throw;
                }
            }
        }
        catch (NativePluginDomainRefusal) { throw; }
        catch (Exception error) { throw Fatal(error); }
        finally
        {
            if (root)
            {
                _watchdog.Dispose();
                _transaction!.Dispose();
                _transaction = null;
            }
            lock (_faultGate)
            {
                _operation = previousOperation;
                _currentCall = previousCall;
            }
            --_exchangeDepth;
        }
    }

    private void DispatchCallback(Frame frame, ulong waitingCall)
    {
        if (frame.Parent != waitingCall || (frame.Id & CallbackBit) == 0 || frame.Id <= _lastCallback || _callDepth == 0)
            throw new InvalidDataException("Native callback does not belong to its current call/sequence.");
        if (++_callbackCount > _maximumCallbacks) throw new InvalidDataException("Native callback budget exceeded.");
        _lastCallback = frame.Id;
        using var reader = Reader(frame.Payload);
        var thread = reader.ReadUInt32();
        var first = reader.ReadUInt32();
        var second = reader.ReadUInt32();
        Finish(reader);
        if (thread != NativeThread) throw new InvalidDataException("Native callback came from an unowned thread.");
        var handler = _callback ?? throw new InvalidOperationException("A native callback has no C# runtime owner.");
        var previous = _callbackOwner;
        _callbackOwner = frame.Id;
        try
        {
            var value = handler(new(Generation, frame.Id, waitingCall, frame.Operation, first, second, thread));
            VerifyOwner();
            _transaction!.Token.ThrowIfCancellationRequested();
            WriteFrame(new(NativePluginDomainMessage.CallbackReply, frame.Operation, Generation, frame.Id, waitingCall,
                Payload(writer => writer.Write(value))));
        }
        finally { _callbackOwner = previous; }
    }

    private void VerifyModule(NativePluginModule module)
    {
        VerifyOwner();
        if (!ReferenceEquals(_module, module) || module.Generation != Generation)
            throw new InvalidOperationException("Native module belongs to a stale process generation.");
    }
    private void VerifyOwner()
    {
        VerifyThread();
        ObjectDisposedException.ThrowIf(_disposed, this);
        if (Fault is not null) throw FaultException();
        if (_retired) throw new ObjectDisposedException(nameof(NativePluginExecutionDomain));
    }
    private void VerifyThread()
    {
        if (Environment.CurrentManagedThreadId != _thread)
            throw new InvalidOperationException("Native-domain requests and callbacks must remain on the creating C# thread.");
    }
    private NativePluginDomainFaultException Fatal(Exception error)
    {
        MarkFault(error, null);
        StopOwnedChild();
        return FaultException(error);
    }
    private NativePluginDomainFaultException FaultException(Exception? inner = null) => new(Fault ??
        throw new InvalidOperationException("A native-domain fault has no retained owner."), this, inner);
    private void MarkFault(Exception error, uint? nativeCode)
    {
        lock (_faultGate)
        {
            if (_fault is null) _fault = new(Generation, ProcessId, _currentCall, _operation, error.Message, nativeCode, "", false);
            else if (error is not NativePluginDomainFaultException && error.Message != _fault.Reason)
                AppendDiagnostic($" Secondary {_operation} failure: {error.Message}");
        }
    }
    private NativePluginDomainFault? CurrentFault() => _fault is null ? null :
        _fault with { Diagnostics = _diagnostics.ToString(), DiagnosticsTruncated = _diagnosticsTruncated };
    private void StopOwnedChild()
    {
        // Process.Start retained this exact child's process handle. Never open a
        // caller-supplied PID or kill a process tree, debugger or unrelated game.
        try
        {
            if (!_process.HasExited) _process.Kill(entireProcessTree: false);
            if (_process.WaitForExit(1000)) ChildExited = true;
        }
        catch (InvalidOperationException) { }
        catch (Win32Exception error) { AppendDiagnostic($" Child retirement: {error.Message}"); }
    }
    private async Task DrainDiagnostics()
    {
        var buffer = new char[1024];
        try
        {
            for (; ; )
            {
                var count = await _process.StandardError.ReadAsync(buffer).ConfigureAwait(false);
                if (count == 0) return;
                lock (_faultGate)
                {
                    var retained = Math.Min(count, 16384 - _diagnostics.Length);
                    if (retained > 0) _diagnostics.Append(buffer, 0, retained);
                    if (retained != count) _diagnosticsTruncated = true;
                }
            }
        }
        catch (ObjectDisposedException) { }
        catch (IOException error) { AppendDiagnostic($" Diagnostic read failure: {error.Message}"); }
    }
    private void DrainAfterExit()
    {
        try
        {
            if (_process.WaitForExit(1000))
            {
                ChildExited = true;
                if (!_diagnosticDrain.Wait(TimeSpan.FromSeconds(1)))
                    lock (_faultGate)
                    {
                        AppendDiagnostic(" Diagnostic drain did not complete.");
                        _diagnosticsTruncated = true;
                    }
            }
        }
        catch (InvalidOperationException) { }
        catch (AggregateException error) { AppendDiagnostic($" Diagnostic drain failure: {error.Message}"); }
    }
    private void AppendDiagnostic(string text)
    {
        lock (_faultGate)
        {
            var retained = Math.Min(text.Length, Math.Max(0, 16384 - _diagnostics.Length));
            if (retained > 0) _diagnostics.Append(text, 0, retained);
            if (retained != text.Length) _diagnosticsTruncated = true;
        }
    }
    private static void VerifyPe(string path, bool dll)
    {
        using var source = File.OpenRead(path);
        using var pe = new PEReader(source);
        VerifyPe(pe, dll);
    }
    private static void VerifyPe(PEReader pe, bool dll)
    {
        var headers = pe.PEHeaders;
        if (headers.CoffHeader.Machine != Machine.I386 || headers.PEHeader?.Magic != PEMagic.PE32 ||
            headers.CorHeader is not null || headers.CoffHeader.Characteristics.HasFlag(Characteristics.Dll) != dll)
            throw new InvalidDataException("Native execution requires an unmanaged Windows PE32/I386 image of the declared kind.");
    }
}
