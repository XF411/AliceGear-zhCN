using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Object = UnityEngine.Object;

namespace AliceGearZhCN
{
    /// <summary>
    /// 新版本提示窗。全部用代码搭，不用游戏的图。按 1280×720 排，别的分辨率整体缩放，窗口始终完整露在画面里。
    /// 最底下是盖住整个画面的挡板：标题和主页的按钮、镜头、滑动列表都要先被射线点中才有反应，挡住射线就点不穿。
    /// </summary>
    internal sealed class UpdateWindow
    {
        static readonly Color
            Back = new Color32(22, 28, 36, 255), Well = new Color32(12, 16, 22, 255), Line = new Color32(52, 62, 74, 255), Key = new Color32(58, 70, 84, 255), Edge = new Color32(112, 126, 142, 255),
            Accent = new Color32(150, 214, 66, 255), Ink = new Color32(18, 24, 14, 255), Main = new Color32(230, 234, 238, 255), Dim = new Color32(160, 172, 184, 255);

        static Font font;
        readonly GameObject root;
        readonly List<KeyValuePair<Text, string>> notes = new List<KeyValuePair<Text, string>>(); // 修改内容的每一段和它原来的字
        float scale;

        /// <param name="answer">第一个参数：要不要打开发布页；第二个：勾没勾“不再提示”。</param>
        public UpdateWindow(string current, List<Release> news, Action<bool, bool> answer)
        {
            if (!font) font = Font.CreateDynamicFontFromOSFont(new[] { "Microsoft YaHei UI", "Microsoft YaHei", "微软雅黑", "Microsoft JhengHei UI", "SimHei", "Yu Gothic UI", "Arial" }, 18);

            root = new GameObject("AliceGearZhCN.UpdateWindow", typeof(Canvas), typeof(CanvasScaler), typeof(PlayerRaycaster));
            try { Build(current, news, answer); }
            // 搭到一半出错，剩下的挡板会让整个画面点不动
            catch { Destroy(); throw; }
        }

        void Build(string current, List<Release> news, Action<bool, bool> answer)
        {
            Object.DontDestroyOnLoad(root);
            var canvas = root.GetComponent<Canvas>();
            canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            canvas.sortingOrder = 30000; // 游戏里最高是 100，而且都画在相机上，本来就在下面
            var scaler = root.GetComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(1280, 720);
            scaler.screenMatchMode = CanvasScaler.ScreenMatchMode.Expand; // 取宽高里缩得多的那个，怎样的比例都放得下
            scaler.enabled = false; // 重新启用会马上算好缩放，不用先按 1 倍排一遍
            scaler.enabled = true;

            Paint(Stretch(root.transform, "Shield", 0, 0, 0, 0), new Color(0, 0, 0, 0.6f));
            var panel = Rect(root.transform, "Panel", new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(-400, -310), new Vector2(400, 310));
            Paint(panel, Back);

            // 上边：标题和版本
            Vector2 topLeft = new Vector2(0, 1), topRight = new Vector2(1, 1), bottomRight = new Vector2(1, 0);
            Paint(Rect(panel, "Top", topLeft, topRight, new Vector2(0, -3), Vector2.zero), Accent);
            Write(Rect(panel, "Title", topLeft, topRight, new Vector2(28, -58), new Vector2(-28, -18)), "AGA 汉化补丁有新版本", 26, Main, TextAnchor.MiddleLeft, true);
            Write(Rect(panel, "Versions", topLeft, topRight, new Vector2(28, -92), new Vector2(-28, -60)), $"当前 {current}，最新 {news[0].Version}", 18, Dim, TextAnchor.MiddleLeft);

            // 中间：修改内容，能滚
            Fill(Stretch(panel, "Notes", 24, 112, -24, -104), news);

            // 下边：不跟着滚
            Write(Rect(panel, "Hint", Vector2.zero, bottomRight, new Vector2(28, 74), new Vector2(-28, 104)), "点“确定”会打开 GitHub 发布页", 15, Dim, TextAnchor.MiddleRight);
            var never = Check(Rect(panel, "Never", Vector2.zero, Vector2.zero, new Vector2(24, 22), new Vector2(184, 66)), "不再提示");
            Press(Rect(panel, "Cancel", bottomRight, bottomRight, new Vector2(-324, 22), new Vector2(-184, 66)), "取消", Key, Main, () => answer(false, never.isOn));
            Press(Rect(panel, "OK", bottomRight, bottomRight, new Vector2(-164, 22), new Vector2(-24, 66)), "确定", Accent, Ink, () => answer(true, never.isOn));

            foreach (var c in root.GetComponentsInChildren<Component>(true)) c.hideFlags = c.gameObject.hideFlags = UpdateNotice.Keep;
        }

        public bool Alive => root;
        /// <summary>藏起来就是整个停用，不挡点击，助手的射线也碰不到。滚到哪、勾没勾都留着。</summary>
        public bool Visible { get => root && root.activeSelf; set { if (root) root.SetActive(value); } }

        /// <summary>
        /// 弹着的时候每帧调用。缩放一变（刚建好、改了分辨率），同样的字高矮和断行都会差一点，全部重排。
        /// 引擎断行不管标点和单词：先排一遍看每行从哪开始，断得不好就提前一点换行，再接着往下看。
        /// </summary>
        public void Fit()
        {
            float now = root.GetComponent<Canvas>().scaleFactor;
            if (scale == now) return;
            scale = now;
            foreach (var note in notes)
            {
                var s = note.Value;
                var generator = note.Key.cachedTextGeneratorForLayout;
                var settings = note.Key.GetGenerationSettings(new Vector2(((RectTransform)note.Key.transform.parent).rect.width, 0));
                for (int from = 0; ;)
                {
                    generator.Populate(s, settings);
                    int at = generator.lines.Where(l => l.startCharIdx > from).Select(l => UpdateNotes.BreakBefore(s, l.startCharIdx, from)).FirstOrDefault(i => i > 0);
                    if (at <= 0) break;
                    s = s.Insert(at, "\n");
                    from = at + 1;
                }
                note.Key.text = s;
            }
            foreach (var text in root.GetComponentsInChildren<Text>()) text.SetAllDirty();
        }

        public void Destroy()
        {
            if (!root) return;
            root.SetActive(false); // 真正销毁要等这一帧结束
            Object.Destroy(root);
        }

        /// <summary>可以滚的修改内容，每一版一段，从新到旧。</summary>
        void Fill(RectTransform area, List<Release> news)
        {
            Paint(area, Well);
            var view = Stretch(area, "View", 16, 12, -28, -12);
            view.gameObject.AddComponent<RectMask2D>();
            var content = Rect(view, "Content", new Vector2(0, 1), new Vector2(1, 1), Vector2.zero, Vector2.zero);
            content.pivot = new Vector2(0.5f, 1);
            var column = content.gameObject.AddComponent<VerticalLayoutGroup>();
            column.childControlWidth = column.childControlHeight = column.childForceExpandWidth = true;
            column.childForceExpandHeight = false;
            column.padding = new RectOffset(0, 0, 0, 16); // 雅黑的字会比文本框低五六个单位，不留边最后一行会被裁掉一截
            content.gameObject.AddComponent<ContentSizeFitter>().verticalFit = ContentSizeFitter.FitMode.PreferredSize;

            for (int i = 0; i < news.Count; i++)
            {
                if (i > 0)
                {
                    Space(content, 22);
                    Paint(Space(content, 1), Line);
                    Space(content, 12);
                }
                Write(Item(content), news[i].Version + "　" + news[i].Date, 20, Accent, TextAnchor.UpperLeft, true);
                Space(content, 10);
                foreach (var part in UpdateNotes.Split(UpdateNotes.Pack(UpdateNotes.Plain(news[i].body))))
                    notes.Add(new KeyValuePair<Text, string>(Write(Item(content), part, 18, Main, TextAnchor.UpperLeft), part));
            }

            var bar = Rect(area, "Bar", new Vector2(1, 0), new Vector2(1, 1), new Vector2(-20, 8), new Vector2(-8, -8));
            Paint(bar, Back);
            // 滑块最短 32：内容再长也抓得住
            var grip = Stretch(Stretch(bar, "Slide", 0, 16, 0, -16), "Grip", 0, -16, 0, 16);
            var scrollbar = bar.gameObject.AddComponent<Scrollbar>();
            scrollbar.targetGraphic = Paint(grip, Edge);
            scrollbar.handleRect = grip;
            scrollbar.direction = Scrollbar.Direction.BottomToTop;
            Plain(scrollbar);

            var scroll = area.gameObject.AddComponent<ScrollRect>();
            scroll.viewport = view;
            scroll.content = content;
            scroll.horizontal = false;
            scroll.movementType = ScrollRect.MovementType.Clamped;
            scroll.scrollSensitivity = 72; // 滚轮一格约三行
            scroll.verticalScrollbar = scrollbar;
            scroll.verticalScrollbarVisibility = ScrollRect.ScrollbarVisibility.AutoHide;
        }

        // ---- 零件

        /// <summary>low、high 是左下角和右上角相对锚点的位置。</summary>
        static RectTransform Rect(Transform parent, string name, Vector2 anchorMin, Vector2 anchorMax, Vector2 low, Vector2 high)
        {
            var r = (RectTransform)new GameObject(name, typeof(RectTransform)).transform;
            r.SetParent(parent, false);
            r.anchorMin = anchorMin;
            r.anchorMax = anchorMax;
            r.offsetMin = low;
            r.offsetMax = high;
            return r;
        }

        static RectTransform Stretch(Transform parent, string name, float left, float bottom, float right, float top) =>
            Rect(parent, name, Vector2.zero, Vector2.one, new Vector2(left, bottom), new Vector2(right, top));

        /// <summary>由列表排位置的一项。</summary>
        static RectTransform Item(Transform column) => Rect(column, "Item", Vector2.zero, Vector2.zero, Vector2.zero, Vector2.zero);

        static RectTransform Space(Transform column, float height)
        {
            var r = Item(column);
            r.gameObject.AddComponent<LayoutElement>().preferredHeight = height;
            return r;
        }

        static Image Paint(RectTransform r, Color color)
        {
            var image = r.gameObject.AddComponent<Image>();
            image.color = color;
            return image;
        }

        /// <summary>先加组件再填字：本插件翻译预制体文字的挂点只在第一次启用时看一眼，那时还是空的，不会来改。</summary>
        static Text Write(RectTransform r, string s, int size, Color color, TextAnchor align, bool bold = false)
        {
            var text = r.gameObject.AddComponent<Text>();
            text.font = font;
            text.fontSize = size;
            text.fontStyle = bold ? FontStyle.Bold : FontStyle.Normal;
            text.color = color;
            text.alignment = align;
            text.lineSpacing = 1.15f;
            text.alignByGeometry = align != TextAnchor.UpperLeft; // 单行的按字的实际高矮居中，理由同上
            text.supportRichText = false; // 发布说明里的尖括号只是字
            text.raycastTarget = false;
            text.horizontalOverflow = HorizontalWrapMode.Wrap;
            text.verticalOverflow = VerticalWrapMode.Overflow;
            text.text = s;
            return text;
        }

        static void Press(RectTransform r, string label, Color color, Color ink, Action action)
        {
            var button = r.gameObject.AddComponent<Button>();
            button.targetGraphic = Paint(r, color);
            button.onClick.AddListener(() => action());
            Plain(button);
            Write(Stretch(r, "Label", 0, 0, 0, 0), label, 20, ink, TextAnchor.MiddleCenter);
        }

        /// <summary>整条都能点的勾选框。</summary>
        static Toggle Check(RectTransform r, string label)
        {
            Paint(r, Back);
            var toggle = r.gameObject.AddComponent<Toggle>();
            var box = Rect(r, "Box", new Vector2(0, 0.5f), new Vector2(0, 0.5f), new Vector2(4, -12), new Vector2(28, 12));
            toggle.targetGraphic = Paint(box, Edge);
            Paint(Stretch(box, "Hole", 2, 2, -2, -2), Well);
            var mark = Stretch(box, "Mark", 6, 6, -6, -6).gameObject;
            Paint((RectTransform)mark.transform, Accent);
            mark.SetActive(false);
            toggle.isOn = false;
            toggle.onValueChanged.AddListener(mark.SetActive);
            Plain(toggle);
            Write(Stretch(r, "Label", 38, 0, 0, 0), label, 18, Main, TextAnchor.MiddleLeft);
            return toggle;
        }

        /// <summary>不参与键盘、手柄的焦点移动。</summary>
        static void Plain(Selectable s) => s.navigation = new Navigation { mode = Navigation.Mode.None };
    }

    /// <summary>
    /// 只挡玩家的点击，别的插件自己发射线探路时当窗口不在。
    /// 助手的循环解析要先探到主页按钮点得到才动手，动手了才算忙；探路也挡住的话，它一直等窗口关，窗口又等它忙起来才让，两边就这么耗着。
    /// 放它探过去点不穿：它一动手，窗口当帧就整个藏起来，它从下一帧才开始点。
    /// </summary>
    internal sealed class PlayerRaycaster : GraphicRaycaster
    {
        static readonly FieldInfo pointers = typeof(PointerInputModule).GetField("m_PointerData", BindingFlags.Instance | BindingFlags.NonPublic);

        public override void Raycast(PointerEventData e, List<RaycastResult> hits)
        {
            if (Own(e.currentInputModule, e)) base.Raycast(e, hits);
        }

        /// <summary>玩家的鼠标、触摸、手柄光标都由输入模块发射线，用的是它自己记着的那几份。看不出来就当是玩家的，照样挡。</summary>
        internal static bool Own(BaseInputModule module, PointerEventData e) =>
            !(module is PointerInputModule && pointers?.GetValue(module) is Dictionary<int, PointerEventData> own) || own.ContainsValue(e);
    }
}
