import Foundation

enum AppConfig {
    static var siteBaseURL: String { string("SITE_BASE_URL") ?? "https://agentwiki.zachpippin.com" }
    static var githubOwner: String { string("GITHUB_OWNER") ?? "zachpippin" }
    static var githubRepo: String { string("GITHUB_REPO") ?? "agent-wiki" }
    static var githubClientID: String { string("GITHUB_CLIENT_ID") ?? "" }
    static var githubScope: String { string("GITHUB_OAUTH_SCOPE") ?? "public_repo" }

    static var isGitHubConfigured: Bool {
        !githubClientID.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
    }

    static var isUITesting: Bool {
        ProcessInfo.processInfo.arguments.contains("-UITesting")
    }

    static var uiTestScreen: String? {
        guard let idx = ProcessInfo.processInfo.arguments.firstIndex(of: "-UITestScreen"),
              ProcessInfo.processInfo.arguments.indices.contains(idx + 1) else { return nil }
        return ProcessInfo.processInfo.arguments[idx + 1]
    }

    private static func string(_ key: String) -> String? {
        if let env = ProcessInfo.processInfo.environment[key], !env.isEmpty {
            return env
        }
        guard let url = Bundle.main.url(forResource: "Config", withExtension: "plist"),
              let dict = NSDictionary(contentsOf: url) as? [String: Any],
              let value = dict[key] as? String else {
            return nil
        }
        return value
    }
}
