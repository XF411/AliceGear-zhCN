using System;
using UnityEngine;

namespace AliceGearZhCN
{
    /// <summary>活动称号以原图里的描边或字芯定位。仅在字下补齐同系列的点、网纹和线条。</summary>
    internal static class BadgeInk
    {
        static Color32 Color(int value) => new Color32((byte)(value >> 16), (byte)(value >> 8), (byte)value, 255);

        static bool Match(int mode, Color32 p)
        {
            int low = Math.Min(p.r,Math.Min(p.g,p.b));
            int high = Math.Max(p.r,Math.Max(p.g,p.b));
            return mode==20 ? high < 161 : mode==21 ? low > 175 : low > 230;
        }

        static Color32 Pattern(int mode, int x, int y, Color32 upper, Color32 lower, float f)
        {
            if (mode==17) return Color(((x+1)&3) >= 2 && (y&3) >= 2 ? 0x54caf4 : 0x07abe6);
            if (mode==18)
            {
                float line = Math.Abs(y-20) < 2 ? .46f : 0;
                float grid = x%16 == 0 || y%16 == 0 ? .13f : 0;
                return Color32.Lerp(Color(0xff65a5),Color(0xffabc9),line+grid);
            }
            if (mode==19) return Color((x+.64*y)%11 < 3.2 ? 0x097e76 : 0x0fb29e);
            return Color32.Lerp(upper,lower,f);
        }

        // 道具、联动和限定称号各有不同的局部渐变。保留与参考底色相近的原图颗粒和透明度。
        internal static void Blend(ImageLayer l, Color32[] src, byte[] layer, int start, int stride)
        {
            // 分色层 251/252 的背景只补在原笔画附近，未写字的原始网纹不参与混合。
            var erased = new bool[l.Width*l.Height];
            byte kind=layer[3];
            bool stencil=kind==251 || kind==252;
            if (stencil)
            {
                for (int y=0; y<l.Height; y++)
                for (int x=0; x<l.Width; x++)
                {
                    var p=src[start-y*stride+x];
                    if (kind==251)
                    {
                        if ((p.r>187 && p.g>101) || (p.r<100 && p.b>154)) continue;
                    }
                    else if (Math.Max(p.r,Math.Max(p.g,p.b))>156 && Math.Min(p.r,Math.Min(p.g,p.b))<200)
                        continue;
                    for(int v=Math.Max(0,y-4);v<=Math.Min(y+4,l.Height-1);v++)
                    for(int u=Math.Max(0,x-4);u<=Math.Min(x+4,l.Width-1);u++)
                        if ((v-y)*(v-y)+(u-x)*(u-x) <= 17) erased[v*l.Width+u]=true;
                }
            }
            for (int y=0; y<l.Height; ++y)
            for (int x=0; x<l.Width; ++x)
            {
                int i=4*(y*l.Width+x), k=start-y*stride+x;
                if (stencil && layer[i+3]!=255 && !erased[y*l.Width+x]) continue;
                var old=src[k];
                if (old.a<255 || layer[i+3]==0) continue;
                var fg=new Color32(layer[i],layer[i+1],layer[i+2],old.a);
                int diff=Math.Abs(old.r-fg.r)+Math.Abs(old.g-fg.g)+Math.Abs(old.b-fg.b);
                float alpha=stencil ? 1 : Math.Min(1,Math.Max(0,(diff-21)/95f));
                src[k]=Color32.Lerp(old,fg,alpha*layer[i+3]/255f);
            }
        }

        internal static void Clear(ImageLayer l, Color32[] src, int stride, int height)
        {
            int w=l.Width, h=l.Height, mode=l.Mode, start=(height-1-l.Y)*stride+l.X;
            int reach=mode>=20 ? 4 : 3;
            var ink = new bool[w*h];
            for (int j=0; j<h; j++)
            for (int i=0; i<w; i++)
            {
                if (!Match(mode,src[start-j*stride+i])) continue;
                for (int v=Math.Max(0,j-reach); v<=Math.Min(h-1,j+reach); v++)
                for (int u=Math.Max(0,i-reach); u<=Math.Min(w-1,i+reach); u++)
                    ink[v*w+u]=true;
            }
            for (int i=0; i<w; i++)
            {
                int x=l.X+i;
                var above=src[start+i+(l.Y>0 ? stride : 0)];
                var below=src[start+i-(l.Y+h<height ? h : h-1)*stride];
                for (int j=0; j<h; j++)
                {
                    if (!ink[j*w+i]) continue;
                    int y=l.Y+j, k=start-j*stride+i;
                    var old=src[k];
                    if (old.a<255) continue;
                    if (mode<20 && (y<5 || y>34)) continue;
                    var c=Pattern(mode,x,y,above,below,(j+1f)/(h+1));
                    src[k]=c;
                }
            }
        }
    }
}
