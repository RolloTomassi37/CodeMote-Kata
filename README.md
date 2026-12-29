# 架构自习室

## 实验分支 · Live2D 伴学

在题库内用角色动作回应切换章节、交卷、复盘、主动学习和私教回信。已准备本机素材的 Windows 设备可双击 [启动本机测试](tools/start_study_preview.cmd)。换机时先阅读 [素材准备、场景说明与验证](docs/study-art.md)。模型和题库文件不随仓库分发。

## 实验分支 · 音乐教室

下载这个分支，解压后直接打开 [public/companion/index.html](public/companion/index.html) 即可试玩。林弦会从一份没发出通知的乐谱订单开始提问。选择一句答复，观察她的反应，再试试提示和回顾。点画笔替换名字、立绘、背景或 3D 模型。

登录版在本地启动后访问 [实验入口](http://127.0.0.1:8421/?companion=1)，进入「学习私教 → 对话陪练」。省略查询参数即可回到常规界面。详见 [调研与使用说明](docs/companion.md)。

一套面向系统架构设计师考试的内部多人练习应用。前端使用原生 JavaScript 和 CSS，后端使用 Flask 和 SQLite。浏览器和手机主屏幕应用共用一份服务端学习记录。

## 可以做什么

- 按考期、章节、来源和作答状态筛题，支持综合知识、案例分析、论文写作。
- 记录作答把握程度和错因，保存主观题草稿，通过错题本和到期复习安排下一轮练习。
- 在企业简洁和 macOS 毛玻璃两套主题之间切换，保留当前答案和输入内容。
- 通过内部账号、密码和验证器动态码登录。个人可查看自己的会话、更新恢复码及查看 AI 用量。管理员可查看成员资料和用量、控制全站 AI 暂停与恢复。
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

打开 [本机自习室](http://127.0.0.1:8421/)，使用默认管理员账号 `owner`、刚才设置的密码和终端显示的一次性设置码完成绑定。请妥善保管恢复码。上面的密钥只存在当前终端会话中。继续使用同一个数据库时，必须保留并加载原来的 `ARCH_AUTH_KEY`，只运行启动命令。重新导入示例题会替换当前可练习目录。

## 内部账号和迁移

- 新建站点可在 `manage.py init` 时传入 `--username` 指定管理员名。已有单人站点先停止写入，使用 SQLite 备份并验证完整性，保留原有服务端密钥。在重新导题或启动新服务之前执行 `python manage.py migrate --db DATABASE --username ADMIN_NAME`。旧账号的密码、验证器、会话、恢复码、答题和历史用量保留。未完成的登录步骤请重新开始。已经迁移的数据库不会被重复重命名。
- 执行 `python manage.py invite --db DATABASE --username MEMBER_NAME`，在提示时输入临时密码。单独交付个人邀请码，七天内可用。未激活的账号可通过 `python manage.py renew --db DATABASE --username MEMBER_NAME` 重新生成。该命令立即作废旧邀请。请勿把邀请码、密码或恢复码写入 Git、日志或共享目录。
- 第一次用临时密码登录后，输入个人邀请码，设置至少 15 个字符的新密码，然后扫码或手动输入密钥绑定 TOTP。只有动态码验证成功才会生效。后续通过恢复码重新绑定只影响本人。设置内可维护显示名、部门和岗位。
- 全员共用题库目录和模型请求上限。作答记录、错因、草稿、收藏、学习计划和时间轴自评按登录账号隔离，模型调用按账号记录。浏览器通过 `/api/state` 的 `profile.username` 识别当前账号，已登录的 POST 需附上 `X-Study-Account` 以防旧页面误写。服务端只使用会话确定归属。升级后请重新打开旧标签页和 PWA。
- 回退须让代码和数据库版本保持一致。在重新接受写入前可以恢复升级前的 SQLite 备份与旧代码。若已产生新数据，先另存并核对新库，不能用单人旧库直接覆盖这些记录。

## 数据和部署

`examples/demo.json` 展示了可导入格式。把自己的题目保存在 `private/` 下，使用 `python app.py import-bank --bank private/bank.json` 导入。仓库不含个人题库、PDF、学习记录、验证器凭据或生产配置。

`tools/build_bank.py` 是可选的题库整理脚本。运行它需要自行提供包含 `backend/seed/questions.json` 和 `backend/seed/subjective-items.json` 的完整本地素材目录，并通过 `--local-root` 指向该目录。它会读取外部题源。请先确认使用权限，并核对生成的题目与来源统计。试用示例无需执行该脚本。

正式部署时关闭 `ARCH_DEV`，使用 HTTPS，并在服务端配置持久化的 `ARCH_DB` 和 `ARCH_AUTH_KEY`。可参考 `deploy/` 内的进程、反向代理与备份示例。可选的模型设置包括 `ARCH_AI_BASE_URL`、`ARCH_AI_MODEL` 和 `ARCH_AI_KEY`。主动提问会向配置的模型服务发送问题及相关学习上下文。请求上限由 `ARCH_RPM`、`ARCH_DAILY`、`ARCH_MONTHLY` 控制。

### 同时使用 HTTPS 子目录和独立域名

两个入口共用同一服务和数据库。原站使用 `/arch/`，独立域名从 `/` 打开。两个域名分别登录，使用同一账号和已绑定的验证器。PWA 从各自的入口安装，清单、图标和 Service Worker 都使用相对路径。原来的图标可继续使用。

1. 在源站 Nginx 的 `http` 中先加载 [入口映射](deploy/arch-studio-map.conf)，再在原站 HTTPS 的 `server` 中加载 [题库路由](deploy/arch-studio.conf)。这两个文件需要一起更新。仅使用原站时保留默认映射即可。
2. 新入口应由自己控制的固定出口代理提供，整个域名专用于题库。代理将 `/` 转发到原站 HTTPS 的 `/arch/`，校验上游证书，使用原站的 Host 和端口。透传浏览器的 Origin、Cookie、Set-Cookie 和账号请求头，关闭接口缓存。
3. 在源站映射文件中启用示例行，替换为实际的代理出口 IP、回源 Host（含非默认端口）与新入口主机名。源站需能通过 `$remote_addr` 识别专用代理。不要使用共享出口、请求自报的转发头或通配域名。出口 IP 或回源 Host 变更时需同步更新映射。
4. 备份现有配置，通过 `nginx -t` 后平滑重载。原站登录凭据的路径保持为 `/arch/`，新入口使用 `/`。保留来源检查和两步验证。回退时恢复原路由和原映射，再检查并重载。无需迁移数据库。

在已安装 Nginx 与项目依赖的 Linux 上运行 `python tests/nginx_entries.py`，可用临时数据库和仅监听本机的代理测试双入口、来源检查、动态码、草稿同步和退出。

### 手机 PWA 登录动画

管理员在手机主屏幕应用中登录成功后，应用会把可用的登录动画保存到本机。第一次打开仍是普通登录页。如果已有登录会话，重新打开应用也会触发准备。用「自习室设置 → 本机登录动画」查看状态、手动开启或关闭并清除。节省流量模式会跳过自动下载，减少动态效果模式默认暂停。手机横屏、软键盘占用空间或进入两步验证时让出画面。

登录页只读取本机 IndexedDB 中的动画与封面。只有通过两步验证的管理员能通过 `/api/login-art/` 下载素材。登录前无法判定使用者身份，同一设备上打开该登录页的人都能看到已保存的画面。请只在个人设备使用。其他成员成功登录后会清除原有动画。不同域名及不同浏览器环境需要分别准备。

部署时将有权使用的静音 H.264 MP4 和同名 JPEG 封面成对放在非公开的 `private/login-art/` 目录，或用 `ARCH_LOGIN_ART_DIR` 指向独立私有目录。文件名前缀为 `rose`、`tide`、`wind`，建议画幅 5∶4。没有素材时沿用普通登录页。替换内容时请同步更新 `public/login-art.js` 中的版本、引用及应用缓存版本。代理需允许本机生成的图片和视频 Blob，参考 `deploy/arch-studio.conf`。素材、原始模型及第三方播放器均不进仓库。

## 资源

公开版使用随附的湖景示例封面。图标授权见 [Lucide 许可](public/LUCIDE-LICENSE.txt)，Inter 字体许可见 [双主题样式表](public/stylekit-themes.css) 开头。可选题源包括 [AndyNull](https://github.com/AndyNull/ruankao-architect-practice/blob/main/NOTICE.md)、[PeterGuy326](https://github.com/PeterGuy326/senior-software-architect-review) 和 [wujiaming88](https://github.com/wujiaming88/awesome-ruankao)。
