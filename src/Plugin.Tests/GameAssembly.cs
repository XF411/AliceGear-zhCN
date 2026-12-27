using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.Serialization;
using HarmonyLib;
using static AliceGearZhCN.Tests.Program;

namespace AliceGearZhCN.Tests
{
    /// <summary>把补丁装到真正的 Assembly-CSharp 上（只在本进程内），不需要引擎的方法直接跑一遍。</summary>
    internal static class GameAssembly
    {
        static Assembly game;

        public static void Run(string dir, string fixtures)
        {
            AppDomain.CurrentDomain.AssemblyResolve += (_, e) =>
            {
                var f = Path.Combine(dir, new AssemblyName(e.Name).Name + ".dll");
                return File.Exists(f) ? Assembly.LoadFrom(f) : null;
            };
            game = Assembly.LoadFrom(Path.Combine(dir, "Assembly-CSharp.dll"));

            var hooks = new HookSet(new Harmony("test"), game);
            var time = System.Diagnostics.Stopwatch.StartNew();
            TextHooks.Install(hooks, game);
            CodeHooks.Install(hooks);
            LineBreak.Install(hooks);
            FontPatcher.Install(hooks, "没有这个文件", _ => { });
            Leftover.Install(hooks, null);
            Console.WriteLine($"挂点自检：{hooks}（{time.ElapsedMilliseconds} ms）");
            // .NET Framework 不肯编译直接调用引擎内部函数的方法，游戏的 Mono 没有这个限制。这几处只能核对“找得到”
            foreach (var p in hooks.Problems)
                if (p.Contains("ECall")) Console.WriteLine("  只核对了存在：" + p.Substring(0, p.IndexOf(" 装不上")));
                else Check(p, false);

            Same("标题和主页要看的都在", "", string.Join("、", GameScreen.Missing));
            Scenario(); Literals(); ScriptTexts(); LineBreaks();
            Startup.Run(fixtures);
        }

        static object Call(object o, string method, params object[] args) => AccessTools.Method(o as Type ?? o.GetType(), method).Invoke(o is Type ? null : o, args);
        static object Blank(string type) => FormatterServices.GetUninitializedObject(game.GetType(type));

        static void Scenario()
        {
            var t = game.GetType("Common.KiteScript.AliceKitePlayer+MessageLocalizer");
            var loc = Activator.CreateInstance(t);
            var table = (IDictionary)AccessTools.Field(t, "localizeTable_").GetValue(loc);
            void Put(int id, string s) => table[GameCrc32.Of("story_test:" + id)] = new Dictionary<uint, string> { { 0, s } };
            Put(1, "こんにちは、\\n世界\\@"); Put(2, "まだ訳していない\\@"); Put(7, "消さない"); Put(8, "SKIP");
            Same("剧情译文", "你好，\\n世界\\@", Call(loc, "getMessage", "story_test", 1));
            Same("剧情没翻到", "まだ訳していない\\@", Call(loc, "getMessage", "story_test", 2));
            Same("剧情黑名单", "消さない", Call(loc, "getMessage", "story_test", 7));
            Same("剧情逻辑串", "SKIP", Call(loc, "getMessage", "story_test", 8));
        }

        static void Literals()
        {
            // 2026-12-22 是星期二
            Same("私信日期", "12月22日（周二）", Call(game.GetType("Common.FollowWin.PrivateMessageElemInfo"), "getDateString", new DateTimeOffset(2026, 12, 22, 0, 0, 0, TimeSpan.Zero)));
            Same("包装的返回值", "测试", CodeHooks.Wrapped("テスト", "l:X::y"));
            var hooks = new HookSet(null, game);
            Check("匿名函数里的文字也找得到", hooks.Inner("Scenario.MiniGame.Volleyball.Body", "playReceve").Concat(hooks.Inner("Pages.Frame.Config.SubPageRoot", "showTopMenu")).Any());
            void Wraps(string type, string method, int count) => Same(type + " 里包装的调用数", count,
                CodeHooks.WrapCalls(PatchProcessor.GetOriginalInstructions(AccessTools.Method(game.GetType(type), method)), AccessTools.Method(game.GetType(type), method))
                    .Count(i => (i.operand as MethodInfo)?.Name == nameof(CodeHooks.Wrapped)));
            Wraps("AreaManager", "setup", 1);
            Wraps("Pages.Frame.QuestTop.SubPages.FrontierMap.InfoUI.MarchInfo", "setDifficultyLabel", 1);
            Wraps("Pages.Frame.QuestTop.SubPages.FrontierMap.Windows.MarchEditWin.Body", "refreshDifficulty", 3); // 另两处取的是编号，不含日文
        }

        static void ScriptTexts()
        {
            var player = Blank("Scenario.ScenarioPlayer");
            var setting = AccessTools.Field(player.GetType(), "messageSetting_");
            setting.SetValue(player, Activator.CreateInstance(setting.FieldType, true));
            var arg = game.GetType("ScrArg");
            Call(player, "msgAddVariable", Activator.CreateInstance(arg, "名前"), Activator.CreateInstance(arg, "テスト"));
            var vars = (IDictionary)AccessTools.Field(setting.FieldType, "variable").GetValue(setting.GetValue(player));
            Same("剧本常量译文，变量名不动", "测试", vars["名前"]);

            // 剧本名：剧情播放器自己有；战斗场景要经过两层 player_
            var request = AccessTools.Field(player.GetType(), "request_");
            var r = FormatterServices.GetUninitializedObject(request.FieldType);
            AccessTools.Field(r.GetType(), "scriptId").SetValue(r, "story_test");
            request.SetValue(player, r);
            Same("剧情的剧本名", "story_test", TextHooks.ScriptName(player));
            object area = Blank("AreaManager"), wrapper = Blank("Common.KiteScript.AliceKitePlayerWrapper"), kite = Blank("Common.KiteScript.AliceKitePlayer");
            AccessTools.Field(kite.GetType(), "scriptName_").SetValue(kite, "battle_test");
            AccessTools.Field(wrapper.GetType(), "player_").SetValue(wrapper, kite);
            AccessTools.Field(area.GetType(), "player_").SetValue(area, wrapper);
            Same("战斗的剧本名", "battle_test", TextHooks.ScriptName(area));
            Same("找不到时", "?", TextHooks.ScriptName(Blank("AreaManager")));
        }

        static void LineBreaks()
        {
            var feed = Blank("UI.AutoLineFeedForUITextEx");
            AccessTools.Field(feed.GetType(), "useJapaneseRule_").SetValue(feed, true);
            var words = (List<string>)Call(feed, "getWordList", "请先完成主线任务，然后领取：奖励……再来一次；好。");
            Check("标点不在词首：" + string.Join("|", words), words.All(w => "，：；…。".IndexOf(w[0]) < 0));
            Same("分词不丢字", "请先完成主线任务，然后领取：奖励……再来一次；好。", string.Concat(words));
        }
    }
}
