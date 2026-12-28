using System;
using UnityEngine;

namespace AliceGearZhCN
{
    /// <summary>在校验过原图指纹的局部区域内，按版式区分文字和底纹。纸张水印、网格和装饰不参与清字。</summary>
    internal static class InkRepair
    {
        static bool Match(Color32 p, int mode)
        {
            int low = Math.Min(p.r, Math.Min(p.g, p.b));
            int high = Math.Max(p.r, Math.Max(p.g, p.b));
            switch (mode)
            {
                case 30: return high >= 130 || low < 25 && high < 50;
                case 6: return high < 177;                              // 资料页正文
                case 7: return high > 119;                                // 黑色标题栏
                case 8: return low < 201;                               // 白底彩字
                case 9: return low > 115 && high-low < 120;              // 彩色姓名牌
                case 10: return low > 147 && high > 208;                // 暗背景高亮字
                case 11: return low > 183;                              // 白色艺术字
                case 12: return high-low > 66 && low < 173;            // 浅底彩色标签
                case 13: return p.g < 172;                              // 绿色圆点称号
                case 14: return p.b < 191;                              // 蓝色圆点称号
                case 15: return p.r < 212;                              // 黄色圆点称号
                case 16: return p.r < 220;                              // 粉色斜纹称号
                case 23: return p.b > 57 || p.g < 161;                 // 黄绿底白字与深色描边
                case 28: return p.r > p.g + 4;                        // 黑板上的粉笔字
                case 24: return high > 168 && low > 48;                // 战斗画面的小字
                default: return false;
            }
        }

        // 仅在旧墨迹下延续四种称号的底纹，不动两端头像、前景图标和徽章外沿。
        static Color32 Weave(int mode, int x, int y, byte alpha)
        {
            // 网点的亮心在横坐标 1、纵坐标 2。压缩后的外圈比中心暗，
            // 左右端还有窄竖光和格线，不能拿一块平色盖掉。
            int u = x & 3, v = y & 3;
            float dot = (u == 1 ? 1f : u == 3 ? .06f : .39f) * (v == 2 ? 1f : v == 3 ? .60f : v == 1 ? .16f : 0f);
            var white = new Color32(255,255,255,alpha);
            if (mode == 13) return Color32.Lerp(new Color32(119,209,110,alpha),white,.50f*dot);
            int dx = Math.Min(Math.Abs(27-x),Math.Abs(252-x));
            float beam = (dx == 0 ? .82f : dx == 1 ? .54f : dx == 2 ? .23f : dx <= 5 ? .08f : 0) *
                Math.Max(0f,1f-Math.Abs(y-20)*.068f);
            float cross = y == 20 ? .76f : y == 21 ? .50f : Math.Abs(y-20) <= 2 ? .12f : .02f;
            Color32 rgb;
            if (mode == 14)
            {
                float t = Math.Min(1f,Math.Abs(140-x)/120f);
                rgb = Color32.Lerp(new Color32(8,68,178,alpha),new Color32(17,107,245,alpha),t);
                rgb = Color32.Lerp(rgb,new Color32(123,216,255,alpha),Math.Min(1f,beam+cross+.34f*dot));
                if (x >= 275) rgb = Color32.Lerp(rgb,white,.20f);
                return rgb;
            }
            if (mode == 15)
            {
                bool grid = (y%9==8 || (x-2)%9==0);
                float t = Math.Min(1f,x/250f);
                rgb = Color32.Lerp(new Color32(255,239,27,alpha),new Color32(255,207,39,alpha),t);
                if (grid) rgb = Color32.Lerp(rgb,new Color32(246,136,2,alpha),.41f);
                rgb = Color32.Lerp(rgb,white,.49f*dot);
            }
            else
            {
                double phase = Math.Abs((x + .565*y + 4.56) % 11.065 - 5.5325);
                rgb = Color32.Lerp(new Color32(255,62,130,alpha),new Color32(255,117,170,alpha),
                    (float)Math.Min(1,Math.Max(0,phase-1)));
                rgb = Color32.Lerp(rgb,white,dot*.34f);
            }
            if (x >= 275) beam = .51f;
            return Color32.Lerp(rgb,white,1-(1-cross)*(1-beam));
        }

        internal static void Draw(ImageLayer layer, Color32[] image, byte[] glyphs, int stride, int height)
        {
            int w = layer.Width, h = layer.Height;
            int origin = (height - layer.Y - 1) * stride + layer.X;
            if (layer.Mode == 25)
            {
                RibbonInk.Clear(layer,image,origin,stride);
                Overlay(image,glyphs,origin,stride,w,h);
                return;
            }
            if (layer.Mode == 22)
            {
                BadgeInk.Blend(layer,image,glyphs,origin,stride);
                return;
            }
            // 专用称号底纹不需要逐像素查找文字。
            if (layer.Mode >= 17 && layer.Mode <= 21)
            {
                BadgeInk.Clear(layer,image,stride,height);
                Overlay(image,glyphs,origin,stride,w,h);
                return;
            }
            var mask = new bool[w*h];
            for (int y = 0; y < h; ++y)
            for (int x = 0; x < w; ++x)
                {
                var p = image[origin-y*stride+x];
                bool title = layer.Mode >= 13 && layer.Mode <= 16;
                bool lightInk = title && Math.Min(p.r,Math.Min(p.g,p.b)) > (layer.Mode == 13 ? 177 : 205) &&
                    (layer.Mode < 15 || (y+layer.Y > 10 || x+layer.X > 100) && (y+layer.Y < 29 || x+layer.X < 205));
                mask[y*w+x] = Match(p, layer.Mode) || lightInk;
            }

            // 把反锯齿过渡像素与标题的暗描边一同排除，防止旧笔画作为新底色扩散。
            int reach = layer.Mode == 30 ? 4 : layer.Mode >= 23 ? 1 : layer.Mode >= 13 ? 2 : layer.Mode == 7 ? 4 : layer.Mode == 10 ? 6 : layer.Mode == 11 ? 4 : 1;
            var seeds = (bool[])mask.Clone();
            for (int y = 0; y < h; ++y)
            for (int x = 0; x < w; ++x)
            {
                if (!seeds[y*w+x]) continue;
                int spread = layer.Mode==6 && w>=600 && h>=180 && x+layer.X>=590 && y+layer.Y>=1030 ? 3 : reach;
                for (int dy = Math.Max(0,y-spread); dy <= Math.Min(h-1,y+spread); ++dy)
                for (int dx = Math.Max(0,x-spread); dx <= Math.Min(w-1,x+spread); ++dx)
                    mask[dy*w+dx] = true;
            }

            if (layer.Mode == 9)
            {
                // 斜姓名牌两端的白纸与字同色。只擦除同一行左右均有色底的文字。
                for (int y = 0; y < h; ++y)
                {
                    for (int x = 0; x < w && mask[y*w+x]; ++x) mask[y*w+x] = false;
                    for (int x = w-1; x >= 0 && mask[y*w+x]; --x) mask[y*w+x] = false;
                }
            }
            // 在插画上按列从文字上下取样，不跨过纹理边界或改动原透明度。
            // 字框内的图标保留区。透明像素中的专用标记不携带原图数据。
            bool Protected(int i) => glyphs[i*4+3] == 0 && glyphs[i*4] == 1 &&
                glyphs[i*4+1] == 2 && glyphs[i*4+2] == 3;
            for (int i = 0; i < mask.Length; ++i)
                if (Protected(i)) mask[i] = true;
            if (layer.Mode == 30)
            {
                // 教程暗色半调底。跨过描边，优先在邻近的同相网点上取样，避开原字和圆形高亮。
                for (int y = 0; y < h; ++y)
                for (int x = 0; x < w; ++x)
                {
                    int i = y*w+x;
                    if (!mask[i] || Protected(i)) continue;
                    int pos = origin-y*stride+x;
                    for (int d = 3; d < Math.Max(w,h); d += 3)
                    {
                        int delta;
                        if (y >= d && !mask[i-d*w]) delta = d*stride;
                        else if (y+d < h && !mask[i+d*w]) delta = -d*stride;
                        else if (x >= d && !mask[i-d]) delta = -d;
                        else if (x+d < w && !mask[i+d]) delta = d;
                        else continue;
                        var sample = image[pos+delta];
                        sample.a = image[pos].a;
                        image[pos] = sample;
                        break;
                    }
                }
            }
            else if (layer.Mode >= 13 && layer.Mode <= 16)
            {
                bool frame = layer.Mode == 15 || layer.Mode == 16;
                for (int v = 0; v < h; ++v)
                for (int u = 0; u < w; ++u)
                {
                    int x = u+layer.X, y = v+layer.Y;
                    if (x > 277 || y < 5 || y > 34) continue;
                    // 280×40 称号圆角中心位于 (260,19.5)。外圈和内侧亮边不属于字形。
                    if (x > 259 && (x-260)*(x-260)+(y-19.5)*(y-19.5) > 17.25*17.25) continue;
                    // 末端最多有三列字边压住圆框，只有偏离框线色的墨迹才清。
                    if (x >= 275)
                    {
                        if (y < 10 || y >= 30) continue;
                        int target = origin-v*stride+u;
                        var oldEdge = image[target];
                        if (oldEdge.a < 250) continue;
                        int dy = Math.Abs(20-y);
                        int limit = 277 - Math.Max(0,dy-4)/2;
                        if (x > limit) continue;
                        bool remnant = layer.Mode == 13 ? oldEdge.g<170 || oldEdge.b>=215 :
                            layer.Mode == 14 ? oldEdge.b<180 || oldEdge.r>180 :
                            oldEdge.r < 210 || (oldEdge.g < (layer.Mode==15 ? 150 : 90)) || oldEdge.b > 237;
                        if (remnant && mask[v*w+u])
                            image[target] = Weave(layer.Mode,x,y,oldEdge.a);
                        continue;
                    }
                    if (x >= 246 && x <= 257 && layer.Mode!=13)
                    {
                        var px = image[origin-v*stride+u];
                        if (!mask[v*w+u] || !seeds[v*w+u] &&
                            (layer.Mode == 14 ? px.r < 166 && px.b >= 201 : px.r>=228 && px.g>=(layer.Mode==15 ? 185:80) && px.b < (layer.Mode==15?204:208) && px.g<213))
                            continue;
                    }
                    if (!mask[v*w+u] && !seeds[v*w+u])
                    {
                        var old = image[origin-v*stride+u];
                        if (Math.Min(old.r,Math.Min(old.g,old.b)) < 232 || frame &&
                            ((x <= 100 && y <= 10) || (x >= 208 && y >= 29))) continue;
                    }
                    int pos = origin-v*stride+u;
                    var p = image[pos];
                    if (frame)
                    {
                        // 白色上下折边和两个三角开孔都是底图的一部分。仅清除压住边线的文字。
                        bool pink = layer.Mode == 16;
                        if (x >= 274 && (y < 12 || y >= 29)) continue;
                        if (x <= 94-2*y && y <= 9)
                        {
                            if (p.r < 239 || p.g < 208 || y == 9 && p.r > 200)
                                image[pos] = y == 9 || x >= 93-2*y ? new Color32(149,109,63,p.a) : new Color32(255,255,255,p.a);
                            continue;
                        }
                        if (x >= 210+2*Math.Max(0,y-30) && x < 274-(y-30) && y >= 29)
                        {
                            if (y == 29 || y == 30)
                                image[pos] = y == 29 ? new Color32(181,138,85,p.a) : new Color32(152,110,61,p.a);
                            else if (p.r < 240 || p.b < 216)
                                image[pos] = new Color32(255,255,255,p.a);
                            continue;
                        }
                        if (y <= 10 && x >= 82 && x <= 100 && Math.Abs(x-92) <= (y-5)*2)
                        {
                            if (Math.Abs(x-92) < (y-6)*2 && y <= 9) image[pos] = new Color32(255,255,255,p.a);
                            else image[pos] = new Color32(147,104,50,p.a);
                            continue;
                        }
                        if (y == 5 && pink && x > 93 || y >= 33 && (pink || x >= 205)) continue;
                        if (y > 33 || y >= 31 && x >= 210) continue;
                    }
                    if (p.a == 255) image[pos] = Weave(layer.Mode,x,y,p.a);
                }
            }
            else if (layer.Mode == 10 || layer.Mode == 11)
            {
                for (int x = 0; x < w; ++x)
                for (int y = 0; y < h; ++y)
                {
                    if (!mask[y*w+x]) continue;
                    int top = y-1;
                    while (y < h && mask[y*w+x]) ++y;
                    int bottom = y;
                    if (top < 0 && layer.Y == 0) continue;
                    if (bottom == h && layer.Y+h == height) continue;
                    for (int v = top+1; v < bottom; ++v)
                    {
                        if (Protected(v*w+x)) continue;
                        int k = origin+x-v*stride;
                        int a = Math.Min(v-top,layer.Y+top);
                        int b = Math.Min(bottom-v,height-1-layer.Y-bottom);
                        int near = top - Math.Min(a,4);
                        int far = bottom + Math.Min(b,4);
                        if (near < 0 || mask[near*w+x]) near = top;
                        if (far >= h || mask[far*w+x]) far = bottom;
                        var bg = Color32.Lerp(image[origin+x-near*stride],image[origin+x-far*stride],(v-top)/(float)(bottom-top));
                        bg.a = image[k].a;
                        image[k] = bg;
                    }
                }
            }
            else
            // 每行只参考原本没有墨迹的两端。先完成整层清字，再绘制中文，防止把新字当作背景采样。
            for (int y = 0; y < h; ++y)
            {
                int row = origin-y*stride;
                for (int x = 0; x < w; ++x)
                {
                    if (!mask[y*w+x]) continue;
                    int start = x;
                    while (x < w && mask[y*w+x]) ++x;
                    int left = start - 1, right = x;
                    if (left < 0 && right == w && layer.Mode != 23 && layer.Mode != 7) continue;
                    if (left < 0 && right == w) { left = 0; right = w-1; }
                    var a = image[row+(left < 0 ? right : left)];
                    var b = image[row+(right == w ? left : right)];
                    for (int u = start; u < x; ++u)
                    {
                        if (Protected(y*w+u)) continue;
                        if (layer.Mode==6 && w>=600 && h>=180 && u>=440 && y+layer.Y>=1050)
                        {
                            // 资料页的淡色图章在黑色正文下面。未被正文遮住的红灰色印泥保留原像素；
                            // 文字与印章相交，只从局部最近的空隙补纸纹。
                            int dst=row+u;
                            var old=image[dst];
                            bool Stamp(Color32 c) => c.r>=214 && c.g>=193 && c.b>=193 && c.r>=c.g+9;
                            if (Stamp(old) || old.r>231 && old.g>226 && old.b>226) continue;
                            bool found=false;
                            for (int k=1; k<=22 && !found; k++)
                            for (int j=-1;j<=1 && !found;j++)
                            for (int i=-1;i<=1;i++)
                            {
                                int sx=u+i*k, sy=y+j*k;
                                if (sx<0 || sy<0 || sx>=w || sy>=h || mask[sy*w+sx]) continue;
                                var paper=image[origin+sx-sy*stride];
                                if (!Stamp(paper) && (paper.r<225 || paper.g<219 || paper.b<219)) continue;
                                image[dst]=paper;
                                found=true;
                                break;
                            }
                            if (found) continue;
                        }
                        var bg = Color32.Lerp(a,b,(u-left)/(float)(right-left));
                        if (layer.Mode == 7 && w >= 300)
                        {
                            // 说明条底图透出地图与人物，浅字下只延续相邻暗色底纹，不把某一行轮廓拉宽。
                            int count=0, red=0, green=0, blue=0;
                            for (int distance=2; distance<=36 && count<5; distance+=2)
                            for (int dy=-1; dy<=1; dy++)
                            for (int dx=-1; dx<=1; dx++)
                            {
                                if (dy==0 && dx==0) continue;
                                int sy=y+distance*dy, sx=u+distance*dx;
                                if (sx<0 || sy<0 || sx>=w || sy>=h || mask[sy*w+sx]) continue;
                                var c=image[origin+sx-sy*stride];
                                if (Math.Max(c.r,Math.Max(c.g,c.b))>90) continue;
                                red+=c.r; green+=c.g; blue+=c.b; count++;
                            }
                            if (count>0)
                            {
                                int noise=((u*157+y*29+u*y*3)&7)-3;
                                byte Channel(int v) => (byte)Math.Max(0, v/count+noise);
                                bg=new Color32(Channel(red),Channel(green),Channel(blue),255);
                            }
                        }
                        else if (layer.Mode == 6 || layer.Mode == 7 || layer.Mode == 8 || layer.Mode == 23)
                        {
                            // RGB565 资料页有固定周期的抖色，用同一列的无字样本接回纸纹。
                            for (int k = 8; k <= 48; k += 8)
                            {
                                if (y >= k && !mask[(y-k)*w+u]) { bg = image[row+u+k*stride]; break; }
                                if (y+k < h && !mask[(y+k)*w+u]) { bg = image[row+u-k*stride]; break; }
                            }
                        }
                        bg.a = image[row+u].a;
                        image[row+u] = bg;
                    }
                }
            }
            Overlay(image,glyphs,origin,stride,w,h);
        }

        static void Overlay(Color32[] image, byte[] glyphs, int origin, int stride, int w, int h)
        {
            for (int y = 0; y < h; ++y)
            for (int x = 0; x < w; ++x)
            {
                int s = (y*w+x)*4, dst = origin-y*stride+x;
                if (glyphs[s+3] == 0) continue;
                var fg = new Color32(glyphs[s],glyphs[s+1],glyphs[s+2],image[dst].a);
                image[dst] = Color32.Lerp(image[dst],fg,glyphs[s+3]/255f);
            }
        }
    }
}
