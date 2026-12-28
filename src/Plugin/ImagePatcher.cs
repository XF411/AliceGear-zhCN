using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Security.Cryptography;
using System.Threading;
using UnityEngine;
using UnityEngine.Rendering;
using Object = UnityEngine.Object;
using ThreadPriority = System.Threading.ThreadPriority;

namespace AliceGearZhCN
{
    // 只在游戏已经加载的纹理上工作。保留 Sprite、材质、UV、九宫格和按钮状态之间的共享关系。
    // 主线程只管找图、读回和上传，核对、补底、叠字都在后台算，算好之前画面上是原图。
    internal sealed class ImagePatcher
    {
        const int Limit = 3;    // 同时在算的张数，也限制占用的内存

        readonly Dictionary<string, ImageRule> rules;
        readonly Dictionary<int, WeakReference> seen = new Dictionary<int, WeakReference>();
        readonly Queue<ImageJob> waiting = new Queue<ImageJob>();
        readonly List<ImageJob> running = new List<ImageJob>();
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
            if (Time.unscaledTime >= next)
            {
                next = Time.unscaledTime + 0.4f;
                Find();
                return;
            }
            if (waiting.Count == 0 && running.Count == 0) return;
            // 一帧里做满 4 毫秒就停，剩下的下一帧接着来。
            long stop = Stopwatch.GetTimestamp() + Stopwatch.Frequency / 250;
            while (Step() && Stopwatch.GetTimestamp() < stop) { }
        }

        void Find()
        {
            if ((SystemInfo.copyTextureSupport & CopyTextureSupport.Basic) == 0) return;
            if (seen.Count > 2048)
            {
                var dead = new List<int>();
                foreach (var pair in seen)
                    if (!(pair.Value.Target as Texture2D)) dead.Add(pair.Key);
                foreach (var id in dead) seen.Remove(id);
            }
            var textures = Resources.FindObjectsOfTypeAll<Texture2D>();
            foreach (var t in textures)
            {
                if (!t) continue;
                int id = t.GetInstanceID();
                if (seen.TryGetValue(id, out var weak) && ReferenceEquals(weak.Target, t)) continue;
                var textureName = t.name;
                if (!rules.ContainsKey(textureName) ||
                    !ImageRule.Select(rules, textureName, t.width, t.height, t.mipmapCount, t.format.ToString(), out var rule)) continue;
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
                waiting.Enqueue(new ImageJob(rule, t, chroma));
            }
        }

        // 上传一张算好的，没有就读回下一张交给后台。没事可做时返回 false。
        bool Step()
        {
            int i = running.FindIndex(j => j.Done);
            if (i < 0 && (waiting.Count == 0 || running.Count >= Limit)) return false;
            var job = i < 0 ? waiting.Dequeue() : running[i];
            if (i >= 0) running.RemoveAt(i);
            if (job.Lost || i >= 0 && !Same(job))
            {
                // 游戏已经收走这张图，或者换成了别的内容。图还在的话，下次重新认。
                if (job.Texture) seen.Remove(job.Texture.GetInstanceID());
                return true;
            }
            try
            {
                if (i >= 0) { Upload(job); return true; }
                job.Pixels = Read(job.Texture);
                if (job.Chroma) job.ChromaPixels = Read(job.Chroma);
                new Thread(job.Run) { IsBackground = true, Priority = ThreadPriority.BelowNormal }.Start();
                running.Add(job);
            }
            catch (Exception e) { log("图片汉化跳过 " + job.Rule.Name + " " + e.Message); }
            return true;
        }

        bool Same(ImageJob job)
        {
            var t = job.Texture;
            return ImageRule.Select(rules, t.name, t.width, t.height, t.mipmapCount, t.format.ToString(), out var rule) && rule == job.Rule;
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
        internal static byte[] Encode(Color32[] p, TextureFormat fmt)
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

        internal static string Digest(Color32[] p, TextureFormat fmt)
        {
            using (var sha = SHA256.Create())
                return BitConverter.ToString(sha.ComputeHash(Encode(p, fmt))).Replace("-", "").ToLowerInvariant();
        }

        static Texture2D Stage(Texture2D original, byte[] raw)
        {
            var tmp = new Texture2D(original.width, original.height, original.format, false, true);
            try
            {
                tmp.LoadRawTextureData(raw);
                tmp.Apply(false, true);
                return tmp;
            }
            catch { Object.Destroy(tmp); throw; }
        }

        static byte Clamp(int v) => (byte)Math.Max(0, Math.Min(255, v));

        static bool Close(Color32 a, Color32 b) =>
            Math.Abs(a.r-b.r) <= 22 && Math.Abs(a.g-b.g) <= 22 && Math.Abs(a.b-b.b) <= 22 && a.a == b.a;

        // 英文小标从已校验过的原图右端平移。压缩纹理的边界按块补齐，
        // 不在汉化包内保存任何原图文字或图标。新字接近小标时保留原间距。
        static void AttachCaption(ImageLayer l, Color32[] main, byte[] layer, int w, int h)
        {
            int tail = w == 680 ? 57 : w == 512 ? 45 : l.Height == 48 ? 89 : 86;
            int last = -1;
            for (int v = 0; v < l.Height; v++)
            for (int u = l.Width - 1; u > last; u--)
                if (layer[4 * (v * l.Width + u) + 3] > 18) { last = u; break; }
            if (last < 0 || last >= l.Width - tail) throw new System.IO.InvalidDataException("名牌文字与小标重叠");
            int start = Math.Min(last + (w == 1024 ? 8 : 5), l.Width - tail);
            for (int v = 0; v < l.Height; v++)
            for (int u = 0; u < tail; u++)
            {
                var pixel = main[(h - 1 - v - l.Y) * w + l.X + l.Width - tail + u];
                int pos = 4 * (v * l.Width + start + u);
                layer[pos] = pixel.r;
                layer[pos + 1] = pixel.g;
                layer[pos + 2] = pixel.b;
                layer[pos + 3] = pixel.a;
            }
        }

        // 已核对的两种登场名牌。按可见外沿拼接游戏自带的前缀与新字，
        // 共同居中。原版字形只存在于当前游戏进程，补丁只带改过的半行。
        static void JoinName(ImageLayer l, Color32[] pixels, byte[] ink, int w, int h)
        {
            if (l.X!=0 || l.Width!=w || !(w==512 && h==200 || w==1024 && h==256))
                throw new System.IO.InvalidDataException("登场名牌尺寸不符");
            int divide=w==512 ? 214 : 546, gap=w==512 ? 34 : 119;
            int left=w, right=-1, begin=w, end=-1;
            for (int y=0; y<l.Height; y++)
            {
                int row=(h-1-l.Y-y)*w;
                for (int x=0; x<divide; x++)
                    if (pixels[row+x].a>85) { left=Math.Min(x,left); right=Math.Max(x,right); }
                for (int x=divide; x<w; x++)
                    if (ink[(y*w+x)*4+3]>85) { begin=Math.Min(x,begin); end=Math.Max(x,end); }
            }
            int width=right-left+1, offset=(w-width-gap-(end-begin+1))/2;
            if (width<=0 || begin>end || offset<0)
                throw new System.IO.InvalidDataException("登场名牌留白不足");
            var line=new byte[w*4];
            for (int y=0; y<l.Height; y++)
            {
                Array.Clear(line,0,line.Length);
                int row=(h-1-l.Y-y)*w;
                for (int x=0; x<width; x++)
                {
                    var c=pixels[row+left+x];
                    int index=4*(offset+x);
                    line[index]=c.r; line[index+1]=c.g; line[index+2]=c.b; line[index+3]=c.a;
                }
                Buffer.BlockCopy(ink,4*(y*w+begin),line,4*(offset+width+gap),4*(end-begin+1));
                Buffer.BlockCopy(line,0,ink,y*line.Length,line.Length);
            }
        }

        internal static void Draw(ImageLayer l, Color32[] main, Color32[] chroma, int w, int h)
        {
            var a = l.Inflate();
            if (l.Mode == 41)
            {
                PatchInk.Draw(l.X, l.Y, l.Width, l.Height, main, a, w, h);
                return;
            }
            if (l.Mode == 29) AttachCaption(l, main, a, w, h);
            if (l.Mode == 39) JoinName(l, main, a, w, h);
            else if (l.Mode >= 31)
            {
                PosterInk.Draw(l, main, a, w, h);
                return;
            }
            if (l.Mode >= 6 && (l.Mode < 26 || l.Mode == 28 || l.Mode == 30))
            {
                InkRepair.Draw(l, main, a, w, h);
                return;
            }
            for (int y = 0; y < l.Height; y++)
            for (int x = 0; x < l.Width; x++)
            {
                int dst = (h - 1 - l.Y - y) * w + l.X + x;
                int s = (y * l.Width + x) * 4;
                int r = a[s], g = a[s+1], b = a[s+2], alpha = a[s+3];
                if (l.Mode == 27 && alpha == 0) continue;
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
                    if (alpha == 0 && r == 1 && g == 2 && b == 3) continue;
                    bool v = l.Mode == 1;
                    int u = v ? y : x, step = v ? -w : 1, len = v ? l.Height : l.Width;
                    var start = main[dst - (u+1)*step];
                    var end = main[dst + (len-u)*step];
                    // 原教程截图在平坦色块上有重复的 4×4 抖色，不能把某一列拉满整行。
                    // 两侧足够接近才使用同相位采样，避免取到相邻图标或边线。
                    if (!v && w == 456 && h == 456 && l.X >= 4 && l.X + l.Width + 4 <= w)
                    {
                        var left = main[dst - (x / 4 + 1)*4];
                        var right = main[dst + ((len-1-x) / 4 + 1)*4];
                        if (Close(start, left)) start = left;
                        if (Close(end, right)) end = right;
                    }
                    var bg = Color32.Lerp(start, end, (u+1f)/(len+1));
                    if (v && w==512 && h==512 && l.Width==120 && len>=48 && l.Y>=4 && l.Y+len+4<=h)
                    {
                        // 灯箱的公司名不透明，底板有纵向渐变及 4×4 块抖色。按同一相位取两端颜色。
                        int edge = (u/4+1)*4, far = ((len-u-1)/4+1)*4;
                        var a0 = main[dst-edge*step];
                        var b0 = main[dst+far*step];
                        bg = Color32.Lerp(a0,b0,edge/(float)(far+edge));
                    }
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
                // 蒙版只包含成组的 2×2 像素，空组连原始透明度与色度一起保留。
                if (l.Mode == 27 && alpha == 0) continue;
                if (l.Mode == 27 && alpha <= 4) alpha = 0;
                int dst = (h/2-1-y/2)*(w/2)+x/2;
                chroma[dst] = new Color32(Clamp(128+(2*g-r-b)/16), (byte)((alpha+2)/4), Clamp(128+(r-b)/8), 255);
            }
        }

        // 场景背景板和车厢滚动字只压缩、上传文字区域覆盖的完整 BC1 或 BC3 块。整张压缩要三四十毫秒。
        static void ApplyCompressed(Texture2D t, ImageLayer l, Color32[] main)
        {
            int bottom = t.height - l.Y - l.Height;
            var part = new Color32[l.Width * l.Height];
            for (int y = 0; y < l.Height; y++)
                Array.Copy(main, (bottom + y) * t.width + l.X, part, y * l.Width, l.Width);
            var format = t.format == TextureFormat.DXT1 ? TextureFormat.RGB24 : TextureFormat.RGBA32;
            var tmp = new Texture2D(l.Width, l.Height, format, t.mipmapCount > 1, true);
            try
            {
                tmp.SetPixels32(part);
                tmp.Apply(true, false);
                tmp.Compress(false);
                tmp.Apply(false, false);
                if (tmp.format != t.format) throw new NotSupportedException("设备不支持同格式压缩");
                for (int level = 0; level < t.mipmapCount; level++)
                {
                    int x = l.X >> level, y = bottom >> level, width = l.Width >> level, height = l.Height >> level;
                    if (height < 4 || width < 4 || ((x | y | width | height) & 3) != 0) break;
                    Graphics.CopyTexture(tmp, 0, level, 0, 0, width, height, t, 0, level, x, y);
                }
            }
            finally { Object.Destroy(tmp); }
        }

        void Upload(ImageJob job)
        {
            if (job.Problem != null) { log(job.Problem); return; }
            if (job.Raw == null)
            {
                foreach (var layer in job.Rule.Layers) ApplyCompressed(job.Texture, layer, job.Pixels);
                log($"图片生效 {job.Rule.Name} {job.Rule.Layers.Length} 处");
                return;
            }
            Texture2D one = null, two = null;
            try
            {
                one = Stage(job.Texture, job.Raw);
                if (job.Chroma) two = Stage(job.Chroma, job.ChromaRaw);
                Graphics.CopyTexture(one, job.Texture);
                if (two) Graphics.CopyTexture(two, job.Chroma);
                log($"图片生效 {job.Rule.Name} {job.Rule.Layers.Length} 处");
            }
            finally
            {
                if (one) Object.Destroy(one);
                if (two) Object.Destroy(two);
            }
        }
    }
}
