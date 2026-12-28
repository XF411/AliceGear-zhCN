using System;
using System.IO;
using UnityEngine;

namespace AliceGearZhCN
{
    /// <summary>擦掉日文后露出的底，从同一张贴图的别处照抄。包里每个像素只记往哪里偏，不带颜色。</summary>
    internal static class PatchInk
    {
        // 第四字节：0 不动，1 照抄，2 照抄后把接缝的色差摊开，3 没有可抄的地方，由四周的颜色平滑接过来。
        internal static void Draw(int left, int top, int w, int h, Color32[] image, byte[] map, int stride, int height)
        {
            var old = (Color32[])image.Clone();
            int Row(int x, int y) => (height-1-y)*stride+x;
            bool Inside(int x, int y) => x >= 0 && y >= 0 && x < stride && y < height;
            int Kind(int x, int y) => x < left || y < top || x >= left+w || y >= top+h ? 0 : map[4*((y-top)*w+x-left)+3];
            bool Clean(int x, int y) => Inside(x, y) && Kind(x, y) == 0;

            var soft = new int[w*h];
            int n = 0;
            for (int i = 0; i < soft.Length; i++)
            {
                int kind = map[4*i+3], x = left+i%w, y = top+i/w;
                soft[i] = -1;
                if (kind == 0) continue;
                if (kind > 3) throw new InvalidDataException("补底方式无效");
                if (kind > 1) soft[i] = n++;
                if (kind == 3) continue;
                Shift(map, i, out int dx, out int dy);
                // 抄的必须是原图没动过的地方，否则会把旧字抄回来。
                if (!Clean(x+dx, y+dy)) throw new InvalidDataException("补底取样越界");
                var c = old[Row(x+dx, y+dy)];
                if (kind == 2) c.a = old[Row(x, y)].a;
                image[Row(x, y)] = c;
            }
            if (n == 0) return;

            // 梯度取自抄来的底，边界取自四周保留的原图，解出来的过渡没有接缝。
            var at = new int[n];
            var near = new int[4*n];
            var fixedSum = new float[3*n];
            var value = new float[3*n];
            var count = new float[n];
            for (int i = 0; i < soft.Length; i++)
            {
                int k = soft[i];
                if (k < 0) continue;
                int x = left+i%w, y = top+i/w, dx = 0, dy = 0;
                bool copied = map[4*i+3] == 2;
                if (copied) Shift(map, i, out dx, out dy);
                at[k] = Row(x, y);
                var self = copied ? image[at[k]] : default;
                for (int d = 0; d < 4; d++)
                {
                    int u = x+(d == 0 ? -1 : d == 1 ? 1 : 0), v = y+(d == 2 ? -1 : d == 3 ? 1 : 0);
                    near[4*k+d] = -1;
                    if (!Inside(u, v)) continue;
                    int next = Kind(u, v), j = next == 0 ? 0 : (v-top)*w+u-left, ex = 0, ey = 0;
                    if (next == 2) Shift(map, j, out ex, out ey);
                    bool here = Clean(u+dx, v+dy), there = next == 2 && Clean(x+ex, y+ey);
                    // 出处那边正好是旧字，看不出落差，这一侧就不参与。
                    if (copied && next != 3 && (!here || next == 2 && !there)) continue;
                    int m = next > 1 ? soft[j] : -1;
                    near[4*k+d] = m;
                    count[k]++;
                    if (m < 0) Add(fixedSum, k, image[Row(u, v)], 1);
                    if (!copied || !here) continue;
                    // 两边各按自己的出处看一次落差，取平均。只看一边的话，来回相加会越差越多。
                    float part = there ? .5f : 1;
                    Add(fixedSum, k, self, part);
                    Add(fixedSum, k, old[Row(u+dx, v+dy)], -part);
                    if (!there) continue;
                    Add(fixedSum, k, old[Row(x+ex, y+ey)], part);
                    Add(fixedSum, k, image[Row(u, v)], -part);
                }
                Add(value, k, copied ? self : new Color32(128, 128, 128, 255), 1);
            }
            for (int pass = 0; pass < 120; pass++)
            {
                float change = 0;
                for (int s = 0; s < n; s++)
                {
                    int k = (pass & 1) == 0 ? s : n-1-s;
                    if (count[k] == 0) continue;
                    for (int c = 0; c < 3; c++)
                    {
                        float sum = fixedSum[3*k+c];
                        for (int d = 0; d < 4; d++) if (near[4*k+d] >= 0) sum += value[3*near[4*k+d]+c];
                        float step = 1.8f*(sum/count[k]-value[3*k+c]);
                        value[3*k+c] += step;
                        change = Math.Max(change, Math.Abs(step));
                    }
                }
                if (change < 1) break;
            }
            for (int k = 0; k < n; k++)
                image[at[k]] = new Color32(Clamp(value[3*k]), Clamp(value[3*k+1]), Clamp(value[3*k+2]), old[at[k]].a);
        }

        static void Shift(byte[] map, int i, out int dx, out int dy)
        {
            int v = map[4*i] | map[4*i+1] << 8 | map[4*i+2] << 16;
            dx = (v & 4095)-2048;
            dy = (v >> 12)-2048;
        }

        static void Add(float[] sum, int k, Color32 c, float sign)
        {
            sum[3*k] += sign*c.r;
            sum[3*k+1] += sign*c.g;
            sum[3*k+2] += sign*c.b;
        }

        static byte Clamp(float v) => (byte)Math.Max(0, Math.Min(255, (int)(v+.5f)));
    }
}
