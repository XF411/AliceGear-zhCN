using System.Collections.Generic;
using System.IO;
using System.Text;

namespace AliceGearZhCN
{
    /// <summary>诊断记录：每条原文只写一次。默认不写原文，因为里面可能有玩家的名字和留言。</summary>
    internal sealed class DiagLog
    {
        const int Limit = 20000; // 倒计时之类每秒变一次的文字会一直产生新条目
        readonly HashSet<ulong> seen = new HashSet<ulong>();
        readonly StreamWriter file;
        readonly bool withText;

        public DiagLog(string path, bool withText)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            file = new StreamWriter(path, false, new UTF8Encoding(false)) { AutoFlush = true, NewLine = "\n" };
            file.WriteLine(withText ? "ctx\th\ttext" : "ctx\th");
            this.withText = withText;
        }

        public void Add(string ctx, ulong hash, string text)
        {
            lock (seen)
            {
                if (seen.Count >= Limit || !seen.Add(hash)) return;
                file.WriteLine(Escape(ctx) + "\t" + hash.ToString("x16") + (withText ? "\t" + Escape(text) : ""));
            }
        }

        public bool Seen(ulong hash) { lock (seen) return seen.Contains(hash); }

        static string Escape(string s) => s.Replace("\\", "\\\\").Replace("\n", "\\n").Replace("\r", "\\r").Replace("\t", "\\t");
    }
}
