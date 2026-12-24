import XCTest
@testable import AgentWikiScan

final class CatalogParserTests: XCTestCase {
    func testParseIndexReadsPartsAndLookup() throws {
        let catalog = try CatalogParser.parseIndex(fixture("index.json"))
        XCTAssertEqual(catalog.name, "Agent Wiki")
        XCTAssertEqual(catalog.parts.count, 2)
        XCTAssertEqual(catalog.parts[0].mpn, "608-2Z")
        XCTAssertEqual(catalog.parts[0].manufacturerSlug, "skf")
        XCTAssertEqual(catalog.lookup.mpn["608-2z"], "https://agentwiki.zachpippin.com/parts/skf/608-2z")
    }

    func testParsePartDetailReadsScoreAndEnvelope() throws {
        let detail = try CatalogParser.parsePartDetail(fixture("part-skf.json"))
        XCTAssertEqual(detail.part.mpn, "608-2Z")
        XCTAssertEqual(detail.specEnvelope, MeasuredDims(w: 22, h: 7, d: 22))
        XCTAssertEqual(detail.bestAutomatedScore, 91.2)
        XCTAssertEqual(detail.bestTriangles, 4200)
        XCTAssertEqual(detail.part.aliases.contains("608-2Z"), true)
    }

    func testParseWantedAndLeaderboard() throws {
        let wanted = try CatalogParser.parseWanted(fixture("wanted.json"))
        XCTAssertEqual(wanted.count, 1)
        XCTAssertEqual(wanted[0].partNumber, "608-2Z")
        XCTAssertEqual(wanted[0].pointsAvailable, 40)

        let liveWanted = try CatalogParser.parseWanted(Data("""
        {"items":[{"id":null,"part_slug":"tesla-1734411","manufacturer":"Tesla","part_number":"1734411","name":"Tesla install guidance says 1734411 can replace 1734412 and vice versa when the connector type matches. This is a replacement family, not the seed identity.","reason":"Related manufacturer part number with no catalog model yet.","points_available":150}]}
        """.utf8))
        XCTAssertEqual(liveWanted[0].partNumber, "1734411")
        XCTAssertEqual(liveWanted[0].modelName, "1734411")
        XCTAssertEqual(liveWanted[0].pointsAvailable, 150)

        let familyNote = try CatalogParser.parseWanted(Data("""
        {"items":[
          {"kind":"unmodeled_part_number","manufacturer":"Tesla","part_number":"1734412-XX-X","name":"Install manual family identifier.","reason":"Related manufacturer part number with no catalog model yet.","points_available":150},
          {"kind":"published_unscanned","id":"skf/608-2z","manufacturer":"SKF","part_number":"608-2Z","name":"608-2Z deep groove ball bearing","reason":"Published catalog model with no verified scan yet.","points_available":80},
          {"kind":"published_unscanned","id":"tesla/1707000-xx-y","manufacturer":"Tesla","part_number":"1707000-xx-y","name":"Powerwall 3","reason":"Published catalog model with no verified scan yet.","points_available":80}
        ]}
        """.utf8))
        XCTAssertEqual(familyNote.map(\.partNumber), ["608-2Z", "1707000-xx-y"])
        XCTAssertEqual(familyNote[0].modelName, "608-2Z deep groove ball bearing")
        XCTAssertFalse(familyNote.contains(where: { $0.modelName.localizedCaseInsensitiveContains("identifier") }))

        let liveBoard = try CatalogParser.parseLeaderboard(Data("""
        {"leaders":[],"catalog_contributors":[{"name":"Zach Pippin","catalog_submissions":4}]}
        """.utf8))
        XCTAssertTrue(liveBoard.isEmpty)

        let board = try CatalogParser.parseLeaderboard(fixture("leaderboard.json"))
        XCTAssertEqual(board, [LeaderboardEntry(github: "scanner-one", points: 140, verifiedScans: 2)])
    }

    func testFallbackWantedUsesCatalogWithoutInventingUsers() throws {
        let catalog = try CatalogParser.parseIndex(fixture("index.json"))
        let wanted = CatalogParser.fallbackWanted(from: catalog.parts)
        XCTAssertEqual(wanted.count, 2)
        XCTAssertEqual(wanted[0].currentBest, "agent-wiki-procedural-v1")
        XCTAssertEqual(wanted[0].pointsAvailable, ScoreEstimator.pointsForBeatingBest)
    }

    private func fixture(_ name: String) throws -> Data {
        let bundle = Bundle(for: CatalogParserTests.self)
        let url = bundle.url(forResource: name.replacingOccurrences(of: ".json", with: ""), withExtension: "json", subdirectory: "Fixtures")
            ?? bundle.url(forResource: name.replacingOccurrences(of: ".json", with: ""), withExtension: "json")
        guard let url else {
            throw XCTSkip("Missing fixture \(name)")
        }
        return try Data(contentsOf: url)
    }
}
