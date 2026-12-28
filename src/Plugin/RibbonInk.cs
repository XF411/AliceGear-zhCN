using System;
using UnityEngine;

namespace AliceGearZhCN
{
    // 横幅上的艺术字与高光相接，直接延伸相邻列会把描边和上一行小字复制进背景。
    internal static class RibbonInk
    {
        internal static void Clear(ImageLayer layer, Color32[] pixels, int origin, int stride)
        {
            int w = layer.Width, h = layer.Height;
            var mask = new bool[w*h];
            for (int y = 0; y < h; y++)
            for (int x = 0; x < w; x++)
            {
                var p = pixels[origin-y*stride+x];
                int low = Math.Min(p.r,Math.Min(p.g,p.b));
                if (low < 178 || p.a < 180) continue;
                int radius = h < 30 ? 4 : 6;
                for (int v = Math.Max(0,y-radius); v <= Math.Min(h-1,y+radius); v++)
                for (int u = Math.Max(0,x-radius); u <= Math.Min(w-1,x+radius); u++)
                    if ((v-y)*(v-y)+(u-x)*(u-x) <= radius*radius+2) mask[v*w+u] = true;
            }
            // 仅取本行文字框内未被遮盖的颜色。用多个方向的插值混合，延续横向细纹。
            var source = new Color32[mask.Length];
            for (int i=0;i<h;i++) Array.Copy(pixels, origin-i*stride, source, i*w, w);
            for (int y=0;y<h;y++)
            for (int x=0;x<w;x++)
            {
                int index = y*w+x;
                if (!mask[index]) continue;
                int red=0, green=0, blue=0, weight=0;
                for (int j = -3; j <= 3; j++)
                {
                    Sample(x,y, j, 2);
                    Sample(x,y, j,-2);
                    Sample(x,y, 2, j);
                    Sample(x,y,-2, j);
                }
                if (weight==0) continue;
                pixels[origin-y*stride+x]=new Color32((byte)(red/weight),(byte)(green/weight),
                    (byte)(blue/weight),source[index].a);

                void Sample(int u, int v, int dx, int dy)
                {
                    for (int d=1;d<=24;d++)
                    {
                        u+=dx;
                        v+=dy;
                        if (u<0 || u>=w || v<0 || v>=h) return;
                        if (mask[v*w+u]) continue;
                        var p=source[v*w+u];
                        if (p.a<180) return;
                        int amount=(dy==0 ? 800 : 240)/(d+2);
                        red+=p.r*amount;
                        green+=p.g*amount;
                        blue+=p.b*amount;
                        weight+=amount;
                        return;
                    }
                }
            }
        }
    }
}
