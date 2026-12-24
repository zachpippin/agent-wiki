import Foundation

struct ShelfSnapshot: Equatable {
    var catalog: CatalogIndex
    var wanted: [WantedItem]
    var wantedSource: String
    var leaderboard: [LeaderboardEntry]
    var leaderboardSource: String
}

actor SiteClient {
    var session: URLSession
    var baseURL: URL

    init(session: URLSession = .shared, baseURL: URL = URL(string: AppConfig.siteBaseURL)!) {
        self.session = session
        self.baseURL = baseURL
    }

    func loadShelf() async throws -> ShelfSnapshot {
        async let indexData = get(path: "/api/index.json")
        async let lookupData = getOptional(path: "/api/lookup.json")
        async let wanted = loadWanted()
        async let board = loadLeaderboard()

        let catalogData = try await indexData
        var catalog = try CatalogParser.parseIndex(catalogData)
        if catalog.lookup.mpn.isEmpty, let lookupData = await lookupData {
            catalog.lookup = try CatalogParser.parseLookupJSON(lookupData, site: catalog.siteURL)
        }
        let wantedResult = await wanted
        let boardResult = await board
        let wantedItems = wantedResult.items.isEmpty ? CatalogParser.fallbackWanted(from: catalog.parts) : wantedResult.items
        return ShelfSnapshot(
            catalog: catalog,
            wanted: wantedItems,
            wantedSource: wantedResult.source,
            leaderboard: boardResult.items,
            leaderboardSource: boardResult.source
        )
    }

    func loadPartDetail(path: String) async throws -> PartDetail {
        let jsonPath = path.hasSuffix(".json") ? path : path + ".json"
        let data = try await get(path: jsonPath)
        return try CatalogParser.parsePartDetail(data)
    }

    func contributorPoints(github: String, leaderboard: [LeaderboardEntry]) async -> Int? {
        if let entry = leaderboard.first(where: { $0.github.caseInsensitiveCompare(github) == .orderedSame }) {
            return entry.points
        }
        let paths = [
            "/api/contributors/\(github).json",
            "/api/profile/\(github).json",
            "/api/points/\(github).json"
        ]
        for path in paths {
            if let data = await getOptional(path: path),
               let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any] {
                if let points = obj["points"] as? Int { return points }
                if let points = obj["points"] as? Double { return Int(points) }
            }
        }
        return nil
    }

    private func loadWanted() async -> (items: [WantedItem], source: String) {
        let paths = ["/api/wanted.json", "/api/wanted", "/wanted.json"]
        for path in paths {
            if let data = await getOptional(path: path), let items = try? CatalogParser.parseWanted(data), !items.isEmpty {
                return (items, path)
            }
        }
        return ([], "catalog-fallback")
    }

    private func loadLeaderboard() async -> (items: [LeaderboardEntry], source: String) {
        let paths = ["/api/leaderboard.json", "/api/leaderboard", "/leaderboard.json"]
        for path in paths {
            if let data = await getOptional(path: path), let items = try? CatalogParser.parseLeaderboard(data) {
                return (items, path)
            }
        }
        return ([], "unpublished")
    }

    private func get(path: String) async throws -> Data {
        let url = baseURL.appending(path: path)
        let (data, response) = try await session.data(from: url)
        guard let http = response as? HTTPURLResponse, (200..<300).contains(http.statusCode) else {
            throw SiteError.http((response as? HTTPURLResponse)?.statusCode ?? -1, path)
        }
        return data
    }

    private func getOptional(path: String) async -> Data? {
        try? await get(path: path)
    }

    enum SiteError: Error {
        case http(Int, String)
    }
}
