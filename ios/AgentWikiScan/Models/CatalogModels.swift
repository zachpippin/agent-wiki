import Foundation

struct CatalogIndex: Equatable {
    var name: String
    var siteURL: String
    var parts: [CatalogPart]
    var lookup: LookupTable
}

struct LookupTable: Equatable {
    var mpn: [String: String]
    var gtin: [String: String]
    var id: [String: String]
}

struct CatalogPart: Equatable, Identifiable, Hashable {
    var id: String
    var manufacturerName: String
    var manufacturerSlug: String
    var mpn: String
    var mpnStatus: String?
    var modelName: String
    var url: String
    var jsonURL: String
    var path: String
    var bestSubmission: String?
    var submissions: [String]
    var aliases: [String]
    var envelopeMM: MeasuredDims?
    var bestScore: Double?
    var bestRank: Double?
    var bestTriangles: Int?

    var partSlug: String {
        SubmissionPackager.partSlug(manufacturer: manufacturerSlug, mpn: mpn)
    }
}

struct PartDetail: Equatable {
    var part: CatalogPart
    var bestAutomatedScore: Double?
    var bestRankScore: Double?
    var bestTriangles: Int?
    var specEnvelope: MeasuredDims?
}

struct WantedItem: Equatable, Identifiable {
    var id: String
    var manufacturer: String
    var partNumber: String
    var modelName: String
    var pointsAvailable: Int
    var reason: String
    var currentBest: String?
    var catalogPartID: String?
    var kind: String?
}

struct LeaderboardEntry: Equatable, Identifiable {
    var id: String { github }
    var github: String
    var points: Int
    var verifiedScans: Int?
}

struct MeasuredDims: Equatable, Hashable, Codable {
    var w: Double
    var h: Double
    var d: Double

    enum CodingKeys: String, CodingKey {
        case w, h, d
        case width, height, depth
    }

    init(w: Double, h: Double, d: Double) {
        self.w = w
        self.h = h
        self.d = d
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        if let w = try c.decodeIfPresent(Double.self, forKey: .w) {
            self.w = w
            self.h = try c.decode(Double.self, forKey: .h)
            self.d = try c.decode(Double.self, forKey: .d)
        } else {
            self.w = try c.decode(Double.self, forKey: .width)
            self.h = try c.decode(Double.self, forKey: .height)
            self.d = try c.decode(Double.self, forKey: .depth)
        }
    }

    func encode(to encoder: Encoder) throws {
        var c = encoder.container(keyedBy: CodingKeys.self)
        try c.encode(w, forKey: .w)
        try c.encode(h, forKey: .h)
        try c.encode(d, forKey: .d)
    }
}

enum CatalogParser {
    static func parseIndex(_ data: Data) throws -> CatalogIndex {
        let raw = try JSONSerialization.jsonObject(with: data)
        guard let root = raw as? [String: Any] else {
            throw ParseError.notObject
        }
        let name = root["name"] as? String ?? "Agent Wiki"
        let site = root["site_url"] as? String ?? AppConfig.siteBaseURL
        let partsJSON = root["parts"] as? [[String: Any]] ?? []
        let parts = partsJSON.compactMap(parsePartSummary)
        let lookup = parseLookup(root["lookup"] as? [String: Any] ?? [:], fallbackParts: parts, site: site)
        return CatalogIndex(name: name, siteURL: site, parts: parts, lookup: lookup)
    }

    static func parseLookupJSON(_ data: Data, site: String = AppConfig.siteBaseURL) throws -> LookupTable {
        let raw = try JSONSerialization.jsonObject(with: data)
        guard let root = raw as? [String: Any] else { throw ParseError.notObject }
        return parseLookup(root, fallbackParts: [], site: site)
    }

    static func parsePartDetail(_ data: Data) throws -> PartDetail {
        let raw = try JSONSerialization.jsonObject(with: data)
        guard let root = raw as? [String: Any] else { throw ParseError.notObject }
        guard var part = parsePartSummary(root) else { throw ParseError.missingField("id") }
        if let aliases = root["aliases"] as? [String] {
            part.aliases = aliases
        }
        var envelope: MeasuredDims?
        if let spec = root["spec_dimensions"] as? [String: Any],
           let box = spec["envelope_mm"] as? [String: Any] {
            envelope = dims(from: box)
            part.envelopeMM = envelope
        }
        var bestScore: Double?
        var bestRank: Double?
        var bestTriangles: Int?
        if let scoreboard = root["scoreboard"] as? [String: Any],
           let rows = scoreboard["submissions"] as? [[String: Any]] {
            let bestID = (scoreboard["best"] as? String) ?? part.bestSubmission
            if let best = rows.first(where: { ($0["id"] as? String) == bestID }) ?? rows.first {
                bestScore = double(best["automated_score"])
                bestRank = double(best["rank_score"])
                if let details = best["details"] as? [String: Any],
                   let validity = details["validity"] as? [String: Any] {
                    bestTriangles = int(validity["triangles"])
                }
                part.bestSubmission = bestID ?? (best["id"] as? String)
            }
        } else if let submissions = root["submissions"] as? [[String: Any]] {
            let bestID = part.bestSubmission
            let best = submissions.first(where: { ($0["id"] as? String) == bestID }) ?? submissions.first
            if let best {
                if let score = best["score"] as? [String: Any] {
                    bestScore = double(score["automated_score"])
                    bestRank = double(score["rank_score"])
                }
                bestTriangles = int(best["triangle_count_full"]) ?? int(best["triangle_count"])
            }
        }
        part.bestScore = bestScore
        part.bestRank = bestRank
        part.bestTriangles = bestTriangles
        return PartDetail(
            part: part,
            bestAutomatedScore: bestScore,
            bestRankScore: bestRank,
            bestTriangles: bestTriangles,
            specEnvelope: envelope
        )
    }

    static func parseWanted(_ data: Data) throws -> [WantedItem] {
        let raw = try JSONSerialization.jsonObject(with: data)
        let rows: [[String: Any]]
        if let array = raw as? [[String: Any]] {
            rows = array
        } else if let root = raw as? [String: Any] {
            rows = (root["items"] as? [[String: Any]])
                ?? (root["parts"] as? [[String: Any]])
                ?? (root["wanted"] as? [[String: Any]])
                ?? []
        } else {
            throw ParseError.notObject
        }
        return rows.compactMap { row in
            let mpn = string(row["part_number"]) ?? string(row["mpn"]) ?? string(row["partNumber"])
            guard let mpn, !mpn.isEmpty else { return nil }
            let manufacturer = string(row["manufacturer"])
                ?? (row["manufacturer"] as? [String: Any]).flatMap { string($0["name"]) }
                ?? ""
            let rawName = string(row["model_name"]) ?? string(row["name"]) ?? mpn
            let kind = string(row["kind"])
            guard isRealWantedPart(partNumber: mpn, name: rawName, kind: kind) else { return nil }
            let points = int(row["points"]) ?? int(row["points_available"]) ?? int(row["pointsAvailable"]) ?? 0
            let id = string(row["id"]) ?? string(row["part_slug"]) ?? "\(manufacturer)/\(mpn)"
            let displayName = displayNameForWanted(partNumber: mpn, name: rawName)
            return WantedItem(
                id: id,
                manufacturer: manufacturer,
                partNumber: mpn,
                modelName: displayName,
                pointsAvailable: points,
                reason: string(row["reason"]) ?? string(row["why"]) ?? rawName,
                currentBest: string(row["current_best_scan"]) ?? string(row["current_best"]) ?? string(row["best_submission"]),
                catalogPartID: string(row["part_id"]) ?? string(row["id"]),
                kind: kind
            )
        }
    }

    static func isRealWantedPart(partNumber: String, name: String, kind: String?) -> Bool {
        let mpn = partNumber.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !mpn.isEmpty else { return false }
        if looksLikeDocumentationNote(mpn) { return false }
        if hasFamilyWildcard(mpn) {
            // Catalog family keys such as 1707000-xx-y stay. Bare manual identifiers do not.
            if kind == "unmodeled_part_number" || looksLikeDocumentationNote(name) {
                return false
            }
        }
        return true
    }

    static func displayNameForWanted(partNumber: String, name: String) -> String {
        if looksLikeDocumentationNote(name) || name.count > 56 {
            return partNumber
        }
        return name
    }

    static func looksLikeDocumentationNote(_ name: String) -> Bool {
        let lowered = name.lowercased()
        let markers = [
            "identifier",
            "install manual",
            "installer manual",
            "application note",
            "guidance says",
            "replacement family",
            "listed on the",
            "installation sheet",
            "family identifier"
        ]
        if markers.contains(where: { lowered.contains($0) }) { return true }
        return name.count > 72 && name.contains(".")
    }

    static func hasFamilyWildcard(_ partNumber: String) -> Bool {
        let tokens = partNumber.uppercased().split { $0 == "-" || $0 == " " || $0 == "_" }
        return tokens.contains { token in
            !token.isEmpty && token.allSatisfy { $0 == "X" }
        } || hasDoubleXWildcard(partNumber)
    }

    static func hasDoubleXWildcard(_ partNumber: String) -> Bool {
        partNumber.range(of: #"(^|[-_ ])x{2,}([-_ ]|$)"#, options: [.regularExpression, .caseInsensitive]) != nil
    }

    static func parseLeaderboard(_ data: Data) throws -> [LeaderboardEntry] {
        let raw = try JSONSerialization.jsonObject(with: data)
        let rows: [[String: Any]]
        if let array = raw as? [[String: Any]] {
            rows = array
        } else if let root = raw as? [String: Any] {
            rows = (root["leaders"] as? [[String: Any]])
                ?? (root["entries"] as? [[String: Any]])
                ?? (root["leaderboard"] as? [[String: Any]])
                ?? (root["users"] as? [[String: Any]])
                ?? []
        } else {
            throw ParseError.notObject
        }
        return rows.compactMap { row in
            let github = string(row["github"])
                ?? string(row["contributor_github"])
                ?? string(row["login"])
                ?? string(row["user"])
            guard let github, !github.isEmpty else { return nil }
            return LeaderboardEntry(
                github: github,
                points: int(row["points"]) ?? 0,
                verifiedScans: int(row["verified_scans"]) ?? int(row["scans"])
            )
        }
    }

    static func fallbackWanted(from parts: [CatalogPart]) -> [WantedItem] {
        parts.map { part in
            let beatPoints = ScoreEstimator.pointsForBeatingBest
            return WantedItem(
                id: part.id,
                manufacturer: part.manufacturerName,
                partNumber: part.mpn,
                modelName: part.modelName,
                pointsAvailable: beatPoints,
                reason: "A higher-detail verified scan that beats the current best can earn points.",
                currentBest: part.bestSubmission,
                catalogPartID: part.id,
                kind: "published_unscanned"
            )
        }
    }

    private static func parsePartSummary(_ row: [String: Any]) -> CatalogPart? {
        guard let id = string(row["id"]) else { return nil }
        let manufacturer = row["manufacturer"] as? [String: Any]
        let name = string(manufacturer?["name"]) ?? string(row["manufacturer"]) ?? ""
        let slug = string(manufacturer?["slug"]) ?? id.split(separator: "/").first.map(String.init) ?? ""
        let submissions: [String]
        if let ids = row["submissions"] as? [String] {
            submissions = ids
        } else if let objs = row["submissions"] as? [[String: Any]] {
            submissions = objs.compactMap { string($0["id"]) }
        } else {
            submissions = []
        }
        return CatalogPart(
            id: id,
            manufacturerName: name,
            manufacturerSlug: slug,
            mpn: string(row["mpn"]) ?? "",
            mpnStatus: string(row["mpn_status"]),
            modelName: string(row["model_name"]) ?? string(row["mpn"]) ?? id,
            url: string(row["url"]) ?? "",
            jsonURL: string(row["json"]) ?? "",
            path: string(row["path"]) ?? "",
            bestSubmission: string(row["best_submission"]),
            submissions: submissions,
            aliases: row["aliases"] as? [String] ?? [],
            envelopeMM: nil,
            bestScore: nil,
            bestRank: nil,
            bestTriangles: nil
        )
    }

    private static func parseLookup(_ root: [String: Any], fallbackParts: [CatalogPart], site: String) -> LookupTable {
        var mpn = lowercaseKeys(root["mpn"] as? [String: String] ?? [:])
        let gtin = root["gtin"] as? [String: String] ?? [:]
        var id = root["id"] as? [String: String] ?? [:]
        if mpn.isEmpty {
            for part in fallbackParts {
                let url = part.url.isEmpty ? "\(site)\(part.path)" : part.url
                mpn[part.mpn.lowercased()] = url
                id[part.id] = url
            }
        }
        return LookupTable(mpn: mpn, gtin: gtin, id: id)
    }

    private static func dims(from box: [String: Any]) -> MeasuredDims? {
        guard let w = double(box["width"]) ?? double(box["w"]),
              let h = double(box["height"]) ?? double(box["h"]),
              let d = double(box["depth"]) ?? double(box["d"]) else { return nil }
        return MeasuredDims(w: w, h: h, d: d)
    }

    private static func lowercaseKeys(_ dict: [String: String]) -> [String: String] {
        Dictionary(uniqueKeysWithValues: dict.map { ($0.key.lowercased(), $0.value) })
    }

    private static func string(_ value: Any?) -> String? {
        if let s = value as? String { return s }
        if let n = value as? NSNumber { return n.stringValue }
        return nil
    }

    private static func double(_ value: Any?) -> Double? {
        if let d = value as? Double { return d }
        if let i = value as? Int { return Double(i) }
        if let n = value as? NSNumber { return n.doubleValue }
        if let s = value as? String { return Double(s) }
        return nil
    }

    private static func int(_ value: Any?) -> Int? {
        if let i = value as? Int { return i }
        if let n = value as? NSNumber { return n.intValue }
        if let d = value as? Double { return Int(d) }
        if let s = value as? String { return Int(s) }
        return nil
    }

    enum ParseError: Error, Equatable {
        case notObject
        case missingField(String)
    }
}
