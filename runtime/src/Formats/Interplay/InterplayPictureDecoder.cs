using System.Buffers.Binary;

namespace OpenNV.Runtime.Formats.Interplay;

/// <summary>
/// Draws the pictures of an Interplay MVE film, eight by eight pixels at a time, as numbers into the film's palette.
/// Written from the published format notes. They leave the order of the pattern bits open to doubt; in every retail
/// Fallout film the lowest bit is the first pixel of its row.
/// </summary>
internal sealed class InterplayPictureDecoder
{
    private const int Block = 8;
    private const int Half = Block / 2;
    private const int DataHeaderBytes = 14;
    private const int DataFlagsWord = 6;
    private const int SwapBeforeDrawing = 1;

    private readonly int _width, _height;
    // The film draws over the picture before last, and may copy from either.
    private byte[] _drawn, _previous;

    internal InterplayPictureDecoder(int width, int height)
    {
        if (width <= 0 || height <= 0 || width % Block != 0 || height % Block != 0)
            throw new InvalidDataException($"A film cannot be {width} by {height} pixels.");
        (_width, _height) = (width, height);
        _drawn = new byte[width * height];
        _previous = new byte[width * height];
    }

    /// <summary>The latest picture, one palette number for each pixel.</summary>
    internal ReadOnlySpan<byte> Picture => _drawn;

    /// <summary>Draws the next picture. The map holds half a byte for each block: how that block is written.</summary>
    internal void Draw(ReadOnlySpan<byte> map, InterplayOpcode blocks)
    {
        var blockCount = _width / Block * (_height / Block);
        if (map.Length < (blockCount + 1) / 2) throw new InvalidDataException("The film's block map does not cover its picture.");
        if ((blocks.Word(DataFlagsWord) & SwapBeforeDrawing) != 0) (_drawn, _previous) = (_previous, _drawn);
        var data = new BlockData(blocks.Payload.Span[DataHeaderBytes..]);
        for (var index = 0; index < blockCount; index++)
        {
            var encoding = index % 2 == 0 ? map[index / 2] & 15 : map[index / 2] >> 4;
            DrawBlock(encoding, index * Block % _width, index * Block / _width * Block, ref data);
        }
    }

    private void DrawBlock(int encoding, int x, int y, ref BlockData data)
    {
        switch (encoding)
        {
            case 0x0:
                Copy(_previous, x, y, 0, 0);
                break;
            case 0x1: break;
            case 0x2:
                CopyNearby(x, y, data.Byte(), direction: 1);
                break;
            case 0x3:
                CopyNearby(x, y, data.Byte(), direction: -1);
                break;
            case 0x4:
                {
                    var offset = data.Byte();
                    Copy(_previous, x, y, (offset & 15) - Block, (offset >> 4) - Block);
                    break;
                }
            case 0x5:
                {
                    var right = (sbyte)data.Byte();
                    var down = (sbyte)data.Byte();
                    Copy(_previous, x, y, right, down);
                    break;
                }
            case 0x7:
                DrawTwoColors(x, y, ref data);
                break;
            case 0x8:
                DrawTwoColorParts(x, y, ref data);
                break;
            case 0x9:
                DrawFourColors(x, y, ref data);
                break;
            case 0xa:
                DrawFourColorParts(x, y, ref data);
                break;
            case 0xb:
                DrawPixels(x, y, 1, ref data);
                break;
            case 0xc:
                DrawPixels(x, y, 2, ref data);
                break;
            case 0xd:
                DrawPixels(x, y, 4, ref data);
                break;
            case 0xe:
                Fill(x, y, Block, Block, data.Byte());
                break;
            case 0xf:
                DrawCheckerboard(x, y, data.Take(2));
                break;
            default: throw new NotSupportedException($"Interplay MVE block encoding 0x{encoding:x} is not known.");
        }
    }

    /// <summary>One byte names a place within a lopsided half circle around the block. What lies there in this same picture is copied.</summary>
    private void CopyNearby(int x, int y, int place, int direction)
    {
        const int beside = 56;
        var (right, down) = place < beside
            ? (Block + place % 7, place / 7)
            : (-14 + (place - beside) % 29, Block + (place - beside) / 29);
        Copy(_drawn, x, y, right * direction, down * direction);
    }

    private void Copy(byte[] from, int x, int y, int right, int down)
    {
        var (sourceX, sourceY) = (x + right, y + down);
        if (sourceX < 0 || sourceY < 0 || sourceX + Block > _width || sourceY + Block > _height)
            throw new InvalidDataException("The film copies from outside its picture.");
        for (var row = 0; row < Block; row++)
            from.AsSpan((sourceY + row) * _width + sourceX, Block).CopyTo(_drawn.AsSpan((y + row) * _width + x));
    }

    // Two colours for the whole block. Their order says whether a bit is one pixel or two by two.
    private void DrawTwoColors(int x, int y, ref BlockData data)
    {
        var colors = data.Take(2);
        if (colors[0] <= colors[1]) DrawPattern(x, y, Block, Block, 1, 1, colors, 1, data.Bits(8));
        else DrawPattern(x, y, Block, Block, 2, 2, colors, 1, data.Bits(2));
    }

    // Two colours for each quarter or half of the block.
    private void DrawTwoColorParts(int x, int y, ref BlockData data)
    {
        var first = data.Take(2);
        if (first[0] <= first[1])
        {
            DrawPattern(x, y, Half, Half, 1, 1, first, 1, data.Bits(2));
            DrawPattern(x, y + Half, Half, Half, 1, 1, data.Take(2), 1, data.Bits(2));
            DrawPattern(x + Half, y, Half, Half, 1, 1, data.Take(2), 1, data.Bits(2));
            DrawPattern(x + Half, y + Half, Half, Half, 1, 1, data.Take(2), 1, data.Bits(2));
            return;
        }
        var firstPattern = data.Bits(4);
        var second = data.Take(2);
        DrawHalves(x, y, sideBySide: second[0] <= second[1], first, firstPattern, second, data.Bits(4), bitsPerCell: 1);
    }

    // Four colours for the whole block. Their order says how large a cell is.
    private void DrawFourColors(int x, int y, ref BlockData data)
    {
        var colors = data.Take(4);
        switch (colors[0] <= colors[1], colors[2] <= colors[3])
        {
            case (true, true):
                DrawPattern(x, y, Block, Half, 1, 1, colors, 2, data.Bits(8));
                DrawPattern(x, y + Half, Block, Half, 1, 1, colors, 2, data.Bits(8));
                break;
            case (true, false):
                DrawPattern(x, y, Block, Block, 2, 2, colors, 2, data.Bits(4));
                break;
            case (false, true):
                DrawPattern(x, y, Block, Block, 2, 1, colors, 2, data.Bits(8));
                break;
            case (false, false):
                DrawPattern(x, y, Block, Block, 1, 2, colors, 2, data.Bits(8));
                break;
        }
    }

    // Four colours for each quarter or half of the block.
    private void DrawFourColorParts(int x, int y, ref BlockData data)
    {
        var first = data.Take(4);
        if (first[0] <= first[1])
        {
            DrawPattern(x, y, Half, Half, 1, 1, first, 2, data.Bits(4));
            DrawPattern(x, y + Half, Half, Half, 1, 1, data.Take(4), 2, data.Bits(4));
            DrawPattern(x + Half, y, Half, Half, 1, 1, data.Take(4), 2, data.Bits(4));
            DrawPattern(x + Half, y + Half, Half, Half, 1, 1, data.Take(4), 2, data.Bits(4));
            return;
        }
        var firstPattern = data.Bits(8);
        var second = data.Take(4);
        DrawHalves(x, y, sideBySide: second[0] <= second[1], first, firstPattern, second, data.Bits(8), bitsPerCell: 2);
    }

    private void DrawHalves(int x, int y, bool sideBySide, ReadOnlySpan<byte> first, ulong firstPattern,
        ReadOnlySpan<byte> second, ulong secondPattern, int bitsPerCell)
    {
        var (width, height) = sideBySide ? (Half, Block) : (Block, Half);
        DrawPattern(x, y, width, height, 1, 1, first, bitsPerCell, firstPattern);
        DrawPattern(x + Block - width, y + Block - height, width, height, 1, 1, second, bitsPerCell, secondPattern);
    }

    // Each cell takes its colour from the lowest bits left, from left to right and from top to bottom.
    private void DrawPattern(int x, int y, int width, int height, int cellWidth, int cellHeight,
        ReadOnlySpan<byte> colors, int bitsPerCell, ulong pattern)
    {
        var mask = (1UL << bitsPerCell) - 1;
        for (var row = 0; row < height; row += cellHeight)
            for (var column = 0; column < width; column += cellWidth)
            {
                Fill(x + column, y + row, cellWidth, cellHeight, colors[(int)(pattern & mask)]);
                pattern >>= bitsPerCell;
            }
    }

    private void DrawPixels(int x, int y, int cell, ref BlockData data)
    {
        for (var row = 0; row < Block; row += cell)
            for (var column = 0; column < Block; column += cell)
                Fill(x + column, y + row, cell, cell, data.Byte());
    }

    private void DrawCheckerboard(int x, int y, ReadOnlySpan<byte> colors)
    {
        for (var row = 0; row < Block; row++)
            for (var column = 0; column < Block; column++)
                _drawn[(y + row) * _width + x + column] = colors[(row + column) % 2];
    }

    private void Fill(int x, int y, int width, int height, byte color)
    {
        for (var row = 0; row < height; row++)
            _drawn.AsSpan((y + row) * _width + x, width).Fill(color);
    }

    /// <summary>The colours and patterns of the blocks, read front to back.</summary>
    private ref struct BlockData(ReadOnlySpan<byte> bytes)
    {
        private ReadOnlySpan<byte> _left = bytes;

        internal ReadOnlySpan<byte> Take(int count)
        {
            if (count > _left.Length) throw new InvalidDataException("The film's block data ends before its picture does.");
            var taken = _left[..count];
            _left = _left[count..];
            return taken;
        }

        internal byte Byte() => Take(1)[0];

        internal ulong Bits(int bytes)
        {
            Span<byte> whole = stackalloc byte[sizeof(ulong)];
            whole.Clear();
            Take(bytes).CopyTo(whole);
            return BinaryPrimitives.ReadUInt64LittleEndian(whole);
        }
    }
}
