import Foundation

struct PartMatch: Equatable, Identifiable {
    var id: String { part.id }
    var part: CatalogPart
    var matchedOn: String
    var score: Int
}

enum PartNumberMatcher {
    static func normalize(_ raw: String) -> String {
        let upper = raw.uppercased()
        let scalars = upper.unicodeScalars.map { scalar -> Character in
            if CharacterSet.alphanumerics.contains(scalar) { return Character(scalar) }
            return "-"
        }
        let collapsed = String(scalars)
            .replacingOccurrences(of: "-+", with: "-", options: .regularExpression)
            .trimmingCharacters(in: CharacterSet(charactersIn: "-"))
        return collapsed
    }

    static func compact(_ raw: String) -> String {
        normalize(raw).replacingOccurrences(of: "-", with: "")
    }

    static func extractCandidates(from ocrLines: [String]) -> [String] {
        var found: [String] = []
        let pattern = try! NSRegularExpression(
            pattern: #"[A-Z0-9][A-Z0-9._+\-/]{1,32}[A-Z0-9]"#,
            options: [.caseInsensitive]
        )
        for line in ocrLines {
            let range = NSRange(line.startIndex..<line.endIndex, in: line)
            pattern.enumerateMatches(in: line, options: [], range: range) { match, _, _ in
                guard let match, let swiftRange = Range(match.range, in: line) else { return }
                let token = String(line[swiftRange])
                if looksLikePartNumber(token) {
                    found.append(token)
                }
            }
            let trimmed = line.trimmingCharacters(in: .whitespacesAndNewlines)
            if looksLikePartNumber(trimmed) {
                found.append(trimmed)
            }
        }
        var seen = Set<String>()
        return found.filter { seen.insert(normalize($0)).inserted }
    }

    static func looksLikePartNumber(_ token: String) -> Bool {
        let n = normalize(token)
        guard n.count >= 3, n.count <= 40 else { return false }
        let hasDigit = n.contains(where: \.isNumber)
        let hasLetter = n.contains(where: \.isLetter)
        return hasDigit || (hasLetter && n.contains("-"))
    }

    static func match(query: String, in catalog: CatalogIndex) -> [PartMatch] {
        let qNorm = normalize(query)
        let qCompact = compact(query)
        guard !qNorm.isEmpty else { return [] }
        var matches: [PartMatch] = []
        for part in catalog.parts {
            if let hit = score(part: part, queryNorm: qNorm, queryCompact: qCompact, queryRaw: query) {
                matches.append(hit)
            }
        }
        if matches.isEmpty {
            if let url = catalog.lookup.mpn[query.lowercased()] ?? catalog.lookup.mpn[qNorm.lowercased()] {
                if let part = catalog.parts.first(where: { url.contains($0.path) || $0.url == url }) {
                    matches.append(PartMatch(part: part, matchedOn: "lookup", score: 80))
                }
            }
        }
        return matches.sorted { lhs, rhs in
            if lhs.score != rhs.score { return lhs.score > rhs.score }
            return lhs.part.mpn < rhs.part.mpn
        }
    }

    static func bestMatch(ocrLines: [String], catalog: CatalogIndex) -> (candidates: [String], matches: [PartMatch]) {
        let candidates = extractCandidates(from: ocrLines)
        var all: [PartMatch] = []
        for candidate in candidates {
            all.append(contentsOf: match(query: candidate, in: catalog))
        }
        if all.isEmpty {
            all.append(contentsOf: match(query: ocrLines.joined(separator: " "), in: catalog))
        }
        var seen = Set<String>()
        let unique = all.filter { seen.insert($0.part.id).inserted }
            .sorted { $0.score > $1.score }
        return (candidates, unique)
    }

    private static func score(part: CatalogPart, queryNorm: String, queryCompact: String, queryRaw: String) -> PartMatch? {
        let mpnNorm = normalize(part.mpn)
        let mpnCompact = compact(part.mpn)
        if mpnNorm == queryNorm || mpnCompact == queryCompact {
            return PartMatch(part: part, matchedOn: part.mpn, score: 100)
        }
        for alias in part.aliases {
            if normalize(alias) == queryNorm || compact(alias) == queryCompact {
                return PartMatch(part: part, matchedOn: alias, score: 92)
            }
        }
        if familyMatches(pattern: part.mpn, value: queryNorm) {
            return PartMatch(part: part, matchedOn: part.mpn, score: 86)
        }
        if mpnCompact.contains(queryCompact), queryCompact.count >= 4 {
            return PartMatch(part: part, matchedOn: part.mpn, score: 70)
        }
        if queryCompact.contains(mpnCompact), mpnCompact.count >= 4 {
            return PartMatch(part: part, matchedOn: part.mpn, score: 68)
        }
        let nameNorm = normalize(part.modelName)
        if nameNorm == queryNorm {
            return PartMatch(part: part, matchedOn: part.modelName, score: 60)
        }
        if queryRaw.count >= 5, part.modelName.localizedCaseInsensitiveContains(queryRaw) {
            return PartMatch(part: part, matchedOn: part.modelName, score: 50)
        }
        return nil
    }

    static func familyMatches(pattern: String, value: String) -> Bool {
        let p = normalize(pattern)
        let v = normalize(value)
        guard p.contains("X") else { return false }
        var regex = "^"
        for ch in p {
            if ch == "X" {
                regex += "[A-Z0-9]"
            } else if ch == "-" {
                regex += "-?"
            } else {
                regex += NSRegularExpression.escapedPattern(for: String(ch))
            }
        }
        regex += "$"
        return v.range(of: regex, options: .regularExpression) != nil
    }
}
