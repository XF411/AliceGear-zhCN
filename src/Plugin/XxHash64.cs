using System;
using System.Text;

namespace AliceGearZhCN
{
    /// <summary>XXH64，seed 0，结果与 Python 的 xxhash.xxh64(原文.encode("utf-8")).intdigest() 相同。</summary>
    internal static unsafe class XxHash64
    {
        const ulong P1 = 11400714785074694791, P2 = 14029467366897019727, P3 = 1609587929392839161,
                    P4 = 9650029242287828579, P5 = 2870177450012600261;

        [ThreadStatic] static byte[] buffer; // 取表可能在子线程，各用各的

        public static ulong Of(string s)
        {
            int max = Encoding.UTF8.GetMaxByteCount(s.Length);
            if (buffer == null || buffer.Length < max) buffer = new byte[Math.Max(max, 1024)];
            return Of(buffer, Encoding.UTF8.GetBytes(s, 0, s.Length, buffer, 0));
        }

        public static ulong Of(byte[] data, int length)
        {
            unchecked
            {
                ulong h;
                int i = 0;
                fixed (byte* p = data) // 空数组时 p 为 null，下面不会读它
                {
                    if (length >= 32)
                    {
                        ulong a = P1 + P2, b = P2, c = 0, d = 0 - P1;
                        for (; i <= length - 32; i += 32)
                        {
                            a = Round(a, *(ulong*)(p + i));
                            b = Round(b, *(ulong*)(p + i + 8));
                            c = Round(c, *(ulong*)(p + i + 16));
                            d = Round(d, *(ulong*)(p + i + 24));
                        }
                        h = Rotl(a, 1) + Rotl(b, 7) + Rotl(c, 12) + Rotl(d, 18);
                        h = (h ^ Round(0, a)) * P1 + P4;
                        h = (h ^ Round(0, b)) * P1 + P4;
                        h = (h ^ Round(0, c)) * P1 + P4;
                        h = (h ^ Round(0, d)) * P1 + P4;
                    }
                    else h = P5;
                    h += (ulong)length;
                    for (; i <= length - 8; i += 8) h = Rotl(h ^ Round(0, *(ulong*)(p + i)), 27) * P1 + P4;
                    if (i <= length - 4) { h = Rotl(h ^ *(uint*)(p + i) * P1, 23) * P2 + P3; i += 4; }
                    for (; i < length; i++) h = Rotl(h ^ p[i] * P5, 11) * P1;
                }
                h = (h ^ h >> 33) * P2;
                h = (h ^ h >> 29) * P3;
                return h ^ h >> 32;
            }
        }

        static ulong Round(ulong acc, ulong input) => unchecked(Rotl(acc + input * P2, 31) * P1);
        static ulong Rotl(ulong x, int n) => x << n | x >> 64 - n;
    }
}
