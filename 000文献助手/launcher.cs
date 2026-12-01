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

// ���׹������� һ�������
// �����ں�̨��Ĭ���У������նˣ�����־д�� logs\ Ŀ¼
// ���±��룺˫�� build_�����.bat��ʹ�� Windows �Դ� .NET Framework ��������
public class LauncherForm : Form
{
    // ===================== ÿ�����޸��� =====================
    private const string AppTitle = "���׹������� �� һ�������";
    private const int DefFront = 5173;
    private const int DefBack = 6173;
    private const string BackendDir = ".";   // Back-end.py λ�ڹ��̸�Ŀ¼
    private const string BackendCmd = "call run_backend.bat";
    private const string BackendScript = "Back-end.py";   // һ��ֹͣʱ���˽ű�����������˽���
    private const string FrontendDir = "Front-end";
    // ========================================================

    private readonly string baseDir;
    private readonly string iniPath;
    private readonly List<Process> procs = new List<Process>();
    private Label lblInfo;
    private volatile bool closing;

    public LauncherForm()
    {
        baseDir = AppDomain.CurrentDomain.BaseDirectory;
        iniPath = Path.Combine(baseDir, "�˿�����.ini");
        BuildUi();
        System.Windows.Forms.Timer t = new System.Windows.Forms.Timer { Interval = 1500 };
        t.Tick += delegate { RefreshStatus(); };
        t.Start();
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
        // Vite���� Node��ֻ���� IPv6 �ػ� ::1��Flask ���� 127.0.0.1��
        // ���밴��ַ�彨��Ӧ���͵��׽��֣��޲� TcpClient() �� IPv4 �׽��֣��� ::1 �ᱨ"Э�鲻����"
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

    // ״̬̽��ŵ���̨�̣߳�UI ʼ������
    private void RefreshStatus()
    {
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
                        frontendUrl += "    �ֻ�(WiFi): http://" + lan + ":" + f;
                    lblInfo.Text = "ǰ��  " + frontendUrl + "    ״̬��" + (fs ? "������" : "δ���") +
                                   "\r\n���  http://127.0.0.1:" + b + "    ״̬��" + (bs ? "������" : "δ���") +
                                   "\r\n�����ں�̨���У���־�� logs\\ �ļ���";
                }));
            }
            catch { }
        });
    }

    // ȡ��Ĭ�����ص������� IPv4��������������������Ϊ���������ʵ�ַ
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

        // �˿��ѱ�ռ��˵�������������У�ֱ�������������ظ�����
        if (!IsListening(b))
        {
            StartHiddenService(Path.Combine(baseDir, BackendDir),
                               "BACKEND_PORT=" + b,
                               BackendCmd,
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
        // ���ף������������������ķ���
        // �Ȱ��ű��������˽��̣�Flask debug �������Ḵ�ɱ���ӽ��̣�����������һ��ɱ����
        // �ٰ��˿�����������̣��� Vite ǰ�ˣ���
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
        Button btnStart = new Button { Text = "һ�����", Location = new Point(16, 92), Size = new Size(118, 36) };
        Button btnStop = new Button { Text = "һ��ֹͣ", Location = new Point(142, 92), Size = new Size(118, 36) };
        Button btnEdit = new Button { Text = "�޸Ķ˿�", Location = new Point(268, 92), Size = new Size(118, 36) };
        Button btnLog = new Button { Text = "�鿴��־", Location = new Point(394, 92), Size = new Size(118, 36) };
        Label lblHint = new Label
        {
            Text = "��ʾ�������ں�̨���У��������ն˴��ڡ�����쳣ʱ��鿴 logs\\ ��־��",
            Location = new Point(16, 142),
            AutoSize = true,
            ForeColor = Color.Gray,
        };

        btnStart.Click += delegate
        {
            StartAll();
            // ���ݽ��ã���ֹ�����ظ�����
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
        Application.Run(new LauncherForm());
    }
}
