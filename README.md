# 架构自习室

## 实验分支 · 音乐教室

下载这个分支，解压后直接打开 [public/companion/index.html](public/companion/index.html) 即可试玩。林弦会从一份没发出通知的乐谱订单开始提问。选择一句答复，观察她的反应，再试试提示和回顾。点画笔替换名字、立绘、背景或 3D 模型。

登录版在本地启动后访问 [实验入口](http://127.0.0.1:8421/?companion=1)，进入「学习私教 → 对话陪练」。省略查询参数即可回到常规界面。详见 [调研与使用说明](docs/companion.md)。

一套面向系统架构设计师考试的个人练习应用。前端使用原生 JavaScript 和 CSS，后端使用 Flask 和 SQLite。浏览器和手机主屏幕应用共用一份服务端学习记录。

## 可以做什么

- 按考期、章节、来源和作答状态筛题，支持综合知识、案例分析、论文写作。
- 记录作答把握程度和错因，保存主观题草稿，通过错题本和到期复习安排下一轮练习。
- 在企业简洁和 macOS 毛玻璃两套主题之间切换，保留当前答案和输入内容。
- 通过密码和验证器动态码登录，在安全管理里查看会话、更新恢复码和管理私教额度。
- 默认使用本地学习建议。配置模型服务后，还可以围绕当前题目提问。

## 本地试用

在仓库的 `arch-studio` 目录下使用 Python 3.11 或更新版本。以下 PowerShell 命令适用于新建的演示环境。示例题只有三道，分别展示选择题、案例和论文的作答流程。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r deploy/requirements.txt
.\.venv\Scripts\python.exe -B -m unittest -q
$env:ARCH_DEV = "1"
$env:ARCH_DB = "private/demo.sqlite3"
$env:ARCH_AUTH_KEY = .\.venv\Scripts\python.exe -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
.\.venv\Scripts\python.exe app.py import-bank --bank examples/demo.json
.\.venv\Scripts\python.exe manage.py init --db $env:ARCH_DB
.\.venv\Scripts\python.exe app.py serve
```

打开 [本机自习室](http://127.0.0.1:8421/)，用刚才设置的密码和终端显示的一次性设置码完成绑定。请妥善保管恢复码。上面的密钥只存在当前终端会话中。继续使用同一个数据库时，必须保留并加载原来的 `ARCH_AUTH_KEY`，只运行启动命令。重新导入示例题会替换当前可练习目录。

## 数据和部署

`examples/demo.json` 展示了可导入格式。把自己的题目保存在 `private/` 下，使用 `python app.py import-bank --bank private/bank.json` 导入。仓库不含个人题库、PDF、学习记录、验证器凭据或生产配置。

`tools/build_bank.py` 是可选的题库整理脚本。运行它需要自行提供包含 `backend/seed/questions.json` 和 `backend/seed/subjective-items.json` 的完整本地素材目录，并通过 `--local-root` 指向该目录。它会读取外部题源。请先确认使用权限，并核对生成的题目与来源统计。试用示例无需执行该脚本。

正式部署时关闭 `ARCH_DEV`，使用 HTTPS，并在服务端配置持久化的 `ARCH_DB` 和 `ARCH_AUTH_KEY`。可参考 `deploy/` 内的进程、反向代理与备份示例。可选的模型设置包括 `ARCH_AI_BASE_URL`、`ARCH_AI_MODEL` 和 `ARCH_AI_KEY`。主动提问会向配置的模型服务发送问题及相关学习上下文。请求上限由 `ARCH_RPM`、`ARCH_DAILY`、`ARCH_MONTHLY` 控制。

## 资源

公开版使用随附的湖景示例封面。图标授权见 [Lucide 许可](public/LUCIDE-LICENSE.txt)，Inter 字体许可见 [双主题样式表](public/stylekit-themes.css) 开头。可选题源包括 [AndyNull](https://github.com/AndyNull/ruankao-architect-practice/blob/main/NOTICE.md)、[PeterGuy326](https://github.com/PeterGuy326/senior-software-architect-review) 和 [wujiaming88](https://github.com/wujiaming88/awesome-ruankao)。
