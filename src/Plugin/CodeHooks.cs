using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Reflection.Emit;
using HarmonyLib;

namespace AliceGearZhCN
{
    /// <summary>写死在代码里、玩家看得到的日文。只改白名单里的方法，其余日文字面量多半是日志或逻辑用的键。</summary>
    internal static class CodeHooks
    {
        // 不在消息表里的日文：在取值的方法里，把这个调用的返回值换成译文
        static readonly (string where, string call)[] Calls =
        {
            ("AreaManager::setup", "getString"), // battleDefines 的 areaClearMessage
            ("Pages.Frame.QuestTop.SubPages.FrontierMap.InfoUI.MarchInfo::setDifficultyLabel", "get_Item"), // march_map.difficultLabel
            ("Pages.Frame.QuestTop.SubPages.FrontierMap.Windows.MarchEditWin.Body::refreshDifficulty", "get_Item"),
        };

        static readonly Dictionary<MethodBase, string> where = new Dictionary<MethodBase, string>(), calls = new Dictionary<MethodBase, string>();

        public static void Install(HookSet hooks)
        {
            foreach (var w in Whitelist()) Patch(hooks, w, nameof(ReplaceLiterals));
            foreach (var (w, call) in Calls) Patch(hooks, w, nameof(WrapCalls), call);
        }

        /// <summary>tools/agzh/literals.txt，编译时嵌进来，和提取工具用同一份。每行一个 类型::方法。</summary>
        static IEnumerable<string> Whitelist()
        {
            using (var r = new StreamReader(typeof(CodeHooks).Assembly.GetManifestResourceStream("literals.txt")))
                for (string line; (line = r.ReadLine()) != null;)
                    if (line.Contains("::") && line[0] != '#') yield return line.Trim();
        }

        static void Patch(HookSet hooks, string w, string transpiler, string call = null)
        {
            int sep = w.IndexOf("::");
            string type = w.Substring(0, sep), method = w.Substring(sep + 2);
            var found = hooks.Find(type, method);
            if (call == null) found.AddRange(hooks.Inner(type, method).Where(HasJapanese));
            foreach (var m in found) { where[m] = "l:" + w; calls[m] = call; }
            hooks.Add("代码文字", w, 1, found, transpiler: new HarmonyMethod(typeof(CodeHooks), transpiler));
        }

        static bool HasJapanese(MethodBase m)
        {
            try { return PatchProcessor.GetOriginalInstructions(m).Any(i => i.opcode == OpCodes.Ldstr && Japanese.Any((string)i.operand)); }
            catch (System.Exception) { return true; } // 读不出来就照常去装，装不上会记进自检，不影响别的挂点
        }

        static IEnumerable<CodeInstruction> ReplaceLiterals(IEnumerable<CodeInstruction> code, MethodBase original)
        {
            foreach (var i in code)
            {
                if (i.opcode == OpCodes.Ldstr) i.operand = Translator.Find((string)i.operand, where[original]) ?? i.operand;
                yield return i;
            }
        }

        internal static IEnumerable<CodeInstruction> WrapCalls(IEnumerable<CodeInstruction> code, MethodBase original)
        {
            foreach (var i in code)
            {
                yield return i;
                if (!(i.operand is MethodInfo m) || m.Name != calls[original] || m.ReturnType != typeof(string)) continue;
                yield return new CodeInstruction(OpCodes.Ldstr, where[original]);
                yield return new CodeInstruction(OpCodes.Call, AccessTools.Method(typeof(CodeHooks), nameof(Wrapped)));
            }
        }

        public static string Wrapped(string src, string ctx)
        {
            try { return Translator.Find(src, ctx) ?? src; }
            catch (System.Exception e) { Translator.Error("代码文字", e); return src; }
        }
    }
}
