import UIKit
import XCTest
@testable import AgentWikiScan

final class TextRecognizerTests: XCTestCase {
    func testVisionReadsSampleNameplate() async throws {
        let url = try fixtureURL("sample-nameplate.png")
        let image = try XCTUnwrap(UIImage(contentsOfFile: url.path))
        let lines = try await TextRecognizer.recognizeLines(in: image)
        let joined = lines.joined(separator: " ").uppercased()
        XCTAssertTrue(joined.contains("608"), "OCR lines: \(lines)")
        XCTAssertTrue(joined.contains("SKF") || joined.contains("608-2Z") || joined.contains("608"), "OCR lines: \(lines)")
    }

    private func fixtureURL(_ name: String) throws -> URL {
        let bundle = Bundle(for: TextRecognizerTests.self)
        let ns = name as NSString
        let url = bundle.url(forResource: ns.deletingPathExtension, withExtension: ns.pathExtension, subdirectory: "Fixtures")
            ?? bundle.url(forResource: ns.deletingPathExtension, withExtension: ns.pathExtension)
        return try XCTUnwrap(url)
    }
}
