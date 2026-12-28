using System;
using System.IO;
using System.Collections.Generic;
using System.Text;

namespace AliceGearZhCN
{
    internal sealed class ImageRule
    {
        internal readonly string Name, Format, Digest, Chrominance;
        internal readonly int Width, Height, Mips;
        internal readonly ImageLayer[] Layers;

        ImageRule(BinaryReader r, ref int budget)
        {
            Name = ReadString(r);
            Format = ReadString(r);
            Digest = ReadString(r);
            Chrominance = ReadString(r);
            Width = r.ReadUInt16();
            Height = r.ReadUInt16();
            Mips = r.ReadUInt16();
            int count = r.ReadUInt16();
            if (Name.Length == 0 || Digest.Length != 64 || Width < 1 || Height < 1 ||
                Mips < 1 || Mips > 13 || Width > 4096 || Height > 4096 || count == 0 || count > 1024)
                throw new InvalidDataException("无效图片规则");
            bool paired = Format == "Alpha8", compressed = Format == "DXT5" || Format == "DXT1";
            if ((!paired && !compressed && Format != "Mask8" && Format != "RGBA32" && Format != "RGB565" && Format != "ARGB4444") ||
                (!compressed && Mips != 1) ||
                (Format == "Mask8" && !Name.StartsWith("ano_", StringComparison.Ordinal) && Name != "lawBtn_label") ||
                (paired && (!Name.EndsWith(".Y", StringComparison.Ordinal) || Chrominance.Length != 64 ||
                  ((Width | Height) & 1) != 0)) || (!paired && Chrominance.Length != 0))
                throw new InvalidDataException("图片格式或色度信息不符");
            Layers = new ImageLayer[count];
            for (int i = 0; i < count; i++)
            {
                var layer = new ImageLayer(r, Width, Height, ref budget);
                if (compressed && ((layer.X | layer.Y | layer.Width | layer.Height) & 3) != 0)
                    throw new InvalidDataException("图片文字区域没有对齐压缩块");
                // 动画每个字独立占一个切片。中文短于日文时，空位仍参与动画，只清掉对应的字。
                if (layer.Mode == 26)
                {
                    if (!paired || ((layer.X | layer.Y | layer.Width | layer.Height) & 1) != 0 ||
                        layer.Width > 120 || layer.Height > 120 ||
                        (Name != "GachaPtWin.Y" && Name != "LvupUIAtlas.Y" && Name != "frontierMapUIAtlas.Y"))
                        throw new InvalidDataException("清空的动画字位无效");
                    Layers[i] = layer;
                    continue;
                }
                if (layer.Mode == 29)
                {
                    if (!(Name.StartsWith("chr9_", StringComparison.Ordinal) || Name == "name") ||
                        !(Format == "ARGB4444" || Format == "RGBA32" || Format == "DXT5") ||
                        !(Width == 1024 || Width == 680 || Width == 512) || layer.Width < 100 || layer.Height > 56)
                        throw new InvalidDataException("名牌小标与贴图不符");
                    Layers[i] = layer;
                    continue;
                }
                if (layer.Mode == 28)
                {
                    if (Format != "DXT5" || Name != "gacha_top_9005_2")
                        throw new InvalidDataException("黑板字层与贴图不符");
                    Layers[i] = layer;
                    continue;
                }
                if (layer.Mode == 27)
                {
                    if (!paired || ((layer.X | layer.Y | layer.Width | layer.Height) & 1) != 0)
                        throw new InvalidDataException("图集局部蒙版必须和色度像素对齐");
                    Layers[i] = layer;
                    continue;
                }
                if ((layer.Mode != 0 && (paired || (compressed && !(Format == "DXT1" && layer.Mode == 1 || Format == "DXT5" && layer.Mode == 4)))) ||
                    (layer.Mode >= 5 && Format != "RGB565" && Format != "ARGB4444"))
                    throw new InvalidDataException("不支持该图片混合模式");
                Layers[i] = layer;
            }
        }

        bool Matches(int width, int height, int mips, string format) =>
            Width == width && Height == height && Mips == mips && (Format == "Mask8" ? "Alpha8" : Format) == format;

        // 同名的高清包与场景内置小图可能属于两名不同角色。先按规格分流，再由 ImageJob 校验像素摘要。
        internal static bool Select(Dictionary<string, ImageRule> rules, string name, int width, int height,
            int mips, string format, out ImageRule result)
        {
            result = null;
            if (string.IsNullOrEmpty(name) || name.IndexOf('@') >= 0) return false;
            if (!rules.TryGetValue(name, out var primary)) return false;
            if (primary.Matches(width, height, mips, format)) { result = primary; return true; }
            var key = FormattableString.Invariant($"{name}@{width}x{height}_{format}");
            if (!rules.TryGetValue(key, out var other) || !other.Matches(width, height, mips, format)) return false;
            result = other;
            return true;
        }

        static string ReadString(BinaryReader r) => Encoding.UTF8.GetString(r.ReadBytes(r.ReadByte()));

        internal static Dictionary<string, ImageRule> Load(string path)
        {
            var rules = new Dictionary<string, ImageRule>(StringComparer.Ordinal);
            using (var data = File.OpenRead(path))
            using (var r = new BinaryReader(data))
            {
                if (ReadString(r) != "AGUI4") throw new InvalidDataException("图片文字版本不匹配");
                int count = r.ReadUInt16(), budget = 64 << 20;
                if (count == 0 || count > 4096) throw new InvalidDataException("图片数量异常");
                for (int i = 0; i < count; i++)
                {
                    var rule = new ImageRule(r, ref budget);
                    rules.Add(rule.Name, rule);
                }
                if (ReadString(r) != "END" || data.ReadByte() >= 0) throw new InvalidDataException("图片文字包损坏");
            }
            return rules;
        }
    }
}
