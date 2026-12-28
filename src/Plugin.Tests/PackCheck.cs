using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Text;
using HarmonyLib;
using static AliceGearZhCN.Tests.Program;

namespace AliceGearZhCN.Tests
{
    /// <summary>核对 Python 打出来的包：读进来再按格式写回去，要和解压后的原始内容逐字节相同，说明每个字段两边理解一致。</summary>
    internal static class PackCheck
    {
        public static void Images(string path)
        {
            var images = ImageRule.Load(path);
            int count = 0;
            foreach (var rule in images.Values)
            {
                var name = rule.Name.Split('@')[0];
                var format = rule.Format == "Mask8" ? "Alpha8" : rule.Format;
                Check(rule.Name + " 规格匹配", ImageRule.Select(images, name, rule.Width, rule.Height,
                    rule.Mips, format, out var picked) && picked == rule);
                Check(rule.Name + " 未知规格保留", !ImageRule.Select(images, name, rule.Width + 1, rule.Height,
                    rule.Mips, format, out _));
                Check(rule.Name + " 未知格式保留", !ImageRule.Select(images, name, rule.Width, rule.Height,
                    rule.Mips, "unknown", out _));
                foreach (var layer in rule.Layers)
                {
                    var data = layer.Inflate();
                    Check(rule.Name + " 字层解压", data.Length == 4 * layer.Width * layer.Height && (layer.Mode == 26 ? data.All(v => v == 0 || v == 255) : data.Any(v => v != 0)));
                    count++;
                }
            }
            System.Console.WriteLine($"已核对 {images.Count} 组图片，{count} 层");
        }

        /// <param name="expect">对照表，每行：ctx（可空）、日文、应得的译文（空表示保持日文），转义规则同译文文件。</param>
        public static void Text(string path, string expect)
        {
            var time = System.Diagnostics.Stopwatch.StartNew();
            var p = TextPack.Load(path);
            time.Stop();
            var hashes = Field<ulong[]>(p, "hashes");
            Same("zh.pack 写回后一致", true, Raw(path).SequenceEqual(Bytes("AGZH", w =>
            {
                w.Write(p.Count);
                foreach (var h in hashes) w.Write(h);
                foreach (var o in Field<uint[]>(p, "offsets")) w.Write(o);
                w.Write(Field<byte[]>(p, "text"));
                w.Write(p.Overrides.Count);
                foreach (var o in p.Overrides) { Short(w, o.Key); var b = Encoding.UTF8.GetBytes(o.Value); w.Write(b.Length); w.Write(b); }
                w.Write(p.Deny.Count);
                foreach (var d in p.Deny) Short(w, d);
                w.Write(p.Prefab.Count);
                foreach (var h in p.Prefab.OrderBy(h => h)) w.Write(h);
            })));
            Check("哈希升序不重复", Enumerable.Range(1, System.Math.Max(0, hashes.Length - 1)).All(i => hashes[i - 1] < hashes[i]));

            Translator.Pack = p;
            int lines = 0;
            foreach (var line in File.ReadLines(expect))
            {
                var c = line.Split('\t').Select(Unescape).ToArray();
                lines++;
                Same($"第 {lines} 行 {c[0]}", c[2] == "" ? null : c[2], Translator.Find(c[1], c[0] == "" ? null : c[0]));
            }
            System.Console.WriteLine($"zh.pack：{p.Count} 条，对照 {lines} 条，载入 {time.ElapsedMilliseconds} ms");
        }

        public static void Font(string path)
        {
            var p = FontPack.Load(path);
            Same("zhfont.pack 写回后一致", true, Raw(path).SequenceEqual(Bytes("AGZF", w =>
            {
                w.Write(p.Size); w.Write(p.Faces.Count);
                foreach (var f in p.Faces)
                {
                    Short(w, f.Key); w.Write(f.Value.Glyphs.Length);
                    foreach (var g in f.Value.Glyphs)
                    {
                        w.Write(g.Code);
                        foreach (var v in new[] { g.Advance, g.MinX, g.MaxX, g.MinY, g.MaxY }) w.Write((short)v);
                        foreach (var v in new[] { g.X, g.Y, g.W, g.H }) w.Write((ushort)v);
                    }
                    w.Write(f.Value.Pixels);
                }
            })));
            foreach (var name in new[] { "common_font_0", "common_font_1" })
                Check("字形包里有 " + name, p.Faces.TryGetValue(name, out var f) && f.Glyphs.Length > 0);
            foreach (var f in p.Faces)
                Check(f.Key + " 没占原图集的位置", f.Value.Glyphs.All(g => (g.X >= p.Size / 2 || g.Y >= p.Size / 2) && g.X + g.W <= p.Size && g.Y + g.H <= p.Size));
            System.Console.WriteLine("zhfont.pack：" + string.Join("，", p.Faces.Select(f => $"{f.Key} {f.Value.Glyphs.Length} 字").ToArray()));
        }

        static T Field<T>(object o, string name) => (T)AccessTools.Field(o.GetType(), name).GetValue(o);

        static byte[] Raw(string path)
        {
            using (var z = new GZipStream(File.OpenRead(path), CompressionMode.Decompress))
            using (var m = new MemoryStream()) { z.CopyTo(m); return m.ToArray(); }
        }

        static byte[] Bytes(string magic, System.Action<BinaryWriter> body)
        {
            using (var m = new MemoryStream())
            using (var w = new BinaryWriter(m)) { w.Write(Encoding.ASCII.GetBytes(magic)); w.Write(1); body(w); w.Flush(); return m.ToArray(); }
        }

        static void Short(BinaryWriter w, string s) { var b = Encoding.UTF8.GetBytes(s); w.Write((ushort)b.Length); w.Write(b); }

        static string Unescape(string s)
        {
            var o = new StringBuilder();
            for (int i = 0; i < s.Length; i++)
                o.Append(s[i] != '\\' ? s[i] : s[++i] == 'n' ? '\n' : s[i] == 't' ? '\t' : s[i] == 'r' ? '\r' : s[i]);
            return o.ToString();
        }
    }
}
