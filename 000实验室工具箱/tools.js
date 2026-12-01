// ============================================================
// 实验室工具箱 - 工具清单
//
// 这个文件是「唯一配置」：浏览器首页用它渲染卡片，
// 工具箱启动器.exe 也解析它，启动时自动拉起里面所有工具。
//
// 字段说明：
//   id           唯一标识
//   name         工具名称
//   subtitle     小标题（内部应用名或英文名）
//   desc         一句话描述
//   icon         表情图标
//   tag          分类标签
//   port         前端端口（广播到 WiFi）
//   backendPort  后端端口（只在本机 127.0.0.1 运行）
//   projectDir   相对本工具箱目录的工具工程路径
//   backendDir   后端入口所在子目录（相对 projectDir，空 = 工程根目录）
//   frontendDir  前端子目录（相对 projectDir）
//   backendCmd   后端启动命令，{BACKEND} 会替换成 backendPort
//   backendEnv   后端环境变量（格式 KEY=VALUE，{BACKEND} 可替换）
//   frontendCmd  前端启动命令，{FRONTEND} 替换成 port，{BACKEND} 替换成 backendPort
//   frontendEnv  前端环境变量
//   backendMatch 停止服务时按此命令行特征清理后端残留进程
//
// 新增工具：复制任意一项，改字段即可，启动器会自动识别。
// ============================================================
const TOOLS = [
  {
    "id": "fullstack",
    "name": "文献管理助手",
    "subtitle": "全栈开发学习",
    "desc": "论文文献管理与学习工具，前后端一体的本地研究助手。",
    "icon": "📚",
    "tag": "学习",
    "port": 5173,
    "backendPort": 6173,
    "projectDir": "../000文献助手",
    "backendDir": "",
    "frontendDir": "Front-end",
    "backendCmd": "call run_backend.bat",
    "backendEnv": "BACKEND_PORT={BACKEND}",
    "frontendCmd": "call ..\\run_frontend.bat",
    "frontendEnv": "VITE_BACKEND_API=http://127.0.0.1:{BACKEND}",
    "backendMatch": "Back-end.py"
  },
  {
    "id": "paper",
    "name": "论文写作助手",
    "subtitle": "AI Paper Assistant",
    "desc": "面向论文写作的本地 AI 助手，覆盖资料整理与写作辅助，LaTeX、word、markdown 三端互通。",
    "icon": "✍️",
    "tag": "写作",
    "port": 5174,
    "backendPort": 6174,
    "projectDir": "../000写作助手",
    "backendDir": "",
    "frontendDir": "frontend",
    "backendCmd": "call run_backend.bat",
    "backendEnv": "BACKEND_PORT={BACKEND}",
    "frontendCmd": "call ..\\run_frontend.bat",
    "frontendEnv": "",
    "backendMatch": "main.py"
  },
  {
    "id": "jobradar",
    "name": "就业信息汇总",
    "subtitle": "JobRadar · 就业情报助手",
    "desc": "多源就业信息自动聚合、去重、AI 结构化与个人匹配评分，本地 Dashboard 集中浏览。",
    "icon": "💼",
    "tag": "求职",
    "port": 5175,
    "backendPort": 6175,
    "projectDir": "../000就业助手",
    "backendDir": "",
    "frontendDir": "frontend",
    "backendCmd": "call run_backend.bat",
    "backendEnv": "",
    "frontendCmd": "call ..\\run_frontend.bat",
    "frontendEnv": "VITE_BACKEND_API=http://127.0.0.1:{BACKEND}",
    "backendMatch": "backend.main:app"
  }
];
