# Generate the mechanical COM calls locally from the public Windows SDK.
param([Parameter(Mandatory)][string]$OutputDirectory)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$header = $env:INCLUDE.Split(';') | Where-Object { $_ } | ForEach-Object {
    Join-Path $_ 'd3d9.h'
} | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
if (!$header) { throw 'Missing d3d9.h. Run from the x86 Visual Studio development environment.' }
$sdk = Get-Content -Raw -LiteralPath $header
$custom = 'AddRef', 'Release', 'QueryInterface', 'CreateDevice', 'GetDirect3D', 'Present', 'Reset'
foreach ($name in 'IDirect3D9', 'IDirect3DDevice9') {
    $expected = if ($name -eq 'IDirect3D9') { 17 } else { 119 }
    $block = [regex]::Match($sdk, "(?s)DECLARE_INTERFACE_\($name,\s*IUnknown\).*?(?:#ifdef D3D_DEBUG_INFO|};)")
    $functions = [regex]::Matches($block.Value, 'STDMETHOD(_?)\(([^)]+)\)\(THIS(?:_\s+([^)]*))?\)\s*PURE;')
    if ($functions.Count -ne $expected) { throw "Unexpected $name method count $($functions.Count)" }
    $rows = foreach ($method in $functions) {
        $signature = $method.Groups[2].Value.Trim()
        $result = 'HRESULT'
        $fn = $signature
        if ($method.Groups[1].Value) { $result, $fn = $signature -split '\s*,\s*', 2 }
        if ($fn -in $custom) { continue }
        # The SDK omits the argument name in a few declarations.
        $arguments = $method.Groups[3].Value.Trim().Replace('D3DPRIMITIVETYPE,','D3DPRIMITIVETYPE PrimitiveType,')
        if ($fn -eq 'MultiplyTransform') { $arguments = 'D3DTRANSFORMSTATETYPE State, CONST D3DMATRIX* pMatrix' }
        if ($fn -in 'SetLight', 'GetLight' -and $arguments.EndsWith('*')) { $arguments += ' pLight' }
        $fields = foreach ($item in ($arguments -split ',')) {
            if (!$item.Trim()) { continue }
            if ($item -notmatch '(\w+)\s*(?:\[[^\]]*\])?$') { throw "Unnamed parameter of $fn" }
            $Matches[1]
        }
        $setup = ''
        $size = ''
        if ($fn -in 'CreateTexture','CreateCubeTexture','CreateVolumeTexture') {
            $setup = 'texturePool(Pool,Usage); '
        }
        if ($fn -in 'CreateVertexBuffer','CreateIndexBuffer') {
            $setup = 'bufferPool(Pool,Usage,Length); '
            $size = ',Length'
        }
        if ($fn -in 'DrawPrimitive','DrawIndexedPrimitive','DrawPrimitiveUP','DrawIndexedPrimitiveUP') {
            $setup = '++draws; '
        }
        $call = "inner->$fn($($fields -join ', '))"
        $body = "return $call;"
        if ($result -eq 'HRESULT' -and $fn.StartsWith('Create')) {
            $body = 'const auto hr=' + $call + '; if(FAILED(hr))warn("' + $fn + '",hr' + $size + '); return hr;'
        }
        "$result STDMETHODCALLTYPE $fn($arguments) override { $setup$body }"
    }
    Set-Content -LiteralPath (Join-Path $OutputDirectory "$name.inc") -Value $rows -Encoding ascii
}
