using System;
using HarmonyLib;
using UnityEngine.UI;

namespace AliceGearZhCN
{
    /// <summary>诊断：生成顶点时只读检查，画面上还带假名的文字记下物体路径。能抓到拼接的、服务器下发的文字。</summary>
    internal static class Leftover
    {
        static DiagLog file;
        static readonly AccessTools.FieldRef<Text, string> rawText = AccessTools.FieldRefAccess<Text, string>("m_Text");

        public static void Install(HookSet hooks, DiagLog log)
        {
            file = log;
            hooks.Add("诊断", "Text.OnPopulateMesh", 1, new[] { AccessTools.Method(typeof(Text), "OnPopulateMesh", new[] { typeof(VertexHelper) }) },
                postfix: new HarmonyMethod(typeof(Leftover), nameof(Drawn)));
        }

        static void Drawn(Text __instance)
        {
            try
            {
                var s = rawText(__instance);
                if (!Japanese.Kana(s)) return;
                ulong h = XxHash64.Of(s);
                if (!file.Seen(h)) file.Add("p:" + TextHooks.Path(__instance.transform), h, s);
            }
            catch (Exception e) { Translator.Error("诊断", e); }
        }
    }
}
