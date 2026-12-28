using System;
using System.Text;
using System.Text.RegularExpressions;

namespace AliceGearZhCN.Setup
{
    /// <summary>只读 Doorstop 的生效节。按字节定位 ASCII 键值，保留原换行、注释、编码及其他节。</summary>
    internal sealed class DoorstopConfig
    {
        static readonly Encoding Bytes = Encoding.GetEncoding(28591);
        static readonly Regex Section = new Regex(@"^[ \t]*\[([^\]]+)\]");
        static readonly Regex Entry = new Regex(@"^[ \t]*(enabled|target_?assembly)[ \t]*=[ \t]*([^;#\r\n]*?)[ \t]*(?:[;#].*)?$", RegexOptions.IgnoreCase);
        readonly string text;
        readonly int position;
        readonly int length;
        readonly int insert;
        internal bool Disabled { get; }
        internal bool Legacy { get; }
        internal bool MissingTarget { get; }
        internal bool Conflict { get; }

        internal DoorstopConfig(byte[] content)
        {
            text = Bytes.GetString(content);
            if (text.IndexOf('\0') >= 0) { Conflict = true; return; }
            bool selected = false, found = false, enabled = false, target = false;
            var start = text.StartsWith("\u00ef\u00bb\u00bf", StringComparison.Ordinal) ? 3 : 0;
            while (start < text.Length)
            {
                int end = text.IndexOf('\n', start);
                if (end < 0) end = text.Length;
                string line = text.Substring(start, end - start).TrimEnd('\r');
                var section = Section.Match(line);
                var entry = Entry.Match(line);
                if (section.Success)
                {
                    string name = section.Groups[1].Value.Trim();
                    bool legacy = name.Equals("UnityDoorstop", StringComparison.OrdinalIgnoreCase);
                    selected = legacy || name.Equals("General", StringComparison.OrdinalIgnoreCase);
                    if (selected)
                    {
                        if (found) { Conflict = true; return; }
                        found = true;
                        Legacy = legacy;
                        insert = Math.Min(text.Length, end + 1);
                    }
                }
                else if (selected && entry.Success)
                {
                    var value = entry.Groups[2];
                    if (entry.Groups[1].Value.Equals("enabled", StringComparison.OrdinalIgnoreCase))
                    {
                        if (enabled || !bool.TryParse(value.Value, out var on)) { Conflict = true; return; }
                        enabled = true;
                        Disabled = !on;
                        position = start + value.Index;
                        length = value.Length;
                    }
                    else
                    {
                        string path = value.Value.Trim('"').Replace('/', '\\');
                        if (path.StartsWith(@".\")) path = path.Substring(2);
                        if (target || !path.Equals(@"BepInEx\core\BepInEx.Preloader.dll", StringComparison.OrdinalIgnoreCase)
                            || Legacy != (entry.Groups[1].Value.IndexOf('_') < 0))
                        { Conflict = true; return; }
                        target = true;
                    }
                }
                start = end + 1;
            }
            Conflict = !found || !target && (!enabled || Legacy);
            MissingTarget = !target;
        }

        internal byte[] Enable()
        {
            if (Conflict) throw new SetupError("无法确认 Doorstop 启动配置，已保留原文件");
            string result = Disabled ? text.Remove(position, length).Insert(position, "true") : text;
            if (MissingTarget)
                result = result.Insert(insert, @"target_assembly=BepInEx\core\BepInEx.Preloader.dll" +
                    (text.Contains("\r\n") ? "\r\n" : "\n"));
            return Bytes.GetBytes(result);
        }
    }
}
