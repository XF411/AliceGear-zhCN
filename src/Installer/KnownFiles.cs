using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;

namespace AliceGearZhCN.Setup
{
    // 同一份文件放在不同的路径，归属也可能不同。表只用于核对，不提供要操作的路径。
    internal sealed class KnownFiles
    {
        readonly HashSet<string> entries = new HashSet<string>(StringComparer.OrdinalIgnoreCase);

        internal KnownFiles()
        {
            using (var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("known-files.txt"))
            using (var reader = new StreamReader(stream, Encoding.UTF8))
            {
                string line;
                while ((line = reader.ReadLine()) != null)
                {
                    if (line.StartsWith("#") || line.Length == 0) continue;
                    var split = line.IndexOf(" # ", StringComparison.Ordinal);
                    if (split <= 65 || line[64] != ' ') throw new SetupError("随包的历史文件表格式有误，请重新下载安装器");
                    entries.Add(line.Substring(0, split).Replace('/', '\\'));
                }
            }
        }

        internal static string Digest(byte[] bytes)
        {
            using (var sha = new SHA256Cng())
                return BitConverter.ToString(sha.ComputeHash(bytes)).Replace("-", "");
        }

        internal void Include(Dictionary<string, byte[]> files)
        {
            foreach (var f in files) entries.Add(Digest(f.Value) + " " + f.Key);
        }

        internal bool Matches(string file, string hash) => entries.Contains(hash + " " + file.Replace('/', '\\'));
    }
}
