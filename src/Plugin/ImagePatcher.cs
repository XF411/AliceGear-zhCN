using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using UnityEngine;
using UnityEngine.Rendering;
using Object = UnityEngine.Object;

namespace AliceGearZhCN
{
    // 只在游戏已经加载的纹理上工作。保留 Sprite、材质、UV、九宫格和按钮状态之间的共享关系。
    internal sealed class ImagePatcher
    {
        readonly Dictionary<string, ImageRule> rules;
        readonly Dictionary<int, WeakReference> seen = new Dictionary<int, WeakReference>();
        readonly Action<string> log;
        float next;

        internal ImagePatcher(string path, Action<string> info)
        {
            log = info;
            rules = ImageRule.Load(path);
            log($"图片汉化已启用，{rules.Count} 组");
        }

        internal void Tick()
        {
            if (Time.unscaledTime < next) return;
            next = Time.unscaledTime + 0.4f;
            if ((SystemInfo.copyTextureSupport & CopyTextureSupport.Basic) == 0) return;
            if (seen.Count > 2048)
            {
                var dead = new List<int>();
                foreach (var pair in seen)
                    if (!(pair.Value.Target as Texture2D)) dead.Add(pair.Key);
                foreach (var id in dead) seen.Remove(id);
            }
            var textures = Resources.FindObjectsOfTypeAll<Texture2D>();
            int processed = 0;
            foreach (var t in textures)
            {
                if (!t) continue;
                int id = t.GetInstanceID();
                if (seen.TryGetValue(id, out var weak) && ReferenceEquals(weak.Target, t)) continue;
                if (!rules.TryGetValue(t.name, out var rule) || t.mipmapCount != rule.Mips) continue;
                if (t.width != rule.Width || t.height != rule.Height || (rule.Format == "Mask8" ? t.format != TextureFormat.Alpha8 : t.format.ToString() != rule.Format)) continue;
                Texture2D chroma = null;
                if (rule.Format == "Alpha8")
                {
                    string name = rule.Name.Substring(0, rule.Name.Length - 2) + ".CgACo";
                    foreach (var c in textures)
                    {
                        if (!c || c.width * 2 != t.width || c.height * 2 != t.height ||
                            c.mipmapCount != 1 || c.format != TextureFormat.RGB24 || c.name != name) continue;
                        if (chroma) { chroma = null; break; } // 不猜同名材质配对
                        chroma = c;
                    }
                    if (!chroma) continue;
                }
                seen[id] = new WeakReference(t);
                try { Apply(rule, t, chroma); }
                catch (Exception e) { log("图片汉化跳过 " + rule.Name + " " + e.Message); }
                if (++processed >= 3) { next = 0; break; }
            }
        }

        // PC 版大量 UI 没开 Read/Write，先在临时目标上只读回第一层。还原渲染状态。
        static Color32[] Read(Texture2D t)
        {
            var prev = RenderTexture.active;
            var rt = RenderTexture.GetTemporary(t.width, t.height, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.Linear);
            Texture2D copy = null;
            try
            {
                Graphics.Blit(t, rt);
                RenderTexture.active = rt;
                copy = new Texture2D(t.width, t.height, TextureFormat.RGBA32, false, true);
                copy.ReadPixels(new Rect(0, 0, t.width, t.height), 0, 0, false);
                return copy.GetPixels32();
            }
            finally
            {
                RenderTexture.active = prev;
                RenderTexture.ReleaseTemporary(rt);
                if (copy) Object.Destroy(copy);
            }
        }

        // 与构建时一致，底行在前。RGB565 和 4444 还原到原始位深，消除显卡展开低位的舍入差异。
        static byte[] Encode(Color32[] p, TextureFormat fmt)
        {
            int step = fmt == TextureFormat.Alpha8 ? 1 : fmt == TextureFormat.RGB24 ? 3 : fmt == TextureFormat.RGBA32 ? 4 : 2;
            var raw = new byte[p.Length * step];
            int j = 0;
            foreach (var v in p)
            {
                if (fmt == TextureFormat.Alpha8) raw[j++] = v.a;
                else if (fmt == TextureFormat.RGB24 || fmt == TextureFormat.RGBA32)
                {
                    raw[j++] = v.r;
                    raw[j++] = v.g;
                    raw[j++] = v.b;
                    if (step == 4) raw[j++] = v.a;
                }
                else
                {
                    int value;
                    if (fmt == TextureFormat.RGB565) value = (v.r >> 3) << 11 | (v.g >> 2) << 5 | v.b >> 3;
                    else if (fmt == TextureFormat.ARGB4444) value = (v.a >> 4) << 12 | (v.r >> 4) << 8 | (v.g >> 4) << 4 | v.b >> 4;
                    else throw new NotSupportedException(fmt.ToString());
                    raw[j++] = (byte)value;
                    raw[j++] = (byte)(value >> 8);
                }
            }
            return raw;
        }

        static string Digest(Color32[] p, TextureFormat fmt)
        {
            using (var sha = SHA256.Create())
                return BitConverter.ToString(sha.ComputeHash(Encode(p, fmt))).Replace("-", "").ToLowerInvariant();
        }

        static Texture2D Stage(Texture2D original, Color32[] pixels)
        {
            var tmp = new Texture2D(original.width, original.height, original.format, false, true);
            try
            {
                tmp.LoadRawTextureData(Encode(pixels, original.format));
                tmp.Apply(false, true);
                return tmp;
            }
            catch { Object.Destroy(tmp); throw; }
        }

        static byte Clamp(int v) => (byte)Math.Max(0, Math.Min(255, v));

        static void Draw(ImageLayer l, Color32[] main, Color32[] chroma, int w, int h)
        {
            var a = l.Inflate();
            for (int y = 0; y < l.Height; y++)
            for (int x = 0; x < l.Width; x++)
            {
                int dst = (h - 1 - l.Y - y) * w + l.X + x;
                int s = (y * l.Width + x) * 4;
                int r = a[s], g = a[s+1], b = a[s+2], alpha = a[s+3];
                if (l.Mode == 3 && main[dst].a < 255) continue;
                if (l.Mode == 4)
                {
                    if (alpha == 0) continue;
                    if (alpha == 1) alpha = 0;
                }
                if (l.Mode == 5)
                {
                    main[dst] = Color32.Lerp(main[dst], new Color32((byte)r,(byte)g,(byte)b,main[dst].a), alpha/255f);
                    continue;
                }
                if (l.Mode == 1 || l.Mode == 2)
                {
                    // 在原图两侧之间插值，保留原画亮暗过渡，用于车站灯箱、标题和渐变标签。
                    bool v = l.Mode == 1;
                    int u = v ? y : x, step = v ? -w : 1, len = v ? l.Height : l.Width;
                    var start = main[dst - (u+1)*step];
                    var end = main[dst + (len-u)*step];
                    var bg = Color32.Lerp(start, end, (u+1f)/(len+1));
                    main[dst] = Color32.Lerp(bg, new Color32((byte)r,(byte)g,(byte)b,255), alpha/255f);
                }
                else if (chroma == null)
                    main[dst] = new Color32((byte)r, (byte)g, (byte)b, (byte)alpha);
                else
                    main[dst].a = (byte)((r + 2*g + b + 2) / 4);
            }
            if (chroma == null) return;
            // 每四个亮度像素共享一个色度和透明度样本。只更新完全落在文字框内的样本。
            for (int y = (l.Y+1)&~1; y+1 < l.Y+l.Height; y += 2)
            for (int x = (l.X+1)&~1; x+1 < l.X+l.Width; x += 2)
            {
                int r = 0, g = 0, b = 0, alpha = 0;
                for (int k = 0; k < 4; ++k)
                {
                    int i = ((y-l.Y+k/2)*l.Width+x-l.X+k%2)*4;
                    r += a[i]; g += a[i+1]; b += a[i+2]; alpha += a[i+3];
                }
                int dst = (h/2-1-y/2)*(w/2)+x/2;
                chroma[dst] = new Color32(Clamp(128+(2*g-r-b)/16), (byte)((alpha+2)/4), Clamp(128+(r-b)/8), 255);
            }
        }

        // 场景背景板和车厢滚动字只上传文字区域覆盖的完整 BC1 或 BC3 块。
        void ApplyCompressed(Texture2D t, ImageRule rule, Color32[] main)
        {
            var format = t.format == TextureFormat.DXT1 ? TextureFormat.RGB24 : TextureFormat.RGBA32;
            var tmp = new Texture2D(t.width, t.height, format, t.mipmapCount > 1, true);
            try
            {
                tmp.SetPixels32(main);
                tmp.Apply(true, false);
                tmp.Compress(false);
                tmp.Apply(false, false);
                if (tmp.format != t.format || tmp.mipmapCount != t.mipmapCount)
                    throw new NotSupportedException("设备不支持同格式压缩");
                foreach (var l in rule.Layers)
                {
                    for (int level=0; level<t.mipmapCount; level++)
                    {
                        int x=l.X >> level, y=(t.height-l.Y-l.Height) >> level;
                        int width=l.Width >> level, height=l.Height >> level;
                        if (height < 4 || width < 4 || ((x|y|width|height)&3) != 0) break;
                        Graphics.CopyTexture(tmp, 0, level, x,y,width,height, t, 0, level, x,y);
                    }
                }
                log($"图片生效 {rule.Name} {rule.Layers.Length} 处");
            }
            finally { Object.Destroy(tmp); }
        }

        void Apply(ImageRule rule, Texture2D t, Texture2D c)
        {
            var main = Read(t);
            bool compressed = t.format == TextureFormat.DXT5 || t.format == TextureFormat.DXT1;
            var hash = Digest(main, compressed ? TextureFormat.RGBA32 : t.format);
            if (hash != rule.Digest) { log($"图片保留原版 {rule.Name} 内容变化 {hash}"); return; }
            var chroma = c ? Read(c) : null;
            if (c && Digest(chroma, c.format) != rule.Chrominance)
            {
                log($"图片保留原版 {rule.Name} 色度变化");
                return;
            }
            foreach (var layer in rule.Layers) Draw(layer, main, chroma, t.width, t.height);
            if (compressed)
            {
                ApplyCompressed(t, rule, main);
                return;
            }
            Texture2D one = null, two = null;
            try
            {
                one = Stage(t, main);
                if (c) two = Stage(c, chroma);
                Graphics.CopyTexture(one, t);
                if (c) Graphics.CopyTexture(two, c);
                log($"图片生效 {rule.Name} {rule.Layers.Length} 处");
            }
            finally
            {
                if (one) Object.Destroy(one);
                if (two) Object.Destroy(two);
            }
        }
    }
}
