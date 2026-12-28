using System.IO;
using UnityEngine;
using static AliceGearZhCN.Tests.Program;

namespace AliceGearZhCN.Tests
{
    /// <summary>补底：照抄、摊开接缝、平滑接过来，三种补法各自怎么处理透明度，以及坏数据要拒绝。</summary>
    internal static class Patches
    {
        const int W = 24, H = 16;

        static Color32[] Picture()
        {
            var p = new Color32[W*H];
            for (int y = 0; y < H; y++)
            for (int x = 0; x < W; x++)
                p[(H-1-y)*W+x] = new Color32((byte)(40+4*x), (byte)(60+6*y), (byte)(x%4*20), (byte)(200+2*x));
            return p;
        }

        // 在 x、y 起的一块上写同一种补法。
        static byte[] Map(int w, int h, int kind, int dx, int dy)
        {
            var map = new byte[4*w*h];
            int bits = kind == 3 ? 0 : dx+2048 | dy+2048 << 12;
            for (int i = 0; i < map.Length; i += 4)
            {
                map[i] = (byte)bits;
                map[i+1] = (byte)(bits >> 8);
                map[i+2] = (byte)(bits >> 16);
                map[i+3] = (byte)kind;
            }
            return map;
        }

        static Color32 At(Color32[] p, int x, int y) => p[(H-1-y)*W+x];

        // 原来的字：一块和周围不搭的颜色，擦完不许剩。透明度也和周围不同，每格不一样。
        static byte InkAlpha(int x, int y) => (byte)(17*(x-8+4*(y-5)));

        static bool KeepsAlpha(Color32[] p)
        {
            for (int y = 5; y < 9; y++)
            for (int x = 8; x < 12; x++)
                if (At(p, x, y).a != InkAlpha(x, y)) return false;
            return true;
        }

        static Color32[] Run(byte[] map)
        {
            var p = Picture();
            for (int y = 5; y < 9; y++)
            for (int x = 8; x < 12; x++) p[(H-1-y)*W+x] = new Color32(255, 0, 255, InkAlpha(x, y));
            PatchInk.Draw(8, 5, 4, 4, p, map, W, H);
            return p;
        }

        internal static void Run()
        {
            var truth = Picture();
            var copy = Run(Map(4, 4, 1, 4, 0));
            Check("照抄右边四格，透明度一起抄", At(copy, 8, 5).Equals(At(truth, 12, 5)) && At(copy, 11, 8).Equals(At(truth, 15, 8)));
            Check("没擦的地方不动", At(copy, 7, 5).Equals(At(truth, 7, 5)) && At(copy, 12, 8).Equals(At(truth, 12, 8)));

            // 渐变底平移以后差一个常数，摊开接缝就该回到原样。
            var seam = Run(Map(4, 4, 2, 4, 0));
            bool near = true;
            for (int y = 5; y < 9; y++)
            for (int x = 8; x < 12; x++)
            {
                Color32 a = At(seam, x, y), b = At(truth, x, y);
                near &= Mathf.Abs(a.r-b.r) <= 2 && Mathf.Abs(a.g-b.g) <= 2 && Mathf.Abs(a.b-b.b) <= 2;
            }
            Check("接缝摊开后和原底一致", near);
            Check("摊开接缝时透明度不动", KeepsAlpha(seam));

            var smooth = Run(Map(4, 4, 3, 0, 0));
            Check("平滑接过来不留旧字", Mathf.Abs(At(smooth, 9, 6).r-At(truth, 9, 6).r) <= 6 && At(smooth, 9, 6).g > 80);
            Check("平滑接过来时透明度不动", KeepsAlpha(smooth));

            Throws("取样落在擦掉的地方", Map(4, 4, 1, 1, 0));
            Throws("取样出界", Map(4, 4, 1, 40, 0));
            Throws("补法不认识", Map(4, 4, 4, 4, 0));
        }

        static void Throws(string name, byte[] map)
        {
            try { Run(map); } catch (InvalidDataException) { Check(name, true); return; }
            Check(name + "：应当报错", false);
        }
    }
}
