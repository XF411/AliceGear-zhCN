using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;

namespace AliceGearZhCN.Setup
{
    // 不执行玩家 DLL。仅当有不同于内嵌版的程序集时，按将实际使用的整套文件验证。
    public sealed class LibraryIdentity : MarshalByRefObject
    {
        internal static bool Compatible(Dictionary<string, byte[]> shipped, Func<string, byte[]> existing, bool useLegacy)
        {
            var byPath = shipped.ToDictionary(p => p.Key, p => existing(p.Key) ?? p.Value);
            // .NET Framework 禁止同一反射域用两组字节加载同名程序集。内嵌与现有文件
            // 各在一个短生命周期域中只读元数据，避免重查或切换目录时拿到上次的版本。
            var domain = AppDomain.CreateDomain("ZhCN BepInEx metadata");
            try
            {
                var type = typeof(LibraryIdentity);
                var reader = (LibraryIdentity)domain.CreateInstanceFromAndUnwrap(type.Assembly.Location, type.FullName);
                return reader.Match(byPath, ReadExpected(shipped), useLegacy);
            }
            finally { AppDomain.Unload(domain); }
        }

        static Dictionary<string, string> ReadExpected(Dictionary<string, byte[]> shipped)
        {
            var domain = AppDomain.CreateDomain("ZhCN BepInEx reference");
            try
            {
                var type = typeof(LibraryIdentity);
                var reader = (LibraryIdentity)domain.CreateInstanceFromAndUnwrap(type.Assembly.Location, type.FullName);
                return reader.Names(shipped);
            }
            finally { AppDomain.Unload(domain); }
        }

        public Dictionary<string, string> Names(Dictionary<string, byte[]> files) =>
            files.ToDictionary(item => item.Key, item => Assembly.ReflectionOnlyLoad(item.Value).FullName);

        public bool Match(Dictionary<string, byte[]> files, Dictionary<string, string> names, bool useLegacy)
        {
            try
            {
                var modules = new Dictionary<string, Assembly>(StringComparer.OrdinalIgnoreCase);
                bool oldHarmonyShim = false;
                foreach (var item in files)
                {
                    var expected = new AssemblyName(names[item.Key]);
                    var bytes = item.Value;
                    var actual = Assembly.ReflectionOnlyLoad(bytes);
                    var id = actual.GetName();
                    if (id.Name != expected.Name || !Token(id, expected) || !Series(expected.Version, id.Version)) return false;
                    if (id.Name == "0Harmony20")
                        oldHarmonyShim = KnownFiles.Digest(bytes) == "4B2FA06106044896E84D0A739A646333D98A34FA2C61C4D1EEFC0BF96F964211";
                    modules.Add(id.Name, actual);
                }
                if (modules["BepInEx"].GetName().Version != modules["BepInEx.Preloader"].GetName().Version) return false;
                var entry = modules["BepInEx.Preloader"].GetType(
                    useLegacy ? "BepInEx.Preloader.Entrypoint" : "Doorstop.Entrypoint", false);
                var method = entry?.GetMethod(useLegacy ? "Main" : "Start",
                    BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly,
                    null, Type.EmptyTypes, null);
                if (method == null || method.IsGenericMethod || method.ReturnType.FullName != "System.Void") return false;
                foreach (var module in modules.Values)
                foreach (var reference in module.GetReferencedAssemblies())
                {
                    if (!modules.TryGetValue(reference.Name, out var dependency))
                    {
                        if (reference.Name.StartsWith("Mono.") || reference.Name.StartsWith("MonoMod.") ||
                            reference.Name.StartsWith("BepInEx") || reference.Name.Contains("Harmony")) return false;
                        continue;
                    }
                    var target = dependency.GetName();
                    // 5.4.21.0 原包中这个兼容层引用 21 年的 MonoMod，实际随附的是 22 年版。
                    bool legacy = oldHarmonyShim && module.GetName().Name == "0Harmony20" &&
                        (reference.Name == "MonoMod.Utils" || reference.Name == "MonoMod.RuntimeDetour") &&
                        reference.Version == new Version(21, 8, 5, 1) && target.Version == new Version(22, 1, 29, 1);
                    if (!Token(reference, target) || !legacy && reference.Version.Major != target.Version.Major ||
                        reference.Version > target.Version) return false;
                }
                return true;
            }
            catch (Exception e) when (e is BadImageFormatException || e is FileLoadException ||
                                       e is ArgumentException || e is FileNotFoundException || e is TypeLoadException ||
                                       e is AmbiguousMatchException) { return false; }
        }

        static bool Token(AssemblyName a, AssemblyName b) =>
            (a.GetPublicKeyToken() ?? Array.Empty<byte>()).SequenceEqual(b.GetPublicKeyToken() ?? Array.Empty<byte>());

        static bool Series(Version a, Version b) => a.Major == b.Major && a.Minor == b.Minor;
    }
}
