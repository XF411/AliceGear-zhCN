using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using HarmonyLib;
using UnityEngine;
using UnityEngine.UI;

namespace AliceGearZhCN
{
    /// <summary>主数据消息表、剧情、prefab 文字，以及剧本字节码常量里会显示出来的那几类。</summary>
    internal static class TextHooks
    {
        static readonly string[] MessageTables =
        {
            "MsgPackTable.System_MessageTableAccessorBase", "MsgPackTable.Voice_Gallery_Actress_MessageTableAccessorBase",
            "MsgPackTable.Chara_Another_MessageTableAccessorBase", "MsgPackTable.Fishing_MessageTableAccessorBase",
            "MsgPackTable.Experience_Center_MessageTableAccessorBase", "MsgPackTable.Error_MessageTableAccessorBase",
            "JsonTable.JSON_MessageTableAccessorBase",
        };

        // 收剧本常量并显示出来的函数，和文字是第几个参数。同一张常量表里还有大量逻辑用的日文，不能在取值处替换
        static readonly (string type, string method, int arg)[] ScriptTexts =
        {
            ("Scenario.ScenarioPlayer", "playEffectiveTitle", 1), // 地名标题
            ("Scenario.ScenarioPlayer", "msgAddVariable", 1),     // 填进 <var> 的内容
            ("Scenario.ScenarioPlayer", "setTVShowMessage", 2),   // 电视字幕
            ("Scenario.MiniGame.Base", "setMsg", 1),              // 小游戏
            ("AreaManager", "showTutorialText", 0),               // 战斗教学提示
        };

        static readonly Dictionary<MethodBase, int> textArg = new Dictionary<MethodBase, int>();
        static readonly Dictionary<Type, FieldInfo> tableName = new Dictionary<Type, FieldInfo>();
        static readonly AccessTools.FieldRef<Text, string> rawText = AccessTools.FieldRefAccess<Text, string>("m_Text");
        static readonly HashSet<int> enabledOnce = new HashSet<int>();
        static PropertyInfo argStr;

        public static void Install(HookSet hooks, Assembly game)
        {
            foreach (var t in MessageTables) AddTable(hooks, t, "getJp");
            AddTable(hooks, "MsgPackTable.Count_DownTableAccessorBase", "getRwdWinMessage");

            hooks.Add("剧情", "getMessage", 1, hooks.Find("Common.KiteScript.AliceKitePlayer+MessageLocalizer", "getMessage"), postfix: Hook(nameof(Scenario)));

            argStr = game.GetType("ScrArg")?.GetProperty("Str");
            foreach (var (type, method, arg) in ScriptTexts)
            {
                var found = argStr == null ? new List<MethodBase>() : hooks.Find(type, method);
                foreach (var m in found) textArg[m] = arg;
                hooks.Add("剧本常量", type + "." + method, 1, found, prefix: Hook(nameof(ScriptText)));
            }

            hooks.Add("界面固定文字", "Text.OnEnable", 1, new[] { AccessTools.Method(typeof(Text), "OnEnable") }, postfix: Hook(nameof(TextEnabled)));
        }

        static void AddTable(HookSet hooks, string type, string method)
        {
            var all = hooks.Find(type, method);
            var byName = all.Where(m => m.GetParameters()[0].ParameterType == typeof(string)).ToList();
            hooks.Add("消息表", type + "." + method + "(string)", 1, byName, postfix: Hook(nameof(MessageByName)));
            hooks.Add("消息表", type + "." + method + "(uint)", 1, all.Except(byName).ToList(), postfix: Hook(nameof(MessageByHash)));
        }

        static HarmonyMethod Hook(string name) => new HarmonyMethod(typeof(TextHooks), name);

        // ---- 主数据
        static void MessageByName(object __instance, string __0, ref string __result)
        {
            // 排序用的读音，不显示；有一百多条和显示用的文字相同，翻了会打乱排序
            if (__0 != null && __0.IndexOf("_READING_", StringComparison.Ordinal) < 0) Message(__instance, __0, 0, ref __result);
        }

        static void MessageByHash(object __instance, uint __0, ref string __result) => Message(__instance, null, __0, ref __result);

        static void Message(object table, string key, uint crc, ref string result)
        {
            try
            {
                if (!Japanese.Any(result)) return;
                if (key != null) crc = GameCrc32.Of(key);
                var ctx = Translator.NeedCtx('m', crc) ? "m:" + TableName(table) + ":" + crc.ToString("x8") : null;
                result = Translator.Find(result, ctx) ?? result;
            }
            catch (Exception e) { Translator.Error("消息表", e); }
        }

        /// <summary>表名在基类的私有字段 fileName_ 里，形如 system_message.json。</summary>
        static string TableName(object table)
        {
            FieldInfo f;
            lock (tableName)
                if (!tableName.TryGetValue(table.GetType(), out f)) tableName[table.GetType()] = f = AccessTools.Field(table.GetType(), "fileName_");
            var name = (f?.GetValue(table) as string ?? "?").Replace(".json", "");
            return name == "count_down" ? "count_down.rwdWinMessage" : name; // 普通数据表要带列名
        }

        // ---- 剧情
        static void Scenario(string __0, int __1, ref string __result)
        {
            try
            {
                if (!Japanese.Any(__result)) return;
                __result = Translator.Find(__result, Translator.NeedCtx('s', (uint)__1) ? "s:" + __0 + ":" + __1 : null) ?? __result;
            }
            catch (Exception e) { Translator.Error("剧情", e); }
        }

        // ---- 剧本常量。参数对象每次调用前都会重新填，直接改它不影响别处
        static void ScriptText(MethodBase __originalMethod, object __instance, object[] __args)
        {
            try
            {
                var arg = __args[textArg[__originalMethod]];
                var src = argStr.GetValue(arg, null) as string;
                if (!Japanese.Any(src)) return;
                var ctx = Translator.NeedCtx('c') ? "c:" + ScriptName(__instance) : null;
                var zh = Translator.Find(src, ctx) ?? JoinedTitle(src, ctx);
                if (zh != null) argStr.SetValue(arg, zh, null);
            }
            catch (Exception e) { Translator.Error("剧本常量", e); }
        }

        /// <summary>有的地名是“常量 + 文本表里的后缀”拼的（喫茶店 + ・店内），传进来时后缀已经翻好，只剩前半段。</summary>
        internal static string JoinedTitle(string src, string ctx)
        {
            var dots = new[] { '・', '·' };
            for (int i = src.LastIndexOfAny(dots); i > 0 && !Japanese.Kana(src.Substring(i)); i = src.LastIndexOfAny(dots, i - 1))
            {
                var head = Translator.Find(src.Substring(0, i), ctx);
                if (head != null) return head + src.Substring(i);
            }
            return null;
        }

        /// <summary>剧情播放器有 CurrentScriptId；小游戏和战斗场景要顺着 player_ 找。</summary>
        internal static string ScriptName(object o)
        {
            for (int i = 0; i < 3 && o != null; i++)
            {
                var p = o.GetType().GetProperty("CurrentScriptId") ?? o.GetType().GetProperty("ScriptName");
                if (p != null) return p.GetValue(o, null) as string ?? "?";
                o = AccessTools.Field(o.GetType(), "player_")?.GetValue(o);
            }
            return "?";
        }

        // ---- prefab 里写死的文字。只看第一次启用，而且只认提取到的那几十条：别的多半是代码填的内容，比如玩家的名字
        static void TextEnabled(Text __instance)
        {
            try
            {
                if (!enabledOnce.Add(__instance.GetInstanceID())) return;
                var src = rawText(__instance);
                if (!Japanese.Any(src)) return;
                var zh = Translator.Find(src, Translator.NeedCtx('p') ? "p:" + Path(__instance.transform) : null, prefabOnly: true);
                if (zh == null || zh == src) return;
                var input = __instance.GetComponentInParent<InputField>();
                if (input != null && input.textComponent == __instance) return; // 玩家输入的内容不翻
                __instance.text = zh;
            }
            catch (Exception e) { Translator.Error("界面固定文字", e); }
        }

        public static string Path(Transform t)
        {
            var s = t.name;
            while ((t = t.parent) != null) s = t.name + "/" + s;
            return s.Replace("(Clone)", "");
        }
    }

    /// <summary>游戏自己的 CRC32：每个字符只取低 8 位，含全角字符的键和标准算法不同。</summary>
    internal static class GameCrc32
    {
        static readonly uint[] table = Build();

        static uint[] Build()
        {
            var t = new uint[256];
            for (uint i = 0; i < 256; i++)
            {
                uint c = i;
                for (int k = 0; k < 8; k++) c = (c & 1) != 0 ? 0xEDB88320 ^ c >> 1 : c >> 1;
                t[i] = c;
            }
            return t;
        }

        public static uint Of(string s)
        {
            if (string.IsNullOrEmpty(s)) return 0;
            uint c = uint.MaxValue;
            foreach (var ch in s) c = table[(c ^ ch) & 0xFF] ^ c >> 8;
            return ~c;
        }
    }
}
