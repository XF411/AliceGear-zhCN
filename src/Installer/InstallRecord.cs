using System.Collections.Generic;

namespace AliceGearZhCN.Setup
{
    public sealed class InstallRecord
    {
        public string Version { get; set; }
        /// <summary>汉化装的 BepInEx 文件。本来就有的不记，卸载时也不删。</summary>
        public List<string> Loader { get; set; } = new List<string>();
        public List<string> Previous { get; set; } = new List<string>();
        public List<string> Plugin { get; set; } = new List<string>();
        /// <summary>换掉过的玩家自己的文件，原件在旁边的 .zhcn-backup，卸载时放回去。</summary>
        public List<string> Backup { get; set; } = new List<string>();
    }
}
