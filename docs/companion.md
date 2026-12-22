# 音乐教室 · 对话陪练

这次实验研究一个问题。学习者能否只点选对白，在一次短故事里反复检验同一个架构方案？

## 从哪里开始

1. 解压分支后，保留整个 `public/companion/` 文件夹，直接打开里面的 `index.html`。演示只含自编故事，不需要账号或互联网。也可在项目根目录运行 `python tools/export_companion.py`，生成单文件 HTML。
2. 试着先选「等通知发出去」。林弦会解释一直等待的后果。你可以重选、听提示或查看思路。接下来还有积分重复发放和事务发件箱两个场景。最后按首次独立答对情况回顾。
3. 点右上角的书本查看对白记录，点画笔编辑伙伴。立绘和模型可以随时切换。键盘数字键选择回答，Esc 收起面板。3D 角色支持拖动、方向键旋转，双击或 Home 回正。
4. 需要接入自己题库时，按 [项目说明](../README.md) 准备独立测试环境。访问 [带实验开关的学习页](http://127.0.0.1:8421/?companion=1)，登录后在「学习私教」打开「对话陪练」，点「换成我的题库练习」。这一步沿用原登录流程。直接打开故事无法访问账户数据。

## GitHub 调研

| 项目 | 适合借鉴的部分 | 在本项目中的取舍 |
| --- | --- | --- |
| [WebGAL](https://github.com/OpenWebGAL/WebGAL) | [选项跳转](https://docs.openwebgal.com/script-reference/commands/choose) 与 [角色立绘控制](https://docs.openwebgal.com/script-reference/commands/changeFigure) | 一句选择进入一个反馈状态，角色跟着状态变化。现有应用只需要小型分支，先不嵌入完整引擎。 |
| [Monogatari](https://github.com/Monogatari/Monogatari) | 浏览器视觉小说、移动布局、场景控制 | 参考对白回看与手机操作。学习记录已有独立服务，避免引入另一套存档。 |
| [QED](https://github.com/minjaedavidpark/QED) | 分步提问、按回答给提示、检查理解 | 错答后先说明后果，允许重试。首次独立答对和提示后完成分开统计。 |
| [TamaGoStudy](https://github.com/tanejakeshav/TamaGoStudy) | 练习和虚拟宠物成长关联 | 先保留陪伴和反应。成长值、连续签到和惩罚机制暂不加入。 |
| [DeskSprite](https://github.com/welltilln/desksprite) | 可替换皮肤、网页内的轻量角色 | 借鉴形象与行为分离。书猫只在陪练中出现，避免遮住原题目。 |
| [Live2D Widget](https://github.com/stevenjoezhang/live2d-widget) | 网页角色及事件触发的提示 | 以后可接入有授权的骨骼模型。当前用普通图片切表情，免去 Cubism 运行库。 |
| [AIRI](https://github.com/moeru-ai/airi) 和 [Open-LLM-VTuber](https://github.com/Open-LLM-VTuber/Open-LLM-VTuber) | 浏览器角色表现、形象定制、语音对话 | 适合研究下一步的语音和口型。现阶段只用点选回答，不申请麦克风权限。 |

这些项目仅作为交互参考。实验没有复制它们的源码或人物模型。角色素材与引擎代码有各自的授权条件，应分别确认。

## 定制素材

- 默认 2D 角色林弦和音乐教室为本次用 Imagegen 生成的原创插画，分别是 `lin.png` 和 `classroom.png`。内置 2D 原画是静态的。可提供默认、答对、提示三张相同构图的立绘，没提供表情图时继续显示默认立绘。
- 图片可用 PNG、JPEG 或 WebP，每张最多 1.5 MB、1600 万像素。用透明底竖幅画人物，用横幅画背景。设备本地存储受浏览器容量限制，图片偏大时请缩小后再试。姓名和图片不随题库账号同步，同一浏览器配置下可能共享。通过「恢复默认素材」可清除本机定制。
- 默认 3D 是代码建模的小人偶，包含眨眼、微笑和歪头反应。可换成单个 GLB 2.0 文件，最多 16 MB，自带几何和纹理，推荐正面朝 +Z。导入模型只做静态展示和旋转，不自动绑定表情或骨骼，仅保留到退出本次陪练。需要 WebGL 2。加载失败时回到 2D。
- 书猫是独立绘制的 SVG，眨眼、摆尾和表情使用矢量部件。系统启用减少动态效果时停止连续动作。

## 实验边界

`public/app.js` 仅在查询参数 `companion=1` 下显示入口。点击后按需加载独立组件。样式隔离在 Shadow DOM 中。退出时释放模型资源。常规题库、个人进度、私教聊天和 PWA 缓存列表不变。

登录版按到期复习、计划、其余题目排序，最多查看前 12 道候选题，取最多 3 道可用的纯文字选择题。练习沿用题库答案与已有解析。提示为本地模板，题库题不包含手写故事那样的逐项追问。只读取题目，本轮统计和对话随关闭清除，不调用付费模型，也不更改错题、收藏或草稿。要正式记录成绩，仍走原答题页。

后续可以先尝试把错项对应的知识点交给现有私教生成一个追问。建议仅在用户主动要求时发送，保留现有额度限制、服务端判分和本地降级。跨设备形象同步需要另行设计私人文件存储。

## 开发与验证

- 对话逻辑用 `node --test tests/companion.test.cjs` 验证。后端回归用 `python -B -m unittest -q`。
- 3D 源码在 `tools/companion-3d/scene.js`。进入该目录运行 `npm ci` 和 `npm run build`，得到 `public/companion/scene.min.js`。浏览器运行时按需使用本地 Three.js，[许可随包提供](../public/companion/THREE-LICENSE.txt)。
- 本地检查包含五种视口、两步登录、原私教输入保留、只读抽题、图片和模型导入。测试覆盖 Chrome 和 WebKit 模拟视口，未在实体 iPhone 或 iPad 验证。
