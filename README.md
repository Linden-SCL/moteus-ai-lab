# Moteus AI Lab

本地伺服实验工作台，版本 0.4。默认打开 [电机仿真](docs/电机仿真.md)。点击“电流环”或双击“启动电流环实验”进入 [FOC 电流环实验](docs/电流环实验.md)，可切换 Id、Iq 指令、扫描带宽并导出波形。三个实验页各自保留记录。运行时无需连接设备、启动编译器或连接网络。

## 本机启动

1. 双击“启动实验台”快捷方式或 start.cmd，浏览器自动打开。优先使用 127.0.0.1:8000，如果已占用会选择空闲端口。
2. 拖动参数即可刷新临时曲线。“运行并保存”将当前实验写入历史。点击“设为基线”可固定当前曲线，继续调参观察差别。
3. 电机仿真中点击“增益试算”，设置初始超调和 Iq 峰值上限，在达标结果中选择一组应用。二阶模型中的“自动调参”独立搜索阻尼比。应用后保留原曲线作对比。两类参数均仅供离线试验。
4. 自动启动的服务在所有标签页关闭约两分钟后退出。需要持续提供 API 时运行 `.\start.cmd --port 8000`，用 Ctrl+C 结束。接口说明位于 /docs。

本地交付包含构建后的前端和 Windows x64 Python 3.12 依赖。启动器依次查找项目虚拟环境、此电脑的 Codex Python、系统 Python。Codex 更新后如启动路径失效，可按下方步骤重建虚拟环境。

## 从命令行调用

在项目根目录打开 PowerShell，执行：

```powershell
.\start.cmd --step --target-deg 10 --natural-hz 5 --damping 0.7
```

也可使用 `python run.py --step` 直接得到单行 JSON，适合脚本调用。网页刷新后显示同一数据库里的最新记录。浏览器服务只监听 IPv4 回环地址。实验保存在 `data/lab.sqlite3`，示例程序没有设备访问、校准、烧录或 AI 云服务。

## 开发环境

推荐 Python 3.12 和 Node.js 22.12+ 或 24。以下命令用于从源代码重新安装和验证，日常使用已构建版本可跳过。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
Push-Location frontend
npm.cmd ci
npm.cmd run build
Pop-Location
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe tests/smoke.py
.\.venv\Scripts\python.exe run.py
```

开发前端时保持后端在 8000 端口运行，另一个终端在 frontend 下运行 `npm.cmd run dev`，Vite 将 /api 请求转给后端。修改后执行 `npm.cmd run build` 更新本地启动页。

## 文件导航

- [总体设计与实施路线](docs/总体设计.md) 说明分层、测试数据、设备接入、AI 权限和交付标准。
- [实验入口](backend/experiments/position_step.py) 组合参数、模型与指标。
- [示例模型](simulation/step.py) 是独立二阶响应，不复现真实 moteus 固件。
- [前端入口](frontend/src/App.vue) 负责输入、画图与回放。
- [接口定义](backend/main.py) 和 [本地存储](backend/storage.py) 可单独扩展。
- [测试目录](tests/) 包含指标与 HTTP 冒烟验证。
