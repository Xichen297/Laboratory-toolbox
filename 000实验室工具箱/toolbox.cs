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
using System.Web.Script.Serialization;
using System.Windows.Forms;

// 实验室工具箱 一键启动器
// 一键启动 = 按 tools.js 自动拉起所有工具（后端仅本机、前端广播 WiFi）
//          + 工具箱静态页面广播 WiFi + 自动打开浏览器
// 重新编译：双击 build_启动器.bat（使用 Windows 自带 .NET Framework 编译器）
public class LauncherForm : Form
{
    private const string AppTitle = "实验室工具箱 · 一键启动器";
    private const int DefToolbox = 5176;
    private const string DefServerCmd = "python -m http.server {PORT} --bind 0.0.0.0";

    private readonly string baseDir;
    private readonly string iniPath;
    private readonly List<Process> procs = new List<Process>();
    private readonly List<Tool> tools = new List<Tool>();
    private Label lblInfo;
    private volatile bool closing;
    private readonly bool headless;

    private class Tool
    {
        public string Id = "";
        public string Name = "";
        public string ProjectDir = "";
        public string FrontendDir = "";
        public string BackendDir = "";
        public string BackendCmd = "";
        public string BackendEnv = "";
        public string FrontendCmd = "";
        public string FrontendEnv = "";
        public string BackendMatch = "";
        public int FrontendPort;
        public int BackendPort;
        public string BackendWorkDir { get { return Path.Combine(ProjectDir, BackendDir); } }
        public string FrontendWorkDir { get { return Path.Combine(ProjectDir, FrontendDir); } }
    }

    public LauncherForm(string[] args)
    {
        baseDir = AppDomain.CurrentDomain.BaseDirectory;
        iniPath = Path.Combine(baseDir, "端口配置.ini");
        headless = Array.IndexOf(args, "--start") >= 0 || Array.IndexOf(args, "--stop") >= 0;
        LoadTools();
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

    private int ToolboxPort { get { return ReadPort("TOOLBOX_PORT", DefToolbox); } }
    private string ServerCmd { get { return ReadString("TOOLBOX_SERVER_CMD", DefServerCmd); } }

    private int ReadPort(string key, int def)
    {
        string v = ReadString(key, null);
        int p;
        return v != null && int.TryParse(v, out p) ? p : def;
    }

    private string ReadString(string key, string def)
    {
        try
        {
            foreach (string line in File.ReadAllLines(iniPath, Encoding.Default))
            {
                string t = line.Trim();
                if (t.StartsWith(key + "=", StringComparison.OrdinalIgnoreCase))
                    return t.Substring(t.IndexOf('=') + 1).Trim();
            }
        }
        catch { }
        return def;
    }

    private static string GetStr(Dictionary<string, object> d, string key)
    {
        object o;
        return d.TryGetValue(key, out o) && o != null ? o.ToString() : "";
    }

    private static int GetInt(Dictionary<string, object> d, string key)
    {
        int n;
        return int.TryParse(GetStr(d, key), out n) ? n : 0;
    }

    // 解析 tools.js：把 "const TOOLS = [ ... ];" 里的数组当 JSON 读出来
    private void LoadTools()
    {
        try
        {
            string content = File.ReadAllText(Path.Combine(baseDir, "tools.js"), Encoding.UTF8);
            int s = content.IndexOf('[');
            int e = content.LastIndexOf(']');
            if (s < 0 || e <= s) return;
            JavaScriptSerializer ser = new JavaScriptSerializer();
            List<Dictionary<string, object>> list =
                ser.Deserialize<List<Dictionary<string, object>>>(content.Substring(s, e - s + 1));
            foreach (Dictionary<string, object> d in list)
            {
                Tool t = new Tool
                {
                    Id = GetStr(d, "id"),
                    Name = GetStr(d, "name"),
                    ProjectDir = GetStr(d, "projectDir"),
                    FrontendDir = GetStr(d, "frontendDir"),
                    BackendDir = GetStr(d, "backendDir"),
                    BackendCmd = GetStr(d, "backendCmd"),
                    BackendEnv = GetStr(d, "backendEnv"),
                    FrontendCmd = GetStr(d, "frontendCmd"),
                    FrontendEnv = GetStr(d, "frontendEnv"),
                    BackendMatch = GetStr(d, "backendMatch"),
                    FrontendPort = GetInt(d, "port"),
                    BackendPort = GetInt(d, "backendPort"),
                };
                if (t.Name.Length == 0) t.Name = t.Id;
                if (t.ProjectDir.Length == 0 || t.FrontendPort == 0 || t.BackendPort == 0) continue;
                t.ProjectDir = Path.GetFullPath(Path.Combine(baseDir, t.ProjectDir));
                tools.Add(t);
            }
        }
        catch { }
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

    private void RefreshStatus()
    {
        if (headless) return;
        int tp = ToolboxPort;
        List<Tool> snapshot = new List<Tool>(tools);
        ThreadPool.QueueUserWorkItem(delegate
        {
            bool ts = IsListening(tp);
            List<string> lines = new List<string>();
            foreach (Tool t in snapshot)
            {
                bool fs = IsListening(t.FrontendPort);
                bool bs = IsListening(t.BackendPort);
                lines.Add(t.Name + "  前端 " + t.FrontendPort + "(" + (fs ? "运行中" : "未启动") + ")" +
                          "  后端 " + t.BackendPort + "(" + (bs ? "运行中" : "未启动") + ")");
            }
            if (closing) return;
            try
            {
                BeginInvoke(new Action(delegate
                {
                    string lan = GetLanIp();
                    string url = "http://localhost:" + tp;
                    if (lan.Length > 0)
                        url += "    手机(WiFi): http://" + lan + ":" + tp;
                    string txt = "工具箱  " + url + "    状态：" + (ts ? "运行中" : "未启动");
                    foreach (string s in lines) txt += "\r\n" + s;
                    txt += "\r\n服务在后台运行，日志见 logs\\ 文件夹";
                    lblInfo.Text = txt;
                }));
            }
            catch { }
        });
    }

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
        int tp = ToolboxPort;
        string logDir = Path.Combine(baseDir, "logs");
        try { Directory.CreateDirectory(logDir); } catch { }

        foreach (Tool t in tools)
        {
            string b = t.BackendPort.ToString();
            string f = t.FrontendPort.ToString();

            if (!IsListening(t.BackendPort))
            {
                string cmd = t.BackendCmd.Replace("{BACKEND}", b).Replace("{FRONTEND}", f);
                string env = t.BackendEnv.Replace("{BACKEND}", b).Replace("{FRONTEND}", f);
                StartHiddenService(t.BackendWorkDir, env, cmd, Path.Combine(logDir, t.Id + "-backend.log"));
            }
            if (!IsListening(t.FrontendPort))
            {
                string cmd = t.FrontendCmd.Replace("{BACKEND}", b).Replace("{FRONTEND}", f);
                string env = t.FrontendEnv.Replace("{BACKEND}", b).Replace("{FRONTEND}", f);
                StartHiddenService(t.FrontendWorkDir, env, cmd, Path.Combine(logDir, t.Id + "-frontend.log"));
            }
        }

        if (!IsListening(tp))
        {
            string cmd = ServerCmd.Replace("{PORT}", tp.ToString())
                                   .Replace("{DIR}", "\"" + baseDir + "\"");
            StartHiddenService(baseDir, "", cmd, Path.Combine(logDir, "toolbox-server.log"));
        }

        // 等服务起来后自动打开工具箱首页（命令行 --start 模式下不弹浏览器）
        if (!headless)
        {
            Thread th = new Thread(new ThreadStart(delegate
            {
                Thread.Sleep(1500);
                try { Process.Start("http://localhost:" + tp); }
                catch { }
            }));
            th.IsBackground = true;
            th.Start();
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

        // 兜底：先按后端进程特征清理（Flask debug 重载器会复活被杀的子进程），再按端口清理监听进程
        List<int> ports = new List<int> { ToolboxPort };
        StringBuilder mm = new StringBuilder();
        bool first = true;
        foreach (Tool t in tools)
        {
            ports.Add(t.FrontendPort);
            ports.Add(t.BackendPort);
            if (t.BackendMatch.Length > 0)
            {
                if (!first) mm.Append(" -or ");
                first = false;
                mm.Append("$_.CommandLine -match [regex]::Escape('").Append(t.BackendMatch.Replace("'", "")).Append("')");
            }
        }
        string matchExpr = mm.Length == 0 ? "$false" : mm.ToString();
        List<string> portStrs = new List<string>();
        foreach (int p in ports) portStrs.Add(p.ToString());
        string ps =
            "Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne $PID -and (" + matchExpr + ") } | " +
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }; " +
            "Get-NetTCPConnection -LocalPort " + string.Join(",", portStrs) +
            " -State Listen -ErrorAction SilentlyContinue | " +
            "ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }";
        try
        {
            Process.Start(new ProcessStartInfo
            {
                FileName = "powershell.exe",
                Arguments = "-NoProfile -Command \"" + ps + "\"",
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
        ClientSize = new Size(700, 236);
        FormBorderStyle = FormBorderStyle.FixedSingle;
        MaximizeBox = false;
        StartPosition = FormStartPosition.CenterScreen;

        lblInfo = new Label { Location = new Point(16, 14), AutoSize = false, Size = new Size(668, 102), Font = new Font("Consolas", 9.5F) };
        Button btnStart = new Button { Text = "一键启动", Location = new Point(16, 132), Size = new Size(120, 38) };
        Button btnStop = new Button { Text = "一键停止", Location = new Point(144, 132), Size = new Size(120, 38) };
        Button btnOpen = new Button { Text = "打开工具箱", Location = new Point(272, 132), Size = new Size(120, 38) };
        Button btnEdit = new Button { Text = "修改端口", Location = new Point(400, 132), Size = new Size(120, 38) };
        Button btnLog = new Button { Text = "查看日志", Location = new Point(528, 132), Size = new Size(120, 38) };
        Label lblHint = new Label
        {
            Text = "提示：一键启动会按 tools.js 自动拉起所有工具（前端广播 WiFi，后端仅本机），并自动打开工具箱页面。",
            Location = new Point(16, 186),
            AutoSize = true,
            ForeColor = Color.Gray,
        };

        btnStart.Click += delegate
        {
            StartAll();
            btnStart.Enabled = false;
            System.Windows.Forms.Timer re = new System.Windows.Forms.Timer { Interval = 2000 };
            re.Tick += delegate { re.Stop(); btnStart.Enabled = true; };
            re.Start();
        };
        btnStop.Click += delegate { StopAll(); };
        btnOpen.Click += delegate
        {
            try { Process.Start("http://localhost:" + ToolboxPort); }
            catch { }
        };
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

        Controls.AddRange(new Control[] { lblInfo, btnStart, btnStop, btnOpen, btnEdit, btnLog, lblHint });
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
            Thread.Sleep(2000);
            Environment.Exit(0);
        }
        if (Array.IndexOf(args, "--stop") >= 0)
        {
            f.StopAll();
            Thread.Sleep(3000);
            Environment.Exit(0);
        }
        Application.Run(f);
    }
}
