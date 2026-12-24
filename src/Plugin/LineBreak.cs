using HarmonyLib;

namespace AliceGearZhCN
{
    /// <summary>
    /// 游戏自带的自动换行按日文标点做：全角逗号当数字用，分号、冒号、破折号等可以落在行首。
    /// 只补这两张表缺的中文标点。
    /// </summary>
    internal static class LineBreak
    {
        const string NoHead = "，；：…—％·～";

        public static void Install(HookSet hooks)
        {
            const string type = "UI.AutoLineFeedForUITextEx";
            hooks.Add("换行", "isNums", 1, hooks.Find(type, "isNums"), postfix: new HarmonyMethod(typeof(LineBreak), nameof(IsNums)));
            hooks.Add("换行", "isNoHeadChars", 1, hooks.Find(type, "isNoHeadChars"), postfix: new HarmonyMethod(typeof(LineBreak), nameof(IsNoHead)));
        }

        static void IsNums(char __0, ref bool __result) { if (__0 == '，') __result = false; }
        static void IsNoHead(char __0, ref bool __result) { if (NoHead.IndexOf(__0) >= 0) __result = true; }
    }
}
