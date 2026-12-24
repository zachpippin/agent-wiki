import Foundation

struct LocalSubmissionRecord: Codable, Equatable, Identifiable {
    var id: String
    var partNumber: String
    var manufacturer: String
    var partSlug: String
    var createdAt: String
    var estimatedPoints: Int
    var prURL: String?
    var prNumber: Int?
    var status: String
    var zipPath: String?
}

enum LocalSubmissionStore {
    private static var fileURL: URL {
        let dir = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("AgentWikiScan", isDirectory: true)
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        return dir.appendingPathComponent("submissions.json")
    }

    static func load() -> [LocalSubmissionRecord] {
        guard let data = try? Data(contentsOf: fileURL) else { return [] }
        return (try? JSONDecoder().decode([LocalSubmissionRecord].self, from: data)) ?? []
    }

    static func save(_ records: [LocalSubmissionRecord]) {
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted]
        if let data = try? encoder.encode(records) {
            try? data.write(to: fileURL)
        }
    }

    static func append(_ record: LocalSubmissionRecord) {
        var all = load()
        all.insert(record, at: 0)
        save(all)
    }
}
