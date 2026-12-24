using System.Collections.Generic;
using System.Linq;
using UnityEngine;

namespace AliceGearZhCN
{
    /// <summary>一个中文字形：排版尺寸和原字体同单位，px～ph 是它在大图集里的像素位置（原点左下）。</summary>
    internal struct Glyph
    {
        public int Code, Advance, MinX, MaxX, MinY, MaxY, X, Y, W, H;
    }

    internal sealed class FontFace
    {
        public Glyph[] Glyphs;
        public byte[] Pixels; // 上传到显存后释放
    }

    /// <summary>zhfont.pack，格式见 docs/design.md。</summary>
    internal sealed class FontPack
    {
        public int Size;
        public readonly Dictionary<string, FontFace> Faces = new Dictionary<string, FontFace>();

        public static FontPack Load(string path)
        {
            using (var r = Pack.Open(path, "AGZF"))
            {
                var p = new FontPack { Size = r.ReadInt32() };
                for (int n = r.ReadInt32(); n > 0; n--)
                {
                    var name = Pack.String(r);
                    var glyphs = new Glyph[r.ReadInt32()];
                    for (int i = 0; i < glyphs.Length; i++)
                        glyphs[i] = new Glyph
                        {
                            Code = r.ReadInt32(), Advance = r.ReadInt16(),
                            MinX = r.ReadInt16(), MaxX = r.ReadInt16(), MinY = r.ReadInt16(), MaxY = r.ReadInt16(),
                            X = r.ReadUInt16(), Y = r.ReadUInt16(), W = r.ReadUInt16(), H = r.ReadUInt16(),
                        };
                    p.Faces[name] = new FontFace { Glyphs = glyphs, Pixels = Pack.Bytes(r, p.Size * p.Size) };
                }
                return p;
            }
        }
    }

#pragma warning disable CS0618 // uv、vert、width 标了过时，但它们就是引擎存的原始值，整体缩放最直接
    internal static class GlyphMerge
    {
        /// <summary>
        /// 原图集放进大图集左下角后，原字形的 UV 跟着缩小，再并入中文字形（同一个字用新的）。
        /// 已经并过的字形表返回 null，避免缩两次。
        /// </summary>
        public static CharacterInfo[] Merge(CharacterInfo[] old, Glyph[] add, int size, float scale)
        {
            // 位图字体的 index 是字符码减去起始偏移：这几个字体都是 32，空格就是 0
            int offset = old.Any(c => c.index == 0) ? 32 : 0;
            var all = new Dictionary<int, CharacterInfo>(old.Length + add.Length);
            foreach (var c in old)
            {
                var s = c;
                // U≥1 表示第二张贴图（common_font_0_Multi），那张没动
                if (c.uv.x < 1) s.uv = new Rect(c.uv.x * scale, c.uv.y * scale, c.uv.width * scale, c.uv.height * scale);
                all[c.index] = s;
            }
            var probe = add[0];
            if (old.Any(c => c.index == probe.Code - offset && c.uv == Uv(probe, size))) return null;
            foreach (var g in add)
                all[g.Code - offset] = new CharacterInfo
                {
                    index = g.Code - offset, width = g.Advance, uv = Uv(g, size),
                    vert = new Rect(g.MinX, g.MaxY, g.MaxX - g.MinX, g.MinY - g.MaxY), // 引擎的约定：y 是上沿，高为负
                    size = old[0].size, style = old[0].style,
                };
            return all.Values.OrderBy(c => c.index).ToArray();
        }

        /// <summary>写回引擎再读出来，有多少个字对不上。</summary>
        public static int Lost(CharacterInfo[] written, CharacterInfo[] back)
        {
            (int, Rect, Rect, float) Shape(CharacterInfo c) => (c.index, c.uv, c.vert, c.width);
            return written.Select(Shape).Except(back.Select(Shape)).Count();
        }

        static Rect Uv(Glyph g, int size) => new Rect((float)g.X / size, (float)g.Y / size, (float)g.W / size, (float)g.H / size);
    }
#pragma warning restore CS0618
}
