using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Runtime.Serialization;
using System.Text.RegularExpressions;
using HarmonyLib;
using UnityEngine.EventSystems;
using static AliceGearZhCN.Tests.Program;

namespace AliceGearZhCN.Tests
{
    /// <summary>新版本提示里不用引擎的部分：比版本、翻页、挑出缺的每一版、把发布说明变成普通文字、拆段。不联网。</summary>
    internal static class Updates
    {
        public static void Run()
        {
            Versions(); Reading(); Pages(); Failures(); Notes(); LongNotes(); Breaks(); Assistant(); Probing();
        }

        static void Versions()
        {
            Check("beta.10 比 beta.9 新", ReleaseVersion.Newer("0.1.0-beta.10", "0.1.0-beta.9") && !ReleaseVersion.Newer("0.1.0-beta.9", "0.1.0-beta.10"));
            Check("正式版比同号测试版新", ReleaseVersion.Newer("0.1.0", "0.1.0-beta.11") && !ReleaseVersion.Newer("0.1.0-beta.11", "0.1.0"));
            Check("一样的不算新", !ReleaseVersion.Newer("0.1.0", "0.1.0") && !ReleaseVersion.Newer("0.1.0-beta.9", "0.1.0-beta.9") && !ReleaseVersion.Newer("0.1.0+local", "0.1.0"));
            Check("先比前三段", ReleaseVersion.Newer("0.10.0-alpha.1", "0.9.9") && ReleaseVersion.Newer("1.0.0-alpha.1", "0.2.0"));
            Check("后缀长短和字母", ReleaseVersion.Newer("0.1.0-beta.1.1", "0.1.0-beta.1") && ReleaseVersion.Newer("0.1.0-rc.1", "0.1.0-beta.9") && ReleaseVersion.Newer("0.1.0-beta.x", "0.1.0-beta.9"));
            Same("v 可有可无", "0.1.0-beta.9", ReleaseVersion.FromTag("v0.1.0-beta.9"));
            Same("去掉加号后面的", "0.1.0-beta.9", ReleaseVersion.FromTag("0.1.0-beta.9+1a2b3c"));
            foreach (var tag in new[] { null, "", "latest", "v1.0", "0.1.0-", "版本 0.1.0", "99999999999.0.0" }) Same("认不出的标签 " + tag, null, ReleaseVersion.FromTag(tag));
        }

        static Release Make(string tag, string body = "- 改动", bool prerelease = false, bool draft = false) =>
            new Release { tag_name = tag, published_at = "2026-12-27T04:00:00Z", body = body, prerelease = prerelease, draft = draft };

        static IEnumerable<Release> Betas(int from, int to) => Enumerable.Range(to, from - to + 1).Reverse().Select(i => Make("v0.1.0-beta." + i, "- 第 " + i + " 版的改动", true));

        /// <summary>照接口的样子一页一页给。某一页是 null 就当没取到。返回取过几页。</summary>
        static List<Release> Collect(string current, out int fetched, params string[] pages)
        {
            int count = 0;
            IEnumerator Fetch(int page, Action<string> got)
            {
                count++;
                yield return null;
                if (pages[page - 1] == null) throw new InvalidOperationException("GitHub 返回 403");
                got(pages[page - 1]);
            }
            var list = new UpdateList(current);
            try { for (var steps = list.Collect(Fetch); steps.MoveNext();) { } }
            finally { fetched = count; }
            return list.Newer();
        }

        static string Quote(string s) => s == null ? "null" : "\"" + Regex.Replace(s, "[\"\\\\\0-\x1f]", m => "\\u" + ((int)m.Value[0]).ToString("x4")) + "\"";
        static string Word(bool b) => b ? "true" : "false";

        /// <summary>照真接口的样子写，用不到的字段也带上几个。</summary>
        static string Page(IEnumerable<Release> releases) => "[\n" + string.Join(",\n", releases.Select(r =>
            "{\"url\": \"https:\\/\\/example.invalid\\/1\", \"id\": 281474976710656, \"author\": {\"login\": \"someone\", \"id\": 1, \"site_admin\": false, \"body\": \"不是这个\"}, "
            + $"\"tag_name\": {Quote(r.tag_name)}, \"name\": null, \"draft\": {Word(r.draft)}, \"prerelease\": {Word(r.prerelease)}, \"published_at\": {Quote(r.published_at)}, "
            + "\"assets\": [{\"name\": \"a.zip\", \"tag_name\": \"v9.9.9\", \"size\": 1.5e+3, \"uploader\": {}}, {\"labels\": []}], "
            + $"\"body\": {Quote(r.body)}, \"reactions\": {{\"+1\": 0, \"-1\": -2}}}}")) + "\n]\n";

        static string Tags(IEnumerable<Release> found) => string.Join(" ", found.Select(r => r.Version));

        /// <summary>和游戏里走的是同一段代码。不能在这里换别的读法，不然真游戏里读不出来也发现不了。</summary>
        static void Reading()
        {
            var body = "## 更新内容\r\n- “引号”\"和\\反斜杠\\n\t制表符，😀，{ } [ ] , :";
            var found = Collect("0.1.0-beta.3", out _, Page(new[] { Make("v0.1.0-beta.9", body, true), Make("v0.1.0-beta.8", null, true) }));
            Same("读出版本", "0.1.0-beta.9 0.1.0-beta.8", Tags(found));
            Same("内容一字不差", body, found[0].body);
            Same("没写内容", null, found[1].body);
            Same("发布时间和测试版标记", "2026-12-27T04:00:00Z True False", $"{found[0].published_at} {found[0].prerelease} {found[0].draft}");

            Same("各种转义", "\"\\/\b\f\n\r\t中😀", Json.Parse(" \"\\\"\\\\\\/\\b\\f\\n\\r\\t\\u4e2d\\uD83D\\ude00\" "));
            var map = (Dictionary<string, object>)Json.Parse("{\"a\":[1,-2.5,1e3],\"b\":{},\"c\":[],\"d\":true,\"e\":false,\"f\":null}");
            Same("数字、空的、对错", "1 -2.5 1000 0 0 True False ", string.Join(" ", ((List<object>)map["a"]).Concat(new object[] { ((Dictionary<string, object>)map["b"]).Count, ((List<object>)map["c"]).Count, map["d"], map["e"], map["f"] })));
            foreach (var bad in new[] { "", " ", "[", "[1,]", "[1 2]", "{\"a\"}", "{\"a\":1,}", "{a:1}", "tru", "nul", "\"没写完", "\"\\", "\"\\x\"", "\"\\u12g4\"", "\"\\u+123\"", "1.2.3", "[] []", "<html>", new string('[', 100000) })
            {
                try { Json.Parse(bad); }
                catch (FormatException) { Check("看不懂的", true); continue; }
                Check("应当看不懂：" + bad, false);
            }
        }

        static void Pages()
        {
            // 隔了 30 版，一版不能少，从新到旧
            var found = Collect("0.1.0-beta.3", out int fetched, Page(Betas(33, 1)));
            Same("隔 30 版", string.Join(" ", Enumerable.Range(4, 30).Reverse().Select(i => "0.1.0-beta." + i)), Tags(found));
            Same("一页就够", 1, fetched);
            Check("每版的内容都在", found.All(r => UpdateNotes.Plain(r.body) == "・第 " + r.Version.Split('.').Last() + " 版的改动"));
            Same("接口给的顺序不影响", Tags(found), Tags(Collect("0.1.0-beta.3", out _, Page(Betas(33, 1).OrderBy(r => r.body)))));

            // 翻页
            found = Collect("0.1.0-beta.3", out fetched, Page(Betas(250, 151)), Page(Betas(150, 51)), Page(Betas(50, 1)));
            Same("翻三页", "247 beta.250 beta.4 3", $"{found.Count} {found[0].Version.Substring(6)} {found.Last().Version.Substring(6)} {fetched}");
            Same("翻到当前版本就停", "97 1", $"{Collect("0.1.0-beta.3", out fetched, Page(Betas(100, 1))).Count} {fetched}");
            Same("正好满一页就再翻一页", "100 2", $"{Collect("0.1.0-alpha.1", out fetched, Page(Betas(100, 1)), "[]").Count} {fetched}");
            Same("两页之间重复的只算一次", 120, Collect("0.1.0-alpha.1", out _, Page(Betas(120, 21)), Page(Betas(21, 1))).Count);
            Same("翻满十页", 950, Collect("0.1.0-alpha.1", out _, Enumerable.Range(0, 10).Select(i => Page(Betas(950 - i * 100, Math.Max(1, 851 - i * 100)))).ToArray()).Count);

            // 挑哪些
            var mixed = new[] { Make("v0.3.0-beta.1", prerelease: true), Make("v0.2.1", draft: true), Make("v0.2.0", prerelease: true), Make("0.1.1"), Make("nightly"), Make("v0.1.1-beta.10"), Make("v0.1.1-beta.9"), Make("v0.1.0") };
            Same("正式版不提示测试版", "0.1.1", Tags(Collect("0.1.0", out _, Page(mixed))));
            Same("测试版都提示", "0.3.0-beta.1 0.2.0 0.1.1 0.1.1-beta.10 0.1.1-beta.9 0.1.0", Tags(Collect("0.1.0-beta.3", out _, Page(mixed))));
            Same("已经最新", "", Tags(Collect("0.3.0-beta.1", out _, Page(mixed))));
            Same("一版都没发过", "", Tags(Collect("0.1.0", out _, "[]")));
            Same("日期", DateTimeOffset.Parse("2026-12-27T04:00:00Z").ToLocalTime().ToString("yyyy-MM-dd"), Make("v1.0.0").Date);
            Same("没有日期", "", new Release { tag_name = "v1.0.0" }.Date);
        }

        static void Failures()
        {
            void Fails(string name, int tried, params string[] pages)
            {
                int fetched = 0;
                try { Collect("0.1.0-beta.3", out fetched, pages); }
                catch (Exception) { Same(name, tried, fetched); return; }
                Check(name + "：应当算没查到", false);
            }
            Fails("第一页就没取到", 1, new string[] { null });
            Fails("中间一页没取到，前面的也不算", 2, Page(Betas(250, 151)), null, Page(Betas(50, 1)));
            Fails("返回的是报错", 1, "{\"message\":\"Not Found\",\"status\":\"404\"}");
            Fails("返回的是网页", 1, "<!DOCTYPE html><html></html>");
            Fails("空的", 1, "");
            Fails("半截", 1, "[{\"tag_name\":\"v0.1.0-beta.9\"");
            Fails("后面多出东西", 1, "[] x");
            // 读不出来不能说成没有新版本
            Fails("没有版本号这一项", 1, "[{\"name\":\"v0.1.0-beta.9\",\"body\":\"甲\"}]");
            Fails("版本号不是文字", 1, "[{\"tag_name\":9}]");
            Fails("里面不是一版一版的", 1, "[\"v0.1.0-beta.9\"]");
            Fails("里面是空的", 1, "[null]");
            Fails("十页还没翻到头", 10, Enumerable.Range(0, 11).Select(i => Page(Betas(1200 - i * 100, 1101 - i * 100))).ToArray());
        }

        const string Sum = "2b706bfa1c03e5097b7579ab2093490ca074db871beddcf68ea646a0528f18a1";

        static void Notes()
        {
            void Note(string name, string expected, string body) => Same(name, expected, UpdateNotes.Plain(body));
            const string nothing = "这一版没有写修改内容";
            foreach (var empty in new[] { null, "", " \r\n\r\n ", "## 更新内容", "## 更新内容\n\n## 下载\n看下面", "### SHA-256\n\n- ZIP  " + Sum }) Note("没写", nothing, empty);

            Note("只要“更新内容”那一节", "前言\n\n小标题\n・细项", "先退出游戏。\n\n## 更新内容\r\n\r\n前言\r\n\r\n### 小标题\r\n- 细项\r\n\r\n## 安装\r\n不要这句");
            Note("空行", "甲\n\n小标题\n乙\n\n丙", "\n\n甲\n### 小标题\n\n\n乙\n \n\n\n丙\n\n");
            Note("更高级的标题也算结束", "・甲", "# 0.1.0\n### 更新内容\n* 甲\n# 别的\n- 乙");
            Note("标题写法不同", "・甲", "## **更新内容**： ##\n+ 甲");
            Note("代码块里的不算标题", "```里的标题\n## 更新内容", "~~~\n```里的标题\n## 更新内容\n~~~");
            Note("提到这四个字不算标题", "更新内容见下\n・甲", "更新内容见下\n- 甲");

            // 没有“更新内容”就要整篇，照以前真发过的两版写法
            Note("整篇，去掉校验值小节", "适用于 1.109.1。\n\n曜日活动\n・先核对\n・再出击\n\n其他\n・只补缺少的次数\n\n非官方测试版。",
                "适用于 1.109.1。\n\n### 曜日活动\n\n- 先核对\n- 再出击\n\n### 其他\n\n- 只补缺少的次数\n\n非官方测试版。\n\n### SHA-256\n\n- ZIP  " + Sum + "\n- EXE  " + Sum + "\n");
            Note("没有小节的校验值只去掉那几行", "・解析优先同星成组\n\n请核对下载包 SHA-256。", "- 解析优先同星成组\n\n请核对下载包 SHA-256。\n\n- ZIP  " + Sum + "\n- EXE  " + Sum);
            Note("表格和代码块里的校验值", "・甲", "- 甲\n\n## 下载\n### 校验值\n| 文件 | SHA-256 |\n|---|---|\n| `a.zip` | `" + Sum + "` |\n\n```\n" + Sum.ToUpperInvariant() + "  a.exe\n```");
            Note("小节里还有别的就留着", "下载\n请用新的安装器", "## 下载\n请用新的安装器\nSHA-256 " + Sum);
            Note("“更新内容”里的不动", "・改了 " + Sum, "## 更新内容\n- 改了 " + Sum);
            Note("不是 64 位的不动", Sum + "0", Sum + "0");

            Note("加粗、代码、链接", "・修复闪退：见说明，按 Ctrl+F8，改 a*b*c", "- **修复闪退**：见[说明](https://example.invalid/a_(b) \"标题\")，按 `Ctrl+F8`，改 `a*b*c`");
            Note("套在一起的", "重点 code 和图片", "__重点 `code`__ 和[![图片](a.png)](b)");
            Note("代码里的不动", "**不加粗** [不](是链接) `", "`**不加粗** [不](是链接)` `` ` ``");
            Note("转义", "*星号* [方括号](x) 1.", "\\*星号\\* \\[方括号\\](x) 1\\.");
            Note("嵌套的列表", "・甲\n　・乙\n　　・丙\n1. 序号照旧", "- 甲\n  - 乙\n\t- 丙\n1. 序号照旧");
            Note("认不出的原样", "> 引用\n| 表 | 格 |\n#12 不是标题\n---\n*斜体* ~~删除~~ [没有地址] ![](x.png) 2 ** 3 snake__case__name", "> 引用\n| 表 | 格 |\n#12 不是标题\n---\n*斜体* ~~删除~~ [没有地址] ![](x.png) 2 ** 3 snake__case__name");
            const string tags = "<color=red>红</color> <size=99>大</size> <b>粗</b> <quad> <a href=\"x\">点我</a> <script>alert(1)</script> {0} \\n %s";
            Note("富文本标签只当文字", tags, tags);
            Note("控制字符", "甲乙", "甲\u0001\u0000乙");
        }

        static void LongNotes()
        {
            var lines = Enumerable.Range(0, 3000).Select(i => $"第 {i} 条：{new string('字', i % 40)}").ToArray();
            var text = UpdateNotes.Plain(string.Join("\n", lines.Select(l => "- " + l)));
            Same("三千条一条不少", string.Join("\n", lines.Select(l => "・" + l)), text);
            var parts = UpdateNotes.Split(text);
            Check("每段都不超", parts.Count > 1 && parts.All(p => p.Length > 0 && p.Length <= 2000));
            Same("在换行处拆，接回来一样", text, string.Join("\n", parts));

            text = string.Concat(Enumerable.Repeat("一行就很长😀", 1000));
            parts = UpdateNotes.Split(text);
            Check("一行超长也拆", parts.Count > 1 && parts.All(p => p.Length <= 2000));
            Same("不丢字", text, string.Concat(parts));
            Check("不拆开一个字", parts.All(p => !char.IsLowSurrogate(p[0]) && !char.IsHighSurrogate(p[p.Length - 1])));
            Same("空行留着", "a\n|\nb", string.Join("|", UpdateNotes.Split("a\n\n\nb", 2)));
            Same("短的不拆", 1, UpdateNotes.Split(new string('a', 2000)).Count);

            Same("中文旁边的空格不换行", "按\u00A0Ctrl+F8\u00A0开启 auto mode，再 试".Replace("再 ", "再\u00A0").Replace("开启 ", "开启\u00A0"), UpdateNotes.Pack("按 Ctrl+F8 开启 auto mode，再 试"));
        }

        /// <summary>照引擎的样子每行排满 width 个字就断，再按 BreakBefore 一处处改，返回最后的样子。</summary>
        static string Wrap(string s, int width)
        {
            for (int from = 0; ;)
            {
                var starts = new List<int>();
                for (int i = 0, used = 0; i < s.Length; i++)
                    if (s[i] == '\n') used = 0;
                    else if (used++ == width) { starts.Add(i); used = 1; }
                int at = starts.Where(i => i > from).Select(i => UpdateNotes.BreakBefore(s, i, from)).FirstOrDefault(i => i > 0);
                if (at <= 0) return s;
                s = s.Insert(at, "\n");
                from = at + 1;
            }
        }

        static void Breaks()
        {
            Same("行首不留逗号", "一二三\n四，五六七八", Wrap("一二三四，五六七八", 4));
            Same("连着几个标点", "一二\n三。”四五", Wrap("一二三。”四五", 3));
            Same("不切开单词", "按下\nCtrl+F8开启", Wrap("按下Ctrl+F8开启", 7));
            Same("版本号不切开", "升级到\n0.1.0-beta.9。", Wrap("升级到0.1.0-beta.9。", 14));
            Same("一行放不下的长串没法不切", "见\nhttps://example.invalid/abc", Wrap("见https://example.invalid/abc", 10));
            Same("全是标点也会停", "。。。。。。。。", Wrap("。。。。。。。。", 3));
            Same("本来就好好的不动", "一二三四\n五六", Wrap("一二三四\n五六", 4));
            var text = string.Concat(Enumerable.Range(0, 400).Select(i => "第" + i + "条，改好了“引号”、beta." + i + "；"));
            Same("只加换行，不丢字", text, Wrap(text, 37).Replace("\n", ""));
        }

        // ---- 日常助手。照它插件类的样子搭几个
        sealed class Worker { public bool Busy { get; set; } }
        sealed class Resident { public bool Busy { get; set; } }
        sealed class Strange { public string Busy => "?"; }
        sealed class Old { Worker runner; public Old(Worker r) { runner = r; } }
        sealed class New { Worker runner; Resident helper; public New(Worker r, Resident h) { runner = r; helper = h; } }
        sealed class Renamed { Worker worker = new Worker(); }
        sealed class Changed { Strange runner = new Strange(); }

        static void Assistant()
        {
            Check("旧版助手", !GameScreen.Working(new Old(new Worker())) && GameScreen.Working(new Old(new Worker { Busy = true })));
            Check("新版助手闲着", !GameScreen.Working(new New(new Worker(), new Resident())));
            Check("跑日常或常驻功能在动手都让开", GameScreen.Working(new New(new Worker { Busy = true }, new Resident())) && GameScreen.Working(new New(new Worker(), new Resident { Busy = true })));
            Check("看不出来就当在忙", GameScreen.Working(new Old(null)) && GameScreen.Working(new New(new Worker(), null)) && GameScreen.Working(new Renamed()) && GameScreen.Working(new Changed()));
        }

        /// <summary>窗口挡玩家的点击，不挡助手探路。不经过引擎造一个输入模块，填上它记指针的那张表。</summary>
        static void Probing()
        {
            var module = (StandaloneInputModule)FormatterServices.GetUninitializedObject(typeof(StandaloneInputModule));
            PointerEventData mouse = new PointerEventData(null) { pointerId = -1 }, touch = new PointerEventData(null) { pointerId = 0 }, probe = new PointerEventData(null);
            Same("探路用的编号和鼠标一样，不能靠编号分", mouse.pointerId, probe.pointerId);
            Check("表还没有就都挡", PlayerRaycaster.Own(module, probe));
            AccessTools.Field(typeof(PointerInputModule), "m_PointerData").SetValue(module, new Dictionary<int, PointerEventData> { { -1, mouse }, { 0, touch } });
            Check("玩家的都挡", PlayerRaycaster.Own(module, mouse) && PlayerRaycaster.Own(module, touch));
            Check("别的插件探路不挡", !PlayerRaycaster.Own(module, probe));
            Check("看不出是谁的就挡", PlayerRaycaster.Own(null, probe));
        }
    }
}
