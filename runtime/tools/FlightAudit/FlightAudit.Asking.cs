using System.Globalization;
using Godot;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Puts lines of script to the running game and writes down what they did, so that another engine given the same lines can be laid beside it.
/// OPENNV_ASK names a folder: whoever wants something puts NAME.ask there, one line for each thing, and finds NAME.answer.
/// Nothing asked here counts as playing a quest.
/// </summary>
public sealed partial class FlightAudit
{
    private async Task AnswerAsks(string folder)
    {
        Directory.CreateDirectory(folder);
        _game.PlayUnfelled();
        GD.Print("OPENNV_ASK_READY " + folder);
        while (true)
        {
            await Frames(2);
            _game.PlayAnswer();
            if (Directory.EnumerateFiles(folder, "*.ask").Order().FirstOrDefault() is not { } path) continue;
            string[] lines;
            try
            {
                lines = File.ReadAllLines(path);
                File.Delete(path);
            }
            catch (IOException) { continue; }
            var name = Path.GetFileNameWithoutExtension(path);
            var part = Path.Combine(folder, "part");
            using (var answer = new StreamWriter(part))
                foreach (var line in lines)
                {
                    var word = line.Split(' ', 2);
                    var rest = word.Length > 1 ? word[1] : "";
                    if (word[0] == "wait")
                    {
                        var until = Time.GetTicksMsec() + float.Parse(rest, CultureInfo.InvariantCulture) * 1000;
                        while (Time.GetTicksMsec() < until)
                        {
                            if (_game.PlayAnswer() is { } told) answer.WriteLine("SAID " + told.ReplaceLineEndings(" "));
                            await Frames(1);
                        }
                    }
                    else if (word[0] == "mark") answer.WriteLine("== " + rest);
                    else if (word[0] == "quests") _game.PlayQuestLedger(answer);
                    else if (word[0] == "refs") foreach (var form in File.ReadLines(rest)) answer.WriteLine(_game.PlayReferenceLine(Convert.ToUInt32(form, 16)));
                    // TOPIC INFO SPEAKER, a line of the file each: how its conditions stand; or one such with 0 or 1: what it does when it begins or ends.
                    else if (word[0] == "judge") foreach (var one in File.ReadLines(rest).Select(row => row.Split(' '))) answer.WriteLine(_game.PlayJudge(Convert.ToUInt32(one[0], 16), Convert.ToUInt32(one[1], 16), Convert.ToUInt32(one[2], 16)));
                    else if (word[0] == "values") foreach (var row in File.ReadLines(rest)) answer.WriteLine(_game.PlayWorth(row));
                    else if (word[0] == "line")
                    {
                        var one = rest.Split(' ');
                        if (_game.PlayConclude(Convert.ToUInt32(one[0], 16), Convert.ToUInt32(one[1], 16), Convert.ToUInt32(one[2], 16), one[3] == "0") is { } why) answer.WriteLine(why);
                    }
                    else if (word[0] == "ref") answer.WriteLine(_game.PlayReferenceLine(Convert.ToUInt32(rest, 16)));
                    else if (word[0] is "run" or "on")
                    {
                        var who = word[0] == "on" ? Convert.ToUInt32(rest.Split(' ')[0], 16) : 0x14;
                        var said = word[0] == "on" ? rest.Split(' ', 2)[1] : rest;
                        if (_game.PlaySay(_game.PlayKey(who), said) is not "ok" and var why) answer.WriteLine($"REFUSED {rest}: {why.ReplaceLineEndings(" ")}");
                    }
                    else if (word[0] == "quit")
                    {
                        GetTree().Quit();
                        return;
                    }
                    else answer.WriteLine("UNKNOWN " + line);
                }
            File.Move(part, Path.Combine(folder, name + ".answer"), true);
        }
    }
}
