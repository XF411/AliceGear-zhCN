using System;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Security.Principal;
using System.Text;
using System.Windows;

namespace AliceGearZhCN.Setup
{
    /// <summary>
    /// 双击打开窗口。命令行（测试和远程帮忙用）：
    ///   --cli status|install|uninstall 游戏目录   结果写到标准输出，成功退出码 0；install 后面加 --share 等于管理员身份安装时的放开权限
    ///   --admin install|uninstall 游戏目录        没有写入权限时，本程序用它以管理员身份重开自己
    /// </summary>
    static class Program
    {
        [STAThread]
        static int Main(string[] args)
        {
            if (args.Length >= 1 && args[0] == "--cli") return Cli(args);
            var app = new Application();
            app.DispatcherUnhandledException += (s, e) =>
            {
                e.Handled = true;
                MessageBox.Show("安装程序遇到意外错误。联系安装包提供者时，请先遮住个人信息。\n\n" + e.Exception, "汉化安装", MessageBoxButton.OK, MessageBoxImage.Error);
            };
            var resume = args.Length == 3 && args[0] == "--admin";
            return app.Run(new MainWindow(resume ? args[2] : GameDir.Find(), resume ? args[1] : null));
        }

        public static bool IsAdmin
        {
            get { using (var me = WindowsIdentity.GetCurrent()) return new WindowsPrincipal(me).IsInRole(WindowsBuiltInRole.Administrator); }
        }

        /// <summary>以管理员身份重开自己接着做。对方点了“否”返回 false。</summary>
        public static bool RestartAsAdmin(string action, string dir)
        {
            try
            {
                Process.Start(new ProcessStartInfo(Process.GetCurrentProcess().MainModule.FileName, $"--admin {action} \"{dir}\"") { Verb = "runas", UseShellExecute = true })?.Dispose();
                return true;
            }
            catch (Win32Exception e) when (e.NativeErrorCode == 1223) { return false; }
        }

        [DllImport("kernel32.dll")] static extern bool AttachConsole(int pid);
        [DllImport("kernel32.dll")] static extern IntPtr GetStdHandle(int which);
        [DllImport("kernel32.dll")] static extern int GetFileType(IntPtr handle);

        static int Cli(string[] args)
        {
            var piped = GetFileType(GetStdHandle(-11)) != 0;
            if (!piped) AttachConsole(-1);
            Console.SetOut(new StreamWriter(Console.OpenStandardOutput(), piped ? new UTF8Encoding(false) : Console.OutputEncoding) { AutoFlush = true });
            try
            {
                if (args.Length == 2 && args[1] == "find") { Console.WriteLine(GameDir.Find() ?? "没找到"); return 0; }
                var share = args.Length == 4 && args[1] == "install" && args[3] == "--share";
                if (args.Length != 3 && !share) throw new SetupError("用法：--cli status|install|uninstall 游戏目录");
                var setup = new Setup(args[2]);
                switch (args[1])
                {
                    case "status":
                        var loader = setup.Loader(out var problem);
                        var disabled = setup.Installed == null ? "" : setup.DisabledOptions();
                        Console.WriteLine($"包 {Setup.Version}；已装 {setup.Installed ?? "无"}；BepInEx {loader}{(problem == null ? "" : "：" + problem)}；上次启动 {setup.LastRun(disabled)}{(disabled.Length == 0 ? "" : "；已关闭 " + disabled)}{(setup.Installed == null || setup.Complete ? "" : "；汉化缺文件")}");
                        break;
                    case "install": Console.WriteLine(setup.Install(share)); break;
                    case "uninstall": Console.WriteLine(setup.Uninstall()); break;
                    default: throw new SetupError("不认识：" + args[1]);
                }
                return 0;
            }
            catch (SetupError e) { Console.WriteLine(e.Message); return 1; }
            catch (NeedAdmin) { Console.WriteLine("没有写入权限"); return 5; }
            catch (Exception e) when (e is IOException || e is ArgumentException || e is UnauthorizedAccessException || e is NotSupportedException)
            { Console.WriteLine("无法读取游戏目录或文件：" + e.Message); return 1; }
        }
    }
}
