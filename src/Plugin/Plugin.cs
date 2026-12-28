using System;
using System.IO;
using System.Linq;
using System.Reflection;
using BepInEx;
using HarmonyLib;

namespace AliceGearZhCN
{
    [BepInPlugin("alicegear.zhcn", "AliceGearZhCN", Version)]
    [BepInProcess("alice_main.exe")]
    public sealed class Plugin : BaseUnityPlugin
    {
        public const string Version = "0.1.0"; // 与 csproj 的 Version 一致

        ImagePatcher images;

        void LateUpdate()
        {
            try { images?.Tick(); }
            catch (Exception e)
            {
                images = null;
                Logger.LogWarning("图片汉化已暂停，文字汉化继续工作：" + e.Message);
            }
        }

        void Awake()
        {
            try { Setup(); }
            catch (Exception e) { Logger.LogError("汉化没有启动，游戏照常显示日文：" + e); }
            UpdateNotice.Begin(Config, Logger.LogInfo);
        }

        void Setup()
        {
            Logger.LogInfo("汉化版本 " + typeof(Plugin).Assembly.GetCustomAttribute<AssemblyInformationalVersionAttribute>()?.InformationalVersion);
            bool text = Config.Bind("汉化", "翻译文字", true, "把日文替换成中文。改动后重启游戏生效，下同。").Value;
            bool font = Config.Bind("汉化", "补中文字形", true, "游戏字体缺一半以上的简体字，关掉后这些字会直接消失。").Value;
            bool lines = Config.Bind("汉化", "修正中文换行", true, "避免逗号、冒号等落在行首。").Value;
            bool diag = Config.Bind("诊断", "记录没翻到的文字", false, "写到 BepInEx/AliceGearZhCN/missing.tsv：出处和原文哈希。").Value;
            bool scan = Config.Bind("诊断", "检查画面上的假名", false, "写到 BepInEx/AliceGearZhCN/visible.tsv：仍带假名的文字所在的物体路径。会稍慢。").Value;
            bool raw = Config.Bind("诊断", "同时记录原文", false, "上面两个文件里附上原文。可能含有玩家名字和留言，发给别人前先看一遍。").Value;

            var dir = Path.GetDirectoryName(Info.Location);
            var textPack = Path.Combine(dir, "zh.pack");
            var fontPack = Path.Combine(dir, "zhfont.pack");
            var diagDir = Path.Combine(Paths.BepInExRootPath, "AliceGearZhCN");

            var imagePack = Path.Combine(dir, "zhimages.pack");
            if (Config.Bind("汉化", "翻译图片", true, "只替换已校验的图片文字。关闭后重启即可恢复原图。").Value && File.Exists(imagePack))
            {
                try
                {
                    // 初始场景会清理普通对象。单装汉化也要保留负责后续贴图的 LateUpdate。
                    gameObject.hideFlags |= UnityEngine.HideFlags.HideAndDontSave;
                    DontDestroyOnLoad(gameObject);
                    images = new ImagePatcher(imagePack, Logger.LogInfo);
                }
                catch (Exception e) { Logger.LogWarning("无法载入图片汉化：" + e.Message); }
            }

            bool hasText = text && File.Exists(textPack);
            font &= File.Exists(fontPack);
            if (!hasText && !font && !diag && !scan)
            {
                Logger.LogInfo("没有启用文本和字体补丁");
                return;
            }

            Translator.LogError = Logger.LogError;
            var time = System.Diagnostics.Stopwatch.StartNew();
            if (hasText) Translator.Pack = TextPack.Load(textPack);
            time.Stop();
            if (diag) Translator.Missing = new DiagLog(Path.Combine(diagDir, "missing.tsv"), raw);

            var game = AppDomain.CurrentDomain.GetAssemblies().FirstOrDefault(a => a.GetName().Name == "Assembly-CSharp") ?? Assembly.Load("Assembly-CSharp");
            var hooks = new HookSet(new Harmony("alicegear.zhcn"), game);
            if (hasText || diag) { TextHooks.Install(hooks, game); CodeHooks.Install(hooks); }
            if (hasText && lines) LineBreak.Install(hooks);
            if (font) FontPatcher.Install(hooks, fontPack, Logger.LogInfo);
            if (scan) Leftover.Install(hooks, new DiagLog(Path.Combine(diagDir, "visible.tsv"), raw));

            Logger.LogInfo($"译文 {Translator.Pack.Count} 条，特例 {Translator.Pack.Overrides.Count} 条，不翻 {Translator.Pack.Deny.Count} 条，载入用了 {time.ElapsedMilliseconds} 毫秒");
            Logger.LogInfo("挂点自检：" + hooks);
            foreach (var p in hooks.Problems) Logger.LogWarning("挂点 " + p);
            if (hasText && !font) Logger.LogWarning("没有启用中文字形，部分汉字会显示不出来");
        }
    }
}
