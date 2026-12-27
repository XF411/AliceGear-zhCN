using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;

namespace AliceGearZhCN
{
    /// <summary>把 Markdown 写的发布说明变成普通文字。只去掉认得的标记，其余原样留着，宁可难看也不丢字。</summary>
    internal static class UpdateNotes
    {
        const string Wanted = "更新内容", Nothing = "这一版没有写修改内容";

        static readonly Regex
            Heading = new Regex(@"^ {0,3}(#{1,6})(?: +(.*?))?(?: +#+)?$"),
            Fence = new Regex(@"^\s*(`{3,}(?=[^`]*$)|~{3,})(.*)$"),
            Bullet = new Regex(@"^( *)[-*+] +(.*)$"),
            Rule = new Regex(@"^ *([-*_])(?: *\1){2,}$"),
            Hash = new Regex("(?<![0-9A-Fa-f])[0-9A-Fa-f]{64}(?![0-9A-Fa-f])"),
            // 校验值拿掉以后剩下的表头、文件名之类
            Leftover = new Regex(@"^(?>[\W_]+|SHA-?256|校验[值和码]?|哈希值?|摘要|文件名?|大小|[a-z0-9.-]+\.(?:zip|exe|dll)|exe|zip|dll)*$", RegexOptions.IgnoreCase),
            // 反斜杠转义和代码要先拿出来，里面的星号、方括号不是标记
            Literal = new Regex(@"\\([!-/:-@\[-`{-~])|(?<!`)(`+)(?!`) ?(.+?) ?(?<!`)\2(?!`)"),
            Link = new Regex(@"!?\[((?:[^\[\]]|\[[^\[\]]*\])+)\]\((?:[^()\s]|\([^()\s]*\))*(?: +""[^""]*"")? *\)"),
            Bold = new Regex(@"\*\*(?=\S)(.+?)(?<=\S)\*\*(?!\*)|(?<!\w)__(?=\S)(.+?)(?<=\S)__(?!\w)"),
            Kept = new Regex("\u0001([0-9]+)\u0002");

        sealed class Line
        {
            public string Text;
            /// <summary>几级标题，0 不是标题。</summary>
            public int Level;
            public bool Code, Hashed;
        }

        /// <summary>有“更新内容”一节就只要那一节，没有就要整篇，去掉对玩家没用的校验值。</summary>
        public static string Plain(string body)
        {
            var lines = Read(body);
            int at = lines.FindIndex(l => l.Level > 0 && Regex.Replace(Inline(l.Text), @"^\W+|\W+$", "") == Wanted);
            lines = at < 0 ? WithoutHashes(lines) : lines.GetRange(at + 1, End(lines, at) - at - 1);
            var shown = new List<string>();
            bool gap = false, title = false; // 标题上面空一行，下面紧挨着内容；其余连着的空行只留一行
            foreach (var line in lines)
            {
                var s = Show(line);
                if (s.Length == 0) { gap = !title; continue; }
                if (shown.Count > 0 && (gap || line.Level > 0)) shown.Add("");
                shown.Add(s);
                gap = false;
                title = line.Level > 0;
            }
            return shown.Count == 0 ? Nothing : string.Join("\n", shown.ToArray());
        }

        static List<Line> Read(string body)
        {
            var lines = new List<Line>();
            string open = null; // 开着的代码块用的是哪种围栏
            // 控制字符显示不出来，还会和下面用来占位的混在一起
            body = Regex.Replace((body ?? "").Replace("\r\n", "\n").Replace('\r', '\n').Replace("\t", "    "), @"[\x00-\x09\x0B-\x1F\x7F]", "");
            foreach (var line in body.Split('\n').Select(s => s.TrimEnd()))
            {
                var f = Fence.Match(line);
                if (open == null && f.Success) open = f.Groups[1].Value;
                else if (open != null && f.Success && f.Groups[2].Length == 0 && f.Groups[1].Value.StartsWith(open, StringComparison.Ordinal)) open = null;
                else if (open != null) lines.Add(new Line { Text = line, Code = true });
                else
                {
                    var h = Heading.Match(line);
                    lines.Add(h.Success ? new Line { Text = h.Groups[2].Value, Level = h.Groups[1].Length } : new Line { Text = line });
                }
            }
            return lines;
        }

        /// <summary>这一节到哪一行为止：同级或更高级的下一个标题。</summary>
        static int End(List<Line> lines, int heading)
        {
            int end = lines.FindIndex(heading + 1, l => l.Level > 0 && l.Level <= lines[heading].Level);
            return end < 0 ? lines.Count : end;
        }

        /// <summary>去掉带校验值的行，和拿掉它们以后什么都不剩的小节。</summary>
        static List<Line> WithoutHashes(List<Line> lines)
        {
            foreach (var l in lines) l.Hashed = Hash.IsMatch(l.Text);
            for (int i = 0; i < lines.Count; i++)
            {
                if (lines[i].Level == 0 || lines[i].Hashed) continue;
                var section = lines.GetRange(i, End(lines, i) - i);
                if (OnlyHashes(section.Skip(1).ToList())) section.ForEach(l => l.Hashed = true);
            }
            return OnlyHashes(lines) ? new List<Line>() : lines.Where(l => !l.Hashed).ToList();
        }

        static bool OnlyHashes(List<Line> lines) => lines.Any(l => l.Hashed) && lines.All(l => l.Hashed || Leftover.IsMatch(l.Text));

        static string Show(Line line)
        {
            if (line.Code || Rule.IsMatch(line.Text)) return line.Text;
            var b = line.Level > 0 ? Match.Empty : Bullet.Match(line.Text);
            return b.Success ? new string('　', b.Groups[1].Length / 2) + "・" + Inline(b.Groups[2].Value) : Inline(line.Text);
        }

        static string Inline(string s)
        {
            var kept = new List<string>();
            s = Literal.Replace(s, m =>
            {
                kept.Add(m.Groups[1].Success ? m.Groups[1].Value : m.Groups[3].Value);
                return "\u0001" + (kept.Count - 1) + "\u0002";
            });
            // 两遍：图片外面还可以再套一层链接
            s = Link.Replace(Link.Replace(s, "$1"), "$1");
            s = Bold.Replace(s, "$1$2");
            return Kept.Replace(s, m => kept[int.Parse(m.Groups[1].Value)]);
        }

        // ---- 排进 Text 之前

        const string Wide = @"[\u2E80-\u9FFF\uF900-\uFAFF\uFF00-\uFFEF]";
        static readonly Regex Loose = new Regex($"(?<={Wide}) | (?={Wide})");

        /// <summary>引擎只在空格处换行，中文里夹的空格会让后面一整句挪到下一行。换成不换行的空格，就照字数排满。</summary>
        public static string Pack(string text) => Loose.Replace(text, "\u00A0");

        const string NoHead = "，。、；：？！…—～・）》〉」』】〕”’％,.;:?!)]}%";

        /// <summary>
        /// 引擎排满就断行，不管断在哪。有一行从 start 开始，如果开头是标点，或者把一个英文单词、数字切成了两半，
        /// 就返回该提前在哪里换行。不用管，或者退到 from（上一处改过的地方）还没有合适的，返回 -1。
        /// </summary>
        public static int BreakBefore(string s, int start, int from)
        {
            bool Head(int i) => NoHead.IndexOf(s[i]) < 0 && !(IsWord(s[i]) && IsWord(s[i - 1])) && !char.IsLowSurrogate(s[i]);
            if (start >= s.Length || s[start - 1] == '\n' || Head(start)) return -1;
            int at = start - 1;
            while (at > from && !Head(at)) at--;
            return at > from && s[at - 1] != '\n' ? at : -1;
        }

        static bool IsWord(char c) => c > ' ' && c < '\x7F';

        /// <summary>
        /// 一个 Text 的网格最多 65,000 个顶点，一个字占 4 个，太长要拆成几个。
        /// 尽量在换行处断开，那个换行由两个 Text 上下排列顶替；一行就超长的从中间断开。不丢字。
        /// </summary>
        public static List<string> Split(string text, int max = 2000)
        {
            var parts = new List<string>();
            int from = 0;
            while (text.Length - from > max)
            {
                int cut = text.LastIndexOf('\n', from + max, max), next = cut + 1;
                if (cut < 0) next = cut = from + max - (char.IsLowSurrogate(text[from + max]) ? 1 : 0);
                parts.Add(text.Substring(from, cut - from));
                from = next;
            }
            parts.Add(text.Substring(from));
            return parts;
        }
    }
}
