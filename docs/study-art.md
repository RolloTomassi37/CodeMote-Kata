# ツナコ · Live2D 伴学

「学习私教」、桌面端「本题私教」和手机私教弹窗使用原提灯角色的半身像。点击头像可换建议或切换解题提示，点「收起」后可以用「展开伴读」恢复。暂停和收起的偏好保存在当前设备上。三款可选伴学外观继续用于管理员的首页、题库、答题反馈等场景。它们与私教都显示为「ツナコ」，问答服务仍由服务端配置决定。

登录后，私教形象从 `private/reader/` 加载，需要 `engine.js`、`model.moc` 和 `texture_00.png` 至 `texture_03.png`。原版 `reader.webm` 可在实时模型加载失败时播放。旧组件的 Cubism 2 运行库使用独立窗口环境，避免覆盖伴学栏的 Pixi 和 Cubism 4。若未安装伴读素材，私教仍可用，已安装的伴学栏会继续处理私教事件。手机主屏幕应用若还显示旧页面，请完全关闭并重新打开。无需清理缓存或重新绑定验证器。

发布时保留非公开的 `private/reader/`、`private/login-art/`、`private/study-art/`，仅让服务进程具备读取权限。站点使用自有云海封面时，继续保留服务器的 `public/sky.jpg`，确保部署副本的 `index.html`、`style.css` 与 `sw.js` 都指向这张图。仓库默认封面为 `lake.webp`。不上传个人数据库、真实题目、私有素材或运行库到 Git。

## 本机测试

在已准备好的 Windows 电脑上双击 [启动本机测试](../tools/start_study_preview.cmd)。浏览器会进入本机题库。点击角色的头部或肩膀可以互动，「对话」依次播放三组追问，「来信」读取本次同步的到期复习数。点展开图标可以换装、预览动作、暂停动画或隐藏伴学。重新开启的入口在自习室设置中。

## 学习事件

| 场景 | 模型动作 | 触发方式 |
| --- | --- | --- |
| 进入自习室、返回首页、停留 | `login`、`home`、`Idle` | 登录完成后进入，片段结束回到待机 |
| 选科、连续点对话 | `main_1`、`main_2`、`main_3` | 分别对应综合知识、案例、论文。每个题库模块另有三句回忆提示 |
| 进入练习、换章节、重做、闭卷回忆 | `mission` | 结合科目或章节给出引导 |
| 选择题答对、情境题选择吻合、回忆掌握 | `mission_complete` | 选择题等服务端判分。连对时显示本轮连续答对数 |
| 选择题答错、情境选择不符、稍后再试 | `main_2` | 引导检查约束、记录错因 |
| 案例与论文 | `main_3`、`complete`、`mission_complete`、`main_2` | 对照参考后再自评。未评分只确认保存，按现有 60% 复盘线区分反馈 |
| 记录错因、本轮结算 | `complete` | 实际保存成功后显示 |
| 收藏、到期复盘、私教回复、来信 | `mail` | 只使用站内学习事件，不连接邮箱 |
| 摸头、普通触碰 | `touch_head`、`touch_body` | 按头像上下区域区分。也能在动作面板直接点选 |

所有动作和短对白都在浏览器内选择。动作预览不写作答记录，也不会请求大模型。正常私教仍沿用原来的服务与额度规则。本地测试启动器关闭付费模型，只走本地私教。素材包不带语音。

## 换机准备

1. 使用 Python 3.11 或更高版本，按主 README 安装 `deploy/requirements.txt`。本机启动器优先使用仓库下的 `.venv`。如有自备题库，将副本放在 `private/bank.json`，否则使用示例题。
2. 将已有登录封面 `rose.jpg`、`wind.jpg`、`tide.jpg` 放到 `private/login-art/`。准备同一份已核对的轻量 ZIP。下面的安装脚本检查轻量包与 Pixi CSP 适配器的摘要，只导入三款皮肤和指定动作。在项目根目录执行命令，将示例路径替换为本机 ZIP 所在位置。

```powershell
npm install --prefix private --ignore-scripts --legacy-peer-deps --no-fund --no-audit @pixi/unsafe-eval@6.5.10
python -B -X utf8 tools/prepare_study_art.py "D:\素材\azurlane-starter.zip"
python -B -X utf8 tools/study_preview.py --open
```

3. 测试服务只监听 `127.0.0.1:18752`，沿用本机演示的临时入口，六小时后停止。重开启动器即可继续使用该目录的本机进度。勿转发 `private/study-preview/` 中的入口文件和数据库。测试库与现有登录账号、正式数据库和其他演示目录分离。
4. 安装器生成 `private/study-art/`，仅此目录内的指定文件可以通过登录后的管理员接口读取。PWA 离线缓存只包含公共代码。登录前的本机视频、登录后的实时模型与设置相互独立。若没有模型，原来的答题流程仍可正常使用。

## 测试与维护

```powershell
python -B -X utf8 -m unittest discover -q
node --test tests/study_cues.test.cjs tests/chronicle.test.cjs tests/companion.test.cjs
```

集成测试需要 Chrome、完整的本机题库副本和三款皮肤。备齐上述伴读模型和备用视频后，还会测试私教头像、手机弹窗、切换提示、收起、播放及视频回退。在单独的终端运行 `python -B -X utf8 tools/study_preview.py --check`，测试独立使用 `private/study-check/` 与端口 18753。再在项目根目录执行下列命令。

```powershell
npm install --prefix private --ignore-scripts --legacy-peer-deps playwright-core@1.56.1
$env:NODE_PATH = (Resolve-Path private/node_modules).Path
node tests/study_art_browser.cjs
```

正式应用通过 `ARCH_STUDY_ART_DIR` 可指定私有目录，默认读取 `private/study-art/`。禁止将模型复制进 public。适配器用于在现有脚本策略下运行 Pixi，无需开放动态求值。不要将 `tools/study_preview.py` 暴露在公网。服务器上仍须完成正常的两步登录，且只有管理员账号可读取素材。如需停用，将私有目录移出配置路径并重新打开页面。不需要迁移数据库。公开发布前需另行确认第三方素材和运行库的使用授权。
