using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Text;
using UnityEngine;
using static AliceGearZhCN.Tests.Program;

namespace AliceGearZhCN.Tests
{
    /// <summary>后台那一段：正常时算出能直接上传的内容，指纹不符或数据坏了就留下原因、不给上传的内容。</summary>
    internal static class Jobs
    {
        const int W = 8, H = 4;

        internal static void Run()
        {
            var good = Make(Digest(), false);
            Work(good);
            var want = Picture();
            for (int x = 2; x < 6; x++) want[(H-2)*W+x] = new Color32(255, 255, 255, 255);
            Check("后台算出要上传的内容", good.Done && good.Problem == null &&
                good.Raw.SequenceEqual(ImagePatcher.Encode(want, TextureFormat.ARGB4444)));

            var other = Make(new string('0', 64), false);
            Work(other);
            Check("指纹不符保留原图", other.Done && other.Raw == null && other.Problem.Contains("内容变化") &&
                other.Pixels.SequenceEqual(Picture()));

            var broken = Make(Digest(), true);
            Work(broken);
            Check("图层坏了保留原图：" + broken.Problem, broken.Done && broken.Raw == null && broken.Problem.StartsWith("图片汉化跳过"));

            // 后台碰了贴图对象就会出事，这里不给贴图也得跑得完，说明没碰。
            Check("贴图没了就不上传", good.Lost);
        }

        static void Work(ImageJob job)
        {
            var t = new System.Threading.Thread(job.Run);
            t.Start();
            t.Join();
        }

        static Color32[] Picture() => Enumerable.Range(0, W*H).Select(i => new Color32((byte)(i%16*17), 34, 51, 255)).ToArray();

        static string Digest() => ImagePatcher.Digest(Picture(), TextureFormat.ARGB4444);

        // 一组只有一层的包：第二行中间四格涂白。
        static ImageJob Make(string digest, bool damage)
        {
            var file = Path.GetTempFileName();
            try
            {
                using (var w = new BinaryWriter(File.Create(file)))
                {
                    void Text(string s) { var b = Encoding.UTF8.GetBytes(s); w.Write((byte)b.Length); w.Write(b); }
                    void Short(params int[] v) { foreach (int n in v) w.Write((ushort)n); }
                    Text("AGUI4");
                    Short(1);
                    Text("test"); Text("ARGB4444"); Text(digest); Text("");
                    Short(W, H, 1, 1);
                    Short(2, 1, 4, 1, 0);
                    byte[] data;
                    using (var m = new MemoryStream())
                    {
                        using (var z = new GZipStream(m, CompressionMode.Compress)) z.Write(Enumerable.Repeat((byte)255, damage ? 12 : 16).ToArray(), 0, damage ? 12 : 16);
                        data = m.ToArray();
                    }
                    w.Write(data.Length);
                    w.Write(data);
                    Text("END");
                }
                return new ImageJob(ImageRule.Load(file)["test"], null, null) { Pixels = Picture() };
            }
            finally { File.Delete(file); }
        }
    }
}
