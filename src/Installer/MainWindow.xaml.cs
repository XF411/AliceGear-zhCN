using System;
using System.Diagnostics;
using System.IO;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Media;
using Microsoft.Win32;

namespace AliceGearZhCN.Setup
{
    public partial class MainWindow : Window
    {
        enum Tone { Plain, Good, Bad }

        string dir;
        bool working;

        /// <summary>resume 是以管理员身份重开后要接着做的事。</summary>
        public MainWindow(string dir, string resume)
        {
            InitializeComponent();
            version.Text = "版本 " + Setup.Version;
            this.dir = dir;
            Look();
            if (resume == "install") Loaded += async (s, e) => await Do("install");
            else if (resume == "uninstall") Loaded += async (s, e) => await Do("uninstall");
            // 关掉游戏后切回来，状态要跟着变
            Activated += (s, e) => { if (!working) Look(said); };
            // 装到一半关窗口会把文件丢在半路
            Closing += (s, e) => { if (working) { e.Cancel = true; Say("正在处理，几秒钟就好，请等它做完再关。", Tone.Plain); } };
        }

        /// <summary>刚说完结果，别被刷新冲掉。</summary>
        bool said;

        void Say(string text, Tone tone)
        {
            status.Text = text;
            messages.ScrollToTop();
            string back = tone == Tone.Good ? "#E3F4E8" : tone == Tone.Bad ? "#FCE8E6" : "#E6EEF7", fore = tone == Tone.Good ? "#14532D" : tone == Tone.Bad ? "#8C1D18" : "#1D2733";
            panel.Background = (Brush)new BrushConverter().ConvertFromString(back);
            status.Foreground = (Brush)new BrushConverter().ConvertFromString(fore);
        }

        /// <summary>看一眼现在的情况，更新文字和按钮。</summary>
        void Look(bool keepText = false)
        {
            folder.Text = dir ?? "没有自动找到，请点右边的“更改”";
            folder.ToolTip = dir;
            string installed = null;
            LoaderState loader = LoaderState.None;
            string problem = null;
            var health = Health.Unknown;
            string disabled = "";
            bool logged = false, complete = true;
            if (dir != null)
                try
                {
                    var setup = new Setup(dir);
                    installed = setup.Installed;
                    loader = setup.Loader(out problem);
                    if (installed != null) disabled = setup.DisabledOptions();
                    health = setup.LastRun(disabled);
                    complete = installed == null || setup.Complete;
                    logged = File.Exists(setup.LogFile) && new FileInfo(setup.LogFile).Length > 0;
                }
                catch (Exception e) when (e is SetupError || e is IOException || e is UnauthorizedAccessException)
                {
                    problem = e.Data["LockedFile"] is string file ? file + " 正被别的程序占着。请关掉占用它的程序（或者重启电脑），再回到这个窗口。" : e.Message;
                    loader = LoaderState.Conflict;
                }

            install.Content = installed == null ? "安装汉化" : installed == Setup.Version ? "重新安装" : "更新汉化";
            install.IsEnabled = !working && dir != null && loader != LoaderState.Conflict;
            uninstall.IsEnabled = !working && installed != null;
            log.IsEnabled = dir != null && GameDir.IsGame(dir);
            log.Content = logged ? "打开日志位置" : "打开游戏文件夹";
            browse.IsEnabled = !working;
            if (keepText) return;

            if (dir == null) Say("没有找到游戏。这是汉化补丁，要先从 DMM 装好原版游戏。\n已经装了的话：在 DMM 里启动游戏，再重新打开本程序，就能自动找到；或者点“更改”，选中游戏文件夹里的 alice_main.exe。", Tone.Bad);
            else if (loader == LoaderState.Conflict) Say(problem, Tone.Bad);
            else if (installed == null) Say("找到游戏了，可以安装。需要的东西都在本程序里，不用另外下载。", Tone.Plain);
            else if (loader == LoaderState.None || loader == LoaderState.Broken || !complete) Say("有文件缺失，或者 BepInEx 被关掉了。可能是上次没装完，也可能是被杀毒软件隔离了。请打开隔离区或保护历史记录看一下。确认安装包来源可靠后，再点“" + install.Content + "”。", Tone.Bad);
            else if (disabled.Length != 0) Say("已安装 " + installed + "。你在设置里关掉了：" + disabled + "。\n想改回来：退出游戏，用记事本打开 BepInEx\\config\\alicegear.zhcn.cfg，把这几项的 false 改成 true。", Tone.Plain);
            else if (health == Health.Partial) Say("已安装 " + installed + "，但和现在的游戏版本对不上，只有一部分是中文。请等新版本，或在 LogOutput.log 里查看汉化插件的警告。", Tone.Bad);
            else if (health == Health.Dead) Say("已安装 " + installed + "，但上次启动游戏时没有生效。请检查杀毒软件的隔离区或保护历史记录。确认来源可靠后再重新安装。", Tone.Bad);
            else if (installed != Setup.Version) Say("现在装的是 " + installed + "，可以更新到 " + Setup.Version + "。", Tone.Plain);
            else if (health == Health.Works) Say("已安装 " + installed + "，上次启动游戏时已生效。", Tone.Good);
            else Say("已安装 " + installed + "。从 DMM 启动游戏就是中文。\n如果游戏里仍然是日文，请先退出游戏，再打开本程序检查上次启动情况。", Tone.Good);
        }

        void Browse(object sender, RoutedEventArgs e)
        {
            var dialog = new OpenFileDialog { Title = "选中游戏文件夹里的 alice_main.exe", Filter = "游戏程序|alice_main.exe", InitialDirectory = dir ?? "" };
            if (dialog.ShowDialog(this) != true) return;
            dir = Path.GetDirectoryName(dialog.FileName);
            said = false;
            Look();
        }

        async void Install(object sender, RoutedEventArgs e) => await Do("install");

        async void Uninstall(object sender, RoutedEventArgs e)
        {
            if (MessageBox.Show(this, "会卸载这个汉化补丁。\n\n你的设置、运行记录和别的插件都会保留。\n安装前就在、程序认不出来的文件，会放回原处或另存到“AliceGear-保留”。\n\n确定卸载吗？", "卸载汉化", MessageBoxButton.YesNo, MessageBoxImage.Question, MessageBoxResult.No) == MessageBoxResult.Yes) await Do("uninstall");
        }

        async Task Do(string action)
        {
            var target = dir;
            if (working || target == null) return;
            working = true;
            Look(true);
            busy.Visibility = Visibility.Visible;
            Say(action == "install" ? "正在安装…" : "正在卸载…", Tone.Plain);
            try
            {
                var result = await Task.Run(() => action == "install" ? new Setup(target).Install(Program.IsAdmin) : new Setup(target).Uninstall());
                result = result.TrimEnd();
                var first = result.IndexOfAny(new[] { '\r', '\n' });
                Say(result.Insert(first < 0 ? result.Length : first, "。"), Tone.Good);
            }
            catch (SetupError e) { Say(e.Message + "。", Tone.Bad); }
            catch (NeedAdmin) when (Program.IsAdmin) { Say("写不进游戏文件夹，用管理员身份也不行。请看看是不是被杀毒软件拦住了。", Tone.Bad); }
            catch (NeedAdmin)
            {
                if (Program.RestartAsAdmin(action, target)) { Close(); return; }
                Say("游戏装在受保护的文件夹里，要在弹出的窗口点“是”才能继续。请再点一次。", Tone.Bad);
            }
            finally { working = false; busy.Visibility = Visibility.Hidden; }
            said = true;
            Look(true);
        }

        void ShowLog(object sender, RoutedEventArgs e)
        {
            var file = Path.Combine(dir, @"BepInEx\LogOutput.log");
            Process.Start("explorer.exe", "/select,\"" + (File.Exists(file) ? file : Path.Combine(dir, "alice_main.exe")) + "\"")?.Dispose();
        }
    }
}
