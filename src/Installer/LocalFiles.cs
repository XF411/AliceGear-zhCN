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
        internal const string Archive = "AliceGear-保留";
        readonly string root;
        readonly string stamp = DateTime.Now.ToString("yyyyMMdd-HHmmss");
        readonly Dictionary<string, string> retained = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        readonly HashSet<string> kept = new HashSet<string>(StringComparer.OrdinalIgnoreCase), restored = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        readonly List<string> notes = new List<string>();

        internal LocalFiles(string root) { this.root = root; }
        internal void Note(string s) => notes.Add(s);
        internal void Keep(string path) => kept.Add(path);
        internal void Restored(string path) => restored.Add(path);
        internal void Saved(string path, string name) => retained[path] = name;

        // 同一目录的普通组件合并提示，引导入口和还原用的副本逐个给出位置。
        IEnumerable<string> Summarize(IEnumerable<string> files, Func<string, string> lead)
        {
            string Name(string file) => retained.TryGetValue(file, out var name) ? name : file;
            var startup = new[] { "winhttp.dll", "doorstop_config.ini", "BepInEx.dll", "AliceGearZhCN.dll" };
            foreach (var group in files.GroupBy(Path.GetDirectoryName, StringComparer.OrdinalIgnoreCase))
            {
                var ordinary = group.Where(f => !startup.Contains(Path.GetFileName(f), StringComparer.OrdinalIgnoreCase)
                    && f.IndexOf(".zhcn-backup", StringComparison.OrdinalIgnoreCase) < 0).ToList();
                foreach (string file in ordinary.Count > 5 ? group.Except(ordinary) : group) yield return lead(Name(file)) + file;
                if (ordinary.Count > 5) yield return lead(Path.GetDirectoryName(Name(ordinary[0]))) + group.Key + "（" + ordinary.Count + " 个文件）";
            }
        }

        internal string Report() => string.Concat(Summarize(restored, _ => "放回了安装前的 ").Concat(notes)
            .Concat(Summarize(retained.Keys, name => "原来的 " + name + " 另存到了 "))
            .Concat(Summarize(kept, _ => "保留了现在的 ")).Distinct().Select(s => "\n" + s));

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
                if (Link(path)) throw new SetupError("这个位置是链接，实际在别的地方，汉化没有做任何改动。请换成普通文件夹，再点一次：" + path);
            }
            return path;
        }

        // 防病毒扫描常在换入文件时短暂持有句柄。
        internal void Retry(string path, Action step)
        {
            for (int i = 0; ; i++)
            {
                try { step(); return; }
                catch (IOException e) when ((e.HResult & 65535) == 32 || (e.HResult & 65535) == 33)
                {
                    if (i == 20)
                    {
                        e.Data["LockedFile"] = path.Substring(root.Length + 1);
                        throw;
                    }
                }
                catch (UnauthorizedAccessException) when (i < 20) { }
                Thread.Sleep(100);
            }
        }

        internal byte[] Bytes(string relative)
        {
            string path = At(relative);
            byte[] bytes = null;
            Retry(path, () => bytes = File.ReadAllBytes(path));
            return bytes;
        }

        string HashOf(string path)
        {
            string hash = null;
            Retry(path, () => hash = KnownFiles.Digest(File.ReadAllBytes(path)));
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
                if (move) Retry(file, () => File.Move(file, target));
                else Retry(file, () => File.Copy(file, target));
                if (HashOf(target) != hash) throw new SetupError("未能完整保存，请检查：" + target);
            }
            else if (move) Delete(relative);
            retained[target] = name;
        }

        internal void Delete(string relative)
        {
            string file = At(relative);
            if (!File.Exists(file)) return;
            Retry(file, () =>
            {
                var attrs = File.GetAttributes(file);
                if ((attrs & FileAttributes.ReadOnly) != 0) File.SetAttributes(file, attrs & ~FileAttributes.ReadOnly);
                File.Delete(file);
            });
        }

        // 已知写入内容的连续前缀才是上次写到一半的临时件。未知同名文件和备份仍另存。
        internal void Interrupted(string relative, byte[] content)
        {
            var part = relative + ".zhcn-new";
            var path = At(part);
            if (!File.Exists(path)) return;
            var count = new FileInfo(path).Length;
            if (content != null && count >= 32 && count <= content.Length &&
                File.ReadAllBytes(path).SequenceEqual(content.Take((int)count)))
                Delete(part);
            else Save(part, true);
        }

        internal void Write(string relative, byte[] bytes)
        {
            string path = At(relative);
            string digest = KnownFiles.Digest(bytes);
            var tmp = At(relative + ".zhcn-new");
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            if (File.Exists(tmp) && HashOf(tmp) != digest)
                Interrupted(relative, relative.EndsWith(".zhcn-backup", StringComparison.OrdinalIgnoreCase) ? null : bytes);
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
            Retry(path, () =>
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
