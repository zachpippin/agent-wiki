import Foundation
import SwiftUI
import UIKit

enum ScanStep: String, Hashable {
    case identify
    case scan
    case preview
    case submit
}

@Observable
final class AppModel {
    var selectedTab: Tab = .shelf
    var shelf: ShelfSnapshot?
    var shelfError: String?
    var isLoadingShelf = false

    var step: ScanStep = .identify
    var nameplateImage: UIImage?
    var ocrLines: [String] = []
    var ocrCandidates: [String] = []
    var matches: [PartMatch] = []
    var selectedPart: CatalogPart?
    var partDetail: PartDetail?
    var manufacturerEntry = ""
    var partNumberEntry = ""
    var isNewPart = false
    var identifyError: String?

    var modelURL: URL?
    var measuredDims: MeasuredDims?
    var triangleCount: Int?
    var modelBytes: Int?
    var captureMethod = "object_capture"
    var scoreEstimate: ScoreEstimate?

    var packaged: PackagedSubmission?
    var zipURL: URL?
    var submitMessage: String?
    var submitError: String?
    var isSubmitting = false

    var githubLogin: String?
    var githubUsernameEntry = ""
    var githubToken: String?
    var deviceCode: DeviceCodeResponse?
    var localRecords: [LocalSubmissionRecord] = LocalSubmissionStore.load()
    var profilePoints: Int?
    var profileError: String?

    let site = SiteClient()

    enum Tab: String, CaseIterable {
        case shelf = "Shelf"
        case scan = "Scan"
        case you = "You"
    }

    init() {
        githubToken = KeychainStore.loadToken()
        if AppConfig.isUITesting {
            applyUITestSeedIfNeeded()
        }
        if let token = githubToken {
            Task { await refreshLogin(token: token) }
        }
    }

    func loadShelf() async {
        isLoadingShelf = true
        shelfError = nil
        defer { isLoadingShelf = false }
        do {
            shelf = try await site.loadShelf()
        } catch {
            shelfError = "Could not read the live shelf. \(error.localizedDescription)"
        }
    }

    func resetScan() {
        step = .identify
        nameplateImage = nil
        ocrLines = []
        ocrCandidates = []
        matches = []
        selectedPart = nil
        partDetail = nil
        manufacturerEntry = ""
        partNumberEntry = ""
        isNewPart = false
        identifyError = nil
        modelURL = nil
        measuredDims = nil
        triangleCount = nil
        modelBytes = nil
        captureMethod = "object_capture"
        scoreEstimate = nil
        packaged = nil
        zipURL = nil
        submitMessage = nil
        submitError = nil
    }

    func runOCR() async {
        identifyError = nil
        guard let image = nameplateImage else {
            identifyError = "Photograph the nameplate first."
            return
        }
        do {
            ocrLines = try await TextRecognizer.recognizeLines(in: image)
            guard let catalog = shelf?.catalog else {
                identifyError = "Shelf is still loading. Try again in a moment."
                return
            }
            let result = PartNumberMatcher.bestMatch(ocrLines: ocrLines, catalog: catalog)
            ocrCandidates = result.candidates
            matches = result.matches
            if let best = result.matches.first {
                select(part: best.part)
            } else if let candidate = result.candidates.first {
                partNumberEntry = candidate
                isNewPart = true
            }
        } catch {
            identifyError = error.localizedDescription
        }
    }

    func select(part: CatalogPart) {
        selectedPart = part
        isNewPart = false
        manufacturerEntry = part.manufacturerName
        partNumberEntry = part.mpn
        Task { await loadDetail(for: part) }
    }

    func confirmManualPart() {
        let mpn = partNumberEntry.trimmingCharacters(in: .whitespacesAndNewlines)
        let manufacturer = manufacturerEntry.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !mpn.isEmpty, !manufacturer.isEmpty else {
            identifyError = "Enter both the manufacturer and the manufacturer part number."
            return
        }
        if let catalog = shelf?.catalog {
            let hits = PartNumberMatcher.match(query: mpn, in: catalog)
            if let hit = hits.first, hit.score >= 86 {
                select(part: hit.part)
                return
            }
        }
        selectedPart = nil
        partDetail = nil
        isNewPart = true
        identifyError = nil
    }

    func loadDetail(for part: CatalogPart) async {
        let path = part.path.isEmpty ? "/parts/\(part.id)" : part.path
        partDetail = try? await site.loadPartDetail(path: path)
        if let detail = partDetail {
            selectedPart = detail.part
        }
    }

    func acceptModel(url: URL, method: String) {
        modelURL = url
        captureMethod = method
        measuredDims = MeshMeasure.dimensionsMM(of: url)
        triangleCount = MeshMeasure.triangleCount(of: url)
        modelBytes = (try? FileManager.default.attributesOfItem(atPath: url.path)[.size] as? NSNumber)?.intValue
        refreshEstimate()
        step = .preview
    }

    func refreshEstimate() {
        guard let catalog = shelf?.catalog else { return }
        let quality = ScanQuality(
            dims: measuredDims,
            triangleCount: triangleCount,
            fileBytes: modelBytes,
            hasNameplatePhoto: nameplateImage != nil,
            captureMethod: captureMethod
        )
        scoreEstimate = ScoreEstimator.estimate(
            part: isNewPart ? nil : selectedPart,
            detail: partDetail,
            quality: quality,
            catalog: catalog
        )
    }

    func packageCurrent() throws -> PackagedSubmission {
        guard let modelURL else { throw PackError.missingModel }
        guard let image = nameplateImage, let photoData = image.jpegData(compressionQuality: 0.86) else {
            throw PackError.missingPhoto
        }
        guard let dims = measuredDims else { throw PackError.missingDims }
        let github = resolvedGitHubUsername()
        guard !github.isEmpty else { throw PackError.missingGitHub }
        let work = try CaptureSupport.workDirectory()
        let photoURL = work.appendingPathComponent("nameplate.jpg")
        try photoData.write(to: photoURL)
        let packaged = try SubmissionPackager.package(
            modelUSDZ: modelURL,
            photos: [photoURL],
            partNumber: partNumberEntry,
            manufacturer: manufacturerEntry,
            contributorGitHub: resolvedGitHubUsername(),
            device: CaptureSupport.deviceName,
            captureMethod: captureMethod,
            dims: dims,
            destinationRoot: work
        )
        self.packaged = packaged
        return packaged
    }

    func exportZip() throws -> URL {
        let packaged: PackagedSubmission
        if let existing = self.packaged {
            packaged = existing
        } else {
            packaged = try packageCurrent()
        }
        let zip = packaged.rootDirectory.appendingPathComponent("\(packaged.partSlug)-\(packaged.submissionID).zip")
        _ = try SubmissionPackager.zip(packaged, to: zip)
        zipURL = zip
        remember(status: "exported", pr: nil, zip: zip)
        return zip
    }

    func submitPullRequest() async {
        submitError = nil
        submitMessage = nil
        guard AppConfig.isGitHubConfigured else {
            submitError = "GitHub client id is not configured. Export a zip instead."
            return
        }
        guard let token = githubToken else {
            submitError = "Sign in with GitHub first."
            return
        }
        isSubmitting = true
        defer { isSubmitting = false }
        do {
            let packaged: PackagedSubmission
            if let existing = self.packaged {
                packaged = existing
            } else {
                packaged = try packageCurrent()
            }
            let login: String
            if let existing = githubLogin {
                login = existing
            } else {
                login = try await GitHubAuth.currentLogin(token: token)
            }
            githubLogin = login
            let pr = try await GitHubSubmitter.openSubmissionPR(token: token, login: login, packaged: packaged)
            submitMessage = "Opened pull request #\(pr.number)."
            remember(status: "pr-open", pr: pr, zip: nil)
        } catch {
            submitError = error.localizedDescription
        }
    }

    func startGitHubLogin() async {
        submitError = nil
        guard AppConfig.isGitHubConfigured else {
            submitError = "Set GITHUB_CLIENT_ID in Config.plist to enable device-flow sign-in."
            return
        }
        do {
            let code = try await GitHubAuth.requestDeviceCode(clientID: AppConfig.githubClientID, scope: AppConfig.githubScope)
            deviceCode = code
            let token = try await GitHubAuth.pollToken(clientID: AppConfig.githubClientID, deviceCode: code.deviceCode, interval: code.interval)
            KeychainStore.saveToken(token)
            githubToken = token
            githubLogin = try await GitHubAuth.currentLogin(token: token)
            deviceCode = nil
        } catch {
            submitError = "GitHub sign-in failed."
        }
    }

    func signOut() {
        KeychainStore.deleteToken()
        githubToken = nil
        githubLogin = nil
        profilePoints = nil
    }

    func refreshProfile() async {
        localRecords = LocalSubmissionStore.load()
        profileError = nil
        if let token = githubToken {
            await refreshLogin(token: token)
            var updated = localRecords
            for index in updated.indices {
                if let number = updated[index].prNumber {
                    if let status = try? await GitHubSubmitter.pullStatus(token: token, number: number) {
                        updated[index].status = status
                    }
                }
            }
            localRecords = updated
            LocalSubmissionStore.save(updated)
        }
        if let login = githubLogin {
            profilePoints = await site.contributorPoints(github: login, leaderboard: shelf?.leaderboard ?? [])
        }
    }

    func loadSampleNameplate() {
        if let image = UIImage(named: "sample-nameplate") ?? UIImage(contentsOfFile: Bundle.main.path(forResource: "sample-nameplate", ofType: "png") ?? "") {
            nameplateImage = image
        }
    }

    func loadSampleScan() {
        guard let url = Bundle.main.url(forResource: "sample", withExtension: "usdz") else { return }
        manufacturerEntry = manufacturerEntry.isEmpty ? "SKF" : manufacturerEntry
        partNumberEntry = partNumberEntry.isEmpty ? "608-2Z" : partNumberEntry
        if selectedPart == nil, let catalog = shelf?.catalog {
            if let hit = PartNumberMatcher.match(query: partNumberEntry, in: catalog).first {
                select(part: hit.part)
            }
        }
        if nameplateImage == nil { loadSampleNameplate() }
        acceptModel(url: url, method: "object_capture")
    }

    func resolvedGitHubUsername() -> String {
        let typed = githubUsernameEntry.trimmingCharacters(in: .whitespacesAndNewlines)
        if let githubLogin, !githubLogin.isEmpty { return githubLogin }
        return typed
    }

    private func remember(status: String, pr: OpenedPullRequest?, zip: URL?) {
        let record = LocalSubmissionRecord(
            id: packaged?.submissionID ?? UUID().uuidString,
            partNumber: partNumberEntry,
            manufacturer: manufacturerEntry,
            partSlug: packaged?.partSlug ?? "",
            createdAt: packaged?.meta.created_at ?? ISO8601DateFormatter().string(from: Date()),
            estimatedPoints: scoreEstimate?.estimatedPoints ?? 0,
            prURL: pr?.url,
            prNumber: pr?.number,
            status: status,
            zipPath: zip?.path
        )
        LocalSubmissionStore.append(record)
        localRecords = LocalSubmissionStore.load()
    }

    private func refreshLogin(token: String) async {
        githubLogin = try? await GitHubAuth.currentLogin(token: token)
    }

    private func applyUITestSeedIfNeeded() {
        selectedTab = {
            switch AppConfig.uiTestScreen {
            case "profile": return .you
            case "identify", "scan", "preview", "submit": return .scan
            default: return .shelf
            }
        }()
    }

    enum PackError: Error {
        case missingModel, missingPhoto, missingDims, missingGitHub
    }
}
