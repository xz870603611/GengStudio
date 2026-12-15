# 梗场 GengStudio 0.5

macOS 中文短剧编辑器。SwiftUI 管理分镜和 AVPlayer 预览，本地 Python 进程合成声音、口型、字幕和 MP4。

## 安装

面向 Apple 芯片 Mac，建议 macOS 15 及以上、Python 3.11、Xcode 命令行工具、包含 libass 和 libx264 的 FFmpeg 及系统中文声音。先阅读下方模型使用范围。运行下列命令安装本地模型依赖并构建应用。

    bash scripts/setup.sh
    bash scripts/package.sh
    open dist/梗场.app

## 一句话拍短剧

选择本地双人短剧，输入话题，点击「编剧并生成」。MLX 运行 Qwen2.5 1.5B，将四句对白放入 15 秒的五镜模板。优先读取本机剪见已安装的 topics 模型，否则从 Hugging Face 获取 mlx-community/Qwen2.5-1.5B-Instruct-4bit。点击「试拍《压岁钱》」可跳过编剧使用预写台词。

雪院场景使用固定的 AI 角色照片，系统中文语音驱动嘴部动作。该模式不合成全身表演。导入单人正面照片后开启口型同步，「同步同角色造型」会把素材和声音应用到所有同名角色。视频素材会按镜头时长裁剪或循环并用台词替换原音。单镜试听、整片预览和导出共用渲染缓存。

本地数据位于 ~/Library/Application Support/GengStudio。当前草稿自动保存到 draft.json，一句话生成时会先备份到 previous-draft.json。素材按路径引用，请保留原文件。命令行执行 dist/梗场.app/Contents/MacOS/GengStudio --drama 可生成示例，追加带引号的话题可测试自动编剧。

## 可选服务

「一句话拍短剧」→「Seedance 云端整片」使用火山方舟 Seedance 2.0 Fast。输入提示词，可选 1 至 9 张 PNG、JPEG 图片或方舟已授权图片素材 ID，按顺序以“图片1”“图片2”引用。含真人人脸不能直接上传，请使用方舟支持的已授权素材。选择 4 至 15 秒并在本机输入方舟 API Key，确认付费后才会提交文字和选定素材。按方舟账户计费。任务 ID 保存在应用支持目录的 .ark-task.txt 文件中。应用不保存密钥。云端独立成片保留原始音轨，在访达中显示。取消本地等待无法撤销已提交的云端任务。该功能未做真实付费调用验证。

「2.1 文生视频」单独使用 Wan 2.1 生成无声视频。首次下载约 29 GB，分片转为 BF16，建议预留至少 25 GB。完整推理尚未验证。

## 模型和使用范围

本地嘴部动画使用 [Wav2Lip](https://github.com/Rudrabha/Wav2Lip) 的 [ONNX 转换权重](https://huggingface.co/bluefoxcreation/Wav2lip-Onnx) 和 [YuNet](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet) 人脸检测。Wav2Lip 预训练权重及对应生成结果仅供个人非商业研究使用。权重由安装脚本单独下载和校验，不随源码分发。

## Wan 2.2 本地图生视频

在 Apple 芯片 Mac 上执行基础安装后，运行以下命令。模型放在用户的应用支持目录内，安装脚本校验下载文件，重试会复用已校验的文件。权重约 13.3 GiB，另留至少 4 GiB 余量，并为 macOS 交换空间预留足够磁盘。

    bash scripts/setup-wan22.sh
    bash scripts/package.sh

导入一张横屏图片，填写动作描述，设置 2 至 5 秒，选择「2.2 图生视频」并点击「本地生成本镜」。成功后新视频成为该镜头的素材，原图保留在磁盘上。要重试可重新导入原图。生成时请保持应用打开。可用命令行独立运行，不改草稿，完成后打印输出路径。

    dist/梗场.app/Contents/MacOS/GengStudio --wan22 "/完整路径/首帧.png" 3 "中间的人转身弯腰，从冰柜取出冰棍，举起给右侧女子看。固定镜头。"

此模式采用 [Shuttrr](https://github.com/sarthakrawool/shuttrr) 的 MLX 引擎和 [Wan2.2 TI2V 5B 社区量化模型](https://huggingface.co/SarthakRawool/Wan2.2-TI2V-5B-MLX-8bit-LowMem)。下载后在本地离线推理。模型只接收一张首帧和文字，不读取其余分镜图作为动作约束。横屏预览为 640 × 352，24 fps，20 步，固定种子 42。图片居中裁剪。输出为无声 MP4，台词和字幕由原有合成流程添加。导出 720p 仅改变封装画幅。模型权重及许可文件单独下载，不随应用分发。
