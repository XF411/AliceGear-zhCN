using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using HarmonyLib;

namespace AliceGearZhCN
{
    /// <summary>逐个装补丁并自检：缺哪个记哪个，其余照常工作。</summary>
    internal sealed class HookSet
    {
        const BindingFlags Own = BindingFlags.Instance | BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly;

        readonly Harmony harmony;
        readonly Assembly game;
        readonly List<string> groups = new List<string>();
        readonly Dictionary<string, int> ok = new Dictionary<string, int>(), total = new Dictionary<string, int>();
        public readonly List<string> Problems = new List<string>();

        public HookSet(Harmony harmony, Assembly game) { this.harmony = harmony; this.game = game; }

        /// <summary>游戏类型里某个名字的全部重载。</summary>
        public List<MethodBase> Find(string type, string method) =>
            (game.GetType(type)?.GetMethods(Own) ?? new MethodInfo[0]).Where(m => m.Name == method).ToList<MethodBase>();

        /// <summary>方法里的匿名函数和协程。编译后是名字以 &lt;方法名&gt; 开头的方法或嵌套类，和 tools/agzh/dotnet.py 的认法一致。</summary>
        public IEnumerable<MethodBase> Inner(string type, string method)
        {
            var t = game.GetType(type);
            if (t == null) return new MethodBase[0];
            var tag = "<" + method + ">";
            return new[] { t }.Concat(t.GetNestedTypes(Own).Where(n => n.Name[0] == '<'))
                .SelectMany(n => n.GetMethods(Own).Where(m => m.Name.StartsWith(tag, StringComparison.Ordinal) || n.Name.StartsWith(tag, StringComparison.Ordinal)))
                .Where(m => m.GetMethodBody() != null);
        }

        /// <summary>targets 少于 expected 就算缺。patch 是本插件里的补丁方法。</summary>
        public void Add(string group, string label, int expected, IList<MethodBase> targets,
            HarmonyMethod prefix = null, HarmonyMethod postfix = null, HarmonyMethod transpiler = null)
        {
            if (!total.ContainsKey(group)) { groups.Add(group); ok[group] = total[group] = 0; }
            total[group] += Math.Max(expected, targets.Count);
            if (targets.Count < expected) Problems.Add($"{group}：{label} 应有 {expected} 处，只找到 {targets.Count} 处");
            foreach (var t in targets)
                try { harmony.Patch(t, prefix, postfix, transpiler); ok[group]++; }
                catch (Exception e) { Problems.Add($"{group}：{label} 装不上：{e.GetBaseException().Message}"); }
        }

        public override string ToString() => string.Join("，", groups.Select(g => $"{g} {ok[g]}/{total[g]}").ToArray());
    }
}
