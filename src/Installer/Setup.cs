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
using System.Threading;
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

    public sealed class Setup
    {
        const string PluginDir = @"BepInEx\plugins\AliceGearZhCN", PluginDll = PluginDir + @"\AliceGearZhCN.dll", Record = PluginDir + @"\installed.json", Core = @"BepInEx\core\BepInEx.dll";
        const string Partner = @"BepInEx\plugins\AliceGearAssistant\installed.json";
        const string Mirror = Record + ".recovery", PartnerMirror = Partner + ".recovery";
        const string Assistant = @"BepInEx\plugins\AliceGearAssistant\AliceGearAssistant.dll";
        const string Preloader = @"BepInEx\core\BepInEx.Preloader.dll";
        // 不同发行版的代理字节不同，按实际读取的 UTF-16 配置键区分。
        bool ReadsKey(string key) => Filled(Proxy) && Encoding.ASCII.GetString(disk.Bytes(Proxy)).Contains(string.Join("\0", key.ToCharArray()));
        bool NewProxy => ReadsKey("target_assembly");
        bool OldProxy => !NewProxy && ReadsKey("targetAssembly");
        const string Proxy = "winhttp.dll", Config = "doorstop_config.ini", Log = @"BepInEx\LogOutput.log";
        const string LoaderPart = "loader/", PluginPart = "plugin/", Fresh = ".zhcn-new", Backup = ".zhcn-backup";
        const string AntiVirus = "有文件不见了，可能是被杀毒软件隔离了。请检查隔离区或保护历史记录，确认安装包来源可靠后再重试。若再次被拦截，请停止安装，联系安装包提供者";
        // 依赖集合直接来自内嵌同一发行包，含 HarmonyXInterop 和附属程序集。
        static bool Component(string file) => file.StartsWith(@"BepInEx\core\", StringComparison.OrdinalIgnoreCase);
        static bool Library(string file) => Component(file) && file.EndsWith(".dll", StringComparison.OrdinalIgnoreCase);
        // 游戏和 BepInEx 运行后自己生成的，不在安装记录里
        static readonly string[] pluginLeftovers = { @"BepInEx\config\alicegear.zhcn.cfg", @"BepInEx\AliceGearZhCN\missing.tsv", @"BepInEx\AliceGearZhCN\visible.tsv" };
        static readonly string[] loaderLeftovers = { @"BepInEx\config\BepInEx.cfg", Log, @"BepInEx\cache\chainloader_typeloader.dat", @"BepInEx\cache\harmony_interop_cache.dat" };
        // 运行时要往里写的地方
        static readonly string[] writable = { @"BepInEx\config", @"BepInEx\cache", @"BepInEx\AliceGearZhCN" };

        public static string Version { get; } = Assembly.GetExecutingAssembly().GetCustomAttribute<AssemblyInformationalVersionAttribute>().InformationalVersion;


        readonly string root;
        readonly LocalFiles disk;
        readonly KnownFiles known = new KnownFiles();
        readonly Dictionary<string, byte[]> loader = Payload(LoaderPart), plugin = Payload(PluginPart);
        IEnumerable<string> Extra => loaderLeftovers.Concat(pluginLeftovers);
        public Setup(string root)
        {
            if (!GameDir.IsGame(root)) throw new SetupError("这个文件夹里没有游戏。要选 alice_main.exe 所在的文件夹");
            this.root = Path.GetFullPath(root).TrimEnd('\\', '/');
            disk = new LocalFiles(this.root);
            known.Include(loader);
            known.Include(plugin);
        }
        string At(string relative) => disk.At(relative);
        string Fingerprint(string file) => disk.Hash(file);
        bool Has(string relative) => File.Exists(At(relative));
        bool Filled(string relative) => Has(relative) && new FileInfo(At(relative)).Length != 0;
        static bool Same(string a, string b) => string.Equals(a, b, StringComparison.OrdinalIgnoreCase);
        static bool In(IEnumerable<string> list, string path) => list.Contains(path, StringComparer.OrdinalIgnoreCase);
        static void Add(List<string> list, string file) { if (!In(list, file)) list.Add(file); }
        bool Official(string file) => known.Matches(file, Fingerprint(file));
        internal static byte[] Encode(object value) => Encoding.UTF8.GetBytes(new JavaScriptSerializer().Serialize(value));

        InstallRecord Read(bool assistant = false, bool mirror = false)
        {
            var file = assistant ? mirror ? PartnerMirror : Partner : mirror ? Mirror : Record;
            // 正好停在替换记录的一瞬间，只剩写好的临时件。
            if (file == Record && !Has(file) && Has(file + Fresh)) file += Fresh;
            if (!Filled(file) || new FileInfo(At(file)).Length > 1024 * 1024) return new InstallRecord();
            var bytes = "";
            disk.Retry(At(file), () => bytes = File.ReadAllText(At(file)));
            var record = InstallRecord.Read(bytes, root, assistant, Official(assistant ? Assistant : PluginDll),
                loader.Keys, assistant ? (IEnumerable<string>)new[] { Assistant } : plugin.Keys, Extra);
            // 旧助手移交后只剩四个字段。只在旁边的原件与之前另存的内容相符时认回手装文件。
            if (!assistant && record.Valid && !record.Raw.ContainsKey("Previous"))
                foreach (string name in plugin.Keys)
                {
                    var hash = Fingerprint(name + Backup);
                    if (hash == null || disk.Find(name, hash) == null) continue;
                    Add(record.Previous, name);
                    record.OriginalHashes[name] = hash;
                }
            return record;
        }

        public string Installed => !Has(PluginDll) && !Has(Record) && !Has(Mirror) ? null : Read().Version ?? "未知版本";
        public bool Complete => Installed == Version ? plugin.All(f => Intact(f.Key, f.Value)) :
            plugin.Keys.Where(n => n.EndsWith(".dll") || n.EndsWith(".pack") && (!n.EndsWith("zhimages.pack") || Read().Plugin.Contains(n))).All(Filled);

        // 只读取磁盘程序集的名字和版本，不载入。不要在另一应用域重新载入带下载标记的安装器。
        // 缺了、全零、截断的读不出来，返回 null。正被占着的先等，等不到就照占用报错，不能当成坏件。
        AssemblyName Identity(string file)
        {
            AssemblyName name = null;
            try { if (Filled(file)) disk.Retry(At(file), () => name = AssemblyName.GetAssemblyName(At(file))); }
            catch (Exception e) when (e.Data["LockedFile"] == null && (e is BadImageFormatException || e is ArgumentException ||
                                       e is FileLoadException || e is FileNotFoundException)) { }
            return name;
        }

        // 接受兼容的旧引导。组件残缺或身份不符时，先保存原件再装入完整依赖。
        bool Compatible(bool legacy)
        {
            Version core = null, preloader = null;
            foreach (var path in loader.Keys.Where(Library))
            {
                bool present = Filled(path);
                var actual = Identity(path);
                if (present && actual?.Name != Path.GetFileNameWithoutExtension(path)) return false;
                // 缺件会补随包 5.4.23.6，按补齐后的版本配对。
                if (Same(path, Core)) core = actual?.Version ?? new Version(5, 4, 23, 6);
                if (Same(path, Preloader))
                {
                    preloader = actual?.Version ?? new Version(5, 4, 23, 6);
                    if (Encoding.ASCII.GetString(present ? disk.Bytes(path) : loader[path]).Contains("Doorstop") == legacy) return false;
                }
            }
            return core?.Major == 5 && core == preloader;
        }

        bool BadProxy => Has(Proxy) && (!Is64Bit(disk.Bytes(Proxy)) || !NewProxy && !OldProxy);

        public LoaderState Loader(out string problem)
        {
            problem = null;
            if (BadProxy) problem = "游戏文件夹里的 winhttp.dll 汉化用不了：可能是别的 mod 工具的，也可能是坏了或者是 32 位的。装着别的 mod 工具，请先用它自己的办法卸掉；没有的话，把 winhttp.dll 移到别的文件夹。然后再点一次";
            else if (Has(@"BepInEx\core\BepInEx.Core.dll")) problem = "游戏里装着 BepInEx 6，汉化要用 BepInEx 5，两个不能同时装。请先卸掉 BepInEx 6，再点一次安装";
            if (problem != null) return LoaderState.Conflict;
            if (!Has(Core) && !Has(Proxy) && !Has(Config))
                return Installed == null ? LoaderState.None : LoaderState.Broken;
            var config = Filled(Config) ? new DoorstopConfig(disk.Bytes(Config)) : null;
            if (config?.Conflict == true && (config.TargetDeclared || !In(Read().Loader, Config) && !In(Read(true).Loader, Config)))
            {
                problem = "doorstop_config.ini 指向别的 mod 工具，或者内容坏了，没有动它。装着别的 mod 工具，请先用它自己的办法卸掉；没有的话，把这个文件移到别的文件夹。然后再点一次安装";
                return LoaderState.Conflict;
            }
            return !Filled(Proxy) || config == null || config.Conflict || config.Disabled || config.MissingTarget ||
                config.Legacy != OldProxy || loader.Keys.Where(Library).Any(f => !Filled(f)) || !Compatible(config.Legacy)
                ? LoaderState.Broken : LoaderState.Good;
        }

        bool Intact(string path, byte[] data) => Has(path) && new FileInfo(At(path)).Length == data.Length && Fingerprint(path) == KnownFiles.Digest(data);

        // 只读 BepInEx 设置的生效节，按固定次序返回选项。看不到配置时不据日志推断玩家选择。
        public string DisabledOptions()
        {
            try
            {
                var names = new[] { "翻译文字", "翻译图片", "补中文字形" };
                var state = new Dictionary<string, bool>();
                bool active = false;
                using (var stream = new FileStream(At(pluginLeftovers[0]), FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
                using (var reader = new StreamReader(stream, Encoding.UTF8))
                {
                    string line;
                    while ((line = reader.ReadLine()) != null)
                    {
                        line = line.Trim();
                        if (line.StartsWith("[", StringComparison.Ordinal)) active = line == "[汉化]";
                        if (!active || line.StartsWith("#", StringComparison.Ordinal)) continue;
                        int split = line.IndexOf('=');
                        if (split <= 0) continue;
                        var key = line.Substring(0, split).Trim();
                        if (names.Contains(key) && bool.TryParse(line.Substring(split + 1).Trim(), out bool enabled))
                            state[key] = enabled;
                    }
                }
                return string.Join("、", names.Where(key => state.TryGetValue(key, out var enabled) && !enabled));
            }
            catch (Exception e) when (e is IOException || e is UnauthorizedAccessException) { return ""; }
        }

        public Health LastRun(string disabled)
        {
            if (!string.IsNullOrEmpty(disabled)) return Health.Unknown;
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

        // 64 位，而且节表里写的内容都在文件里。0 字节和只剩半截的载入会失败，游戏打不开。
        static bool Is64Bit(byte[] dll)
        {
            if (dll.Length < 0x40 || BitConverter.ToUInt16(dll, 0) != 0x5A4D) return false;
            int header = BitConverter.ToInt32(dll, 0x3C);
            if (header < 0 || header > dll.Length - 24 || BitConverter.ToUInt32(dll, header) != 0x4550
                || BitConverter.ToUInt16(dll, header + 4) != 0x8664) return false;
            int table = header + 24 + BitConverter.ToUInt16(dll, header + 20), count = BitConverter.ToUInt16(dll, header + 6);
            return table + 40 * count <= dll.Length && Enumerable.Range(0, count).Select(i => table + 40 * i).All(at =>
                (long)BitConverter.ToUInt32(dll, at + 16) + BitConverter.ToUInt32(dll, at + 20) <= dll.Length);
        }

        // ───── 安装 ─────

        /// <summary>安装、更新、修复都是它。返回给人看的结果。share 表示普通权限写不进这里，要给游戏留几个能写的地方。</summary>
        public string Install(bool share = false) => Change(() => InstallCore(share), "安装");
        public string Uninstall() => Change(UninstallCore, "卸载");

        string Change(Func<string> action, string verb)
        {
            string result = null;
            Guard(() =>
            {
                NotRunning();
                // 与日常助手约定同一路径的安装、修复、移交、卸载必须串行。
                var identity = KnownFiles.Digest(Encoding.UTF8.GetBytes(root.ToUpperInvariant()));
                using (var mutex = new Mutex(false, @"Local\AliceGear.Install." + identity))
                {
                    bool acquired;
                    try { acquired = mutex.WaitOne(TimeSpan.FromSeconds(60)); }
                    catch (AbandonedMutexException) { acquired = true; }
                    if (!acquired) throw new SetupError("另一安装器正在操作此游戏目录。请等它完成后重试");
                    try
                    {
                        if (Has(Partner + ".aga-transaction") || Has(Record + ".aga-next"))
                            throw new SetupError("日常助手的文件移交尚未完成，请先用新版助手恢复");

                        if (Has(".alicegear-zhcn.pending") || Has(".alicegear-zhcn.done"))
                            throw new SetupError("检测到较早试验版未完成的操作。请先用原安装器重试，完成后再更新");
                        NotRunning();
                        // 在写入之前检查冲突和将要用到的目录。不能跟着别的程序留下的链接走。
                        foreach (var p in loader.Keys.Concat(plugin.Keys).Concat(Extra).Concat(new[] { Record, Partner, Mirror, PartnerMirror, Assistant, LocalFiles.Archive }))
                        {
                            At(p);
                            At(p + Backup);
                            At(p + Fresh);
                        }
                        if (Loader(out var problem) == LoaderState.Conflict && (verb != "卸载" || BadProxy))
                            throw new SetupError(problem);
                        result = action() + disk.Report();
                    }
                    finally { mutex.ReleaseMutex(); }
                }
            }, verb);
            return result;
        }

        // 先把换下的内容另存。旁边的备份用于一键恢复，另存还可在它丢失时找回原件。
        void Protect(InstallRecord r, string file, bool shared)
        {
            var hash = Fingerprint(file);
            if (hash == null) return;
            disk.Save(file);
            var paths = shared ? r.Backup : r.Previous;
            if (In(paths, file)) return;
            if (Has(file + Backup) && Fingerprint(file + Backup) != hash) disk.Save(file + Backup, true);
            disk.Write(file + Backup, File.ReadAllBytes(At(file)));
            Add(paths, file);
            r.OriginalHashes[file] = hash;
        }

        string Original(InstallRecord r, string file)
        {
            var backup = file + Backup;
            var hash = Fingerprint(backup);
            if (!r.OriginalHashes.TryGetValue(file, out var original))
            {
                // 已发行的两版没有原件摘要。只对其明确登记的同名备份做兼容。
                if (!r.Valid || hash == null)
                {
                    disk.Note("缺少可核对的原件，已保留当前文件：" + At(file));
                    return null;
                }
                r.OriginalHashes[file] = hash;
                return At(backup);
            }
            if (hash == original) return At(backup);
            var copy = disk.Find(file, original);
            if (copy != null) return copy;
            disk.Note("未找到与原记录相符的备份，当前文件和现有备份均未删除：" + At(file));
            return null;
        }

        void Restore(InstallRecord r, string file, bool template = false, bool legacy = false)
        {
            var original = Original(r, file);
            if (original == null) return;
            var digest = r.OriginalHashes[file];
            if (In(Extra, file) && Has(file))
            {
                // 运行后的设置、日志、缓存优先保留在原位，备份另存。
                if (Fingerprint(file) != digest && original == At(file + Backup)) disk.Save(file + Backup, true, file);
            }
            else if (Fingerprint(file) != digest)
            {
                if (Has(file) && loader.TryGetValue(file, out var expected))
                {
                    // 随包完整配置仅在核心归本工具时可作凭据，玩家后盖的整套也含相同配置。
                    bool ours = Intact(file, expected);
                    if (Same(file, Config))
                    {
                        var before = new DoorstopConfig(File.ReadAllBytes(original));
                        ours = (!before.Conflict && Intact(file, before.Enable()))
                            || (template && (legacy || In(r.Loader, Core)));
                    }
                    // 整套是我们装的，后来坏了的组件另存一份，照样放回原件。
                    if (Library(file) && Identity(file) == null)
                    {
                        disk.Save(file);
                        ours = true;
                    }
                    if (!ours)
                    {
                        // 组件一留可能十几个，现件和旁边的备份到最后分别合并着说。
                        if (Component(file) && original == At(file + Backup)) disk.Keep(At(file));
                        else disk.Note("保留了现在的 " + At(file) + "\n安装前的那份在 " + original);
                        return;
                    }
                }
                else if (Has(file) && !Official(file)) disk.Save(file);
                disk.Write(file, File.ReadAllBytes(original));
                disk.Restored(At(file));
            }
            if (Fingerprint(file + Backup) == digest) disk.Delete(file + Backup);
        }

        const string LegacyConfig = "[UnityDoorstop]\r\nenabled=true\r\ntargetAssembly=BepInEx\\core\\BepInEx.Preloader.dll\r\n";

        bool Supplied(InstallRecord owner, string file, bool legacy)
        {
            if (!Same(file, Config)) return Official(file);
            // 整套换代时核心最后才放回。中途重试时代理可能已经放回或收走。核心后来不见了或坏了，整套也还是我们的。
            if (In(owner.Loader, Core) && (Identity(Core) == null || Intact(Core, loader[Core])))
                return In(owner.Loader, Config) && Intact(file, loader[Config]);
            // 玩家自己的核心按卸载前的代理识别模板。
            return In(owner.Loader, Config) && (legacy
                ? Intact(file, Encoding.ASCII.GetBytes(LegacyConfig))
                : NewProxy && Intact(file, loader[Config]));
        }

        void Merge(InstallRecord record, InstallRecord other)
        {
            // 助手装的整套已经被玩家换掉，剩下同字节的文件也是玩家那套的，不能当成工具装的接过来。
            // 只坏了核心一件不算换过，所以连预加载器一起看。
            bool replaced = In(other.Loader, Core) && new[] { Core, Preloader }.All(f => Has(f) && !Official(f));
            foreach (var file in other.Loader)
                if (!replaced && Supplied(other, file, OldProxy) || In(other.Backup, file)) Add(record.Loader, file);
            foreach (var file in other.Backup)
            {
                Add(record.Backup, file);
                if (!record.OriginalHashes.ContainsKey(file) && other.OriginalHashes.TryGetValue(file, out var hash))
                    record.OriginalHashes[file] = hash;
            }
        }

        void KeepRecord(InstallRecord r)
        {
            if (!r.Valid && Has(Record)) disk.Save(Record);
            if (r.Valid && !Has(Record) && Has(Record + Fresh)) disk.Retry(At(Record), () => File.Move(At(Record + Fresh), At(Record)));
            if (Has(Mirror)) disk.Save(Mirror, true);
        }

        string InstallCore(bool share)
        {
            var before = Installed;
            var r = Read();
            if (!r.Valid && Has(Record)) disk.Note("原汉化记录不完整，将保留无法确认归属的引导文件");
            var partner = Read(true);
            Merge(r, partner);
            if (Filled(Assistant) && (!partner.Valid || !partner.Raw.ContainsKey("gameDir")))
                disk.Note("日常助手还是旧版或缺少记录，请先更新日常助手，再卸载任一工具");
            var files = new Dictionary<string, byte[]>(StringComparer.OrdinalIgnoreCase);
            var start = Filled(Config) ? new DoorstopConfig(disk.Bytes(Config)) : null;
            bool legacy = OldProxy && start?.Legacy == true && !start.Conflict;
            // 旧代理调用 Main，新代理调用 Start。兼容性要按最终落盘的入口及整组依赖判定。
            // 缺旧代理时包里没有同代替代品，改用随包的配套引导，卸载时放回玩家的原件。
            bool replace = !Compatible(legacy);
            if (replace && legacy)
            {
                legacy = false;
                replace = !Compatible(false);
            }
            // 上次整套换到一半：核心已是随包那份，还有组件停在原件，接着换完。
            replace |= In(r.Loader, Core) && Intact(Core, loader[Core]) && r.Backup.Any(f => Library(f) && !Intact(f, loader[f]) &&
                r.OriginalHashes.TryGetValue(f, out var hash) && Fingerprint(f) == hash);
            bool fresh = !Filled(Core);
            // 清单丢失时，本版及历史包中路径和内容都吻合的插件仍属汉化。
            // 不能把整套缺记录的包当成手装旧件，导致点卸载后 DLL 又被放回。
            bool manual = !r.Valid && !Has(Record) && !Has(Mirror) && !Official(PluginDll);
            foreach (var path in plugin.Keys.OrderBy(p => p == PluginDll ? 0 : 1))
            {
                if (Has(path))
                {
                    if (manual) Protect(r, path, false);
                    else if (!Official(path) || !r.Valid && !Intact(path, plugin[path])) disk.Save(path);
                }
                files.Add(path, plugin[path]);
            }
            // 残缺旧引导换代时整套保管，交给另一安装器后同版组件也能原位还原。
            if (replace && !fresh && !Intact(Core, loader[Core]))
                foreach (var path in loader.Keys.Where(p => Has(p) && !In(r.Loader, p) && !In(r.Backup, p)))
                    Protect(r, path, true);
            foreach (var item in loader)
            {
                string path = item.Key;
                byte[] data = item.Value;
                if (Same(path, Config) && start != null && !start.Conflict && start.Legacy == legacy)
                    data = start.Enable();
                else if (Same(path, Proxy) && (legacy || !replace && NewProxy && (!In(r.Loader, Proxy) || !In(r.Loader, Core) || !Official(Core)))) continue;
                else if (path != Proxy && path != Config)
                {
                    if (Filled(path) && (!Library(path) || !replace)) continue;
                    if (!Library(path) && !fresh && !In(r.Loader, path)) continue;
                }
                if (Intact(path, data)) continue;
                if (Has(path))
                {
                    if (!In(r.Loader, path) || In(r.Backup, path)) Protect(r, path, true);
                    else if (!Official(path)) disk.Save(path);
                }
                Add(r.Loader, path);
                files[path] = data;
            }
            // 原来的手装内容不会因重装而更新。已确认过的摘要只从旧记录继承。
            foreach (var path in r.Previous.Concat(r.Backup)) Original(r, path);
            // 老安装器把运行时设置也列为手装件。新版不写它们，趁旧记录仍可核对时
            // 将有差异的备份归档，当前设置留在原位。旧助手随后精简记录也不会丢失原件。
            foreach (var path in r.Previous.Where(p => In(pluginLeftovers, p)).ToArray())
            {
                if (!Has(path) || !r.OriginalHashes.TryGetValue(path, out var hash) || Fingerprint(path + Backup) != hash) continue;
                Restore(r, path);
                r.Previous.Remove(path);
                r.OriginalHashes.Remove(path);
            }
            KeepRecord(r);
            r.Version = Version;
            r.GameDir = root;
            r.Plugin = plugin.Keys.ToList();
            disk.Write(Record, Encode(r));
            foreach (var path in files.Keys.OrderBy(f => f == PluginDll ? 0 : f == Core ? 1 : f == Proxy ? 4 : f == Config ? 3 : 2))
                disk.Write(path, files[path]);
            if (share) Share();
            Thread.Sleep(210);
            if (!Complete || Loader(out _) != LoaderState.Good) throw new SetupError(AntiVirus);
            return (before == null ? "装好了" : before == Version ? "已重新安装" : "已更新到 " + Version) + "。照常从 DMM 启动游戏即可";
        }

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

        // 受管文件被玩家换过时，更新保留新旧两份。按内容去重，不覆盖任何未知同名文件。

        bool OtherPlugins()
        {
            var dirs = new Stack<string>(new[] { At(@"BepInEx\plugins"), At(@"BepInEx\patchers") });
            var ours = At(PluginDll);
            while (dirs.Count != 0)
            {
                var directory = dirs.Pop();
                if (!Directory.Exists(directory)) continue;
                if (LocalFiles.Link(directory)) return true;
                foreach (var path in Directory.EnumerateFiles(directory))
                    if (Same(Path.GetExtension(path), ".dll") && !Same(ours, path)) return true;
                foreach (var sub in Directory.EnumerateDirectories(directory)) dirs.Push(sub);
            }
            return false;
        }

        void HandOver(InstallRecord record, InstallRecord other)
        {
            if (record.Loader.Count == 0 && record.Backup.Count == 0) return;
            if (!other.Valid)
            {
                disk.Note("助手的安装记录不可用，BepInEx 留给日常助手用。请用新版助手重新安装");
                return;
            }
            // 已安装的旧版本没有副本。若存在副本，两份均独立读取、保留各自的附加字段。
            var copy = Read(true, true);
            var target = other.Receive(record);
            if (copy.Valid) disk.Write(PartnerMirror, copy.Receive(record));
            disk.Write(Partner, target);
            disk.Note("BepInEx 留给日常助手用");
        }

        string UninstallCore()
        {
            var r = Read();
            bool hasPartner = Filled(Assistant);
            bool taken = Loader(out _) == LoaderState.Conflict, more = taken || OtherPlugins();
            if (!r.Valid && !Has(Record) && !Has(Mirror) && !plugin.Keys.Any(Has))
                return "没有安装汉化";
            // 安装过程中留下的临时件和损坏记录没有可信归属，另存而不当原件恢复。
            KeepRecord(r);
            // 早期的记录没有游戏目录，要靠插件原件作证。先补全再删插件，卸到一半再来才认得出。
            if (r.Valid && !r.Raw.ContainsKey("GameDir"))
            {
                foreach (var path in r.Previous.Concat(r.Backup)) Original(r, path);
                disk.Write(Record, Encode(r));
            }
            foreach (var file in plugin.Keys.Concat(loader.Keys).Concat(new[] { Record }))
            {
                if (Has(file + Fresh))
                {
                    if (!plugin.TryGetValue(file, out var data)) loader.TryGetValue(file, out data);
                    // 放回原件时停下留的，原件别处还有一份。
                    bool copy = r.OriginalHashes.TryGetValue(file, out var first) && Fingerprint(file + Fresh) == first &&
                        (Fingerprint(file + Backup) == first || Fingerprint(file) == first || disk.Find(file, first) != null);
                    if (Same(file, Config) || copy) disk.Delete(file + Fresh); else disk.Interrupted(file, data);
                }
                if (Has(file + Backup + Fresh)) disk.Save(file + Backup + Fresh, true);
            }
            if (hasPartner) HandOver(r, Read(true));
            if (Has(pluginLeftovers[0])) disk.Note("保留汉化设置：" + At(pluginLeftovers[0]));

            foreach (var path in plugin.Keys.OrderBy(f => f == PluginDll ? 0 : 1))
            {
                if (In(r.Previous, path)) { Restore(r, path); continue; }
                if (!Has(path)) continue;
                if (!Official(path)) disk.Save(path, true);
                else disk.Delete(path);
            }
            foreach (var path in r.Previous.Where(f => In(Extra, f))) Restore(r, path);
            bool manual = Has(PluginDll);
            // 玩家后来整包换过引导时，新旧版可能共用相同文件。按单件摘要删会拆散玩家的引导。
            bool legacy = OldProxy;
            bool template = Supplied(r, Config, legacy);
            // 核心读不出来时看预加载器：是玩家那一代的，就是玩家换过整套以后核心又坏了，不然是我们的坏件。
            bool Foreign(string file) => Identity(file) != null && !Official(file);
            bool changed = (In(r.Loader, Core) || In(r.Backup, Core)) && (Identity(Core) != null ? Foreign(Core) :
                Has(Core) && Foreign(Preloader) && !(r.OriginalHashes.TryGetValue(Preloader, out var old) && Fingerprint(Preloader) == old));
            // 玩家自己的核心可能与后来装入的版本共用同一个依赖项，连同修好的组件一起保留。
            bool ownCore = In(r.Loader, Core);
            var kept = r.Loader.Where(p => !ownCore && Component(p) && Has(p)).Select(At).ToArray();
            if (!hasPartner && kept.Length > 0)
            {
                var paths = kept.Length > 5 ? At(@"BepInEx\core") + "（" + kept.Length + " 个文件）" : string.Join("\n", kept);
                disk.Note("BepInEx 是你自己装的，留着没动。安装时补上的文件也留着，不影响使用：\n" + paths);
            }
            bool alone = !hasPartner && !more && !manual;
            var removed = new string[0];
            if (alone && changed)
            {
                // 记录马上就删，留在旁边的旧备份以后会被当成玩家这一套的原件放回去。
                foreach (var path in loader.Keys.Concat(Extra).Where(f => Has(f + Backup))) disk.Save(path + Backup, true, path);
            }
            else if (alone)
            {
                // 坏的代理放回去，游戏打不开。收进保留目录，当成没有这份备份。
                if (In(r.Backup, Proxy) && Original(r, Proxy) is string bad && !Is64Bit(File.ReadAllBytes(bad)))
                {
                    if (Same(bad, At(Proxy + Backup))) disk.Save(Proxy + Backup, true, Proxy); else disk.Saved(bad, Proxy);
                    r.Backup.Remove(Proxy);
                }
                // 玩家自己的核心要靠代理认配置，所以先还配置。整套是我们装的，先关掉入口，核心最后放回。
                foreach (var path in r.Loader.Union(r.Backup).OrderBy(f => f == Config && !ownCore ? 0 : f == Proxy ? 1 : f == Core ? 3 : 2))
                {
                    if (!ownCore && Component(path)) continue;
                    bool isSupplied = Same(path, Config) ? template : Official(path);
                    if (In(r.Backup, path)) { Restore(r, path, template, legacy); continue; }
                    if (!Has(path)) continue;
                    if (isSupplied) disk.Delete(path);
                    else if (Same(path, Core)) disk.Save(path, true);
                    else disk.Keep(At(path));
                }
                removed = new[] { Config, Proxy }.Where(f => !ownCore && In(r.Loader, f) && !In(r.Backup, f) && !Has(f)).ToArray();
                if (removed.Length != 0 && Has(Core))
                    disk.Note("安装时补上的 " + string.Join("、", removed) + " 已经收走，这套 BepInEx 现在不会启动。还要用它，请从它的官方包里把收走的文件放回游戏目录");
            }
            // 没换成就卸，或者上次已经放回去了，核心都还是安装前那份。
            if (changed) disk.Note(r.OriginalHashes.TryGetValue(Core, out var hash) && Fingerprint(Core) == hash
                ? "BepInEx 是你自己装的，留着没动" : "游戏里的 BepInEx 已经换过，没有动它");
            else if (more || manual) disk.Note(taken ? "BepInEx 可能有别的 mod 工具在用，留着没动" : "还有别的插件在用 BepInEx，留着没动");
            else if (!hasPartner && !ownCore && Has(Core) && kept.Length == 0 && removed.Length == 0)
                disk.Note("没有记录能确认 BepInEx 是汉化装的，留着没动，不影响游戏" +
                    (Has(Proxy) ? "。确定没有别的插件在用，可以把 winhttp.dll 移到别的文件夹，它就不再启动" : ""));
            if (!hasPartner)
            {
                var backups = r.Backup.Where(p => (changed || manual || more || Component(p)) && Has(p + Backup)).Select(p => At(p + Backup)).ToArray();
                if (backups.Length != 0)
                    disk.Note("旁边文件名带 .zhcn-backup 的是安装前的文件，也都留着：\n" +
                        string.Join("\n", backups.Take(5)) + (backups.Length <= 5 ? "" : "\n等 " + backups.Length + " 个"));
            }
            disk.Delete(Record);
            foreach (var d in plugin.Keys.Concat(r.Loader).Concat(new[] { Record }).SelectMany(Parents)
                .Distinct(StringComparer.OrdinalIgnoreCase).OrderByDescending(s => s.Length))
            {
                var dir = Path.Combine(root, d);
                Try(() => { if (Directory.Exists(dir) && !LocalFiles.Link(dir) && !Directory.EnumerateFileSystemEntries(dir).Any()) Directory.Delete(dir); });
            }
            return manual ? "已放回原有的手动汉化" : "汉化已卸载，设置和运行记录已保留";
        }

        static IEnumerable<string> Parents(string file)
        {
            for (var d = Path.GetDirectoryName(file); !string.IsNullOrEmpty(d); d = Path.GetDirectoryName(d)) yield return d;
        }

        // ───── 公用 ─────

        void NotRunning() { if (GameDir.IsRunning(root)) throw new SetupError("游戏还开着。先关掉游戏，再点一次"); }

        void Guard(Action act, string what)
        {
            try { act(); }
            catch (UnauthorizedAccessException) { throw new NeedAdmin(); }
            // 225、226：系统说文件有病毒或已隔离
            catch (IOException e) when (e is FileNotFoundException || (e.HResult & 0xFFFF) == 225 || (e.HResult & 0xFFFF) == 226) { throw new SetupError(AntiVirus); }
            catch (IOException e) when ((e.HResult & 0xFFFF) == 112 || (e.HResult & 0xFFFF) == 39)
            {
                throw new SetupError("磁盘空间不足，操作没有完成。原来的文件和备份都还在，请不要删除。腾出空间后，用同一个版本再试一次");
            }
            catch (IOException e) when (e.Data["LockedFile"] is string path)
            {
                throw new SetupError(what + "没有完成：" + path + " 正被别的程序占着。请关掉占用它的程序（或者重启电脑），再点一次" + what);
            }
            catch (IOException e) { throw new SetupError(what + "没有完成：" + e.Message.TrimEnd('。', '.') + "。请关掉游戏和占用这些文件的程序，再试一次"); }
        }

        static void Try(Action act) { try { act(); } catch (Exception e) when (e is IOException || e is UnauthorizedAccessException) { } }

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
