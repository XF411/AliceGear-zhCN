using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using System.Web.Script.Serialization;

namespace AliceGearZhCN.Setup
{
    /// <summary>找游戏目录。</summary>
    public static class GameDir
    {
        const string ProductId = "alicegearaegisexe", GameExe = "alice_main";

        public static bool IsGame(string dir)
        {
            try { return !string.IsNullOrWhiteSpace(dir) && Path.IsPathRooted(dir) && File.Exists(Path.Combine(dir, GameExe + ".exe")) && Directory.Exists(Path.Combine(dir, GameExe + "_Data")); }
            catch (ArgumentException) { return false; }
        }

        /// <summary>先看 DMM 客户端的记录，再看正开着的游戏。找不到返回 null。</summary>
        public static string Find()
        {
            var dir = FromDmm() ?? Running().FirstOrDefault(IsGame);
            return dir == null ? null : Path.GetFullPath(dir).TrimEnd('\\', '/');
        }

        static string FromDmm()
        {
            var file = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "dmmgameplayer5", "dmmgame.cnf");
            try
            {
                var json = new JavaScriptSerializer { MaxJsonLength = int.MaxValue }.DeserializeObject(File.ReadAllText(file)) as Dictionary<string, object>;
                if (json == null || !json.TryGetValue("contents", out var list) || !(list is IEnumerable contents)) return null;
                foreach (var item in contents.OfType<Dictionary<string, object>>())
                    if (item.TryGetValue("productId", out var id) && ProductId.Equals(id)
                        && item.TryGetValue("detail", out var d) && d is Dictionary<string, object> detail
                        && detail.TryGetValue("path", out var p) && p is string path && IsGame(path)) return path;
            }
            catch (Exception e) when (e is IOException || e is UnauthorizedAccessException || e is ArgumentException || e is InvalidOperationException) { }
            return null;
        }

        /// <summary>这个目录里的游戏是不是开着。</summary>
        public static bool IsRunning(string dir) => Running().Any(d => string.Equals(d, dir.TrimEnd('\\', '/'), StringComparison.OrdinalIgnoreCase));

        static IEnumerable<string> Running()
        {
            foreach (var p in Process.GetProcessesByName(GameExe))
                using (p)
                {
                    var path = ProcessPath(p.Id);
                    if (path.Length > 0) yield return Path.GetDirectoryName(path);
                }
        }

        static string ProcessPath(int pid)
        {
            var process = OpenProcess(0x1000 /* 只查询 */, false, pid);
            if (process == IntPtr.Zero) return "";
            try
            {
                var path = new StringBuilder(1024);
                var size = path.Capacity;
                return QueryFullProcessImageName(process, 0, path, ref size) ? path.ToString() : "";
            }
            finally { CloseHandle(process); }
        }

        [DllImport("kernel32.dll")] static extern IntPtr OpenProcess(int access, bool inherit, int pid);
        [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr handle);
        [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] static extern bool QueryFullProcessImageName(IntPtr process, int flags, StringBuilder path, ref int size);
    }
}
