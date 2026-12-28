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
        // BepInEx x64 5.4.21.0 原配的旧 Doorstop。只与 [UnityDoorstop] 配对使用。
        const string LegacyProxy = "CF9DD372CA0DDBE01153502C49F8F756197BB260001792FE766F6C0242DC7FC0";
        bool OldProxy => Filled(Proxy) && Same(Fingerprint(Proxy), LegacyProxy);
        const string Proxy = "winhttp.dll", Config = "doorstop_config.ini", Log = @"BepInEx\LogOutput.log";
        const string LoaderPart = "loader/", PluginPart = "plugin/", Fresh = ".zhcn-new", Backup = ".zhcn-backup";
        const string AntiVirus = "有文件不见了，可能是被杀毒软件隔离了。请检查隔离区或保护历史记录，确认安装包来源可靠后再重试。若再次被拦截，请停止安装，联系安装包提供者";
        // 依赖集合直接来自内嵌同一发行包，含 HarmonyXInterop 和附属程序集。
        static bool Library(string file) => file.StartsWith(@"BepInEx\core\", StringComparison.OrdinalIgnoreCase)
            && file.EndsWith(".dll", StringComparison.OrdinalIgnoreCase);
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
            if (!Filled(file) || new FileInfo(At(file)).Length > 1024 * 1024) return new InstallRecord();
            var bytes = "";
            LocalFiles.Retry(() => bytes = File.ReadAllText(At(file)));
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

        // 接受兼容的旧引导。组件残缺或身份不符时，先保存原件再装入完整依赖。
        bool Compatible(bool legacy)
        {
            var assemblies = loader.Where(f => Library(f.Key)).ToDictionary(f => f.Key, f => f.Value);
            if (assemblies.All(f => !Filled(f.Key) || Intact(f.Key, f.Value))) return !legacy;
            return LibraryIdentity.Compatible(assemblies, key => Filled(key) ? File.ReadAllBytes(At(key)) : null, legacy);
        }

        public LoaderState Loader(out string problem)
        {
            problem = null;
            if (Has(@"BepInEx\core\BepInEx.Core.dll")) problem = "游戏里装着 BepInEx 6，汉化需要 BepInEx 5，请先移走不兼容的版本";
            else if (Filled(Proxy) && !Is64Bit(At(Proxy))) problem = "游戏目录的 winhttp.dll 不是有效的 64 位引导，请先检查它的来源";
            else if (Filled(Proxy) && !Official(Proxy) && !OldProxy) problem = "其他工具占用了 winhttp.dll。请先检查该工具再重试";
            if (problem != null) return LoaderState.Conflict;
            if (!Has(Core) && !Has(Proxy) && !Has(Config)) return LoaderState.None;
            var config = Filled(Config) ? new DoorstopConfig(File.ReadAllBytes(At(Config))) : null;
            if (config?.Conflict == true && (config.TargetDeclared || !In(Read().Loader, Config) && !In(Read(true).Loader, Config)))
            {
                problem = "请先检查 doorstop_config.ini 是否有其他启动目标或重复的开关。原文件已保留";
                return LoaderState.Conflict;
            }
            return !Filled(Proxy) || config == null || config.Conflict || config.Disabled || config.MissingTarget ||
                config.Legacy != OldProxy || loader.Keys.Where(Library).Any(f => !Filled(f)) || !Compatible(config.Legacy)
                ? LoaderState.Broken : LoaderState.Good;
        }

        bool Intact(string path, byte[] data) => Has(path) && new FileInfo(At(path)).Length == data.Length && Fingerprint(path) == KnownFiles.Digest(data);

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
                        foreach (var p in loader.Keys.Concat(plugin.Keys).Concat(Extra).Concat(new[] { Record, Partner, Mirror, PartnerMirror, Assistant }))
                        {
                            At(p);
                            At(p + Backup);
                            At(p + Fresh);
                        }
                        if (Loader(out var problem) == LoaderState.Conflict) throw new SetupError(problem);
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

        void Restore(InstallRecord r, string file)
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
                if (Has(file) && !Official(file)) disk.Save(file);
                disk.Write(file, File.ReadAllBytes(original));
                disk.Note("已恢复 " + At(file));
            }
            if (Fingerprint(file + Backup) == digest) disk.Delete(file + Backup);
        }

        void Merge(InstallRecord record, InstallRecord other)
        {
            foreach (var file in other.Loader)
                if (Official(file) || In(other.Backup, file)) Add(record.Loader, file);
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
            var start = Filled(Config) ? new DoorstopConfig(File.ReadAllBytes(At(Config))) : null;
            bool legacy = OldProxy && start?.Legacy == true && !start.Conflict;
            // 旧代理调用 Main，新代理调用 Start。兼容性要按最终落盘的入口及整组依赖判定。
            // 缺旧代理时包里没有同代替代品，改用随包的配套引导，卸载时放回玩家的原件。
            bool replace = !Compatible(legacy);
            if (replace && legacy)
            {
                legacy = false;
                replace = !Compatible(false);
            }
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
            if (replace && !fresh)
                foreach (var path in loader.Keys.Where(p => Has(p) && !In(r.Loader, p) && !In(r.Backup, p)))
                    Protect(r, path, true);
            foreach (var item in loader)
            {
                string path = item.Key;
                byte[] data = item.Value;
                if (Same(path, Config) && start != null && !start.Conflict && start.Legacy == legacy)
                    data = start.Enable();
                else if (Same(path, Proxy) && legacy) continue;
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
            foreach (var path in files.Keys.OrderBy(f => f == PluginDll ? 0 : f == Proxy ? 2 : 1))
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
                disk.Note("助手的安装记录不可用，已保留共用引导。请用新版助手重新安装");
                return;
            }
            // 已安装的旧版本没有副本。若存在副本，两份均独立读取、保留各自的附加字段。
            var copy = Read(true, true);
            var target = other.Receive(record);
            if (copy.Valid) disk.Write(PartnerMirror, copy.Receive(record));
            disk.Write(Partner, target);
            disk.Note("共用引导交给日常助手管理");
        }

        string UninstallCore()
        {
            var r = Read();
            bool hasPartner = Filled(Assistant);
            bool more = OtherPlugins();
            if (!r.Valid && !Has(Record) && !Has(Mirror) && !plugin.Keys.Any(Has))
                return "没有安装汉化";
            // 安装过程中留下的临时件和损坏记录没有可信归属，另存而不当原件恢复。
            KeepRecord(r);
            foreach (var file in plugin.Keys.Concat(loader.Keys).Concat(new[] { Record }))
            {
                if (Has(file + Fresh)) disk.Save(file + Fresh, true);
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
            if (!hasPartner && !more && !manual && (!Has(Core) || Official(Core)))
            {
                foreach (var path in r.Loader.Union(r.Backup).OrderBy(f => f == Proxy ? 0 : 1))
                {
                    if (In(r.Backup, path)) { Restore(r, path); continue; }
                    if (!Has(path)) continue;
                    if (Official(path)) disk.Delete(path);
                    else disk.Note("保留修改过的文件：" + At(path));
                }
            }
            foreach (var path in r.Backup.Where(f => In(loaderLeftovers, f)))
                if (Has(path + Backup)) disk.Note("保留已有运行文件与备份：" + At(path + Backup));
            if (!r.Valid && Has(Core)) disk.Note("无法确认原来引导的来源，已保留 BepInEx");
            else if (more || manual) disk.Note("还有别的插件在用 BepInEx，已保留引导");
            else if (Has(Core)) disk.Note("BepInEx 不是汉化装的，已保留");
            if (!hasPartner && r.Backup.Any(path => Has(path + Backup)))
                disk.Note("引导原件还在对应文件旁边，文件名多了 " + Backup + "，请一并保留");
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
