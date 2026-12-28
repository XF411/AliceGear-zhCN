using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Threading;

namespace AliceGearZhCN.Setup
{
    // 路径只能取自程序常量或内嵌包。旧记录中的字符串不能直接拿来做文件操作。
    internal sealed class LocalFiles
    {
        const string Archive = "AliceGear-保留";
        readonly string root;
        readonly string stamp = DateTime.Now.ToString("yyyyMMdd-HHmmss");
        readonly HashSet<string> retained = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        readonly List<string> notes = new List<string>();

        internal LocalFiles(string root) { this.root = root; }
        internal void Note(string s) => notes.Add(s);
        internal string Report()
        {
            if (retained.Count > 0) notes.Add("原来的文件另存到了下面的位置，可以在这里找回：\n" + string.Join("\n", retained));
            return notes.Count == 0 ? "" : "\n" + string.Join("\n", notes.Distinct());
        }

        [DllImport("kernel32.dll", EntryPoint = "GetFileAttributesW", CharSet = CharSet.Unicode, ExactSpelling = true)]
        static extern uint Attributes(string path);

        internal static bool Link(string path)
        {
            uint attr = Attributes(path);
            return attr != uint.MaxValue && (attr & (uint)FileAttributes.ReparsePoint) != 0;
        }

        internal string At(string relative)
        {
            string path = root;
            foreach (var s in relative.Replace('/', '\\').Split('\\'))
            {
                if (s.Length == 0 || s.EndsWith(".") || s.Trim() != s || s.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0)
                    throw new SetupError("安装文件名无效，请重新下载：" + relative);
                path = Path.Combine(path, s);
                if (Link(path)) throw new SetupError("文件指向别处，已跳过。请先检查这个链接：" + path);
            }
            return path;
        }

        // 防病毒扫描常在换入文件时短暂持有句柄。
        internal static void Retry(Action step)
        {
            for (int i = 0; ; i++)
            {
                try { step(); return; }
                catch (IOException e) when (i < 20 && ((e.HResult & 65535) == 32 || (e.HResult & 65535) == 33)) { }
                catch (UnauthorizedAccessException) when (i < 20) { }
                Thread.Sleep(100);
            }
        }

        static string HashOf(string path)
        {
            string hash = null;
            Retry(() => hash = KnownFiles.Digest(File.ReadAllBytes(path)));
            return hash;
        }

        internal string Hash(string file)
        {
            string path = At(file);
            return File.Exists(path) ? HashOf(path) : null;
        }

        internal string Find(string relative, string hash)
        {
            var dir = At(Archive);
            if (hash == null || !Directory.Exists(dir)) return null;
            foreach (string child in Directory.EnumerateDirectories(dir))
            {
                if (Link(child)) continue;
                string from = Path.Combine(Archive, Path.GetFileName(child), relative);
                if (string.Equals(hash, Hash(from), StringComparison.OrdinalIgnoreCase)) return At(from);
            }
            return null;
        }

        internal void Save(string relative, bool move = false, string asName = null)
        {
            string hash = Hash(relative);
            if (hash == null) return;
            var file = At(relative);
            string name = asName ?? relative;
            string target = Find(name, hash);
            if (target == null)
            {
                for (int n = 0; ; n++)
                {
                    var dir = Path.Combine(Archive, stamp + (n == 0 ? "" : "-" + n));
                    target = At(Path.Combine(dir, name));
                    if (!File.Exists(target)) break;
                }
                Directory.CreateDirectory(Path.GetDirectoryName(target));
                if (move) Retry(() => File.Move(file, target));
                else Retry(() => File.Copy(file, target));
                if (HashOf(target) != hash) throw new SetupError("未能完整保存，请检查：" + target);
            }
            else if (move) Delete(relative);
            retained.Add(target);
        }

        internal void Delete(string relative)
        {
            string file = At(relative);
            if (!File.Exists(file)) return;
            Retry(() =>
            {
                var attrs = File.GetAttributes(file);
                if ((attrs & FileAttributes.ReadOnly) != 0) File.SetAttributes(file, attrs & ~FileAttributes.ReadOnly);
                File.Delete(file);
            });
        }

        internal void Write(string relative, byte[] bytes)
        {
            string path = At(relative);
            string digest = KnownFiles.Digest(bytes);
            var tmp = At(relative + ".zhcn-new");
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            if (File.Exists(tmp) && HashOf(tmp) != digest) Save(relative + ".zhcn-new", true);
            if (Hash(relative) == digest)
            {
                if (File.Exists(tmp)) Delete(relative + ".zhcn-new");
                return;
            }
            if (!File.Exists(tmp))
            {
                using (var stream = new FileStream(tmp, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                {
                    stream.Write(bytes, 0, bytes.Length);
                    stream.Flush(true);
                }
            }
            if (HashOf(tmp) != digest) throw new SetupError("写入后文件内容异常，请检查磁盘和防病毒软件：" + path);
            Retry(() =>
            {
                if (!File.Exists(path)) File.Move(tmp, path);
                else
                {
                    var attrs = File.GetAttributes(path);
                    if ((attrs & FileAttributes.ReadOnly) != 0) File.SetAttributes(path, attrs & ~FileAttributes.ReadOnly);
                    File.Replace(tmp, path, null);
                }
            });
            if (Hash(relative) != digest) throw new SetupError("新文件不见了或内容发生变化，请检查防病毒软件后重试：" + path);
        }
    }
}
