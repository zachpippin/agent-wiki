import XCTest
@testable import AgentWikiScan

final class PartNumberMatcherTests: XCTestCase {
    func testNormalizeStripsNoise() {
        XCTAssertEqual(PartNumberMatcher.normalize(" 608-2z "), "608-2Z")
        XCTAssertEqual(PartNumberMatcher.compact("1734412-02-X"), "173441202X")
    }

    func testExactMPNMatch() throws {
        let catalog = try CatalogParser.parseIndex(fixture("index.json"))
        let matches = PartNumberMatcher.match(query: "608-2Z", in: catalog)
        XCTAssertEqual(matches.first?.part.id, "skf/608-2z")
        XCTAssertEqual(matches.first?.score, 100)
    }

    func testFamilyWildcardMatch() throws {
        let catalog = try CatalogParser.parseIndex(fixture("index.json"))
        XCTAssertTrue(PartNumberMatcher.familyMatches(pattern: "1734412-02-X", value: "1734412-02-A"))
        let matches = PartNumberMatcher.match(query: "1734412-02-D", in: catalog)
        XCTAssertEqual(matches.first?.part.id, "tesla/1734412-02-x")
    }

    func testOCRCandidateExtractionAndMatch() throws {
        let catalog = try CatalogParser.parseIndex(fixture("index.json"))
        let result = PartNumberMatcher.bestMatch(
            ocrLines: ["SKF", "608-2Z", "DEEP GROOVE BALL BEARING"],
            catalog: catalog
        )
        XCTAssertTrue(result.candidates.contains(where: { PartNumberMatcher.normalize($0) == "608-2Z" }))
        XCTAssertEqual(result.matches.first?.part.id, "skf/608-2z")
    }

    func testUnknownPartDoesNotMatch() throws {
        let catalog = try CatalogParser.parseIndex(fixture("index.json"))
        let matches = PartNumberMatcher.match(query: "A000066", in: catalog)
        XCTAssertTrue(matches.isEmpty)
    }

    private func fixture(_ name: String) throws -> Data {
        let bundle = Bundle(for: PartNumberMatcherTests.self)
        let stem = name.replacingOccurrences(of: ".json", with: "")
        let url = bundle.url(forResource: stem, withExtension: "json", subdirectory: "Fixtures")
            ?? bundle.url(forResource: stem, withExtension: "json")
        return try Data(contentsOf: try XCTUnwrap(url))
    }
}
