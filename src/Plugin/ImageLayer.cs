using System;
using System.IO;
using System.IO.Compression;

namespace AliceGearZhCN
{
    // 左上角坐标。只含中文和排版效果，不存原画、底图或日文字形。补底层只记擦哪一片、从哪里抄，擦的范围已抹平，认不出原来的字。
    internal sealed class ImageLayer
    {
        internal readonly int X, Y, Width, Height;
        internal readonly int Mode;
        readonly byte[] compressed;

        internal byte[] Inflate()
        {
            using (var stream = new GZipStream(new MemoryStream(compressed), CompressionMode.Decompress))
            using (var reader = new BinaryReader(stream))
            {
                int length = Width * Height * 4;
                var pixels = reader.ReadBytes(length);
                if (pixels.Length != length || stream.ReadByte() >= 0)
                    throw new InvalidDataException("图层数据不完整");
                return pixels;
            }
        }

        internal ImageLayer(BinaryReader r, int width, int height, ref int budget)
        {
            X = r.ReadUInt16();
            Y = r.ReadUInt16();
            Width = r.ReadUInt16();
            Height = r.ReadUInt16();
            if (Width == 0 || Height == 0 || X + Width > width || Y + Height > height)
                throw new InvalidDataException("图片文字超出贴图范围");
            Mode = r.ReadUInt16();
            int size = r.ReadInt32();
            if (Mode > 41 || (Mode == 1 && (Y == 0 || Y + Height >= height)) ||
                (Mode == 2 && (X == 0 || X + Width >= width)) || size < 18 || size > Width * Height * 4 + 65536)
                throw new InvalidDataException("无效图层");
            if ((budget -= size) < 0) throw new InvalidDataException("图片文字包过大");
            compressed = r.ReadBytes(size);
            if (compressed.Length != size) throw new EndOfStreamException();
        }
    }
}
