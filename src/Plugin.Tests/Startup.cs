using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.Serialization;
using BepInEx;
using BepInEx.Configuration;
using BepInEx.Logging;
using HarmonyLib;
using static AliceGearZhCN.Tests.Program;

namespace AliceGearZhCN.Tests
{
    /// <summary>照 BepInEx 的样子把插件启动一遍：配置、日志、有没有包各种情况。要先载入 Assembly-CSharp。</summary>
    internal static class Startup
    {
        public static void Run(string fixtures)
        {
            var root = Path.Combine(Path.GetTempPath(), "agzh-test-" + Guid.NewGuid().ToString("N"));
            var dir = Path.Combine(root, "BepInEx/plugins/AliceGearZhCN");
            Directory.CreateDirectory(dir);
            var setPaths = AccessTools.Method(typeof(Paths), "SetExecutablePath");
            var args = new object[setPaths.GetParameters().Length];
            args[0] = Path.Combine(root, "alice_main.exe");
            setPaths.Invoke(null, args);

            var log = Start(root, dir);
            var version = typeof(Plugin).Assembly.GetCustomAttribute<AssemblyInformationalVersionAttribute>().InformationalVersion;
            string header = "Info 汉化版本 " + version;
            Check("没有包时仅记录版本和未启用原因：" + string.Join("｜", log), log.Count == 2 && log[0] == header && log[1].Contains("没有启用"));
            Check("配置文件是中文的", File.ReadAllText(Path.Combine(root, "t.cfg")).Contains("翻译文字 = true"));
            Check("默认检查新版本", File.ReadAllText(Path.Combine(root, "t.cfg")).Contains("启动时检查新版本 = true") && Waiting() == 1);
            Check("没开诊断就不建目录", !Directory.Exists(Path.Combine(root, "BepInEx/AliceGearZhCN")));

            File.Copy(Path.Combine(fixtures, "broken.pack"), Path.Combine(dir, "zh.pack"));
            log = Start(root, dir);
            Check("包坏了只报错，不影响游戏：" + string.Join("｜", log), log.Count == 2 && log[0] == header && log[1].StartsWith("Error 汉化没有启动"));

            File.Copy(Path.Combine(fixtures, "zh.pack"), Path.Combine(dir, "zh.pack"), true);
            File.Copy(Path.Combine(fixtures, "zhfont.pack"), Path.Combine(dir, "zhfont.pack"));
            File.WriteAllText(Path.Combine(root, "t.cfg"), File.ReadAllText(Path.Combine(root, "t.cfg")).Replace("记录没翻到的文字 = false", "记录没翻到的文字 = true"));
            log = Start(root, dir);
            Check("启动版本只记录一次", log.Count(l => l == header) == 1);
            Check("正常启动：" + string.Join("｜", log), log.Any(l => l.Contains("译文 510 条")) && log.Any(l => l.Contains("挂点自检：消息表 16/16")) && !log.Any(l => l.StartsWith("Error")));
            Check("打开诊断后有记录文件", File.Exists(Path.Combine(root, "BepInEx/AliceGearZhCN/missing.tsv")));
            int before = Waiting();
            File.WriteAllText(Path.Combine(root, "t.cfg"), File.ReadAllText(Path.Combine(root, "t.cfg")).Replace("启动时检查新版本 = true", "启动时检查新版本 = false"));
            CloseDiagnostics(null);
            Start(root, dir);
            Same("关掉以后不等场景，也就不会发请求", before, Waiting());
            CloseDiagnostics(root);
        }

        /// <summary>在等场景载入、准备去查新版本的有几个。</summary>
        static int Waiting() => ((Delegate)AccessTools.Field(typeof(UnityEngine.SceneManagement.SceneManager), "sceneLoaded").GetValue(null))?
            .GetInvocationList().Count(d => d.Method.DeclaringType == typeof(UpdateNotice)) ?? 0;

        static List<string> Start(string root, string dir)
        {
            var lines = new List<string>();
            var logger = new ManualLogSource("AliceGearZhCN");
            logger.LogEvent += (_, e) => lines.Add(e.Level + " " + e.Data);
            var info = (PluginInfo)Activator.CreateInstance(typeof(PluginInfo), true);
            AccessTools.Property(typeof(PluginInfo), "Location").SetValue(info, Path.Combine(dir, "AliceGearZhCN.dll"), null);
            // 不经过引擎造一个插件对象，填上 BepInEx 会给的三样东西
            var plugin = FormatterServices.GetUninitializedObject(typeof(Plugin));
            void Set(string name, object value) => AccessTools.Field(typeof(BaseUnityPlugin), $"<{name}>k__BackingField").SetValue(plugin, value);
            Set("Info", info); Set("Logger", logger); Set("Config", new ConfigFile(Path.Combine(root, "t.cfg"), true));
            AccessTools.Method(typeof(Plugin), "Awake").Invoke(plugin, null);
            return lines;
        }
    }
}
