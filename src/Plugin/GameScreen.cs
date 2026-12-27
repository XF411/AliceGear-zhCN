using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Reflection;
using System.Runtime.InteropServices;
using BepInEx.Bootstrap;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.SceneManagement;
using Object = UnityEngine.Object;

namespace AliceGearZhCN
{
    /// <summary>
    /// 现在能不能在画面上弹自己的窗：标题画面在等点击，或者主页上什么都没开着；而且玩家正看着游戏，日常助手没在动手。
    /// 只读游戏和助手的状态，读不出来就当不能。
    /// </summary>
    internal static class GameScreen
    {
        const BindingFlags Any = BindingFlags.Instance | BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.FlattenHierarchy;

        /// <summary>游戏里的一个字段或属性。</summary>
        sealed class Member
        {
            static readonly Assembly game = AppDomain.CurrentDomain.GetAssemblies().FirstOrDefault(a => a.GetName().Name == "Assembly-CSharp");
            public readonly string Name;
            public readonly Type Owner;
            readonly PropertyInfo property;
            readonly FieldInfo plain;

            public Member(string type, string name)
            {
                Name = type + "." + name;
                Owner = game?.GetType(type);
                property = Owner?.GetProperty(name, Any);
                plain = Owner?.GetField(name, Any);
            }

            public bool Found => property != null || plain != null;
            /// <summary>找不到时是 null。</summary>
            public object Get(object from = null) => property != null ? property.GetValue(from, null) : plain?.GetValue(from);
        }

        static readonly Member
            changing = new Member("SceneChanger", "IsRunning"),
            errorBox = new Member("GameRestarterDialog", "IsValid"),
            // 标题画面：在等“点击开始”，自己的对话框，各种小窗
            titleStarted = new Member("Title.TitleUI", "isStart_"),
            titleDialog = new Member("Title.TitleUI", "isEnableDialog_"),
            titleWindow = new Member("Title.ResourcesSimpleWindow", "IsThereLeastOneWindows"),
            // 页面是一棵树，最里层那个是当前页
            roots = new Member("Pages.PageRoot", "AllPageRoots"),
            children = new Member("Pages.PageBase", "ChildPages"),
            pageChanging = new Member("Pages.FramePageController", "IsTrans"),
            fade = new Member("Common.UniversalFader.TransitionFade", "Instance"),
            fader = new Member("Common.UniversalFader.TransitionFade", "Fader"),
            fading = new Member("Common.UniversalFader.UniversalFader", "IsRunning"),
            faded = new Member("Common.UniversalFader.UniversalFader", "CurrentTarget"),
            // 主页：登录奖励和公告是一串弹出来的，期间有块挡板；数据没读完、教程没做完时 HomeInfo 是空的
            popups = new Member("Pages.Frame.HomeTop.MainPage", "IsWindowStrm"),
            homeInfo = new Member("Pages.Frame.HomeTop.MainPage", "HomeInfo"),
            blocker = new Member("Pages.Frame.HomeTop.MainPage", "collider_"),
            windows = new Member("Sub.UI.SimpleWindow.SimpleWindow", "WindowCount"),
            fullWindows = new Member("Common.FullscreenWindow.RootFrame", "AllRoots"),
            guide = new Member("Common.TutorialMask.Root", "Instance");
        static readonly Member[]
            guides = new[] { "arrow_", "hitokoe_", "scHitokoe_", "swipe_" }.Select(n => new Member("Common.TutorialMask.Root", n)).ToArray(),
            all = guides.Concat(new[] { changing, errorBox, titleStarted, titleDialog, titleWindow, roots, children, pageChanging, fade, fader, fading, faded,
                popups, homeInfo, blocker, windows, fullWindows, guide }).ToArray();

        static Object title;

        /// <summary>游戏更新后对不上的名字。</summary>
        public static IEnumerable<string> Missing => all.Where(m => !m.Found).Select(m => m.Name);

        public static bool Ready
        {
            get
            {
                // 载入、通信、切换画面时，游戏会把整个 EventSystem 关掉
                var events = EventSystem.current;
                if (!events || !events.isActiveAndEnabled || changing.Get() is true || errorBox.Get() is true) return false;
                var scene = SceneManager.GetActiveScene().name;
                return (scene == "title" && AtTitle() || scene == "game" && AtHome()) && Foreground && !AssistantBusy;
            }
        }

        static bool AtTitle()
        {
            if (!titleStarted.Found || !titleDialog.Found || !titleWindow.Found) return true; // 细节认不出时只看场景名
            if (!title) title = Object.FindObjectOfType(titleStarted.Owner);
            return title && titleStarted.Get(title) is true && titleDialog.Get(title) is false && titleWindow.Get() is false;
        }

        static bool AtHome()
        {
            if (Missing.Any()) return false;
            Component page = null;
            for (var level = roots.Get() as IEnumerable; level != null; level = children.Get(page) as IEnumerable)
            {
                var last = level.OfType<Component>().LastOrDefault(c => c);
                if (!last) break;
                page = last;
            }
            if (!page || page.GetType() != popups.Owner || pageChanging.Get() is true) return false;
            if (popups.Get(page) is true || homeInfo.Get(page) == null || (blocker.Get(page) as GameObject)?.activeSelf != false) return false;
            var curtain = fader.Get(fade.Get());
            if (fading.Get(curtain) is true || faded.Get(curtain) is true) return false;
            if ((int)windows.Get() != 0 || (fullWindows.Get() as IEnumerable)?.OfType<Component>().Any(c => c) == true) return false;
            var mask = guide.Get();
            return !guides.Any(g => g.Get(mask) as Object);
        }

        /// <summary>装着日常助手，而且它在动手：弹窗会挡住它要点的地方。</summary>
        static bool AssistantBusy =>
            Chainloader.PluginInfos.TryGetValue("aga.assistant", out var info) && (!info.Instance || Working(info.Instance));

        /// <summary>
        /// 助手没有给别的插件用的接口，只能按名字读它插件类的私有字段：runner 跑日常任务，类型叫 Resident 的管常驻功能（旧版没有），
        /// 两个都有公开的 Busy。改名要两边一起改；对不上就当它在忙。
        /// </summary>
        internal static bool Working(object assistant)
        {
            var fields = assistant.GetType().GetFields(Any);
            var workers = fields.Where(f => f.Name == "runner" || f.FieldType.Name == "Resident").ToList();
            return !workers.Any(f => f.Name == "runner")
                || workers.Select(f => f.GetValue(assistant)).Any(w => !(w?.GetType().GetProperty("Busy")?.GetValue(w, null) is false));
        }

        static readonly int self = Process.GetCurrentProcess().Id;

        /// <summary>玩家正看着游戏。Application.isFocused 在最小化以后常常还是 true，所以直接问系统。</summary>
        static bool Foreground
        {
            get
            {
                var window = GetForegroundWindow();
                GetWindowThreadProcessId(window, out int owner);
                return owner == self && !IsIconic(window);
            }
        }

        [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
        [DllImport("user32.dll")] static extern int GetWindowThreadProcessId(IntPtr window, out int process);
        [DllImport("user32.dll")] static extern bool IsIconic(IntPtr window);
    }
}
