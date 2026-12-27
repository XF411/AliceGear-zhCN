using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace AliceGearZhCN
{
    /// <summary>
    /// 够用的小型 JSON，只读。对象是 Dictionary&lt;string, object&gt;，数组是 List&lt;object&gt;，数字是 double，其余是 string、bool、null。
    /// 不用引擎的 JsonUtility：插件是游戏运行以后才载入的，它不认这样的程序集里自己定义的类型，数组读出来是 null，还不报错。
    /// </summary>
    internal static class Json
    {
        const int MaxDepth = 32;

        /// <summary>格式不对时抛 FormatException。</summary>
        public static object Parse(string text)
        {
            int i = 0;
            var value = Read(text, ref i, 0);
            Skip(text, ref i);
            return i == text.Length ? value : throw Bad(i);
        }

        static FormatException Bad(int i) => new FormatException($"返回的内容看不懂，第 {i + 1} 个字符不对");

        static void Skip(string s, ref int i)
        {
            while (i < s.Length && (s[i] == ' ' || s[i] == '\n' || s[i] == '\r' || s[i] == '\t')) i++;
        }

        static bool Take(string s, ref int i, char c)
        {
            Skip(s, ref i);
            if (i >= s.Length || s[i] != c) return false;
            i++;
            return true;
        }

        static object Read(string s, ref int i, int depth)
        {
            Skip(s, ref i);
            if (i >= s.Length || depth > MaxDepth) throw Bad(i);
            switch (s[i])
            {
                case '{':
                    i++;
                    var map = new Dictionary<string, object>();
                    if (Take(s, ref i, '}')) return map;
                    do
                    {
                        Skip(s, ref i);
                        var key = Text(s, ref i);
                        if (!Take(s, ref i, ':')) throw Bad(i);
                        map[key] = Read(s, ref i, depth + 1);
                    } while (Take(s, ref i, ','));
                    return Take(s, ref i, '}') ? map : throw Bad(i);
                case '[':
                    i++;
                    var list = new List<object>();
                    if (Take(s, ref i, ']')) return list;
                    do list.Add(Read(s, ref i, depth + 1)); while (Take(s, ref i, ','));
                    return Take(s, ref i, ']') ? list : throw Bad(i);
                case '"': return Text(s, ref i);
                case 't': return Word(s, ref i, "true", true);
                case 'f': return Word(s, ref i, "false", false);
                case 'n': return Word(s, ref i, "null", null);
                default:
                    int from = i;
                    while (i < s.Length && "+-.0123456789eE".IndexOf(s[i]) >= 0) i++;
                    return double.TryParse(s.Substring(from, i - from), NumberStyles.Float, CultureInfo.InvariantCulture, out var number) ? number : throw Bad(from);
            }
        }

        static object Word(string s, ref int i, string word, object value)
        {
            if (string.CompareOrdinal(s, i, word, 0, word.Length) != 0) throw Bad(i);
            i += word.Length;
            return value;
        }

        static string Text(string s, ref int i)
        {
            if (i >= s.Length || s[i] != '"') throw Bad(i);
            i++;
            var text = new StringBuilder();
            while (i < s.Length)
            {
                char c = s[i++];
                if (c == '"') return text.ToString();
                if (c != '\\') { text.Append(c); continue; }
                if (i >= s.Length) break;
                c = s[i++];
                if (c == 'u')
                {
                    if (i + 4 > s.Length || !ushort.TryParse(s.Substring(i, 4), NumberStyles.AllowHexSpecifier, CultureInfo.InvariantCulture, out var code)) throw Bad(i);
                    text.Append((char)code);
                    i += 4;
                    continue;
                }
                int k = "nrtbf\"\\/".IndexOf(c);
                if (k < 0) throw Bad(i - 1);
                text.Append("\n\r\t\b\f\"\\/"[k]);
            }
            throw Bad(i);
        }
    }
}
