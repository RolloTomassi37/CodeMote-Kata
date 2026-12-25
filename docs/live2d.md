# Arch-chan 对话陪练试用

打开单文件 Arch-chan-Live2D.html 即可体验，使用支持 WebGL 2 的 Chrome。首次加载需要联网读取 Live2D 官方 Cubism Core，角色、物理参数、贴图、教室背景和练习数据都在文件内。若运行库加载失败仍可点选对白。此页面不访问真实题库，无需登录，不保存作答，也不会调用模型 API。

## 角色和引擎

- [Arch-chan](https://github.com/Speykious/arch-chan/tree/ed43dcf7e88d56f79d2e42fecb084bf6923f44e0/Live2D) 由 RavioliMavioli 制作，Speykious 归档。仓库标注 CC0 1.0，许可与原始运行文件在 public/live2d/arch/。文件名区分大小写，保留空格及纹理目录。模型包只包含网页运行文件，不包含编辑器工程。
- [Eikanya 的说明](https://github.com/Eikanya/Live2d-model) 用于核对 model3.json 与相关资源的配套关系。未使用其游戏提取素材。
- 渲染使用 [Live2D Widget](https://github.com/stevenjoezhang/live2d-widget) 的 live2d-widgets 1.0.1 Cubism 5 组件，未加载通用挂件的外部模型列表和工具栏。运行时适配了该版本的内部接口，升级前重新验证。CC0 只涉及模型。挂件、Cubism Framework 与 [Cubism Core](https://www.live2d.com/en/sdk/download/web/) 各有自己的授权要求。公开发布前另核查其许可。
- 该模型的 EyeBlink 组和 HitAreas 为空。study.js 使用实际眼睑、眉毛、嘴型、头部、脸颊等模型参数响应轻触和答题。处于半身视角时通过模型矩阵调整构图。触屏拖动和鼠标移动控制视线。隐藏页面及打开说明时暂停渲染。

## 从实验分支复现

在项目根目录执行以下命令。

~~~sh
npm ci --prefix tools/live2d-demo
npm run build --prefix tools/live2d-demo
python -m http.server 18745 --bind 127.0.0.1 --directory public
~~~

可直接打开 private/Arch-chan-Live2D.html，或打开 [本机演示](http://127.0.0.1:18745/live2d/)。本地题库在登录后使用查询参数 live2d=1，可在学习私教打开独立演示。未启用参数时不显示入口，不加载角色。当前练习复用 public/companion/dialogue.js 的三个示例场景。

部署到非本机域名时，需根据官方 SDK 授权在 public/live2d/vendor/ 提供 live2dcubismcore.min.js 并测试实际站点的内容安全策略。请勿将单文件演示代替生产部署或放宽整站脚本策略。压缩包和仓库不附带 Cubism Core。
