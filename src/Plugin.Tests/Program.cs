using System;
using System.IO;
using System.Linq;
using System.Text;
using UnityEngine;

namespace AliceGearZhCN.Tests
{
    /// <summary>
    /// 离线测试，不启动游戏：dotnet run -c Release
    /// --game-asm 目录：另外把补丁真的装到那个目录里的 Assembly-CSharp.dll 上，核对挂点并跑几个不依赖引擎的方法。
    /// --text zh.pack 对照表、--font zhfont.pack：核对打包工具做出来的包，见 PackCheck。
    /// 工具里的 l10n.py hooks 会带齐参数，在游戏自带的 Mono 里跑。
    /// </summary>
    internal static class Program
    {
        static int passed, failed;
        static readonly string dir = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "fixtures");

        static int Main(string[] args)
        {
            Console.OutputEncoding = Encoding.UTF8;
            Translator.LogError = s => Check("补丁不该出错：" + s, false);
            Hashes(); Texts(); Allocations(); Fonts(); Diagnostics(); Patches.Run(); Jobs.Run();
            string Arg(string name, int k = 1) { int i = Array.IndexOf(args, name); return i < 0 ? null : Path.GetFullPath(args[i + k]); }
            if (Arg("--text") != null) PackCheck.Text(Arg("--text"), Arg("--text", 2));
            if (Arg("--images") != null) PackCheck.Images(Arg("--images"));
            if (Arg("--font") != null) PackCheck.Font(Arg("--font"));
            Translator.Pack = TextPack.Load(Path.Combine(dir, "zh.pack"));
            if (Arg("--game-asm") != null) GameAssembly.Run(Arg("--game-asm"), dir);
            else Console.WriteLine("（没给 --game-asm，跳过游戏程序集上的挂点核对）");
            Updates.Run();
            Console.WriteLine($"通过 {passed}，失败 {failed}");
            return failed == 0 ? 0 : 1;
        }

        public static void Check(string name, bool ok)
        {
            if (ok) passed++;
            else { failed++; Console.WriteLine("失败：" + name); }
        }

        public static void Same(string name, object expected, object actual) =>
            Check($"{name}：应为 [{expected}]，实际 [{actual}]", Equals(expected, actual));

        static void Hashes()
        {
            foreach (var line in File.ReadAllLines(Path.Combine(dir, "xxh64.tsv")))
            {
                var p = line.Split('\t');
                var bytes = Enumerable.Range(0, p[1].Length / 2).Select(k => Convert.ToByte(p[1].Substring(k * 2, 2), 16)).ToArray();
                Same("XXH64 长度 " + bytes.Length, p[0], XxHash64.Of(Encoding.UTF8.GetString(bytes)).ToString("x16"));
            }
            Same("游戏 CRC32", 2395922670u, GameCrc32.Of("jp"));
            Same("游戏 CRC32 只取低 8 位", GameCrc32.Of("A" + (char)0x43), GameCrc32.Of("A" + (char)0xFF43));
        }

        static void Texts()
        {
            Check("假名", Japanese.Any("テスト") && Japanese.Any("ﾃｽﾄ") && Japanese.Any("漢字") && Japanese.Any("々") && Japanese.Any("〆"));
            Check("不含日文", !Japanese.Any("sessionId={0}") && !Japanese.Any("★") && !Japanese.Any("") && !Japanese.Any(null));
            Check("中文不算假名", !Japanese.Kana("你好・世界ー") && Japanese.Kana("你好の"));

            Same("空包", null, new TextPack().Find(1));
            Translator.Pack = TextPack.Load(Path.Combine(dir, "zh.pack"));
            Same("条数", 510, Translator.Pack.Count);
            Same("主表", "测试", Translator.Find("テスト", null));
            Same("占位符", "攻击力 {0}", Translator.Find("攻撃力 {0}", null));
            Same("剧情控制符", "你好，\\n世界\\@", Translator.Find("こんにちは、\\n世界\\@", "s:a:1"));
            for (int i = 0; i < 500; i++) Same("例文" + i, "例句" + i, Translator.Find("例文" + i, null));
            Same("没有译文", null, Translator.Find("未登録の文", null));
            Same("空译文当没翻", null, Translator.Find("空の訳", null));
            Same("特例优先于主表", "特别译法", Translator.Find("特例", "m:system_message:0000002a"));
            Same("别处用普通译法", "普通译法", Translator.Find("特例", "m:system_message:0000002b"));
            Same("黑名单", null, Translator.Find("消さない", "s:story_test:7"));
            Same("黑名单只管那一处", "不该出现", Translator.Find("消さない", "s:story_test:8"));
            Check("按类别判断要不要拼 ctx", "mscpl".All(k => Translator.NeedCtx(k)) && !new TextPack().HasCtx('m'));
            Check("编号对得上才拼 ctx", Translator.NeedCtx('m', 0x2a) && !Translator.NeedCtx('m', 0x2b) && Translator.NeedCtx('s', 7) && !Translator.NeedCtx('s', 0x2a));
            Same("界面固定文字", "测试", Translator.Find("テスト", null, prefabOnly: true));
            Same("代码填的内容不当成界面文字", null, Translator.Find("例文1", null, prefabOnly: true));
            Same("特例不受这个限制", "只在这里", Translator.Find("特例", "p:Win/Root/Text", prefabOnly: true));
            Same("只写预制体内部路径也认", "只在这里", Translator.Find("特例", "p:Scene/Canvas/Win/Root/Text"));
            Same("路径按物体名对齐", "普通译法", Translator.Find("特例", "p:Scene/MyWin/Root/Text"));
            Same("整个剧本的常量不翻", null, Translator.Find("特例", "c:script_a"));
            Same("别的剧本照翻", "普通译法", Translator.Find("特例", "c:script_b"));
            Same("拼接的地名", "公园·园内", TextHooks.JoinedTitle("公園·园内", null));
            Same("拼不出来", null, TextHooks.JoinedTitle("駅前・店内", null));
            Same("后半段还是日文就不拼", null, TextHooks.JoinedTitle("公園・まだ日本語", null));

            Throws("包不完整", () => TextPack.Load(Path.Combine(dir, "broken.pack")));
            Throws("拿错了包", () => TextPack.Load(Path.Combine(dir, "zhfont.pack")));
        }

        /// <summary>取表每次刷新界面都要走，译过一次的句子不能再分配内存。</summary>
        static void Allocations()
        {
            GC.Collect();
            int before = GC.CollectionCount(0);
            for (int i = 0; i < 2000000; i++)
                if (Translator.NeedCtx('m', 1) || Translator.Find("例文1", null) == null || Translator.Find("未登録の文", null) != null) Check("查找", false);
            Check("反复查找不触发垃圾回收", GC.CollectionCount(0) - before <= 1);
        }

        static void Throws(string name, Action a)
        {
            try { a(); } catch (IOException) { Check(name, true); return; } catch (InvalidDataException) { Check(name, true); return; }
            Check(name + "：应当报错", false);
        }

#pragma warning disable CS0618
        static void Fonts()
        {
            var pack = FontPack.Load(Path.Combine(dir, "zhfont.pack"));
            Same("图集边长", 64, pack.Size);
            var face = pack.Faces["common_font_0"];
            Check("第二个字体对得上", pack.Faces["common_font_1"].Glyphs[0].X == 40 && pack.Faces["common_font_1"].Pixels[64] == 1);

            // 照着实测的原字体摆：index = 字符码 - 32，“国”已有，另有一个在第二张贴图上的字
            CharacterInfo Old(int code, float u) => new CharacterInfo { index = code - 32, uv = new Rect(u, 0.5f, 0.25f, 0.25f), vert = new Rect(2, -8, 28, -29), width = 32 };
            var old = new[] { Old(' ', 0), Old('は', 0.5f), Old('国', 0.75f), Old('塚', 1.5f) };
            var all = GlyphMerge.Merge(old, face.Glyphs, 64, 0.5f);
            CharacterInfo Get(char c) => all.Single(x => x.index == c - 32);
            Same("同字替换、新字加入", 5, all.Length);
            Check("按 index 排序", all.Select(x => x.index).SequenceEqual(all.Select(x => x.index).OrderBy(x => x)));
            Same("原字形 UV 缩一半", new Rect(0.25f, 0.25f, 0.125f, 0.125f), Get('は').uv);
            Same("第二张贴图不动", old[3].uv, Get('塚').uv);
            Same("新字形 UV", new Rect(0.5f, 0, 30 / 64f, 30 / 64f), Get('国').uv);
            var g = Get('败');
            Same("排版尺寸", "32 2 30 -36 -8", $"{g.advance} {g.minX} {g.maxX} {g.minY} {g.maxY}");
            Same("左下角 UV", new Vector2(0, 33 / 64f), g.uvBottomLeft);
            Same("右上角 UV", new Vector2(28 / 64f, 61 / 64f), g.uvTopRight);
            Check("再并一次不会重复缩放", GlyphMerge.Merge(all, face.Glyphs, 64, 0.5f) == null);

            // 四个角各自都要正好缩一半：引擎的四个角属性互相牵连，逐个改会缩两次
            var turned = Old('は', 0.5f); turned.uv = new Rect(0.5f, 0.75f, 0.25f, -0.125f); turned.flipped = true;
            var half = GlyphMerge.Merge(new[] { Old(' ', 0), turned }, face.Glyphs, 64, 0.5f).Single(x => x.index == 'は' - 32);
            Check("四个角都只缩一次", half.uvBottomLeft == turned.uvBottomLeft * 0.5f && half.uvBottomRight == turned.uvBottomRight * 0.5f
                && half.uvTopLeft == turned.uvTopLeft * 0.5f && half.uvTopRight == turned.uvTopRight * 0.5f);
            Same("写回后一致", 0, GlyphMerge.Lost(all, all.Reverse().ToArray()));
            var damaged = all.ToArray(); damaged[1].uv = new Rect();
            Same("写回后有出入能发现", 1, GlyphMerge.Lost(all, damaged));
        }
#pragma warning restore CS0618

        static void Diagnostics()
        {
            var file = Path.Combine(Path.GetTempPath(), "agzh-test-" + Guid.NewGuid().ToString("N"), "missing.tsv");
            Translator.Missing = new DiagLog(file, false);
            Translator.Find("未登録の文", "s:story_x:3");
            Translator.Find("未登録の文", "s:story_x:4");
            Translator.Find("已经是中文", "p:A/B");
            Translator.Find("未登録の札", "p:A\t/B");
            using (var r = new StreamReader(new FileStream(file, FileMode.Open, FileAccess.Read, FileShare.ReadWrite)))
                Same("诊断记录", $"ctx\th\ns:story_x:3\t{XxHash64.Of("未登録の文"):x16}\np:A\\t/B\t{XxHash64.Of("未登録の札"):x16}\n", r.ReadToEnd());
            CloseDiagnostics(Path.GetDirectoryName(file));
        }

        /// <summary>关掉诊断记录，删掉本次测试在临时目录里建的文件夹；还要接着用就传 null。</summary>
        public static void CloseDiagnostics(string temp)
        {
            ((StreamWriter)HarmonyLib.AccessTools.Field(typeof(DiagLog), "file").GetValue(Translator.Missing)).Dispose();
            Translator.Missing = null;
            if (temp != null) Directory.Delete(temp, true);
        }
    }
}
