using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Text;

namespace AliceGearZhCN
{
    /// <summary>zh.pack：升序哈希 + UTF-8 译文，用到才解码。格式见 docs/design.md。</summary>
    internal sealed class TextPack
    {
        ulong[] hashes = new ulong[0];
        uint[] offsets = new uint[1];
        byte[] text = new byte[0];
        string[] decoded = new string[0]; // 解码过的留着，同一条反复取时不再分配内存
        readonly bool[] ctxKinds = new bool[128];
        readonly HashSet<ulong> ctxIds = new HashSet<ulong>();

        public readonly Dictionary<string, string> Overrides = new Dictionary<string, string>();
        public readonly HashSet<string> Deny = new HashSet<string>();
        /// <summary>预制体里写死的那些文字的哈希。Text.OnEnable 只认这些，免得把玩家名字、留言当成界面文字翻掉。</summary>
        public readonly HashSet<ulong> Prefab = new HashSet<ulong>();
        public int Count => hashes.Length;

        /// <summary>特例表或黑名单里有没有这一类 ctx（按首字母）。没有就不必拼 ctx。</summary>
        public bool HasCtx(char kind) => ctxKinds[kind];

        /// <summary>m、s 两类取得最频繁，先比末尾的编号（行键 CRC、剧情序号），对不上的就不用拼 ctx。</summary>
        public bool HasCtx(char kind, uint id) => ctxIds.Contains((ulong)kind << 32 | id);

        public static TextPack Load(string path)
        {
            using (var r = Pack.Open(path, "AGZH"))
            {
                var p = new TextPack();
                int n = r.ReadInt32();
                p.hashes = Pack.Array<ulong>(r, n, 8);
                p.offsets = Pack.Array<uint>(r, n + 1, 4);
                p.text = Pack.Bytes(r, (int)p.offsets[n]);
                p.decoded = new string[n];
                for (int i = r.ReadInt32(); i > 0; i--)
                {
                    var ctx = p.Ctx(r);
                    p.Overrides[ctx] = Encoding.UTF8.GetString(Pack.Bytes(r, r.ReadInt32()));
                }
                for (int i = r.ReadInt32(); i > 0; i--) p.Deny.Add(p.Ctx(r));
                p.Prefab.UnionWith(Pack.Array<ulong>(r, r.ReadInt32(), 8));
                return p;
            }
        }

        string Ctx(BinaryReader r)
        {
            var s = Pack.String(r);
            if (s.Length == 0 || s[0] >= ctxKinds.Length) return s;
            ctxKinds[s[0]] = true;
            var tail = s.Substring(s.LastIndexOf(':') + 1);
            var style = s[0] == 'm' ? NumberStyles.AllowHexSpecifier : NumberStyles.None;
            if (uint.TryParse(tail, style, CultureInfo.InvariantCulture, out uint id)) ctxIds.Add((ulong)s[0] << 32 | id);
            return s;
        }

        public string Find(ulong hash)
        {
            int i = System.Array.BinarySearch(hashes, hash);
            if (i < 0 || offsets[i + 1] == offsets[i]) return null; // 空译文当作没翻
            return decoded[i] ?? (decoded[i] = Encoding.UTF8.GetString(text, (int)offsets[i], (int)(offsets[i + 1] - offsets[i])));
        }
    }

    /// <summary>两种包共用的读取。</summary>
    internal static class Pack
    {
        public static BinaryReader Open(string path, string magic)
        {
            var r = new BinaryReader(new BufferedStream(new GZipStream(File.OpenRead(path), CompressionMode.Decompress), 1 << 16));
            if (Encoding.ASCII.GetString(r.ReadBytes(4)) == magic && r.ReadUInt32() == 1) return r;
            r.Dispose();
            throw new InvalidDataException(Path.GetFileName(path) + " 的格式或版本不对，请换成与插件配套的包");
        }

        public static byte[] Bytes(BinaryReader r, int count)
        {
            var b = r.ReadBytes(count);
            if (b.Length != count) throw new EndOfStreamException("包不完整");
            return b;
        }

        public static string String(BinaryReader r) => Encoding.UTF8.GetString(Bytes(r, r.ReadUInt16()));

        public static T[] Array<T>(BinaryReader r, int count, int size)
        {
            var a = new T[count];
            Buffer.BlockCopy(Bytes(r, count * size), 0, a, 0, count * size);
            return a;
        }
    }
}
