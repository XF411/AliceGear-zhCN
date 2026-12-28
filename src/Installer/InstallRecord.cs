using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;

namespace AliceGearZhCN.Setup
{
    // 读老格式只接受内嵌包和程序自己列出的名字。不能因为清单里有一条路径就操作它。
    public sealed class InstallRecord
    {
        public string Version { get; set; }
        public string GameDir { get; set; }
        public List<string> Loader { get; set; } = new List<string>();
        public List<string> Plugin { get; set; } = new List<string>();
        public List<string> Backup { get; set; } = new List<string>();
        public List<string> Previous { get; set; } = new List<string>();
        public Dictionary<string, string> OriginalHashes { get; set; } = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        internal Dictionary<string, object> Raw;
        internal bool Valid => Raw != null;

        internal static InstallRecord Read(string text, string root, bool assistant, bool legacyProof,
            IEnumerable<string> loader, IEnumerable<string> plugin, IEnumerable<string> extra)
        {
            var empty = new InstallRecord();
            if (string.IsNullOrWhiteSpace(text)) return empty;
            try
            {
                string Key(string name) => assistant ? char.ToLowerInvariant(name[0]) + name.Substring(1) : name;
                var obj = new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(text);
                if (obj == null || !obj.TryGetValue(Key("Version"), out var v) || !(v is string version)
                    || !Regex.IsMatch(version, @"^\d{1,5}\.\d{1,5}\.\d{1,5}([-+.][a-zA-Z0-9.-]+)?$")) return empty;
                if (obj.TryGetValue(Key("GameDir"), out var location))
                {
                    if (!(location is string game) || !string.Equals(root, game.Replace('/', '\\').TrimEnd('\\'), StringComparison.OrdinalIgnoreCase)) return empty;
                }
                else if (!legacyProof || !Regex.IsMatch(version, assistant ? @"^0\.1\.0-(beta\.[1-8]|dev)$" : @"^0\.1\.0-beta\.[1-3]$"))
                    return empty;

                List<string> Select(string key, IEnumerable<string> candidates, bool optional = false)
                {
                    if (optional && !obj.ContainsKey(key)) return new List<string>();
                    if (!obj.TryGetValue(key, out var value) || !(value is IList items)) throw new ArgumentException();
                    var paths = new HashSet<string>(items.OfType<string>().Select(s => s.Replace('/', '\\')), StringComparer.OrdinalIgnoreCase);
                    var result = candidates.Where(paths.Contains).Distinct(StringComparer.OrdinalIgnoreCase).ToList();
                    if (paths.Count != result.Count || items.Count != paths.Count) throw new ArgumentException();
                    return result;
                }
                var record = new InstallRecord
                {
                    Raw = obj, GameDir = root, Version = version,
                    Loader = Select(Key("Loader"), loader),
                    Backup = Select(Key("Backup"), loader.Concat(extra)),
                    Plugin = Select(Key("Plugin"), plugin),
                    Previous = assistant ? new List<string>() : Select("Previous", plugin.Concat(extra), true)
                };
                if (assistant) foreach (var name in Select("legacyZhBackup", loader.Concat(extra), true))
                    if (!record.Backup.Contains(name)) record.Backup.Add(name);
                if (obj.TryGetValue(Key("OriginalHashes"), out var hashes) || obj.TryGetValue("Originals", out hashes))
                {
                    if (!(hashes is Dictionary<string, object> pairs)) return empty;
                    foreach (var entry in pairs)
                        if (entry.Value is string hash && Regex.IsMatch(hash, @"^[0-9a-fA-F]{64}$"))
                            record.OriginalHashes[entry.Key.Replace('/', '\\')] = hash.ToUpperInvariant();
                }
                return record;
            }
            catch (Exception e) when (e is ArgumentException || e is FormatException || e is InvalidOperationException || e is OverflowException)
            { return empty; }
        }

        // 助手的其他字段原样保留。只传已核实的引导和备份，不传汉化 DLL 或词库。
        internal byte[] Receive(InstallRecord from)
        {
            Raw["loader"] = Loader.Union(from.Loader, StringComparer.OrdinalIgnoreCase).ToArray();
            Raw["backup"] = Backup.Union(from.Backup, StringComparer.OrdinalIgnoreCase).ToArray();
            if (Raw.ContainsKey("gameDir"))
            {
                foreach (string name in from.Backup)
                    if (from.OriginalHashes.TryGetValue(name, out var hash)) OriginalHashes[name] = hash;
                Raw["originalHashes"] = OriginalHashes;
            }
            return Setup.Encode(Raw);
        }
    }
}
