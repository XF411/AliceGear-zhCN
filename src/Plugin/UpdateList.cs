using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Text.RegularExpressions;

namespace AliceGearZhCN
{
#pragma warning disable CS0649 // 字段由 JsonUtility 填
    /// <summary>发布页上的一版。字段名和接口返回的一样，JsonUtility 按名字填。</summary>
    [Serializable]
    internal sealed class Release
    {
        public string tag_name, published_at, body;
        public bool draft, prerelease;

        public string Version => ReleaseVersion.FromTag(tag_name);

        /// <summary>按本机时区的发布日期，读不出来是空的。</summary>
        public string Date => DateTimeOffset.TryParse(published_at, CultureInfo.InvariantCulture, DateTimeStyles.AssumeUniversal, out var t)
            ? t.ToLocalTime().ToString("yyyy-MM-dd", CultureInfo.InvariantCulture) : "";
    }

    /// <summary>接口返回的最外层是数组，JsonUtility 不认，包一层再读。</summary>
    [Serializable]
    internal sealed class ReleasePage { public Release[] items; }
#pragma warning restore CS0649

    /// <summary>从发布列表里挑出比当前新的版本。</summary>
    internal sealed class UpdateList
    {
        public const int PageSize = 100, MaxPages = 10;

        readonly string current;
        readonly List<Release> found = new List<Release>();

        public UpdateList(string current) { this.current = current; }

        /// <summary>
        /// 一页一页往后翻，翻到当前版本或翻完为止。哪一页没取到就抛异常，整个不算：不能给人看一份漏了几版的清单。
        /// fetch 取一页，把内容交给第二个参数，取不到就抛；read 是 JsonUtility。都从外面传进来，方便离线测试。
        /// </summary>
        public IEnumerator Collect(Func<int, Action<string>, IEnumerator> fetch, Func<string, ReleasePage> read)
        {
            bool done = false;
            for (int page = 1; !done; page++)
            {
                if (page > MaxPages) throw new FormatException("版本太多，没翻到头");
                string text = null;
                for (var steps = fetch(page, t => text = t); steps.MoveNext();) yield return steps.Current;
                // 出错时返回的是对象。JsonUtility 遇到对不上的字段会直接跳过，不报错，所以自己先看一眼
                if (text == null || !text.TrimStart().StartsWith("[", StringComparison.Ordinal)) throw new FormatException("返回的不是发布列表");
                done = Add(read("{\"items\":" + text + "}").items ?? new Release[0]);
            }
        }

        /// <summary>返回不用再往后翻了。</summary>
        bool Add(Release[] page)
        {
            bool done = page.Length < PageSize;
            foreach (var r in page)
            {
                var version = r.Version;
                if (version == null || r.draft) continue;
                if (!ReleaseVersion.Newer(version, current)) { done = true; continue; }
                if (!ReleaseVersion.IsTest(current) && (r.prerelease || ReleaseVersion.IsTest(version))) continue;
                // 翻页时正好发了新版，上一页最后一个会在下一页再出现一次
                if (found.All(x => x.Version != version)) found.Add(r);
            }
            return done;
        }

        /// <summary>从新到旧。</summary>
        public List<Release> Newer() => found.OrderBy(r => r.Version, Comparer<string>.Create((a, b) =>
            ReleaseVersion.Newer(a, b) ? -1 : ReleaseVersion.Newer(b, a) ? 1 : 0)).ToList();
    }

    /// <summary>比较发行版和预发行版，规则和日常助手的一样：beta.10 排在 beta.9 后，正式版排在同号测试版后。</summary>
    internal static class ReleaseVersion
    {
        static readonly Regex Syntax = new Regex(@"^(\d+\.\d+\.\d+)(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?(?:\+[\w.-]+)?$");

        /// <summary>标签或程序集里的版本号：开头的 v 可有可无，+ 后面的不要。认不出是 null。</summary>
        public static string FromTag(string tag)
        {
            var m = Syntax.Match((tag ?? "").TrimStart('v', 'V'));
            return m.Success && Version.TryParse(m.Groups[1].Value, out _) ? m.Value.Split('+')[0] : null;
        }

        /// <summary>是不是 beta 之类的测试版。</summary>
        public static bool IsTest(string version) => Syntax.Match(version).Groups[2].Success;

        /// <summary>a 比 b 新。有一个认不出就算不是。</summary>
        public static bool Newer(string a, string b)
        {
            Match left = Syntax.Match(a ?? ""), right = Syntax.Match(b ?? "");
            if (!left.Success || !right.Success || !Version.TryParse(left.Groups[1].Value, out var x) || !Version.TryParse(right.Groups[1].Value, out var y)) return false;
            if (x != y) return x > y;
            if (!left.Groups[2].Success || !right.Groups[2].Success) return !left.Groups[2].Success && right.Groups[2].Success;
            string[] p = left.Groups[2].Value.Split('.'), q = right.Groups[2].Value.Split('.');
            for (int i = 0; i < Math.Min(p.Length, q.Length); i++)
            {
                if (p[i] == q[i]) continue;
                bool n = ulong.TryParse(p[i], out var l), m = ulong.TryParse(q[i], out var r);
                if (n != m) return m;
                if (!n) return string.CompareOrdinal(p[i], q[i]) > 0;
                if (l != r) return l > r;
            }
            return p.Length > q.Length;
        }
    }
}
