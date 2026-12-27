using System;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using BepInEx.Configuration;
using UnityEngine;
using UnityEngine.Networking;
using UnityEngine.SceneManagement;

namespace AliceGearZhCN
{
    /// <summary>
    /// 启动后向 GitHub 查一次有没有新版本，有就在标题画面或主页弹窗。查不到就当没有，只在日志里留一行。
    /// 自己建常驻物体。查到的内容和窗口放在静态字段里，物体万一被清掉，下次载入场景时补一个，不会重新查，也不会弹两次。
    /// </summary>
    internal sealed class UpdateNotice : MonoBehaviour
    {
        // 地址写死，不用接口返回的
        const string Repo = "XF411/AliceGear-zhCN", Page = "https://github.com/" + Repo + "/releases";
        /// <summary>换场景、清理资源时留着，也不让 FindObjectsOfType 找到：游戏弹报错框时会把它找得到的脚本全部停用。</summary>
        public const HideFlags Keep = HideFlags.HideAndDontSave;

        static ConfigEntry<bool> wanted;
        static Action<string> log;
        static string current;
        static List<Release> news; // 查完了，而且有新版本
        static UpdateNotice host;
        static UpdateWindow window;
        static bool asked, warned;

        float next, readySince = float.MaxValue;

        /// <summary>插件启动时调用一次。这时还没有场景，只登记，等第一个场景载入再动手。</summary>
        public static void Begin(ConfigFile config, Action<string> info)
        {
            log = info;
            try
            {
                wanted = config.Bind("更新", "启动时检查新版本", true, "启动时向 GitHub 查一次有没有新版本，不上传任何内容。改成 false 就不查，也不联网。");
                current = ReleaseVersion.FromTag(typeof(UpdateNotice).Assembly.GetCustomAttribute<AssemblyInformationalVersionAttribute>()?.InformationalVersion);
                if (wanted.Value && current != null) SceneManager.sceneLoaded += Loaded;
            }
            catch (Exception e) { log("检查新版本没有启动：" + e.Message); }
        }

        static void Loaded(Scene scene, LoadSceneMode mode)
        {
            if (host) return;
            try
            {
                var o = new GameObject("AliceGearZhCN.Update") { hideFlags = Keep };
                DontDestroyOnLoad(o);
                host = o.AddComponent<UpdateNotice>();
                host.hideFlags = Keep;
                if (asked) return;
                asked = true;
                var list = new UpdateList(current);
                host.StartCoroutine(Quiet(list.Collect(Fetch, JsonUtility.FromJson<ReleasePage>), () => Found(list.Newer())));
            }
            catch (Exception e) { Failed(e.Message); }
        }

        static void Finish()
        {
            SceneManager.sceneLoaded -= Loaded;
            news = null;
            window?.Destroy();
            window = null;
            if (host) Destroy(host.gameObject);
        }

        // ---- 查

        /// <summary>中途出错就当没查到，不往外抛。</summary>
        static IEnumerator Quiet(IEnumerator steps, Action done)
        {
            while (true)
            {
                object step;
                try
                {
                    if (!steps.MoveNext()) { done(); yield break; }
                    step = steps.Current;
                }
                catch (Exception e) { Failed(e.Message); yield break; }
                yield return step;
            }
        }

#if UPDATE_TEST
        /// <summary>只有实机核对用的构建才有：不联网，读插件旁边 update-test 文件夹里的 1.json、2.json……没有那个文件就当没取到。</summary>
        static IEnumerator Fetch(int page, Action<string> got)
        {
            yield return null;
            got(System.IO.File.ReadAllText(System.IO.Path.Combine(System.IO.Path.GetDirectoryName(typeof(UpdateNotice).Assembly.Location), "update-test", page + ".json")));
        }
#else
        static IEnumerator Fetch(int page, Action<string> got)
        {
            using (var request = UnityWebRequest.Get($"https://api.github.com/repos/{Repo}/releases?per_page={UpdateList.PageSize}&page={page}"))
            {
                // 只说明是哪个程序。不带令牌、版本和电脑的信息
                request.SetRequestHeader("Accept", "application/vnd.github+json");
                request.SetRequestHeader("User-Agent", "AliceGearZhCN");
                request.timeout = 10;
                yield return request.SendWebRequest();
                if (request.responseCode != 200 || request.result != UnityWebRequest.Result.Success)
                    throw new InvalidOperationException(request.responseCode > 0 ? "GitHub 返回 " + request.responseCode : request.error);
                got(request.downloadHandler.text);
            }
        }
#endif

        static void Failed(string why)
        {
            log($"没查到有没有新版本（{why}），不影响游戏");
            Finish();
        }

        static void Found(List<Release> newer)
        {
            log(newer.Count == 0 ? "检查过了，没有新版本" : $"有新版本 {newer[0].Version}，当前是 {current}");
            if (newer.Count == 0) Finish();
            else news = newer;
        }

        // ---- 弹

        /// <summary>放在 LateUpdate：助手这一帧开始动手，这一帧就让开；缩放也已经算好。</summary>
        void LateUpdate()
        {
            if (news == null) return;
            float now = Time.unscaledTime;
            bool visible = window != null && window.Visible;
            if (!visible && now < next) return; // 弹着的时候每帧都看，助手一动手就让开
            next = now + 0.25f;
            if (!Ready())
            {
                readySince = float.MaxValue;
                if (visible) window.Visible = false;
                return;
            }
            // 画面稳定半秒，而且没按着鼠标才弹，免得正好接住玩家点别处的那一下
            readySince = Math.Min(readySince, now);
            if (!visible && (now - readySince < 0.5f || Input.GetMouseButton(0))) return;
            try
            {
                if (window == null || !window.Alive) window = new UpdateWindow(current, news, Answer);
                window.Visible = true;
                window.Fit();
            }
            catch (Exception e)
            {
                log("新版本提示弹不出来：" + e.Message);
                Finish();
            }
        }

        static bool Ready()
        {
            try { return GameScreen.Ready; }
            catch (Exception e)
            {
                if (!warned) log("看不出现在是什么画面，先不弹新版本提示：" + e.GetBaseException().Message);
                warned = true;
                return false;
            }
        }

        static void Answer(bool open, bool never)
        {
            Finish();
            if (open) Application.OpenURL(Page);
            try { if (never) wanted.Value = false; } // 赋值就会写进配置文件
            catch (Exception e) { log("“不再提示”没有保存下来：" + e.Message); }
        }
    }
}
