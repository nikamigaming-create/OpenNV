using System.Globalization;
using System.Text;
using System.Text.RegularExpressions;
using System.Xml.Linq;
using System.Runtime.CompilerServices;
using System.Security.Cryptography;

namespace OpenNV.Runtime.Content;

// Engine entity names remain tokens; XML never resolves external entities.
internal static class FalloutMenuXml
{
    private static readonly ConditionalWeakTable<RuntimeLiveContentSource, Dictionary<string, (string Hash, XElement Root)>> Parsed = new();
    // System color is inherited through actual source tile ancestry. A view
    // extracting a subtree must retain its authored owner, not assume the menu
    // itself declares the trait or substitute another UI color channel.
    internal static XElement? InheritedSystemColor(XElement tile) => tile.AncestorsAndSelf()
        .Select(owner => owner.Element("systemcolor")).FirstOrDefault(value => value is not null);

    internal static XElement Read(string path)
    {
        var source = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Owned menu source is absent.");
        return Read(source, path);
    }

    internal static XElement Read(RuntimeLiveContentSource source, string path)
    {
        if (!source.TryRead(path, null, out var bytes, out _)) throw new FileNotFoundException("Owned menu XML is missing.", path);
        var cache = Parsed.GetValue(source, _ => new(StringComparer.OrdinalIgnoreCase));
        var normalized = path.Replace('\\', '/');
        var hash = Convert.ToHexString(SHA256.HashData(bytes));
        XElement document;
        lock (cache)
        {
            if (!cache.TryGetValue(normalized, out var parsed) || parsed.Hash != hash)
            {
                try { cache[normalized] = parsed = (hash, Parse(bytes)); }
                catch (System.Xml.XmlException error)
                {
                    throw new System.Xml.XmlException($"Owned menu {normalized}: {error.Message}", error,
                        error.LineNumber, error.LinePosition);
                }
            }
            // Every menu owns its mutable tiles; only the declaration is shared.
            document = new XElement(parsed.Root);
        }
        return path.Replace('\\', '/').Equals("menus/options/start_menu.xml", StringComparison.OrdinalIgnoreCase) ||
            path.Replace('\\', '/').Equals("menus/main/hud_main_menu.xml", StringComparison.OrdinalIgnoreCase) ||
            path.Replace('\\', '/').Equals("menus/main/inventory_menu.xml", StringComparison.OrdinalIgnoreCase)
            ? FalloutUiOrganizer.From(source).Apply(path, document)
            : document;
    }

    internal static string Filename(XElement property, Func<string, string, float> number,
        Func<string, string, string> text)
    {
        if (!property.HasElements) return property.Value.Trim();
        var operations = property.Elements().ToArray();
        var final = operations[^1];
        if (final.Name != "copy" || final.Attribute("src") is not { } source ||
            final.Attribute("trait") is not { } trait)
            throw new NotSupportedException("Owned texture expression must finish with a source string copy.");
        // The selector is an ordinary numeric tile expression. Arithmetic and
        // conditions retain the same evaluator used by all other tile traits.
        var prefix = new XElement("selector", operations[..^1].Select(value => new XElement(value)));
        var index = operations.Length == 1 ? 0 : Number(prefix, number);
        var key = trait.Value;
        if (key.EndsWith('_'))
        {
            if (!float.IsFinite(index) || index != MathF.Truncate(index))
                throw new InvalidDataException("Texture trait index is not a finite integer.");
            key += index.ToString(CultureInfo.InvariantCulture);
        }
        return text(source.Value, key);
    }

    internal static XElement Parse(ReadOnlySpan<byte> bytes)
    {
        var text = Regex.Replace(Encoding.UTF8.GetString(bytes), @"<!--.*?-->", "", RegexOptions.Singleline);
        // A small set of misspelt opening tags is present in the selected owned
        // JAM/MCM resources. Retail's tile loader accepts these source-local
        // corrections; a file that still leaves a tag open is rejected.
        text = text.Replace("<_KeyInut>", "<_KeyInput>", StringComparison.Ordinal);
        text = text.Replace("<or src=\"me()\" trait=\"_altTarget\"/> </_target>",
            "<or src=\"me()\" trait=\"_altTarget\"/> </onlyif> </_target>", StringComparison.Ordinal);
        text = text.Replace("<_JHMOffsetBase> 20 <_JHMOffsetBase>", "<_JHMOffsetBase> 20 </_JHMOffsetBase>", StringComparison.Ordinal);
        // The owned tile grammar admits an empty property whose opening tag
        // omits its final bracket. Keep it empty; never invent a trait value.
        text = Regex.Replace(text, @"<([A-Za-z_][A-Za-z0-9_.-]*)</\1\s*>", "<$1></$1>");
        // The retail tile grammar also terminates engine entities at
        // whitespace/end-of-property (the owned Stats title omits ';').
        text = Regex.Replace(text, @"&(-?[A-Za-z_][A-Za-z0-9_]*)(?:;|(?=\s|<|$))", match => "entity_" + match.Groups[1].Value);
        return XElement.Parse("<source>" + CloseInnermost(text) + "</source>");
    }

    // The game's own menus close a tile under another kind's name (a rect as a
    // hotrect) and even once too often, and nest rightly only when a closing
    // tag ends the innermost open one whatever it is called.
    private static string CloseInnermost(string text)
    {
        var open = new Stack<string>();
        return Regex.Replace(text, @"<(?<closes>/?)(?<name>[A-Za-z_][A-Za-z0-9_.-]*)[^<>]*>", tag =>
        {
            if (tag.Groups["closes"].Length != 0) return open.TryPop(out var innermost) ? $"</{innermost}>" : "";
            if (!tag.Value.EndsWith("/>", StringComparison.Ordinal)) open.Push(tag.Groups["name"].Value);
            return tag.Value;
        });
    }

    internal static float Number(XElement property, Func<string, string, float> reference)
        => Number(property, reference, 0);

    private static float Number(XElement property, Func<string, string, float> reference, float accumulator)
    {
        if (property.Attribute("src") is { } source)
        {
            var trait = (string?)property.Attribute("trait") ?? throw new InvalidDataException("Menu reference has no trait.");
            if (trait.EndsWith('_'))
            {
                if (!float.IsFinite(accumulator) || accumulator != MathF.Truncate(accumulator))
                    throw new InvalidDataException("Menu indexed trait requires an integral accumulator.");
                trait += accumulator.ToString(CultureInfo.InvariantCulture);
            }
            return reference(source.Value, trait);
        }
        if (!property.HasElements)
        {
            var token = property.Value.Trim();
            if (float.TryParse(token, NumberStyles.Float, CultureInfo.InvariantCulture, out var literal) && float.IsFinite(literal)) return literal;
            return token.ToLowerInvariant() switch
            {
                "entity_true" or "entity_highdef" => 1,
                "entity_false" or "entity_console" or "entity_xbox" or "entity_left" => 0,
                "entity_center" => 1,
                "entity_right" => 2,
                "entity_up" => 5,
                "entity_down" => 6,
                "entity_scale" or "entity_uselocalcolor" => -1,
                _ => throw new NotSupportedException($"Menu numeric token has no owner: {token}"),
            };
        }
        var value = 0.0f;
        foreach (var operation in property.Elements())
        {
            if (operation.Name == "and" && value == 0 || operation.Name == "or" && value != 0)
            {
                value = value == 0 ? 0 : 1;
                continue;
            }
            var operand = Number(operation, reference, value);
            value = operation.Name.LocalName switch
            {
                "copy" => operand,
                "add" => value + operand,
                "sub" => value - operand,
                "mul" or "mult" => value * operand,
                "min" => Math.Min(value, operand),
                "max" => Math.Max(value, operand),
                "div" when operand != 0 => value / operand,
                "floor" => MathF.Floor(value),
                "ceil" => MathF.Ceiling(value),
                "abs" => MathF.Abs(value),
                "eq" => value == operand ? 1 : 0,
                "neq" => value != operand ? 1 : 0,
                "gt" => value > operand ? 1 : 0,
                "gte" => value >= operand ? 1 : 0,
                "lt" => value < operand ? 1 : 0,
                "lte" => value <= operand ? 1 : 0,
                "and" => value != 0 && operand != 0 ? 1 : 0,
                "or" => value != 0 || operand != 0 ? 1 : 0,
                "not" => operand == 0 ? 1 : 0,
                "onlyif" => operand != 0 ? value : 0,
                "onlyifnot" => operand == 0 ? value : 0,
                _ => throw new NotSupportedException($"Menu operator has no owner: {operation.Name}"),
            };
        }
        if (!float.IsFinite(value)) throw new InvalidDataException("Owned menu expression produced a non-finite result.");
        return value;
    }

    internal static string String(XElement property, FalloutPluginStack records)
    {
        if (property.HasElements) throw new NotSupportedException("Menu string expression needs a tile-state owner.");
        var token = property.Value.Trim();
        if (!token.StartsWith("entity_-", StringComparison.Ordinal)) return token;
        return FalloutGameSettingStrings.Read(records, token[8..]);
    }

    // Relative tile names in owned resources can end at the attribute boundary;
    // a missing closing parenthesis does not introduce another name character.
    internal static IEnumerable<XElement> TileChildren(XElement tile) => tile.Elements().Where(element =>
        element.Name.LocalName is "rect" or "hotrect" or "image" or "text" or "nif" or "menu" or "window" or "radial");

    // Native children are linked in reverse creation order. Unnamed sibling
    // advances that list with wrap, hence the preceding authored tile.
    internal static XElement UnnamedSibling(XElement tile)
    {
        var siblings = TileChildren(tile.Parent ?? throw new InvalidDataException("Sibling has no parent tile.")).ToArray();
        var index = Array.IndexOf(siblings, tile);
        if (index < 0) throw new InvalidDataException("Relative source is not an actual child tile.");
        return siblings[(index + siblings.Length - 1) % siblings.Length];
    }

    internal static string NumericText(float value)
    {
        // Tile string reactions store the x87 nearest-integer result and use
        // signed decimal text. Preserve the ordinary round-to-nearest-even mode.
        var rounded = MathF.Round(value, MidpointRounding.ToEven);
        if (!float.IsFinite(rounded) || (double)rounded < int.MinValue || (double)rounded > int.MaxValue)
            throw new InvalidDataException("Numeric tile text exceeds signed integer storage.");
        return ((int)rounded).ToString(CultureInfo.InvariantCulture);
    }

    internal static string? RelativeName(string source, string kind)
    {
        var prefix = kind + "(";
        if (!source.StartsWith(prefix, StringComparison.OrdinalIgnoreCase)) return null;
        var name = source[prefix.Length..];
        if (name.EndsWith(')')) name = name[..^1];
        if (name.Length == 0 || name.Contains('(') || name.Contains(')'))
            throw new InvalidDataException("Owned relative tile name is empty or malformed.");
        return name;
    }

    internal static XElement Expand(XElement source)
    {
        var live = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Owned menu source is absent.");
        return Expand(source, path => Read(live, path));
    }

    internal static XElement Expand(RuntimeLiveContentSource live, XElement source) =>
        Expand(source, path => Read(live, path));

    private static XElement Expand(XElement source, Func<string, XElement> read)
    {
        var active = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        XElement Build(XElement tile)
        {
            var result = new XElement(tile.Name, tile.Attributes());
            void Merge(XElement value)
            {
                if (value.Attribute("name") is { } name)
                {
                    var existing = result.Elements().SingleOrDefault(child => child.Name == value.Name && (string?)child.Attribute("name") == name.Value);
                    if (existing is null) result.Add(new XElement(value));
                    else
                    {
                        var combined = new XElement(value.Name, value.Attributes(), existing.Elements().Select(child => new XElement(child)));
                        foreach (var property in value.Elements())
                        {
                            combined.Elements(property.Name).Where(child => (string?)child.Attribute("name") == (string?)property.Attribute("name")).Remove();
                            combined.Add(new XElement(property));
                        }
                        existing.ReplaceWith(Build(combined));
                    }
                }
                else
                {
                    result.Elements(value.Name).Remove();
                    result.Add(new XElement(value));
                }
            }
            foreach (var include in tile.Elements("include"))
            {
                var path = "menus/prefabs/" + include.Attribute("src")!.Value;
                if (!active.Add(path)) throw new InvalidDataException("Owned menu prefab cycle.");
                foreach (var value in Build(read(path)).Elements()) Merge(value);
                active.Remove(path);
            }
            foreach (var value in tile.Elements().Where(value => value.Name != "include"))
                Merge(value.Attribute("name") is null ? value : Build(value));
            return result;
        }
        return Build(source);
    }
}
