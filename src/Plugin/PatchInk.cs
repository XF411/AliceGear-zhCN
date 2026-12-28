using System;
using System.IO;
using UnityEngine;

namespace AliceGearZhCN
{
    /// <summary>擦掉日文后露出的底，从同一张贴图的别处照抄。包里每个像素只记往哪里偏，不带颜色。</summary>
    internal static class PatchInk
    {
        // 第四字节：0 不动，1 照抄，2 照抄后把接缝的色差摊开，3 没有可抄的地方，由四周的颜色平滑接过来。
        // 1 连透明度一起抄，2 和 3 只改颜色，透明度留这一格原来的。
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
                image[Row(x, y)] = old[Row(x+dx, y+dy)];
            }
            if (n == 0) return;

            // 梯度取自抄来的底，边界取自四周保留的原图，解出来的过渡没有接缝。
            var at = new int[n];
            // 四周在 value 里的位置。不参与的指向末尾多出来的一格，那里一直是 0，求和时不用再判断。
            var near = new int[4*n];
            var fixedSum = new float[3*n];
            var value = new float[3*n+3];
            var rate = new float[n];
            for (int i = 0; i < soft.Length; i++)
            {
                int k = soft[i];
                if (k < 0) continue;
                int x = left+i%w, y = top+i/w, dx = 0, dy = 0, count = 0;
                bool copied = map[4*i+3] == 2;
                if (copied) Shift(map, i, out dx, out dy);
                at[k] = Row(x, y);
                var self = copied ? image[at[k]] : default;
                for (int d = 0; d < 4; d++)
                {
                    int u = x+(d == 0 ? -1 : d == 1 ? 1 : 0), v = y+(d == 2 ? -1 : d == 3 ? 1 : 0);
                    near[4*k+d] = 3*n;
                    if (!Inside(u, v)) continue;
                    int next = Kind(u, v), j = next == 0 ? 0 : (v-top)*w+u-left, ex = 0, ey = 0;
                    if (next == 2) Shift(map, j, out ex, out ey);
                    bool here = Clean(u+dx, v+dy), there = next == 2 && Clean(x+ex, y+ey);
                    // 出处那边正好是旧字，看不出落差，这一侧就不参与。
                    if (copied && next != 3 && (!here || next == 2 && !there)) continue;
                    count++;
                    if (next > 1) near[4*k+d] = 3*soft[j];
                    else Add(fixedSum, k, image[Row(u, v)], 1);
                    if (!copied || !here) continue;
                    // 两边各按自己的出处看一次落差，取平均。只看一边的话，来回相加会越差越多。
                    float part = there ? .5f : 1;
                    Add(fixedSum, k, self, part);
                    Add(fixedSum, k, old[Row(u+dx, v+dy)], -part);
                    if (!there) continue;
                    Add(fixedSum, k, old[Row(x+ex, y+ey)], part);
                    Add(fixedSum, k, image[Row(u, v)], -part);
                }
                if (count > 0) rate[k] = 1.8f/count;
                Add(value, k, copied ? self : new Color32(128, 128, 128, 255), 1);
            }
            for (int pass = 0; pass < 120 && Sweep(value, fixedSum, rate, near, n, (pass & 1) != 0); pass++) { }
            for (int k = 0; k < n; k++)
                image[at[k]] = new Color32(Clamp(value[3*k]), Clamp(value[3*k+1]), Clamp(value[3*k+2]), old[at[k]].a);
        }

        // 超松弛迭代走一遍，正反交替。还有哪格动了一级以上就返回 true。
        // 补底的时间几乎都在这里，游戏的 Mono 不省下标检查，所以用指针，三个颜色也展开写。
        static unsafe bool Sweep(float[] value, float[] fixedSum, float[] rate, int[] near, int n, bool back)
        {
            bool moving = false;
            fixed (float* all = value, sums = fixedSum, rates = rate)
            fixed (int* links = near)
            for (int i = 0; i < n; i++)
            {
                int k = back ? n-1-i : i;
                float w = rates[k];
                if (w == 0) continue;
                int* at = links+4*k;
                float* v = all+3*k, s = sums+3*k, a = all+at[0], b = all+at[1], c = all+at[2], d = all+at[3];
                float x = w*(s[0]+a[0]+b[0]+c[0]+d[0])-1.8f*v[0];
                float y = w*(s[1]+a[1]+b[1]+c[1]+d[1])-1.8f*v[1];
                float z = w*(s[2]+a[2]+b[2]+c[2]+d[2])-1.8f*v[2];
                v[0] += x;
                v[1] += y;
                v[2] += z;
                if (x >= 1 || x <= -1 || y >= 1 || y <= -1 || z >= 1 || z <= -1) moving = true;
            }
            return moving;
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
