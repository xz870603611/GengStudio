# 梗场 GengStudio 0.2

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

「Seedance 云端整片」将输入的文字提交到火山方舟，使用用户自行提供的 API Key 按账户计费。应用不保存密钥。云端独立成片保留原始音轨，在访达中显示。取消本地等待无法撤销已提交的云端任务。该功能未做真实付费调用验证。

「AI 生成本镜」单独使用 Wan 2.1 生成无声视频。首次下载约 29 GB，分片转为 BF16，建议预留至少 25 GB。完整推理尚未验证。

## 模型和使用范围

本地嘴部动画使用 [Wav2Lip](https://github.com/Rudrabha/Wav2Lip) 的 [ONNX 转换权重](https://huggingface.co/bluefoxcreation/Wav2lip-Onnx) 和 [YuNet](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet) 人脸检测。Wav2Lip 预训练权重及对应生成结果仅供个人非商业研究使用。权重由安装脚本单独下载和校验，不随源码分发。
