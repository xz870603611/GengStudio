import SwiftUI
import AVKit
import UniformTypeIdentifiers

let home = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0].appendingPathComponent("GengStudio")
let engine = Bundle.main.url(forResource: "GengStudio_GengStudio", withExtension: "bundle")?.appendingPathComponent("Engine") ?? Bundle.module.resourceURL!.appendingPathComponent("Engine")
let accent = Color(red: 1, green: 0.65, blue: 0.32)
let cast = ["罗道人", "剑侠客", "女子"]
let voiceFolder = home.appendingPathComponent("voices")
let hasCast = FileManager.default.fileExists(atPath: voiceFolder.appendingPathComponent("角色.json").path)
let systemVoices = ["Tingting", "Eddy (中文（中国大陆）)", "Grandpa (中文（中国大陆）)", "Flo (中文（中国大陆）)"]

let voices = systemVoices + (hasCast ? cast : [])

func castShot(_ index: Int) -> Shot {
    guard hasCast else { return Shot() }
    let name = cast[index % cast.count]
    return Shot(role: name, voice: name, source: voiceFolder.appendingPathComponent(name + ".png").path, lip: true)
}

struct Shot: Codable, Identifiable, Equatable {
    var id = UUID()
    var role = ""
    var line = ""
    var prompt = ""
    var seconds = 5
    var voice = voices[0]
    var source = ""
    var lip: Bool?

    var url: URL {
        source.hasPrefix("/") ? URL(fileURLWithPath: source) : engine.appendingPathComponent(source)
    }
}

struct Project: Codable, Equatable {
    var title = "下班前的一条消息"
    var shots = [
        Shot(role: "小橘", line: "今天终于能准点下班了！", prompt: "夕阳照进办公室，穿白衬衫、戴蓝领带的橘猫背起皮包，开心地挥手。", voice: voices[1], source: "0.jpg"),
        Shot(role: "老板", line: "小橘，走之前把文案改一下，就一个字。", prompt: "办公桌上手机亮起，橘猫的爪子悬在屏幕上方，特写。", source: "1.jpg"),
        Shot(role: "小橘", line: "把明年上线的年，改成天？", prompt: "穿白衬衫、戴蓝领带的橘猫低头看手机，瞪大眼睛，笑容消失。", voice: voices[1], source: "2.jpg")
    ]
}

struct Request: Codable {
    let shots: [Shot]
    let output: String
    let idea: String
    let mode: String
    let references: [String]
    let seconds: Int
}

func process(_ shots: [Shot], ai: Bool, job: Process = Process(), mode: String = "render", idea: String = "", key: String = "", references: [String] = [], seconds: Int = 15) throws -> URL {
    let id = UUID().uuidString
    let input = home.appendingPathComponent(id + ".json")
    let writing = mode == "write" || mode == "sample"
    let output = home.appendingPathComponent(id + (writing ? ".project.json" : ".mp4"))
    let log = home.appendingPathComponent(id + ".log")
    let fm = FileManager.default
    defer {
        try? fm.removeItem(at: input)
        try? fm.removeItem(at: log)
    }
    try JSONEncoder().encode(Request(shots: shots, output: output.path, idea: idea, mode: mode, references: references, seconds: seconds)).write(to: input)
    fm.createFile(atPath: log.path, contents: nil)
    let handle = try FileHandle(forWritingTo: log)
    defer { try? handle.close() }
    let script = mode == "wan22" ? "wan22.py" : writing ? "dialogue.py" : mode == "cloud" ? "cloud.py" : ai ? "generate.py" : "render.py"
    let localAI = writing || ai || shots.contains { $0.lip == true }
    job.executableURL = localAI ? home.appendingPathComponent("venv/bin/python") : URL(fileURLWithPath: "/usr/bin/python3")
    job.arguments = [engine.appendingPathComponent(script).path, input.path]
    job.standardError = handle
    job.standardOutput = handle
    job.environment = ProcessInfo.processInfo.environment.merging(["PYTHONDONTWRITEBYTECODE": "1"]) { _, new in new }
    if mode == "cloud" { job.environment?["ARK_API_KEY"] = key }
    try job.run()
    job.waitUntilExit()
    guard job.terminationStatus == 0 else {
        try? fm.removeItem(at: output)
        let message = (try? String(contentsOf: log)) ?? "生成失败"
        throw NSError(domain: "GengStudio", code: 1, userInfo: [NSLocalizedDescriptionKey: String(message.suffix(420))])
    }
    return output
}

@main
struct Studio: App {
    init() {
        try? FileManager.default.createDirectory(at: home, withIntermediateDirectories: true)
        if CommandLine.arguments.count == 5 && CommandLine.arguments[1] == "--wan22" {
            let args = CommandLine.arguments
            let shot = Shot(prompt: args[4], seconds: Int(args[3]) ?? 0, source: URL(fileURLWithPath: args[2]).path)
            do {
                print(try process([shot], ai: true, mode: "wan22").path)
                exit(0)
            } catch {
                print(error.localizedDescription)
                exit(1)
            }
        }
        if let flag = CommandLine.arguments.firstIndex(of: "--drama") {
            do {
                let idea = CommandLine.arguments.dropFirst(flag + 1).first ?? ""
                let json = try process([], ai: false, mode: idea.isEmpty ? "sample" : "write",
                                       idea: idea.isEmpty ? "压岁钱去哪了" : idea)
                defer { try? FileManager.default.removeItem(at: json) }
                let project = try JSONDecoder().decode(Project.self, from: Data(contentsOf: json))
                let movie = try process(project.shots, ai: false)
                print(movie.path)
                exit(0)
            } catch {
                print(error.localizedDescription)
                exit(1)
            }
        }
        if CommandLine.arguments.contains("--demo") {
            do {
                let movie = try process(Project().shots, ai: false)
                print(movie.path)
                exit(0)
            } catch {
                print(error.localizedDescription)
                exit(1)
            }
        }
    }
    var body: some Scene {
        Window("梗场", id: "main") { Editor().preferredColorScheme(.dark) }
            .defaultSize(width: 1120, height: 760)
    }
}

struct Poster: View {
    let shot: Shot
    @State private var image: NSImage?
    var body: some View {
        Color.black.overlay {
            if let image {
                Image(nsImage: image).resizable().scaledToFill()
            } else {
                Image(systemName: "photo.on.rectangle").font(.title).foregroundStyle(.secondary)
            }
        }.clipped().task(id: shot.source) {
            image = nil
            guard !shot.source.isEmpty else { return }
            if let still = NSImage(contentsOf: shot.url) {
                image = still
            } else {
                let generator = AVAssetImageGenerator(asset: AVURLAsset(url: shot.url))
                generator.appliesPreferredTrackTransform = true
                if let frame = try? await generator.image(at: .zero), !Task.isCancelled {
                    image = NSImage(cgImage: frame.image, size: .zero)
                }
            }
        }
    }
}

struct Editor: View {
    static let draft = home.appendingPathComponent("draft.json")
    @State private var project = (try? JSONDecoder().decode(Project.self, from: Data(contentsOf: draft))) ?? Project()
    @State private var index = 0
    @State private var player: AVPlayer?
    @State private var running: Process?
    @State private var previewURL: URL?
    @State private var busy = ""
    @State private var error = ""
    @State private var creator = false
    @State private var idea = ""
    @State private var key = ""
    @State private var cloud = false
    @State private var references: [String] = []
    @State private var assetID = ""
    @State private var cloudSeconds = 4
    @State private var confirmPaid = false
    @State private var confirmAI = false
    @State private var useWan22 = true
    @State private var confirmNew = false
    var shot: Shot { project.shots[index] }
    var total: Int { project.shots.reduce(0) { $0 + $1.seconds } }

    func clearPreview() {
        player?.pause()
        player = nil
        if let previewURL { try? FileManager.default.removeItem(at: previewURL) }
        previewURL = nil
    }

    func render(all: Bool = false, ai: Bool = false, save: URL? = nil) {
        clearPreview()
        let shots = all ? project.shots : [shot]
        let mode = ai && useWan22 ? "wan22" : "render"
        busy = mode == "wan22" ? "Wan 2.2 在本机生成动作，可能需要数分钟…" : ai ? "正在准备模型并生成画面…" : "正在合成配音和画面…"
        let job = Process()
        running = job
        Task {
            let progress = Task { @MainActor in
                while mode == "wan22" && !Task.isCancelled && running === job {
                    if job.isRunning, let path = job.arguments?.last {
                        let log = URL(fileURLWithPath: path).deletingPathExtension().appendingPathExtension("log")
                        if let message = try? String(contentsOf: log),
                           let line = message.split(separator: "\n").last(where: { $0.hasPrefix("Wan 2.2  ") }) {
                            busy = String(line)
                        }
                    }
                    try? await Task.sleep(nanoseconds: 800_000_000)
                }
            }
            defer { progress.cancel(); busy = ""; running = nil }
            do {
                let file = try await Task.detached { try process(shots, ai: ai, job: job, mode: mode) }.value
                guard running === job else {
                    try? FileManager.default.removeItem(at: file)
                    return
                }
                if ai {
                    project.shots[index].source = file.path
                    project.shots[index].lip = false
                } else if let save {
                    try Data(contentsOf: file, options: .mappedIfSafe).write(to: save, options: .atomic)
                    try? FileManager.default.removeItem(at: file)
                    NSWorkspace.shared.activateFileViewerSelecting([save])
                } else {
                    previewURL = file
                    player = AVPlayer(url: file)
                    player?.play()
                }
            } catch { if running != nil { self.error = error.localizedDescription } }
        }
    }

    func create(_ mode: String) {
        let text = mode == "sample" ? "压岁钱去哪了" : idea
        let secret = mode == "cloud" ? key : ""
        let inputs = mode == "cloud" ? references : []
        let seconds = cloudSeconds
        key = ""
        creator = false
        clearPreview()
        busy = mode == "cloud" ? "正在等待云端有声短剧…" : "正在编写对白和分镜…"
        let job = Process()
        running = job
        Task {
            do {
                let result = try await Task.detached {
                    try process([], ai: false, job: job, mode: mode, idea: text, key: secret, references: inputs, seconds: seconds)
                }.value
                guard running === job else { busy = ""; return }
                running = nil
                busy = ""
                if mode == "cloud" {
                    NSWorkspace.shared.activateFileViewerSelecting([result])
                    player = AVPlayer(url: result)
                    player?.play()
                    return
                }
                defer { try? FileManager.default.removeItem(at: result) }
                let next = try JSONDecoder().decode(Project.self, from: Data(contentsOf: result))
                guard !next.shots.isEmpty else { return }
                let backup = home.appendingPathComponent("previous-draft.json")
                try JSONEncoder().encode(project).write(to: backup, options: .atomic)
                index = 0
                project = next
                render(all: true)
            } catch {
                if running != nil { self.error = error.localizedDescription }
                busy = ""
                running = nil
            }
        }
    }

    func chooseReference() {
        let panel = NSOpenPanel()
        panel.allowedContentTypes = [.png, .jpeg]
        if panel.runModal() == .OK, let url = panel.url, references.count < 9 {
            references.append(url.path)
        }
    }

    var cloudOptions: some View {
        VStack(alignment: .leading, spacing: 10) {
            Stepper("Seedance 2.0 Fast · 720p · \(cloudSeconds) 秒", value: $cloudSeconds, in: 4...15)
            Text("按添加顺序用「图片1」「图片2」引用。含真人人脸请使用方舟已授权素材 ID。").font(.callout)
            HStack {
                Button("添加参考图", action: chooseReference)
                TextField("方舟图片素材 ID", text: $assetID)
                Button("添加 ID") {
                    let id = assetID.trimmingCharacters(in: .whitespacesAndNewlines)
                    references.append(id.hasPrefix("asset://") ? id : "asset://" + id)
                    assetID = ""
                }.disabled(assetID.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
            }.disabled(references.count >= 9)
            if !references.isEmpty {
                ScrollView {
                    VStack {
                        ForEach(references.indices, id: \.self) { i in
                            HStack {
                                Text("图片\(i+1)")
                                Text(references[i].hasPrefix("asset://") ? references[i] : URL(fileURLWithPath: references[i]).lastPathComponent)
                                    .lineLimit(1).help(references[i])
                                Spacer()
                                Button("移除") { references.remove(at: i) }
                            }
                        }
                    }
                }.frame(height: min(108, CGFloat(references.count) * 32))
            }
            SecureField("火山方舟 API Key（仅本次使用）", text: $key)
            Text("仅提交上方文字和所选素材，按方舟账户计费。停止等待不会撤销云端任务。").font(.callout)
        }
    }

    var creationSheet: some View {
        VStack(alignment: .leading, spacing: 18) {
            Text("一句话拍短剧").font(.title.bold())
            Picker("生成方式", selection: $cloud) {
                Text(hasCast ? "本地三人短剧" : "本地双人短剧").tag(false)
                Text("Seedance 云端整片").tag(true)
            }.pickerStyle(.segmented)
            TextField("写下你的梗，例如小时候的压岁钱去哪了", text: $idea, axis: .vertical)
                .lineLimit(3...6).textFieldStyle(.roundedBorder)
            if cloud {
                cloudOptions
            } else {
                Text(hasCast ? "小卖部 · 罗道人、剑侠客、女子   /   5 镜 · 15 秒" : "雪院 · 先生与小夏   /   5 镜 · 15 秒").font(.headline)
                Text("本地编写四句对白，用固定角色照合成口型和字幕。当前草稿会备份到 previous-draft.json。Wav2Lip 权重仅供非商业研究使用。")
            }
            HStack {
                Button("取消") { creator = false; key = "" }.keyboardShortcut(.cancelAction)
                Spacer()
                if !cloud { Button("试拍《压岁钱》") { create("sample") } }
                Button(cloud ? "确认生成内容…" : "编剧并生成") {
                    if cloud { confirmPaid = true } else { create("write") }
                }
                    .buttonStyle(.borderedProminent)
                    .disabled(idea.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || (cloud && (key.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || !assetID.isEmpty)))
            }
        } .frame(width: 520).padding(24)
        .alert("提交付费任务？", isPresented: $confirmPaid) {
            Button("取消", role: .cancel) {}
            Button("付费生成并保存") { create("cloud") }
        } message: {
            Text("火山方舟将接收提示词和 \(references.count) 张参考图或素材 ID，生成 \(cloudSeconds) 秒有声视频。请确认素材使用权及账户费用。")
        }
    }

    func saveMovie() {
        let panel = NSSavePanel()
        panel.allowedContentTypes = [.mpeg4Movie]
        panel.nameFieldStringValue = project.title + ".mp4"
        if panel.runModal() == .OK, let url = panel.url { render(all: true, save: url) }
    }

    func choose() {
        let panel = NSOpenPanel()
        panel.allowedContentTypes = [.png, .jpeg, .mpeg4Movie, .quickTimeMovie, .webP]
        if panel.runModal() == .OK, let url = panel.url {
            project.shots[index].source = url.path
            if ["mp4", "mov"].contains(url.pathExtension.lowercased()) { project.shots[index].lip = false }
        }
    }

    var body: some View {
        VStack(spacing: 0) {
            HStack(spacing: 16) {
                Label("梗场", systemImage: "movieclapper.fill").font(.title2.bold()).foregroundStyle(accent)
                Divider().frame(height: 22)
                TextField("短剧名称", text: $project.title).textFieldStyle(.plain).font(.headline)
                Button("一句话拍短剧") {
                    cloud = false
                    idea = project.shots.count == 1 ? shot.prompt : ""
                    creator = true
                }.foregroundStyle(accent)
                Button("新建短剧") { confirmNew = true }
                Button("整片预览") { render(all: true) }
                Button("导出 MP4", action: saveMovie).buttonStyle(.borderedProminent).tint(accent).foregroundColor(.black)
            }.padding(20)
            Divider()
            HStack(spacing: 0) {
                ScrollView { inspector.padding(20) }.frame(width: 344)
                Divider()
                VStack(spacing: 16) {
                    HStack {
                        Text(player == nil ? "镜头 \(index+1)" : "播放预览").font(.headline)
                        Spacer()
                        Text("16:9   ·   720p").foregroundStyle(.secondary)
                    }
                    Spacer(minLength: 0)
                    ZStack {
                        if let player { MovieView(player: player) }
                        else {
                            Poster(shot: shot).overlay(alignment: .bottom) {
                                Text(shot.line).font(.title3.bold()).shadow(color: .black, radius: 3).padding(22)
                            }
                        }
                        if !busy.isEmpty {
                            ProgressView(busy).padding(20).background(.regularMaterial, in: RoundedRectangle(cornerRadius: 12))
                        }
                    }.aspectRatio(16/9, contentMode: .fit).clipShape(RoundedRectangle(cornerRadius: 10))
                    Spacer(minLength: 0)
                    HStack {
                        Button("导入图片或视频", action: choose)
                        Spacer()
                        if player != nil { Button("返回分镜", action: clearPreview) }
                        Button("▶  试听本镜") { render() }
                    }
                }.padding(24).background(Color.black.opacity(0.28))
            }
            Divider()
            timeline
        }.frame(minWidth: 960, minHeight: 720).disabled(!busy.isEmpty)
        .overlay(alignment: .top) {
            if !busy.isEmpty {
                Button("取消任务") {
                    if let running, running.isRunning { running.terminate(); self.running = nil }
                }.padding(18)
            }
        }
        .sheet(isPresented: $creator, onDismiss: { key = ""; references = []; assetID = "" }) { creationSheet }
        .onDisappear { clearPreview(); if running?.isRunning == true { running?.terminate() } }
        .onChange(of: project) { value in
            clearPreview()
            do { try JSONEncoder().encode(value).write(to: Self.draft, options: .atomic) }
            catch { self.error = error.localizedDescription }
        }
        .alert("操作未完成", isPresented: Binding(get: { !error.isEmpty }, set: { _ in error = "" })) {
            Button("好") { error = "" }
        } message: { Text(error) }
        .alert("生成当前镜头？", isPresented: $confirmAI) {
            Button("取消", role: .cancel) {}
            Button("生成") { render(ai: true) }
        } message: { Text(useWan22 ? "Wan 2.2 使用当前图片和动作描述，在本机生成 640 × 352、24 fps 的无声镜头。成功后会替换镜头素材，原图文件保留。首次使用请先安装本地模型。" : "Wan 2.1 根据画面描述生成无声视频，成功后替换当前素材。首次运行下载约 29 GB，分片压缩后约占 15 GB，建议预留 25 GB。") }
        .alert("替换当前草稿？", isPresented: $confirmNew) {
            Button("取消", role: .cancel) {}
            Button("新建", role: .destructive) {
                index = 0
                project = Project(title: "未命名短剧", shots: (0..<3).map(castShot))
            }
        }
    }

    var inspector: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack {
                Text("分镜设置").font(.title3.bold())
                Spacer()
                Button("同步同角色造型") {
                    let current = shot
                    for i in project.shots.indices where project.shots[i].role == current.role {
                        project.shots[i].voice = current.voice
                        project.shots[i].source = current.source
                        project.shots[i].lip = current.lip
                    }
                }.disabled(shot.role.isEmpty || shot.source.isEmpty)
            }
            TextField("出镜角色", text: $project.shots[index].role)
            Picker("声音", selection: $project.shots[index].voice) {
                ForEach(voices, id: \.self) { Text($0.components(separatedBy: " ")[0]).tag($0) }
            }
            Toggle("照片口型同步 · 非商用", isOn: Binding(get: { shot.lip == true }, set: {
                project.shots[index].lip = $0
            })).disabled(!["jpg","jpeg","png","webp"].contains(shot.url.pathExtension.lowercased()))
            Text("台词与字幕").foregroundStyle(.secondary)
            TextField("输入角色台词", text: $project.shots[index].line, axis: .vertical).lineLimit(2...4)
            Stepper("时长     \(shot.seconds) 秒", value: $project.shots[index].seconds, in: 2...12)
            Divider()
            Text("画面描述").foregroundStyle(.secondary)
            TextEditor(text: $project.shots[index].prompt).font(.body).padding(6)
                .background(.quaternary, in: RoundedRectangle(cornerRadius: 6)).frame(minHeight: 58)
            Picker("视频模型", selection: $useWan22) {
                Text("2.2 图生视频").tag(true)
                Text("2.1 文生视频").tag(false)
            }.pickerStyle(.segmented)
            let validImage = ["png", "jpg", "jpeg", "webp"].contains(shot.url.pathExtension.lowercased())
            let hint = useWan22 && !validImage ? "请先导入首帧图片" :
                useWan22 && shot.seconds > 5 ? "请设置为 2 至 5 秒" : ""
            Button { confirmAI = true } label: {
                Label(hint.isEmpty ? "本地生成本镜" : hint, systemImage: "sparkles").frame(maxWidth: .infinity)
            }.controlSize(.large).disabled(!hint.isEmpty || shot.prompt.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
        }.textFieldStyle(.roundedBorder)
    }

    var timeline: some View {
        VStack(spacing: 12) {
            HStack {
                Text("分镜").font(.headline)
                Text("\(project.shots.count) 镜  ·  \(total) 秒").foregroundStyle(.secondary)
                Spacer()
                Button("前移") { project.shots.swapAt(index,index-1); index -= 1 }.disabled(index == 0)
                Button("后移") { project.shots.swapAt(index,index+1); index += 1 }.disabled(index+1 == project.shots.count)
                Button("删除") {
                    let old = index
                    index = max(0, index-1)
                    project.shots.remove(at: old)
                }.disabled(project.shots.count == 1)
                Button("＋ 添加镜头") {
                    project.shots.append(castShot(project.shots.count))
                    index = project.shots.count-1
                }
            }
            ScrollViewReader { scroll in
                ScrollView(.horizontal) {
                    HStack(spacing: 14) {
                        ForEach(Array(project.shots.enumerated()), id: \.element.id) { i, item in
                            Button {
                                clearPreview()
                                index = i
                            } label: {
                                VStack(alignment: .leading, spacing: 7) {
                                    Poster(shot: item).frame(width: 156, height: 82)
                                        .clipShape(RoundedRectangle(cornerRadius: 7))
                                        .overlay(RoundedRectangle(cornerRadius: 7).stroke(index == i ? accent : .clear, lineWidth: 2))
                                    HStack {
                                        Text("\(i+1)  " + (item.role.isEmpty ? "未命名" : item.role)).lineLimit(1)
                                        Spacer()
                                        Text("\(item.seconds)s").foregroundStyle(.secondary)
                                    }.frame(width: 156)
                                }.padding(2)
                            }.buttonStyle(.plain).id(i)
                        }
                    }
                }.onChange(of: index) { i in scroll.scrollTo(i) }
            }
        }.padding(20).frame(height: 194)
    }
}

struct MovieView: NSViewRepresentable {
    let player: AVPlayer

    func makeNSView(context: Context) -> AVPlayerView {
        let view = AVPlayerView()
        view.controlsStyle = .inline
        view.player = player
        return view
    }

    func updateNSView(_ view: AVPlayerView, context: Context) {
        if view.player !== player { view.player = player }
    }
}
