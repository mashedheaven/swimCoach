import PhotosUI
import SwiftUI
import UniformTypeIdentifiers

/// A picked or recorded video copied into our temp folder.
struct PickedMovie: Transferable {
    let url: URL
    static var transferRepresentation: some TransferRepresentation {
        FileRepresentation(contentType: .movie) { SentTransferredFile($0.url) } importing: { received in
            let dst = FileManager.default.temporaryDirectory.appendingPathComponent("pick-\(UUID().uuidString).\(received.file.pathExtension.isEmpty ? "mov" : received.file.pathExtension)")
            try FileManager.default.copyItem(at: received.file, to: dst)
            return PickedMovie(url: dst)
        }
    }
}

struct AnalyzeView: View {
    @EnvironmentObject var session: Session
    @State private var pickerItem: PhotosPickerItem?
    @State private var movie: URL?
    @State private var recordedAt: Date?   // known for in-app recordings; matches the video to a watch swim
    @State private var showCamera = false
    @State private var strokeHint = ""
    @State private var consent = false
    @State private var stage: String?
    @State private var progress: Double = 0
    @State private var error: String?
    @State private var tips: [String] = []
    @State private var result: Analysis?
    @State private var showResult = false

    var body: some View {
        Form {
            Group {
                Section {
                    PhotosPicker(selection: $pickerItem, matching: .videos) {
                        Label("Choose a video", systemImage: "photo.on.rectangle")
                    }
                    if UIImagePickerController.isSourceTypeAvailable(.camera) {
                        Button { showCamera = true } label: { Label("Record a swim", systemImage: "video") }
                    }
                    if let movie {
                        Label(movie.lastPathComponent, systemImage: "film").font(.callout).foregroundStyle(.secondary)
                    }
                } header: { Text("Video") } footer: {
                    Text("Side-on, whole body in frame, steady camera, 10–60 s of continuous swimming. Only the first 60 s are analysed.")
                }

                Section("Stroke (optional)") {
                    Picker("Stroke", selection: $strokeHint) {
                        Text("Detect automatically").tag("")
                        Text("Freestyle").tag("freestyle")
                        Text("Breaststroke").tag("breaststroke")
                        Text("Butterfly").tag("butterfly")
                    }
                }

                Section {
                    Toggle("I have consent from everyone in this video", isOn: $consent)
                }

                if let error {
                    Section {
                        ErrorBanner(message: error)
                        ForEach(tips, id: \.self) { Text("• \($0)").font(.caption) }
                    }
                }

                Section {
                    if let stage {
                        VStack(alignment: .leading) {
                            Text(stage).font(.callout)
                            ProgressView(value: progress)
                        }
                    } else {
                        Button { Task { await analyze() } } label: {
                            HStack { Spacer(); Text("Analyse").bold(); Spacer() }
                        }
                        .disabled(movie == nil || !consent)
                    }
                }
            }
            .listRowBackground(GlassRow())
        }
        .poolDeck()
        .navigationTitle("Analyse a swim")
        .onChange(of: pickerItem) { _, item in
            guard let item else { return }
            Task {
                error = nil
                recordedAt = nil   // the server reads it from the file's own metadata
                do { movie = try await item.loadTransferable(type: PickedMovie.self)?.url }
                catch { self.error = "Couldn't load that video: \(error.localizedDescription)" }
            }
        }
        .fullScreenCover(isPresented: $showCamera) {
            CameraRecorder { url, started in movie = url; recordedAt = started }.ignoresSafeArea()
        }
        .navigationDestination(isPresented: $showResult) {
            if let result, let id = result.videoId { AnalysisDetailView(videoId: id, preloaded: result) }
        }
    }

    private func analyze() async {
        guard let movie else { return }
        error = nil; tips = []
        stage = "Uploading…"; progress = 0.05
        do {
            let job = try await APIClient.shared.uploadVideo(fileURL: movie, strokeHint: strokeHint.isEmpty ? nil : strokeHint,
                                                             recordedAt: recordedAt)
            let stages = ["Loading AI models", "Extracting frames", "Detecting pose", "Running stroke classifiers",
                          "Measuring biomechanics", "Rendering feedback"]
            while true {
                try await Task.sleep(for: .seconds(1.5))
                let s = try await APIClient.shared.job(job.jobId)
                if s.status == "done", let r = s.result {
                    result = r; stage = nil; showResult = true
                    return
                }
                if s.status == "error" {
                    stage = nil; error = s.error ?? "Analysis failed"; tips = s.tips ?? []
                    return
                }
                let name = s.stage ?? "Working"
                let i = Double(stages.firstIndex(of: name) ?? 0)
                stage = name + "…"
                progress = min(0.95, 0.1 + (i + (s.stageProgress ?? 0)) / Double(stages.count) * 0.85)
            }
        } catch {
            stage = nil
            self.error = session.handle(error)
        }
    }
}

/// UIImagePickerController in video mode.
struct CameraRecorder: UIViewControllerRepresentable {
    var onDone: (URL, Date?) -> Void   // the file, and when recording started
    @Environment(\.dismiss) private var dismiss

    func makeUIViewController(context: Context) -> UIImagePickerController {
        let p = UIImagePickerController()
        p.sourceType = .camera
        p.mediaTypes = [UTType.movie.identifier]
        p.videoQuality = .typeHigh
        p.videoMaximumDuration = 90
        p.delegate = context.coordinator
        return p
    }

    func updateUIViewController(_ vc: UIImagePickerController, context: Context) {}
    func makeCoordinator() -> Coordinator { Coordinator(self) }

    final class Coordinator: NSObject, UIImagePickerControllerDelegate, UINavigationControllerDelegate {
        let parent: CameraRecorder
        init(_ p: CameraRecorder) { parent = p }

        func imagePickerController(_ picker: UIImagePickerController, didFinishPickingMediaWithInfo info: [UIImagePickerController.InfoKey: Any]) {
            if let url = info[.mediaURL] as? URL {
                // the camera creates the file when recording starts (this callback only fires after "Use Video")
                let started = (try? FileManager.default.attributesOfItem(atPath: url.path))?[.creationDate] as? Date
                let dst = FileManager.default.temporaryDirectory.appendingPathComponent("rec-\(UUID().uuidString).mov")
                try? FileManager.default.copyItem(at: url, to: dst)
                parent.onDone(dst, started)
            }
            parent.dismiss()
        }
        func imagePickerControllerDidCancel(_ picker: UIImagePickerController) { parent.dismiss() }
    }
}
