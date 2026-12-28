using System;
using UnityEngine;

namespace AliceGearZhCN
{
    /// <summary>一张贴图从读回到上传。Run 在后台线程里跑，只碰数组，贴图对象留给主线程。</summary>
    internal sealed class ImageJob
    {
        internal readonly ImageRule Rule;
        internal readonly Texture2D Texture, Chroma;
        internal Color32[] Pixels, ChromaPixels;    // 主线程读回，后台接着改
        internal byte[] Raw, ChromaRaw;             // 可以直接上传的内容，压缩格式没有
        internal string Problem;                    // 有值就保留原图，只记日志
        volatile bool done;

        internal ImageJob(ImageRule rule, Texture2D texture, Texture2D chroma)
        {
            Rule = rule;
            Texture = texture;
            Chroma = chroma;
        }

        /// <summary>变成 true 以后，后台不再碰这里的任何东西。</summary>
        internal bool Done => done;

        internal bool Lost => !Texture || Rule.Chrominance.Length > 0 && !Chroma;

        internal void Run()
        {
            try { Work(); }
            catch (Exception e) { Problem = "图片汉化跳过 " + Rule.Name + " " + e.Message; }
            done = true;
        }

        void Work()
        {
            bool compressed = Rule.Format == "DXT5" || Rule.Format == "DXT1";
            var format = compressed ? TextureFormat.RGBA32 : Rule.Format == "Mask8" ? TextureFormat.Alpha8 :
                (TextureFormat)Enum.Parse(typeof(TextureFormat), Rule.Format);
            var hash = ImagePatcher.Digest(Pixels, format);
            if (hash != Rule.Digest) { Problem = $"图片保留原版 {Rule.Name} 内容变化 {hash}"; return; }
            if (ChromaPixels != null && ImagePatcher.Digest(ChromaPixels, TextureFormat.RGB24) != Rule.Chrominance)
            {
                Problem = $"图片保留原版 {Rule.Name} 色度变化";
                return;
            }
            foreach (var layer in Rule.Layers) ImagePatcher.Draw(layer, Pixels, ChromaPixels, Rule.Width, Rule.Height);
            if (compressed) return;
            Raw = ImagePatcher.Encode(Pixels, format);
            if (ChromaPixels != null) ChromaRaw = ImagePatcher.Encode(ChromaPixels, TextureFormat.RGB24);
        }
    }
}
