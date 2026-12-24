import XCTest

final class MainFlowUITests: XCTestCase {
    override func setUpWithError() throws {
        continueAfterFailure = false
    }

    func testBrowseScreenShowsLiveShelf() {
        let app = launch(screen: "browse")
        XCTAssertTrue(app.otherElements["screen.browse"].waitForExistence(timeout: 12) || app.staticTexts["Scan the real part."].waitForExistence(timeout: 12))
        XCTAssertTrue(app.staticTexts["Wanted"].waitForExistence(timeout: 20))
        XCTAssertTrue(app.staticTexts["Current best"].exists)
        XCTAssertTrue(app.staticTexts["Leaderboard"].exists)
        attach(app, name: "browse")
    }

    func testIdentifyScreenReadsSampleNameplate() {
        let app = launch(screen: "identify")
        XCTAssertTrue(app.staticTexts["Read the nameplate."].waitForExistence(timeout: 20))
        let warning = app.staticTexts.matching(NSPredicate(format: "label CONTAINS 'single manufacturer product'")).firstMatch
        XCTAssertTrue(warning.waitForExistence(timeout: 4))
        attach(app, name: "identify")
    }

    func testScanScreenShowsUnsupportedFallbackOnSimulator() {
        let app = launch(screen: "scan")
        XCTAssertTrue(app.staticTexts["Capture the object."].waitForExistence(timeout: 20))
        XCTAssertTrue(app.otherElements["scan.fallback"].waitForExistence(timeout: 6) || app.staticTexts["Object Capture needs a LiDAR iPhone or iPad."].waitForExistence(timeout: 6))
        attach(app, name: "scan")
    }

    func testPreviewSubmitAndProfileScreens() {
        var app = launch(screen: "preview")
        XCTAssertTrue(app.staticTexts["Check the scan."].waitForExistence(timeout: 25))
        let estimate = app.descendants(matching: .any)["preview.estimate"]
        let estimateBadge = app.staticTexts["ESTIMATE"]
        XCTAssertTrue(estimate.waitForExistence(timeout: 8) || estimateBadge.waitForExistence(timeout: 8))
        attach(app, name: "preview")

        app = launch(screen: "submit")
        XCTAssertTrue(app.staticTexts["Open a pull request."].waitForExistence(timeout: 25))
        XCTAssertTrue(app.buttons["submit.export"].waitForExistence(timeout: 6) || app.buttons["EXPORT ZIP"].waitForExistence(timeout: 6))
        attach(app, name: "submit")

        app = launch(screen: "profile")
        XCTAssertTrue(app.staticTexts["Your scans"].waitForExistence(timeout: 12) || app.otherElements["screen.profile"].waitForExistence(timeout: 12))
        XCTAssertTrue(app.staticTexts["Points"].exists)
        attach(app, name: "profile")
    }

    func testMainFlowFromIdentifyToSubmit() {
        let app = launch(screen: "identify")
        XCTAssertTrue(app.staticTexts["Read the nameplate."].waitForExistence(timeout: 20))
        let field = app.textFields["identify.partField"]
        if field.waitForExistence(timeout: 8), (field.value as? String)?.isEmpty != false {
            field.tap()
            field.typeText("608-2Z")
        }
        if app.buttons["identify.continue"].waitForExistence(timeout: 4) {
            app.buttons["identify.continue"].tap()
        } else {
            app.buttons["CONTINUE TO SCAN"].tap()
        }
        XCTAssertTrue(app.staticTexts["Capture the object."].waitForExistence(timeout: 8))
        if app.buttons["scan.sample"].waitForExistence(timeout: 4) {
            app.buttons["scan.sample"].tap()
        } else if app.buttons["LOAD SAMPLE SCAN"].waitForExistence(timeout: 2) {
            app.buttons["LOAD SAMPLE SCAN"].tap()
        }
        XCTAssertTrue(app.staticTexts["Check the scan."].waitForExistence(timeout: 10))
        if app.buttons["preview.continue"].waitForExistence(timeout: 4) {
            app.buttons["preview.continue"].tap()
        } else {
            app.buttons["CONTINUE TO SUBMIT"].tap()
        }
        XCTAssertTrue(app.staticTexts["Open a pull request."].waitForExistence(timeout: 8))
        app.buttons["tab.you"].tap()
        XCTAssertTrue(app.otherElements["screen.profile"].waitForExistence(timeout: 6) || app.staticTexts["Points"].waitForExistence(timeout: 6))
    }

    private func launch(screen: String) -> XCUIApplication {
        let app = XCUIApplication()
        app.launchArguments = ["-UITesting", "-UITestScreen", screen]
        app.launch()
        return app
    }

    private func attach(_ app: XCUIApplication, name: String) {
        let shot = XCTAttachment(screenshot: app.screenshot())
        shot.name = name
        shot.lifetime = .keepAlways
        add(shot)
    }
}
