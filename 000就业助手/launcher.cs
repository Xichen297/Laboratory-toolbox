using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net;
using System.Net.NetworkInformation;
using System.Net.Sockets;
using System.Text;
using System.Threading;
using System.Windows.Forms;

// 就业信息汇总(JobRadar) 一键启动器
// 服务在后台静默运行（不弹终端），日志写入 logs\ 目录
// 重新编译：双击 build_启动器.bat（使用 Windows 自带 .NET Framework 编译器）
public class LauncherForm : Form
{
    // ===================== 每工程修改区 =====================
    private const string AppTitle = "就业信息汇总 · 一键启动器";
    private const int DefFront = 5175;
    private const int DefBack = 6175;
    private const string BackendDir = ".";   // 后端入口 backend/main.py，工作目录为工程根目录
    private const string BackendCmd = "call run_backend.bat";
    private const string BackendModule = "backend.main:app";
    private const string BackendScript = "backend.main:app";   // 一键停止时按此命令行特征清理残留后端进程
    private const string FrontendDir = "frontend";
    // ========================================================

    private readonly string baseDir;
    private readonly string iniPath;
    private readonly List<Process> procs = new List<Process>();
    private Label lblInfo;
    private volatile bool closing;
    private readonly bool headless;

    public LauncherForm(string[] args)
    {
        // 支持命令行：
        //   --base "项目目录"  指定工程根目录（复制到工具箱后也能用）
        //   --start           启动所有服务后退出（不弹窗口）
        //   --stop            停止所有服务后退出
        string baseArg = null;
        for (int i = 0; i < args.Length - 1; i++)
            if (args[i] == "--base") baseArg = args[i + 1];
        headless = Array.IndexOf(args, "--start") >= 0 || Array.IndexOf(args, "--stop") >= 0;
        baseDir = string.IsNullOrEmpty(baseArg)
            ? AppDomain.CurrentDomain.BaseDirectory
            : Path.GetFullPath(baseArg);
        iniPath = Path.Combine(baseDir, "端口配置.ini");
        BuildUi();
        if (!headless)
        {
            System.Windows.Forms.Timer t = new System.Windows.Forms.Timer { Interval = 1500 };
            t.Tick += delegate { RefreshStatus(); };
            t.Start();
        }
        RefreshStatus();
        FormClosed += delegate { closing = true; };
    }

    private int FrontendPort { get { return ReadPort("FRONTEND_PORT", DefFront); } }
    private int BackendPort { get { return ReadPort("BACKEND_PORT", DefBack); } }

    private int ReadPort(string key, int def)
    {
        try
        {
            foreach (string line in File.ReadAllLines(iniPath, Encoding.Default))
            {
                string t = line.Trim();
                if (t.StartsWith(key + "=", StringComparison.OrdinalIgnoreCase))
                {
                    string v = t.Substring(t.IndexOf('=') + 1).Trim();
                    int p;
                    if (int.TryParse(v, out p)) return p;
                }
            }
        }
        catch { }
        return def;
    }

    private bool IsListening(int port)
    {
        // Vite（新 Node）只监听 IPv6 回环 ::1，Flask 监听 127.0.0.1。
        // 必须按地址族建对应类型的套接字：无参 TcpClient() 是 IPv4 套接字，连 ::1 会报"协议不兼容"
        foreach (AddressFamily af in new AddressFamily[] { AddressFamily.InterNetwork, AddressFamily.InterNetworkV6 })
        {
            try
            {
                using (TcpClient c = new TcpClient(af))
                {
                    IPAddress ip = af == AddressFamily.InterNetwork ? IPAddress.Loopback : IPAddress.IPv6Loopback;
                    c.Connect(ip, port);
                    return true;
                }
            }
            catch { }
        }
        return false;
    }

    // 状态探测放到后台线程，UI 始终流畅
    private void RefreshStatus()
    {
        if (headless) return;
        int f = FrontendPort;
        int b = BackendPort;
        ThreadPool.QueueUserWorkItem(delegate
        {
            bool fs = IsListening(f);
            bool bs = IsListening(b);
            if (closing) return;
            try
            {
                BeginInvoke(new Action(delegate
                {
                    string lan = GetLanIp();
                    string frontendUrl = "http://localhost:" + f;
                    if (lan.Length > 0)
                        frontendUrl += "    手机(WiFi): http://" + lan + ":" + f;
                    lblInfo.Text = "前端  " + frontendUrl + "    状态：" + (fs ? "运行中" : "未启动") +
                                   "\r\n后端  http://127.0.0.1:" + b + "    状态：" + (bs ? "运行中" : "未启动") +
                                   "\r\n服务在后台运行，日志见 logs\\ 文件夹";
                }));
            }
            catch { }
        });
    }

    // 取带默认网关的网卡的 IPv4（跳过虚拟网卡），作为局域网访问地址
    private string GetLanIp()
    {
        try
        {
            foreach (NetworkInterface ni in NetworkInterface.GetAllNetworkInterfaces())
            {
                if (ni.OperationalStatus != OperationalStatus.Up) continue;
                if (ni.NetworkInterfaceType == NetworkInterfaceType.Loopback) continue;
                bool hasGateway = false;
                foreach (GatewayIPAddressInformation g in ni.GetIPProperties().GatewayAddresses)
                {
                    if (!IPAddress.IsLoopback(g.Address)) { hasGateway = true; break; }
                }
                if (!hasGateway) continue;
                foreach (UnicastIPAddressInformation ip in ni.GetIPProperties().UnicastAddresses)
                {
                    if (ip.Address.AddressFamily == AddressFamily.InterNetwork && !IPAddress.IsLoopback(ip.Address))
                        return ip.Address.ToString();
                }
            }
        }
        catch { }
        return "";
    }

    private void StartHiddenService(string workDir, string env, string cmdLine, string logFile)
    {
        string cmd = "cd /d \"" + workDir + "\"";
        if (env.Length > 0) cmd += " && set " + env;
        cmd += " && " + cmdLine + " >> \"" + logFile + "\" 2>&1";
        ProcessStartInfo psi = new ProcessStartInfo
        {
            FileName = Environment.GetEnvironmentVariable("ComSpec"),
            Arguments = "/c \"" + cmd + "\"",
            WorkingDirectory = baseDir,
            UseShellExecute = false,
            CreateNoWindow = true,
        };
        lock (procs)
        {
            procs.Add(Process.Start(psi));
        }
    }

    private void StartAll()
    {
        int f = FrontendPort;
        int b = BackendPort;
        string logDir = Path.Combine(baseDir, "logs");
        try { Directory.CreateDirectory(logDir); } catch { }

        // 端口已被占用说明服务已在运行，直接跳过，避免重复拉起
        if (!IsListening(b))
        {
            string cmdLine = BackendCmd;
            StartHiddenService(Path.Combine(baseDir, BackendDir),
                               "",
                               cmdLine,
                               Path.Combine(logDir, "backend.log"));
        }
        if (!IsListening(f))
        {
            StartHiddenService(Path.Combine(baseDir, FrontendDir),
                               "VITE_BACKEND_API=http://127.0.0.1:" + b,
                               "call ..\\run_frontend.bat",
                               Path.Combine(logDir, "frontend.log"));
        }
        RefreshStatus();
    }

    private void StopAll()
    {
        List<Process> list;
        lock (procs) { list = new List<Process>(procs); procs.Clear(); }
        foreach (Process p in list)
        {
            if (!p.HasExited)
            {
                try
                {
                    Process.Start(new ProcessStartInfo
                    {
                        FileName = Environment.GetEnvironmentVariable("ComSpec"),
                        Arguments = "/c taskkill /T /F /PID " + p.Id,
                        UseShellExecute = false,
                        CreateNoWindow = true,
                    });
                }
                catch { }
            }
        }
        // 兜底：覆盖启动器重启后残留的服务。
        // 先按后端入口清理进程（uvicorn 可能由 cmd 包了一层），再按端口清理监听进程（含 Vite 前端）。
        int f = FrontendPort;
        int b = BackendPort;
        try
        {
            Process.Start(new ProcessStartInfo
            {
                FileName = "powershell.exe",
                Arguments = "-NoProfile -Command \"" +
                            "Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine -match [regex]::Escape('" + BackendScript + "') } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }; " +
                            "Get-NetTCPConnection -LocalPort " + f + "," + b +
                            " -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }\"",
                UseShellExecute = false,
                CreateNoWindow = true,
            });
        }
        catch { }
        RefreshStatus();
    }

    private void BuildUi()
    {
        Text = AppTitle;
        Font = new Font("Microsoft YaHei UI", 9F);
        ClientSize = new Size(570, 190);
        FormBorderStyle = FormBorderStyle.FixedSingle;
        MaximizeBox = false;
        StartPosition = FormStartPosition.CenterScreen;

        lblInfo = new Label { Location = new Point(16, 14), AutoSize = false, Size = new Size(538, 64), Font = new Font("Consolas", 10F) };
        Button btnStart = new Button { Text = "一键启动", Location = new Point(16, 92), Size = new Size(118, 36) };
        Button btnStop = new Button { Text = "一键停止", Location = new Point(142, 92), Size = new Size(118, 36) };
        Button btnEdit = new Button { Text = "修改端口", Location = new Point(268, 92), Size = new Size(118, 36) };
        Button btnLog = new Button { Text = "查看日志", Location = new Point(394, 92), Size = new Size(118, 36) };
        Label lblHint = new Label
        {
            Text = "提示：服务在后台运行，不弹出终端窗口。启动异常时请查看 logs\\ 日志。",
            Location = new Point(16, 142),
            AutoSize = true,
            ForeColor = Color.Gray,
        };

        btnStart.Click += delegate
        {
            StartAll();
            // 短暂禁用，防止连点重复拉起
            btnStart.Enabled = false;
            System.Windows.Forms.Timer re = new System.Windows.Forms.Timer { Interval = 2000 };
            re.Tick += delegate { re.Stop(); btnStart.Enabled = true; };
            re.Start();
        };
        btnStop.Click += delegate { StopAll(); };
        btnEdit.Click += delegate
        {
            try { Process.Start("notepad.exe", iniPath); }
            catch { }
        };
        btnLog.Click += delegate
        {
            try { Process.Start("explorer.exe", Path.Combine(baseDir, "logs")); }
            catch { }
        };

        Controls.AddRange(new Control[] { lblInfo, btnStart, btnStop, btnEdit, btnLog, lblHint });
    }

    [STAThread]
    public static void Main(string[] args)
    {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);

        LauncherForm f = new LauncherForm(args);
        if (Array.IndexOf(args, "--start") >= 0)
        {
            f.StartAll();
            Thread.Sleep(1000);
            Environment.Exit(0);
        }
        if (Array.IndexOf(args, "--stop") >= 0)
        {
            f.StopAll();
            Thread.Sleep(2500);
            Environment.Exit(0);
        }
        Application.Run(f);
    }
}
