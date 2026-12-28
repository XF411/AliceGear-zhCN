using System;
using UnityEngine;

namespace AliceGearZhCN
{
    /// <summary>横幅使用本机已核对的原纹理补底。包中只有中文、色系编号和排版选区。</summary>
    internal static class PosterInk
    {
        static bool Letter(Color32 c, int mode)
        {
            int r = c.r, g = c.g, b = c.b;
            int light = Math.Min(r, Math.Min(g,b));
            switch (mode)
            {
                case 32: return r > 80 && r > b * 1.3 && g > b * 1.13 || b > 62 && b > g * 1.38 && b > r * 1.17 || light > 135;
                case 33: return r > 83 && r > g * 1.44 && r > b * 1.15 || light > 116;
                case 34: return b > 45 && b > r * 1.42 && b > g * 1.22 || light > 105;
                case 35: return light > 110;
                case 36: return light > 196;
                // 登场贴纸的浅灰背景紧接深色头发和手指，按描边色取旧字，保留灰阶和角色线条。
                case 37: return b >= 153 && b-r >= 51 && (g-r >= 34 || b-g>=68);
                case 38: return r>=204 && g+34<=r && b+34<=r || b>=153 && g+34<=b && r+17<=b;
                // 双色网印的奶黄和青绿笔画共用藏青线，切片外的灰蓝角色不参与清除。
                case 40: return r >= 155 && g >= 150 && b+30 < r ||
                                g >= 143 && g-r >= 38 && g-b >= 19 ||
                                r < 90 && g < 98 && b >= 67 && b <= 166 && b-r >= 40 && b-g >= 34;
                default: return true;
            }
        }

        // 以邻近未遮盖像素为边界，先接回大尺度明暗，再沿边缘平滑过渡。
        // 只在标题原有区域内修补。尺寸、透明度和贴图上其他部分保持不变。
        internal static void Draw(ImageLayer l, Color32[] image, byte[] glyph, int stride, int height)
        {
            int w = l.Width, h = l.Height, width = w+2, count = width*(h+2);
            int start = (height-l.Y-1)*stride+l.X;
            int radius = l.Mode==31 ? 0 : l.Mode>=36 ? 1 : Math.Min(5, Math.Max(1, h/10));
            var erase = new bool[count];
            var baseColor = new Color32[count];
            for (int y=-1; y<=h; y++)
            for (int x=-1; x<=w; x++)
            {
                if (y+l.Y<0 || y+l.Y>=height || x+l.X<0 || x+l.X>=stride) continue;
                int i=(y+1)*width+x+1;
                var p = image[start-y*stride+x];
                baseColor[i] = p;
                // 克拉标志周围的白边与深蓝阴影常跨进采样边缘。两类颜色都不能用来补底。
                if (l.Mode==34 && (p.b>p.r*1.55 && p.g<p.b*.65 || Math.Min(p.r,p.g)>223) ||
                    l.Mode==35 && Letter(p,35))
                    baseColor[i].a=0;
                if (x<0 || x>=w || y<0 || y>=h || (glyph[4*(y*w+x)+3]&1)==0 || !Letter(p,l.Mode)) continue;
                for (int v=Math.Max(0,y-radius); v<=Math.Min(h-1,y+radius); v++)
                for (int u=Math.Max(0,x-radius); u<=Math.Min(w-1,x+radius); u++)
                {
                    if ((glyph[4*(v*w+u)+3]&1)==0) continue;
                    if (l.Mode==37 || l.Mode==38)
                    {
                        var near=image[start-v*stride+u];
                        if (Math.Max(near.b,near.r)<153 && !Letter(near,l.Mode) && !(l.Mode==38 && u+l.X>=49 && u+l.X<56 && v+l.Y>=37)) continue;
                    }
                    erase[(v+1)*width+u+1]=true;
                }
            }
            if (l.Mode==36)
            {
                // 白描边、黑字的说明文字。描边围住的深色笔画一并清除，保留行间能看到的脸和衣领。
                for (int y=1; y<=h; y++)
                for (int x=1; x<=w; x++)
                {
                    int i=y*width+x;
                    if (erase[i] || (glyph[4*((y-1)*w+x-1)+3]&1)==0) continue;
                    var c=baseColor[i];
                    if (Math.Max(c.r, Math.Max(c.g, c.b))>115 && Math.Min(c.r, Math.Min(c.g, c.b))<97) continue;
                    bool White(int u, int v)
                    {
                        for (int k=1; k<=10; k++)
                        {
                            int xx=x+k*u, yy=y+k*v;
                            if (xx<1 || xx>w || yy<1 || yy>h) break;
                            if (Letter(baseColor[yy*width+xx],36)) return true;
                        }
                        return false;
                    }
                    erase[i]=(White(-1,0) && White(1,0)) || (White(0,-1) && White(0,1));
                }
            }
            for (int i=0; i<count; i++) if (erase[i]) baseColor[i].a=0;
            int[] offsets = {-1,1,-width,width,-width-1,-width+1,width-1,width+1};
            // 波前逐圈向内推进。同一圈只用已完成的上一圈，避免横拉、竖条和扫描方向偏色。
            var ring = new int[count];
            var colors = new Color32[count];
            int s=0,e=0;
            for (int i=width; i<count-width; i++)
            {
                if (!erase[i]) continue;
                foreach (int d in offsets)
                    if (baseColor[i+d].a>1) { ring[e++]=i; baseColor[i].a=1; break; }
            }
            while (s<e)
            {
                int end=e;
                for (int j=s; j<end; j++)
                {
                    int i=ring[j],r=0,g=0,b=0,n=0;
                    foreach (int d in offsets)
                    {
                        int k=i+d;
                        var p=baseColor[k];
                        if (p.a<=1)
                        {
                            if (p.a==0 && erase[k]) { ring[e++]=k; baseColor[k].a=1; }
                            continue;
                        }
                        r+=p.r; g+=p.g; b+=p.b; n++;
                    }
                    if (n>0) colors[i]=new Color32((byte)((r+n/2)/n),(byte)((g+n/2)/n),(byte)((b+n/2)/n),255);
                }
                while (s<end) { int i=ring[s++]; baseColor[i]=colors[i]; }
            }
            for (int pass=0; pass<5; pass++)
            for (int j=e-1; j>=0; j--)
            {
                int i=ring[j],r=0,g=0,b=0,n=0;
                foreach(int d in offsets)
                {
                    var p=baseColor[i+d];
                    if (p.a<=1) continue;
                    r+=p.r; g+=p.g; b+=p.b; n++;
                }
                if (n>0) baseColor[i]=new Color32((byte)((r+n/2)/n),(byte)((g+n/2)/n),(byte)((b+n/2)/n),255);
            }
            for (int y=0; y<h; y++)
            for (int x=0; x<w; x++)
            {
                int p=start-y*stride+x, i=(y+1)*width+x+1, j=4*(y*w+x);
                // 受保护的票沿、横幅饰线仍参与背景取样，写回时保留它们的原始值。
                if (glyph[j+3]==1 && glyph[j]==1 && glyph[j+1]==2 && glyph[j+2]==3) continue;
                var bg=baseColor[i];
                if (!erase[i] || bg.a<2) bg=image[p];
                if (erase[i] && l.Mode==40)
                {
                    // 延续同一位置的红底双色网点，字外保留原有肖像和装饰。
                    int dot=(x+l.X+2*(y+l.Y))%3;
                    var ink=dot==0 ? new Color32(204,31,90,255) :
                        dot==1 ? new Color32(223,45,110,255) : new Color32(220,34,104,255);
                    int edge=Math.Min(x+l.X-192,400-x-l.X);
                    if (l.Y>120)
                    {
                        // 小标题两侧沿背面人物的灰蓝网纹走，避免平滑插值把网纹磨成雾面。
                        int tone=((x+l.X)*3+(y+l.Y)*5)%4;
                        int slope=x<100 ? x+y/3 : w-x-y/3+7;
                        int value=(x<100 ? 99 : 83)+tone*8+Math.Min(29,y);
                        byte step=(byte)Math.Min(174,value);
                        var shade=new Color32((byte)(step-9),step,(byte)(step+49),255);
                        bg=Color32.Lerp(bg,shade,.63f);
                        edge=slope-18;
                    }
                    if (edge>0) bg=Color32.Lerp(bg,ink,Math.Min(1,edge/53f));
                }
                if (erase[i] && (l.Mode==37 || l.Mode==38))
                {
                    // 色纸上的网点和格线跟随整张贴纸的坐标。延续两侧发梢的走向。
                    int u=x+l.X, v=y+l.Y;
                    if (l.Mode==37)
                    {
                        bool edge=(u>=56-v*.42 && u<70 && v<=25) ||
                            (u>=84 && u<=96+(v-34)*.35 && v<=49);
                        int band=(u+v+3)%18==0 || (u-v+144)%18==0 ? 17 : 0;
                        if (edge) bg=(u<70 && u < 57-v*.42 || u>=84 && u>95+(v-34)*.35)
                            ? new Color32(17,34,51,255) : new Color32(51,68,102,255);
                        else if (u>=111 && v>=35+(u-110)*.18) bg=new Color32(209,221,237,255);
                        else bg=new Color32((byte)(170+band),(byte)(187+band),204,255);
                    }
                    else if (u>=49 && u<56 && v>=37 && v<=49 && u>=53-Math.Abs(v-42)*.26 && u>=52+Math.Max(0,v-46))
                    {
                        bg=u==53 || v>=48 ? new Color32(36,19,37,255) : new Color32(88,53,84,255);
                    }
                    else
                    {
                        int dot=u%3==0 && v%3==0 ? 17 : 0;
                        bg=new Color32((byte)(204+dot),204,221,255);
                    }
                }
                bg.a=image[p].a;
                int alpha=glyph[j+3]>>1;
                image[p]=alpha==0 ? bg : Color32.Lerp(bg,new Color32(glyph[j],glyph[j+1],glyph[j+2],bg.a),alpha/127f);
            }
        }
    }
}
