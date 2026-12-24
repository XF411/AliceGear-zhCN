using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using HarmonyLib;
using UnityEngine;
using UnityEngine.UI;

namespace AliceGearZhCN
{
    /// <summary>
    /// 往游戏原来的位图字体对象里补中文字形。字体对象不换，字号、行距、气泡尺寸的计算都不受影响。
    /// 回标题后游戏会重新载入字体，所以按对象判断，见到新的就重做。
    /// </summary>
    internal static class FontPatcher
    {
        // 游戏字体 → 字形包里的字体
        static readonly Dictionary<string, string> faceOf = new Dictionary<string, string>
        {
            { "common_font_0", "common_font_0" }, { "common_font_0_Multi", "common_font_0" },
            { "install_font", "common_font_0" }, { "common_font_1", "common_font_1" },
        };
        const int AtlasCount = 3; // 上面四个字体实际用三张图集，都建好后就不用留着像素数据了

        static Task<FontPack> pack;
        // 只留弱引用，不妨碍游戏卸载字体
        static readonly Dictionary<int, WeakReference> done = new Dictionary<int, WeakReference>();
        // 原图集名 → 大图集。静态引用加 HideFlags，游戏定期清理无引用资源时不会被回收
        static readonly Dictionary<string, Texture2D> atlases = new Dictionary<string, Texture2D>();
        static Action<string> log;

        public static void Install(HookSet hooks, string path, Action<string> info)
        {
            log = info;
            pack = Task.Run(() => FontPack.Load(path)); // 解压几十 MB，放到后台
            hooks.Add("字体", "FontUpdateTracker.TrackText", 1, new[] { AccessTools.Method(typeof(FontUpdateTracker), "TrackText") },
                postfix: new HarmonyMethod(typeof(FontPatcher), nameof(Tracked)));
        }

        /// <summary>Text 启用、换字体时都会经过这里，早于生成顶点。</summary>
        static void Tracked(Text __0)
        {
            var font = __0.font;
            if (font is null) return;
            int id = font.GetInstanceID();
            // 重新载入的字体可能沿用旧编号，所以还要比对象本身
            if (done.TryGetValue(id, out var known) && ReferenceEquals(known.Target, font)) return;
            done[id] = new WeakReference(font); // 失败也不反复重试
            if (font == null || font.dynamic || !faceOf.TryGetValue(font.name, out var face)) return;
            try { Patch(font, face); }
            catch (Exception e) { Translator.Error("字体 " + font.name, e.GetBaseException()); }
        }

        /// <summary>可以重复调用：已经换过的贴图、并过的字形不会再动。</summary>
        static void Patch(Font font, string faceName)
        {
            if (!pack.Result.Faces.TryGetValue(faceName, out var face) || face.Glyphs.Length == 0) return;
            var material = font.material;
            var atlas = material.mainTexture as Texture2D;
            if (atlas == null) throw new InvalidOperationException(font.name + " 没有图集");
            // 两样都备好再一起换。先换一样、另一样出错的话，全部文字都会变成碎块
            var big = atlases.ContainsValue(atlas) ? null : Enlarge(atlas, face, pack.Result.Size);
            var merged = GlyphMerge.Merge(font.characterInfo, face.Glyphs, pack.Result.Size, 0.5f);
            if (big != null) material.mainTexture = big;
            if (merged != null) font.characterInfo = merged;
            if (big == null && merged == null) return;
            foreach (var t in UnityEngine.Object.FindObjectsOfType<Text>()) // 已经用旧图集排好的文字重排一次
                if (t.font == font) { t.cachedTextGeneratorForLayout.Invalidate(); t.FontTextureChanged(); t.SetAllDirty(); }
            var now = font.characterInfo;
            int bad = merged == null ? 0 : GlyphMerge.Lost(merged, now);
            log($"字体 {font.name} 已补中文字形，现有 {now.Length} 个字" + (bad > 0 ? $"，其中 {bad} 个写回后对不上，显示可能不正常" : ""));
        }

        /// <summary>原图集在左下角、中文字形在其余位置的大图集。同名的只建一次，但每次都重新拷原图集，它可能随资源更新变了。</summary>
        static Texture2D Enlarge(Texture2D atlas, FontFace face, int size)
        {
            if (atlas.width * 2 != size || atlas.height * 2 != size) throw new InvalidOperationException($"{atlas.name} 是 {atlas.width}×{atlas.height}，和字形包对不上");
            if (!atlases.TryGetValue(atlas.name, out var big))
            {
                if (face.Pixels == null) throw new InvalidOperationException("没料到的图集 " + atlas.name);
                big = new Texture2D(size, size, atlas.format, false)
                {
                    name = atlas.name, filterMode = atlas.filterMode, wrapMode = atlas.wrapMode, anisoLevel = atlas.anisoLevel,
                    hideFlags = HideFlags.HideAndDontSave,
                };
                big.LoadRawTextureData(face.Pixels);
                big.Apply(false, true); // 上传后丢掉内存里的副本
                atlases[atlas.name] = big;
                if (atlases.Count == AtlasCount) foreach (var f in pack.Result.Faces.Values) f.Pixels = null;
            }
            Graphics.CopyTexture(atlas, 0, 0, 0, 0, atlas.width, atlas.height, big, 0, 0, 0, 0);
            return big;
        }
    }
}
