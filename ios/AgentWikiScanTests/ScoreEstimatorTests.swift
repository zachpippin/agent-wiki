import XCTest
@testable import AgentWikiScan

final class ScoreEstimatorTests: XCTestCase {
    func testNewPartAwardsNewPartPoints() throws {
        let catalog = try CatalogParser.parseIndex(fixture("index.json"))
        let estimate = ScoreEstimator.estimate(
            part: nil,
            detail: nil,
            quality: ScanQuality(
                dims: MeasuredDims(w: 70, h: 50, d: 15),
                triangleCount: 12_000,
                fileBytes: 800_000,
                hasNameplatePhoto: true,
                captureMethod: "object_capture_lidar"
            ),
            catalog: catalog
        )
        XCTAssertTrue(estimate.isNewPart)
        XCTAssertGreaterThanOrEqual(estimate.estimatedPoints, 100)
        XCTAssertLessThanOrEqual(estimate.estimatedPoints, 150)
        XCTAssertTrue(estimate.wouldBeatBest)
        XCTAssertTrue(estimate.disclaimer.contains("Estimate only"))
    }

    func testHigherDetailCanBeatCurrentBest() throws {
        let catalog = try CatalogParser.parseIndex(fixture("index.json"))
        let detail = try CatalogParser.parsePartDetail(fixture("part-skf.json"))
        let estimate = ScoreEstimator.estimate(
            part: detail.part,
            detail: detail,
            quality: ScanQuality(
                dims: MeasuredDims(w: 22.1, h: 7.0, d: 22.0),
                triangleCount: 20_000,
                fileBytes: 1_200_000,
                hasNameplatePhoto: true,
                captureMethod: "object_capture_lidar"
            ),
            catalog: catalog
        )
        XCTAssertFalse(estimate.isNewPart)
        XCTAssertTrue(estimate.wouldBeatBest)
        XCTAssertGreaterThan(estimate.estimatedPoints, 0)
        XCTAssertLessThanOrEqual(estimate.estimatedPoints, ScoreEstimator.pointsForBeatingBest)
    }

    func testWeakerScanDoesNotBeatBest() throws {
        let catalog = try CatalogParser.parseIndex(fixture("index.json"))
        let detail = try CatalogParser.parsePartDetail(fixture("part-skf.json"))
        let estimate = ScoreEstimator.estimate(
            part: detail.part,
            detail: detail,
            quality: ScanQuality(
                dims: MeasuredDims(w: 40, h: 20, d: 40),
                triangleCount: 80,
                fileBytes: 20_000,
                hasNameplatePhoto: true,
                captureMethod: "object_capture_lidar"
            ),
            catalog: catalog
        )
        XCTAssertFalse(estimate.wouldBeatBest)
        XCTAssertEqual(estimate.estimatedPoints, 0)
    }

    private func fixture(_ name: String) throws -> Data {
        let bundle = Bundle(for: ScoreEstimatorTests.self)
        let stem = name.replacingOccurrences(of: ".json", with: "")
        let url = bundle.url(forResource: stem, withExtension: "json", subdirectory: "Fixtures")
            ?? bundle.url(forResource: stem, withExtension: "json")
        return try Data(contentsOf: try XCTUnwrap(url))
    }
}
