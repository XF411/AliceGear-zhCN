using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using System.Security.AccessControl;
using System.Security.Principal;
using System.Text;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;

namespace AliceGearZhCN.Setup
{
    public enum LoaderState
    {
        /// <summary>没装 BepInEx。</summary>
        None,
        /// <summary>有 BepInEx 5，能用，不动它。</summary>
        Good,
        /// <summary>有 BepInEx 5，但缺文件或被关掉了，补齐就能用。</summary>
        Broken,
        /// <summary>有别的东西占着，不敢动。</summary>
        Conflict,
    }

    /// <summary>看上次启动游戏的日志，汉化有没有生效。</summary>
    public enum Health
    {
        /// <summary>装好以后没有日志：没开过游戏，或者开了但没加载。</summary>
        Unknown,
        Works,
        /// <summary>加载了，但和游戏版本对不上，只有一部分是中文。</summary>
        Partial,
        Dead,
    }

    /// <summary>
    /// 安装和卸载汉化。
    /// 只写包里带的文件；写到一半出错就全部还原。装过什么记在 installed.json，卸载时只删记下的和运行时生成的。
    /// 玩家自己的 BepInEx 能用就一个字节都不动；要补文件或打开它时，先把原文件留一份，卸载时放回去。
    /// </summary>
    public sealed class Setup
    {
        const string PluginDir = @"BepInEx\plugins\AliceGearZhCN", PluginDll = PluginDir + @"\AliceGearZhCN.dll", Record = PluginDir + @"\installed.json", Core = @"BepInEx\core\BepInEx.dll";
        const string Proxy = "winhttp.dll", Config = "doorstop_config.ini", Log = @"BepInEx\LogOutput.log";
        const string LoaderPart = "loader/", PluginPart = "plugin/", Fresh = ".zhcn-new", Old = ".zhcn-old", Backup = ".zhcn-backup";
        const string AntiVirus = "文件刚写好就不见了，多半是被杀毒软件删了。请把游戏文件夹加进杀毒软件的信任区，再装一次";
        // 缺一个 BepInEx 就起不来
        static readonly string[] essentials = { Core, @"BepInEx\core\BepInEx.Preloader.dll", @"BepInEx\core\0Harmony.dll", @"BepInEx\core\Mono.Cecil.dll", @"BepInEx\core\MonoMod.RuntimeDetour.dll", @"BepInEx\core\MonoMod.Utils.dll" };
        // 游戏和 BepInEx 运行后自己生成的，不在安装记录里
        static readonly string[] pluginLeftovers = { @"BepInEx\config\alicegear.zhcn.cfg", @"BepInEx\AliceGearZhCN\missing.tsv", @"BepInEx\AliceGearZhCN\visible.tsv" };
        static readonly string[] loaderLeftovers = { @"BepInEx\config\BepInEx.cfg", Log, @"BepInEx\cache\chainloader_typeloader.dat", @"BepInEx\cache\harmony_interop_cache.dat" };
        // 运行时要往里写的地方
        static readonly string[] writable = { @"BepInEx\config", @"BepInEx\cache", @"BepInEx\AliceGearZhCN" };

        public static string Version { get; } = Assembly.GetExecutingAssembly().GetCustomAttribute<AssemblyInformationalVersionAttribute>().InformationalVersion;

        readonly string root;

        public Setup(string root)
        {
            if (!GameDir.IsGame(root)) throw new SetupError("这个文件夹里没有游戏。要选 alice_main.exe 所在的文件夹");
            this.root = Path.GetFullPath(root).TrimEnd('\\', '/');
        }

        string At(string relative) => Path.Combine(root, relative);
        bool Has(string relative) => File.Exists(At(relative));
        /// <summary>在，而且不是断电留下的空文件。</summary>
        bool Filled(string relative) => Has(relative) && new FileInfo(At(relative)).Length > 0;
        static bool Same(string a, string b) => string.Equals(a, b, StringComparison.OrdinalIgnoreCase);
        static bool In(IEnumerable<string> list, string path) => list.Contains(path, StringComparer.OrdinalIgnoreCase);

        // ───── 查看 ─────

        /// <summary>装着的版本，没装是 null。手动装的没有记录，算“未知版本”。只剩记录也算装着，这样才卸得掉。</summary>
        public string Installed => !Has(PluginDll) && !Has(Record) ? null : ReadRecord().Version ?? "未知版本";

        /// <summary>汉化自己的文件齐不齐。</summary>
        public bool Complete
        {
            get
            {
                var record = ReadRecord();
                return Payload(PluginPart).All(f => record.Version == Version ? Has(f.Key) && new FileInfo(At(f.Key)).Length == f.Value.Length : !f.Key.EndsWith(".txt") ? Filled(f.Key) : true);
            }
        }

        public LoaderState Loader(out string problem)
        {
            problem = null;
            var record = ReadRecord();
            if (Has(@"BepInEx\core\BepInEx.Core.dll")) { problem = "游戏里装着 BepInEx 6，汉化要用 BepInEx 5，两个不能同时装。请先卸掉 BepInEx 6"; return LoaderState.Conflict; }
            if (Filled(Proxy) && !In(record.Loader, Proxy) && !Is64Bit(At(Proxy))) { problem = "游戏目录里的 winhttp.dll 是 32 位的，和游戏对不上。请先删掉它"; return LoaderState.Conflict; }
            var config = Filled(Config) ? File.ReadAllText(At(Config)) : "";
            var target = Regex.Match(config, @"^[ \t]*target_?assembly[ \t]*=[ \t]*(.*?)[ \t\r]*$", RegexOptions.Multiline | RegexOptions.IgnoreCase).Groups[1].Value;
            if (target.Length > 0 && !target.Trim('"').Replace('/', '\\').EndsWith(@"\BepInEx.Preloader.dll", StringComparison.OrdinalIgnoreCase)
                || Filled(Proxy) && !In(record.Loader, Proxy) && config == "" && !Has(Core))
            {
                problem = "游戏里装着别的 mod 工具，它也在用 winhttp.dll，会和汉化冲突。请先卸掉那个工具";
                return LoaderState.Conflict;
            }
            if (record.Loader.Count == 0 && !Has(Core) && !Has(Proxy) && !Has(Config)) return LoaderState.None;
            // 自己装的逐个核对内容；玩家自己的只看缺不缺
            var ours = Payload(LoaderPart).Where(f => In(record.Loader, f.Key) && !Same(f.Key, Config)).All(f => record.Version == Version ? Intact(f.Key, f.Value) : Filled(f.Key));
            return ours && essentials.All(Filled) && Filled(Proxy) && config != "" && !IsDisabled(config) ? LoaderState.Good : LoaderState.Broken;
        }

        bool Intact(string path, byte[] data) => Has(path) && new FileInfo(At(path)).Length == data.Length && File.ReadAllBytes(At(path)).SequenceEqual(data);

        public Health LastRun()
        {
            try
            {
                var log = new FileInfo(At(Log));
                if (Installed == null || !log.Exists || log.Length == 0 || log.LastWriteTimeUtc < File.GetLastWriteTimeUtc(At(Has(Record) ? Record : PluginDll))) return Health.Unknown;
                string text;
                using (var r = new StreamReader(new FileStream(log.FullName, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete), Encoding.UTF8)) text = r.ReadToEnd();
                if (!Regex.IsMatch(text, @"AliceGearZhCN\] 译文 [1-9]\d* 条") || Regex.IsMatch(text, @"^\[Error\s*:\s*AliceGearZhCN\] 汉化没有启动", RegexOptions.Multiline)) return Health.Dead;
                return Regex.IsMatch(text, @"^\[Warning\s*:\s*AliceGearZhCN\]", RegexOptions.Multiline) ? Health.Partial : Health.Works;
            }
            catch (Exception e) when (e is IOException || e is UnauthorizedAccessException) { return Health.Unknown; }
        }

        public string LogFile => At(Log);
        public string Folder => root;

        static bool IsDisabled(string config) => Regex.IsMatch(config, @"^[ \t]*enabled[ \t]*=[ \t]*false", RegexOptions.Multiline | RegexOptions.IgnoreCase);

        static bool Is64Bit(string dll)
        {
            using (var r = new BinaryReader(new FileStream(dll, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete)))
            {
                if (r.BaseStream.Length < 0x40) return false;
                r.BaseStream.Position = 0x3C;
                var header = r.ReadInt32();
                if (header < 0 || header + 6 > r.BaseStream.Length) return false;
                r.BaseStream.Position = header + 4;
                return r.ReadUInt16() == 0x8664;
            }
        }

        // ───── 安装 ─────

        /// <summary>安装、更新、修复都是它。返回给人看的结果。share 表示普通权限写不进这里，要给游戏留几个能写的地方。</summary>
        public string Install(bool share = false)
        {
            NotRunning();
            Recover();
            var state = Loader(out var problem);
            if (state == LoaderState.Conflict) throw new SetupError(problem);
            var before = Installed;
            var record = ReadRecord();
            var files = new Dictionary<string, byte[]>(StringComparer.OrdinalIgnoreCase);

            void Put(string path, byte[] data, bool mine = true)
            {
                // 要换掉玩家自己的文件，先留一份
                if (Filled(path) && !In(record.Loader, path) && !In(record.Backup, path))
                {
                    files[path + Backup] = File.ReadAllBytes(At(path));
                    record.Backup.Add(path);
                }
                files[path] = data;
                if (mine && !In(record.Loader, path)) record.Loader.Add(path);
            }

            var whole = !Has(Core) && record.Loader.Count == 0;      // 整套都由我们装
            // winhttp.dll 和它的配置要配套，新旧版写法不同，缺一个就两个都换
            var pair = !Filled(Proxy) || !Filled(Config);
            foreach (var f in Payload(LoaderPart))
            {
                var path = f.Key;
                if (In(record.Loader, path)) { if (Same(path, Config) ? !Filled(path) : !Intact(path, f.Value)) Put(path, f.Value); }
                else if (Same(path, Proxy) || Same(path, Config)) { if (pair) Put(path, f.Value); }
                else if (!Filled(path) && (whole || In(essentials, path))) Put(path, f.Value);
            }
            if (!files.ContainsKey(Config))
            {
                var config = File.ReadAllText(At(Config));
                if (IsDisabled(config)) Put(Config, new UTF8Encoding(false).GetBytes(Regex.Replace(config, @"^([ \t]*enabled[ \t]*=[ \t]*)false", "$1true", RegexOptions.Multiline | RegexOptions.IgnoreCase)), In(record.Loader, Config));
            }
            var plugin = Payload(PluginPart);
            // 无安装记录的旧版可能是玩家手动放入的。和加载器的备份分开，避免交给日常助手。
            if (!Has(Record))
            {
                foreach (var path in plugin.Keys.Concat(pluginLeftovers).Where(Has))
                {
                    if (Has(path + Backup)) throw new SetupError("已存在同名备份，请先保管好该文件：" + path + Backup);
                    files[path + Backup] = File.ReadAllBytes(At(path));
                    record.Previous.Add(path);
                }
            }
            foreach (var f in plugin) files[f.Key] = f.Value;
            record.Version = Version;
            record.Plugin = plugin.Keys.ToList();

            // 记录第一个换上去：装到一半断电，也知道哪些是自己的
            var order = new List<KeyValuePair<string, byte[]>> { new KeyValuePair<string, byte[]>(Record, new UTF8Encoding(false).GetBytes(new JavaScriptSerializer().Serialize(record))) };
            order.AddRange(files.OrderBy(f => f.Key.EndsWith(Backup) ? 0 : 1));
            Guard(() => { Write(order); if (share) Share(); }, "安装");
            // 杀毒软件常在写完后把 winhttp.dll 删掉
            System.Threading.Thread.Sleep(300);
            if (order.Any(f => !Has(f.Key) || new FileInfo(At(f.Key)).Length != f.Value.Length)) throw new SetupError(AntiVirus);
            return (before == null ? "装好了" : before == Version ? "已重新安装" : "已更新到 " + Version) + "。照常从 DMM 启动游戏，就是中文";
        }

        /// <summary>先全部写成临时文件，再一起换上去。中途出错就还原。</summary>
        void Write(List<KeyValuePair<string, byte[]>> files)
        {
            var made = new List<string>();
            var swapped = new List<string>();
            try
            {
                foreach (var f in files)
                {
                    for (var d = Path.GetDirectoryName(At(f.Key)); !Directory.Exists(d); d = Path.GetDirectoryName(d)) made.Add(d);
                    Directory.CreateDirectory(Path.GetDirectoryName(At(f.Key)));
                    File.WriteAllBytes(At(f.Key) + Fresh, f.Value);
                }
                foreach (var f in files.Select(f => f.Key))
                {
                    if (Has(f)) File.Move(At(f), At(f) + Old);
                    swapped.Add(f);
                    File.Move(At(f) + Fresh, At(f));
                }
            }
            catch
            {
                foreach (var f in swapped)
                    Try(() => { if (Has(f + Old)) { Delete(f); File.Move(At(f) + Old, At(f)); } else if (!Has(f + Fresh)) Delete(f); });
                foreach (var f in files) Try(() => Delete(f.Key + Fresh));
                foreach (var d in made.Distinct().OrderByDescending(d => d.Length)) Try(() => Directory.Delete(d));
                throw;
            }
            foreach (var f in files) Try(() => Delete(f.Key + Old));
        }

        /// <summary>上次装到一半被打断（断电、强行结束）：换下来还没换上的放回去，临时文件清掉。</summary>
        void Recover()
        {
            var paths = Payload(LoaderPart).Keys.Concat(Payload(PluginPart).Keys).Concat(new[] { Record, Proxy + Backup, Config + Backup })
                .Concat(Payload(PluginPart).Keys.Concat(pluginLeftovers).Select(f => f + Backup));
            Guard(() =>
            {
                foreach (var f in paths)
                {
                    if (Has(f + Old)) { if (Has(f)) Delete(f + Old); else File.Move(At(f) + Old, At(f)); }
                    Delete(f + Fresh);
                }
            }, "清理上次没装完的文件");
        }

        /// <summary>游戏装在 Program Files 之类的地方时，DMM 用普通权限开游戏，BepInEx 写不了设置和日志就会直接退出。只放开它要写的几处。</summary>
        void Share()
        {
            var users = new SecurityIdentifier(WellKnownSidType.BuiltinUsersSid, null);
            foreach (var d in writable.Select(At))
            {
                var acl = Directory.CreateDirectory(d).GetAccessControl();
                acl.AddAccessRule(new FileSystemAccessRule(users, FileSystemRights.Modify, InheritanceFlags.ContainerInherit | InheritanceFlags.ObjectInherit, PropagationFlags.None, AccessControlType.Allow));
                Directory.SetAccessControl(d, acl);
            }
            Directory.CreateDirectory(At(@"BepInEx\patchers"));
            if (!Has(Log)) File.WriteAllBytes(At(Log), new byte[0]);
            var log = File.GetAccessControl(At(Log));
            log.AddAccessRule(new FileSystemAccessRule(users, FileSystemRights.Modify, AccessControlType.Allow));
            File.SetAccessControl(At(Log), log);
        }

        // ───── 卸载 ─────

        /// <summary>别的插件还在用 BepInEx，或者它不是我们装的，就留着。</summary>
        public string Uninstall()
        {
            NotRunning();
            Recover();
            if (Installed == null) throw new SetupError("这里没有装汉化");
            var record = ReadRecord();
            var whole = In(record.Loader, Core);
            var others = OtherPlugins();
            var delete = record.Plugin.Concat(Payload(PluginPart).Keys).Where(f => !Same(f, PluginDll)).Concat(pluginLeftovers).ToList();
            if (!others) delete.AddRange(record.Loader);
            if (!others && whole) delete.AddRange(loaderLeftovers);
            // 这两个最后删：中途出错还认得出装过，能再卸一次
            delete.Add(PluginDll);
            delete.Add(Record);
            if (others) HandOver(record);
            Guard(() =>
            {
                foreach (var f in delete.Distinct(StringComparer.OrdinalIgnoreCase).Where(Inside))
                {
                    if (Same(f, PluginDll) && !others)
                        foreach (var b in record.Backup.Where(Inside).Where(b => Has(b + Backup))) { Delete(b); File.Move(At(b) + Backup, At(b)); }
                    if (In(record.Previous, f) && (Payload(PluginPart).ContainsKey(f) || In(pluginLeftovers, f)))
                    {
                        // 卸载中途被打断后，已恢复的原件不能再删。
                        if (Has(f + Backup))
                        {
                            Delete(f);
                            File.Move(At(f + Backup), At(f));
                        }
                    }
                    else Delete(f);
                }
                var folders = delete.Where(Inside).SelectMany(Parents);
                if (!others && whole) folders = folders.Concat(writable).Concat(new[] { @"BepInEx\patchers", @"BepInEx\plugins", @"BepInEx\core", "BepInEx" });
                foreach (var d in folders.Distinct(StringComparer.OrdinalIgnoreCase).OrderByDescending(d => d.Length))
                    if (Directory.Exists(At(d)) && !Directory.EnumerateFileSystemEntries(At(d)).Any()) Directory.Delete(At(d));
            }, "卸载");
            return (In(record.Previous, PluginDll) ? "已恢复安装前的手动汉化" : "汉化已卸载，游戏恢复成日文") + (!whole ? "。BepInEx 不是汉化装的，留着没动" : others ? "。还有别的插件在用 BepInEx，留着没动" : "");
        }

        /// <summary>BepInEx 是汉化装的，但日常助手（AliceGearAssistant）还在用：把清单并进它的安装记录，由最后卸载的那个收尾。</summary>
        void HandOver(InstallRecord record)
        {
            const string theirs = @"BepInEx\plugins\AliceGearAssistant\installed.json";
            if (record.Loader.Count == 0 && record.Backup.Count == 0 || !Has(theirs)) return;
            Guard(() =>
            {
                Dictionary<string, object> o;
                try { o = new JavaScriptSerializer().DeserializeObject(File.ReadAllText(At(theirs))) as Dictionary<string, object>; }
                catch (Exception e) when (e is ArgumentException || e is InvalidOperationException) { return; }
                if (o == null) return;
                string[] Merge(string key, List<string> mine) => (o.TryGetValue(key, out var v) && v is object[] a ? a.OfType<string>() : new string[0]).Concat(mine).Distinct(StringComparer.OrdinalIgnoreCase).ToArray();
                o["loader"] = Merge("loader", record.Loader);
                o["backup"] = Merge("backup", record.Backup);
                File.WriteAllText(At(theirs), new JavaScriptSerializer().Serialize(o), new UTF8Encoding(false));
            }, "卸载");
        }

        bool OtherPlugins()
        {
            var ours = At(PluginDir) + "\\";
            return new[] { @"BepInEx\plugins", @"BepInEx\patchers" }.Select(At).Where(Directory.Exists)
                .SelectMany(d => Directory.EnumerateFiles(d, "*", SearchOption.AllDirectories))
                .Any(f => !f.StartsWith(ours, StringComparison.OrdinalIgnoreCase));
        }

        static IEnumerable<string> Parents(string file)
        {
            for (var d = Path.GetDirectoryName(file); !string.IsNullOrEmpty(d); d = Path.GetDirectoryName(d)) yield return d;
        }

        /// <summary>记录文件谁都能改，只认游戏目录里面的路径。</summary>
        bool Inside(string relative)
        {
            try { return !Path.IsPathRooted(relative) && Path.GetFullPath(At(relative)).StartsWith(root + "\\", StringComparison.OrdinalIgnoreCase); }
            catch (Exception e) when (e is ArgumentException || e is NotSupportedException || e is PathTooLongException) { return false; }
        }

        // ───── 公用 ─────

        void NotRunning() { if (GameDir.IsRunning(root)) throw new SetupError("游戏还开着。先关掉游戏，再点一次"); }

        /// <summary>只读的文件直接删会报没有权限，先去掉只读。</summary>
        void Delete(string relative)
        {
            var path = At(relative);
            if (!File.Exists(path)) return;
            if ((File.GetAttributes(path) & FileAttributes.ReadOnly) != 0) File.SetAttributes(path, FileAttributes.Normal);
            File.Delete(path);
        }

        void Guard(Action act, string what)
        {
            try { act(); }
            catch (UnauthorizedAccessException) { throw new NeedAdmin(); }
            // 225、226：系统说文件有病毒或已隔离
            catch (IOException e) when (e is FileNotFoundException || (e.HResult & 0xFFFF) == 225 || (e.HResult & 0xFFFF) == 226) { throw new SetupError(AntiVirus); }
            catch (IOException e) { throw new SetupError(what + "没有完成：" + e.Message.TrimEnd('。', '.') + "。请关掉游戏和占用这些文件的程序，再试一次"); }
        }

        static void Try(Action act) { try { act(); } catch (Exception e) when (e is IOException || e is UnauthorizedAccessException) { } }

        InstallRecord ReadRecord()
        {
            try
            {
                var r = Has(Record) ? new JavaScriptSerializer().Deserialize<InstallRecord>(File.ReadAllText(At(Record))) : null;
                return r == null ? new InstallRecord() : new InstallRecord { Version = r.Version, Loader = Clean(r.Loader), Plugin = Clean(r.Plugin), Previous = Clean(r.Previous), Backup = Clean(r.Backup) };
            }
            catch (Exception e) when (e is IOException || e is ArgumentException || e is InvalidOperationException) { return new InstallRecord(); }
        }

        static List<string> Clean(List<string> list) => (list ?? new List<string>()).Where(f => !string.IsNullOrWhiteSpace(f)).ToList();

        static Dictionary<string, byte[]> payload;

        /// <summary>包里某一部分的文件：装到哪里 → 内容。</summary>
        static Dictionary<string, byte[]> Payload(string part)
        {
            if (payload == null)
            {
                var files = new Dictionary<string, byte[]>();
                using (var zip = new ZipArchive(Assembly.GetExecutingAssembly().GetManifestResourceStream("payload.zip")))
                    foreach (var e in zip.Entries.Where(e => e.Name.Length > 0))
                        using (var from = e.Open())
                        using (var to = new MemoryStream())
                        {
                            from.CopyTo(to);
                            files[e.FullName] = to.ToArray();
                        }
                payload = files;
            }
            var under = part == PluginPart ? PluginDir + "\\" : "";
            return payload.Where(f => f.Key.StartsWith(part)).ToDictionary(f => under + f.Key.Substring(part.Length).Replace('/', '\\'), f => f.Value, StringComparer.OrdinalIgnoreCase);
        }
    }
}
