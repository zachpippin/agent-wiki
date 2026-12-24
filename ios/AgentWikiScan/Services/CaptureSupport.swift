import Foundation
import RealityKit
import UIKit
import _RealityKit_SwiftUI

enum CaptureSupport {
    @MainActor
    static var isObjectCaptureSupported: Bool {
        ObjectCaptureSession.isSupported && PhotogrammetrySession.isSupported
    }

    static var deviceName: String {
        var system = utsname()
        uname(&system)
        let machine = withUnsafePointer(to: &system.machine) {
            $0.withMemoryRebound(to: CChar.self, capacity: 1) { String(cString: $0) }
        }
        return "\(UIDevice.current.model) \(machine) iOS \(UIDevice.current.systemVersion)"
    }

    static func workDirectory() throws -> URL {
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent("AgentWikiScan/\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        return dir
    }
}

@MainActor
final class CaptureController: ObservableObject {
    @Published var session: ObjectCaptureSession?
    @Published var stateLabel = "Idle"
    @Published var shotCount = 0
    @Published var feedbackText = ""
    @Published var reconstructionProgress: Double = 0
    @Published var isReconstructing = false
    @Published var errorMessage: String?

    private var imagesDirectory: URL?
    private var observeTask: Task<Void, Never>?

    func start() {
        guard CaptureSupport.isObjectCaptureSupported else {
            errorMessage = "This device cannot run Object Capture."
            return
        }
        do {
            let root = try CaptureSupport.workDirectory()
            let images = root.appendingPathComponent("Images", isDirectory: true)
            try FileManager.default.createDirectory(at: images, withIntermediateDirectories: true)
            imagesDirectory = images
            let session = ObjectCaptureSession()
            var config = ObjectCaptureSession.Configuration()
            config.checkpointDirectory = root.appendingPathComponent("Checkpoints", isDirectory: true)
            session.start(imagesDirectory: images, configuration: config)
            self.session = session
            observe(session)
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    func beginDetecting() {
        _ = session?.startDetecting()
    }

    func beginCapturing() {
        session?.startCapturing()
    }

    func captureShot() {
        session?.requestImageCapture()
    }

    func finishCapture() {
        session?.finish()
    }

    func cancel() {
        session?.cancel()
        observeTask?.cancel()
        session = nil
    }

    func reconstructUSDZ() async throws -> URL {
        guard let imagesDirectory else { throw CaptureError.noImages }
        isReconstructing = true
        reconstructionProgress = 0
        defer { isReconstructing = false }
        let output = imagesDirectory.deletingLastPathComponent().appendingPathComponent("model.usdz")
        var configuration = PhotogrammetrySession.Configuration()
        configuration.sampleOrdering = .sequential
        configuration.featureSensitivity = .high
        let photogrammetry = try PhotogrammetrySession(input: imagesDirectory, configuration: configuration)
        try photogrammetry.process(requests: [.modelFile(url: output, detail: .reduced)])
        for try await outputEvent in photogrammetry.outputs {
            switch outputEvent {
            case .requestProgress(_, let fraction):
                reconstructionProgress = fraction
            case .requestComplete(_, let result):
                if case .modelFile(let url) = result {
                    reconstructionProgress = 1
                    return url
                }
            case .requestError(_, let error):
                throw error
            case .processingComplete:
                if FileManager.default.fileExists(atPath: output.path) {
                    return output
                }
            default:
                break
            }
        }
        if FileManager.default.fileExists(atPath: output.path) {
            return output
        }
        throw CaptureError.reconstructionFailed
    }

    private func observe(_ session: ObjectCaptureSession) {
        observeTask?.cancel()
        observeTask = Task { [weak self] in
            for await state in session.stateUpdates {
                await MainActor.run {
                    self?.stateLabel = Self.label(for: state)
                    self?.shotCount = session.numberOfShotsTaken
                    self?.feedbackText = session.feedback.map(Self.label(for:)).sorted().joined(separator: " · ")
                }
            }
        }
        Task { [weak self] in
            for await count in session.numberOfShotsTakenUpdates {
                await MainActor.run { self?.shotCount = count }
            }
        }
    }

    private static func label(for state: ObjectCaptureSession.CaptureState) -> String {
        switch state {
        case .initializing: return "Initializing"
        case .ready: return "Ready"
        case .detecting: return "Detecting object"
        case .capturing: return "Capturing"
        case .finishing: return "Finishing"
        case .completed: return "Capture complete"
        case .failed: return "Capture failed"
        @unknown default: return "Working"
        }
    }

    private static func label(for feedback: ObjectCaptureSession.Feedback) -> String {
        switch feedback {
        case .objectTooClose: return "Move farther"
        case .objectTooFar: return "Move closer"
        case .movingTooFast: return "Slow down"
        case .environmentLowLight: return "Need more light"
        case .environmentTooDark: return "Too dark"
        case .outOfFieldOfView: return "Keep the object in view"
        case .objectNotFlippable: return "Cannot flip"
        case .overCapturing: return "Enough coverage"
        case .objectNotDetected: return "Object not detected"
        @unknown default: return "Adjust capture"
        }
    }

    enum CaptureError: Error {
        case noImages
        case reconstructionFailed
    }
}
