import XCTest
@testable import AgentWikiScan

final class SubmissionPackagerTests: XCTestCase {
    func testPartSlug() {
        XCTAssertEqual(SubmissionPackager.partSlug(manufacturer: "SKF", mpn: "608-2Z"), "skf-608-2z")
        XCTAssertEqual(SubmissionPackager.partSlug(manufacturer: "tesla", mpn: "1734412-02-X"), "tesla-1734412-02-x")
        XCTAssertEqual(SubmissionPackager.partSlug(manufacturer: "80/20", mpn: "1010"), "80-20-1010")
        XCTAssertEqual(SubmissionPackager.partSlug(manufacturer: "A. O. Smith", mpn: "HPTU-50N"), "a.-o.-smith-hptu-50n")
    }

    func testPackageWritesContractLayoutAndMeta() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString, isDirectory: true)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: root) }

        let model = try fixtureURL("sample.usdz")
        let photo = try fixtureURL("sample-nameplate.png")
        let created = Date(timeIntervalSince1970: 1_767_000_000)
        let packaged = try SubmissionPackager.package(
            modelUSDZ: model,
            photos: [photo],
            partNumber: "608-2Z",
            manufacturer: "SKF",
            contributorGitHub: "octocat",
            device: "iPhone test",
            captureMethod: "object_capture_lidar",
            dims: MeasuredDims(w: 22, h: 7, d: 22),
            createdAt: created,
            destinationRoot: root,
            submissionID: "octocat-scan-test"
        )

        XCTAssertEqual(packaged.partSlug, "skf-608-2z")
        XCTAssertTrue(FileManager.default.fileExists(atPath: packaged.modelURL.path))
        XCTAssertTrue(packaged.modelURL.path.contains("submissions/skf-608-2z/octocat-scan-test/model.usdz"))
        XCTAssertEqual(packaged.photoURLs.count, 1)
        XCTAssertTrue(packaged.photoURLs[0].path.contains("/photos/"))
        XCTAssertEqual(packaged.meta.license, "CC-BY-4.0")
        XCTAssertEqual(packaged.meta.sha256, try SubmissionPackager.sha256Hex(ofFile: packaged.modelURL))
        XCTAssertEqual(packaged.meta.measured_dims_mm.w, 22)

        let decoded = try JSONDecoder().decode(SubmissionMeta.self, from: Data(contentsOf: packaged.metaURL))
        XCTAssertEqual(decoded.part_number, "608-2Z")
        XCTAssertEqual(decoded.contributor_github, "octocat")

        let zip = root.appendingPathComponent("submission.zip")
        _ = try SubmissionPackager.zip(packaged, to: zip)
        let zipData = try Data(contentsOf: zip)
        XCTAssertGreaterThan(zipData.count, 100)
        XCTAssertEqual(Array(zipData.prefix(2)), [0x50, 0x4b])
    }

    func testPackageRequiresNameplatePhoto() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString, isDirectory: true)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: root) }
        XCTAssertThrowsError(
            try SubmissionPackager.package(
                modelUSDZ: try fixtureURL("sample.usdz"),
                photos: [],
                partNumber: "608-2Z",
                manufacturer: "SKF",
                contributorGitHub: "octocat",
                device: "iPhone",
                captureMethod: "object_capture_lidar",
                dims: MeasuredDims(w: 22, h: 7, d: 22),
                destinationRoot: root
            )
        )
    }

    private func fixtureURL(_ name: String) throws -> URL {
        let bundle = Bundle(for: SubmissionPackagerTests.self)
        let ns = name as NSString
        let url = bundle.url(forResource: ns.deletingPathExtension, withExtension: ns.pathExtension, subdirectory: "Fixtures")
            ?? bundle.url(forResource: ns.deletingPathExtension, withExtension: ns.pathExtension)
        return try XCTUnwrap(url)
    }
}
