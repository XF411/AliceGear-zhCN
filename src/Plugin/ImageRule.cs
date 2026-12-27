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
                (Format == "Mask8" && !Name.StartsWith("ano_", StringComparison.Ordinal)) ||
                (paired && (!Name.EndsWith(".Y", StringComparison.Ordinal) || Chrominance.Length != 64 ||
                  ((Width | Height) & 1) != 0)) || (!paired && Chrominance.Length != 0))
                throw new InvalidDataException("图片格式或色度信息不符");
            Layers = new ImageLayer[count];
            for (int i = 0; i < count; i++)
            {
                var layer = new ImageLayer(r, Width, Height, ref budget);
                if (compressed && ((layer.X | layer.Y | layer.Width | layer.Height) & 3) != 0)
                    throw new InvalidDataException("图片文字区域没有对齐压缩块");
                if ((layer.Mode != 0 && (paired || (compressed && !(Format == "DXT1" && layer.Mode == 1)))) ||
                    (layer.Mode == 5 && Format != "RGB565" && Format != "ARGB4444"))
                    throw new InvalidDataException("不支持该图片混合模式");
                Layers[i] = layer;
            }
        }

        static string ReadString(BinaryReader r) => Encoding.UTF8.GetString(r.ReadBytes(r.ReadByte()));

        internal static Dictionary<string, ImageRule> Load(string path)
        {
            var rules = new Dictionary<string, ImageRule>(StringComparer.Ordinal);
            using (var data = File.OpenRead(path))
            using (var r = new BinaryReader(data))
            {
                if (ReadString(r) != "AGUI3") throw new InvalidDataException("图片文字版本不匹配");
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
