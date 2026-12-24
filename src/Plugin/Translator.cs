using System;
using System.Collections.Generic;
using System.Linq;

namespace AliceGearZhCN
{
    /// <summary>查找顺序：denylist → overrides（按 ctx）→ 主表（按原文哈希）。</summary>
    internal static class Translator
    {
        public static TextPack Pack = new TextPack();
        public static DiagLog Missing; // 诊断模式才有
        public static Action<string> LogError = _ => { };

        static readonly HashSet<string> reported = new HashSet<string>();

        /// <summary>拼 ctx 要分配字符串，用不到就不拼。</summary>
        public static bool NeedCtx(char kind) => Missing != null || Pack.HasCtx(kind);
        public static bool NeedCtx(char kind, uint id) => Missing != null || Pack.HasCtx(kind, id);

        /// <summary>没有译文时返回 null。ctx 的首字母是类别；不需要 ctx 时传 null。prefabOnly：主表里只认预制体的文字。</summary>
        public static string Find(string src, string ctx, bool prefabOnly = false)
        {
            if (!Japanese.Any(src)) return null;
            ulong h = XxHash64.Of(src);
            if (ctx != null && Pack.HasCtx(ctx[0]))
            {
                var keys = Keys(ctx, h).ToList();
                if (keys.Any(Pack.Deny.Contains)) return null;
                foreach (var k in keys) if (Pack.Overrides.TryGetValue(k, out var special)) return special;
            }
            var zh = prefabOnly && !Pack.Prefab.Contains(h) ? null : Pack.Find(h);
            // p、c 会反复收到已经翻好的中文，只有还带假名的才算漏翻
            if (zh == null && ctx != null && Missing != null && (ctx[0] != 'p' && ctx[0] != 'c' || Japanese.Kana(src)))
                Missing.Add(ctx, h, src);
            return zh;
        }

        /// <summary>同一处在 overrides、denylist 里可以有的写法，从最具体的开始。</summary>
        static IEnumerable<string> Keys(string ctx, ulong h)
        {
            char kind = ctx[0];
            if (kind == 'c' || kind == 'l') yield return ctx + ":" + h.ToString("x16"); // 一处有多条，可以只管其中一条
            yield return ctx;
            if (kind != 'p') yield break;
            // 提取工具只知道预制体内部的路径，运行时前面还有场景里的上级物体
            for (int i; (i = ctx.IndexOf('/')) > 0;) yield return ctx = "p:" + ctx.Substring(i + 1);
        }

        /// <summary>补丁里出错只记一次，画面照旧显示日文。</summary>
        public static void Error(string where, Exception e)
        {
            lock (reported) if (!reported.Add(where)) return;
            LogError(where + " 出错，这里保持日文：" + e);
        }
    }

    internal static class Japanese
    {
        /// <summary>有没有假名或汉字，范围和 tools/agzh/text.py 的 JP 相同。没有的一律原样，网页通信用的前缀、资源名靠这条挡住。</summary>
        public static bool Any(string s)
        {
            if (s != null)
                foreach (var c in s)
                    if (IsKana(c) || c >= 0x3400 && c <= 0x4DBF || c >= 0x4E00 && c <= 0x9FFF || c >= 0xF900 && c <= 0xFAFF || c == '々' || c == '〆') return true;
            return false;
        }

        public static bool Kana(string s)
        {
            if (s != null) foreach (var c in s) if (IsKana(c)) return true;
            return false;
        }

        // 不算中点、长音符：中文里也会用
        static bool IsKana(char c) => c >= 0x3041 && c <= 0x3096 || c >= 0x30A1 && c <= 0x30FA || c >= 0xFF66 && c <= 0xFF9F;
    }
}
