import CryptoKit
import Foundation

struct SubmissionMeta: Equatable, Codable {
    var part_number: String
    var manufacturer: String
    var contributor_github: String
    var device: String
    var capture_method: String
    var measured_dims_mm: MeasuredDims
    var created_at: String
    var license: String
    var sha256: String
    var nameplate_photo: String?
}

struct PackagedSubmission: Equatable {
    var partSlug: String
    var submissionID: String
    var rootDirectory: URL
    var submissionDirectory: URL
    var modelURL: URL
    var photoURLs: [URL]
    var metaURL: URL
    var meta: SubmissionMeta
    var zipURL: URL?
}

enum SubmissionPackager {
    static let license = "CC-BY-4.0"

    static func partSlug(manufacturer: String, mpn: String) -> String {
        let left = slugify(manufacturer)
        let right = slugify(mpn)
        if left.isEmpty { return right }
        if right.isEmpty { return left }
        return "\(left)-\(right)"
    }

    static func slugify(_ raw: String) -> String {
        var text = raw.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        text = text.replacingOccurrences(of: "/", with: "-").replacingOccurrences(of: " ", with: "-")
        let allowed = CharacterSet(charactersIn: "abcdefghijklmnopqrstuvwxyz0123456789._-")
        text = String(text.unicodeScalars.map { allowed.contains($0) ? Character($0) : "-" })
        while text.contains("--") {
            text = text.replacingOccurrences(of: "--", with: "-")
        }
        text = text.trimmingCharacters(in: CharacterSet(charactersIn: "-._"))
        return text.isEmpty ? "part" : text
    }

    static func normalizedCaptureMethod(_ raw: String) -> String {
        switch raw {
        case "object_capture", "lidar", "photogrammetry", "cad":
            return raw
        case "object_capture_lidar", "simulator_fixture":
            return "object_capture"
        default:
            return "object_capture"
        }
    }

    static func makeSubmissionID(github: String, date: Date = Date()) -> String {
        let formatter = DateFormatter()
        formatter.locale = Locale(identifier: "en_US_POSIX")
        formatter.timeZone = TimeZone(secondsFromGMT: 0)
        formatter.dateFormat = "yyyyMMdd-HHmmss"
        let who = slugify(github.isEmpty ? "anon" : github)
        return "\(who)-scan-\(formatter.string(from: date))"
    }

    static func sha256Hex(of data: Data) -> String {
        SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined()
    }

    static func sha256Hex(ofFile url: URL) throws -> String {
        try sha256Hex(of: Data(contentsOf: url))
    }

    static func package(
        modelUSDZ: URL,
        photos: [URL],
        partNumber: String,
        manufacturer: String,
        contributorGitHub: String,
        device: String,
        captureMethod: String,
        dims: MeasuredDims,
        createdAt: Date = Date(),
        destinationRoot: URL,
        submissionID: String? = nil
    ) throws -> PackagedSubmission {
        guard !photos.isEmpty else { throw PackError.missingNameplatePhoto }
        let slug = partSlug(manufacturer: manufacturer, mpn: partNumber)
        let sid = submissionID ?? makeSubmissionID(github: contributorGitHub, date: createdAt)
        let submissions = destinationRoot.appendingPathComponent("submissions", isDirectory: true)
        let partDir = submissions.appendingPathComponent(slug, isDirectory: true)
        let submissionDir = partDir.appendingPathComponent(sid, isDirectory: true)
        let photosDir = submissionDir.appendingPathComponent("photos", isDirectory: true)
        try FileManager.default.createDirectory(at: photosDir, withIntermediateDirectories: true)

        let modelDest = submissionDir.appendingPathComponent("model.usdz")
        if FileManager.default.fileExists(atPath: modelDest.path) {
            try FileManager.default.removeItem(at: modelDest)
        }
        try FileManager.default.copyItem(at: modelUSDZ, to: modelDest)

        var photoDests: [URL] = []
        var nameplateName = "nameplate.jpg"
        for (index, photo) in photos.enumerated() {
            let ext = photo.pathExtension.isEmpty ? "jpg" : photo.pathExtension.lowercased()
            let name = index == 0 ? "nameplate.\(ext == "jpeg" ? "jpg" : ext)" : "photo-\(index + 1).\(ext)"
            if index == 0 { nameplateName = name }
            let dest = photosDir.appendingPathComponent(name)
            if FileManager.default.fileExists(atPath: dest.path) {
                try FileManager.default.removeItem(at: dest)
            }
            try FileManager.default.copyItem(at: photo, to: dest)
            photoDests.append(dest)
        }

        let hash = try sha256Hex(ofFile: modelDest)
        let iso = ISO8601DateFormatter()
        iso.formatOptions = [.withInternetDateTime]
        let meta = SubmissionMeta(
            part_number: partNumber,
            manufacturer: manufacturer,
            contributor_github: contributorGitHub,
            device: device,
            capture_method: normalizedCaptureMethod(captureMethod),
            measured_dims_mm: dims,
            created_at: iso.string(from: createdAt),
            license: license,
            sha256: hash,
            nameplate_photo: nameplateName
        )
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        let metaURL = submissionDir.appendingPathComponent("meta.json")
        try encoder.encode(meta).write(to: metaURL)

        return PackagedSubmission(
            partSlug: slug,
            submissionID: sid,
            rootDirectory: destinationRoot,
            submissionDirectory: submissionDir,
            modelURL: modelDest,
            photoURLs: photoDests,
            metaURL: metaURL,
            meta: meta,
            zipURL: nil
        )
    }

    static func zip(_ packaged: PackagedSubmission, to zipURL: URL) throws -> URL {
        let files = try collectFiles(under: packaged.rootDirectory.appendingPathComponent("submissions"))
        let root = packaged.rootDirectory
        var entries: [(String, Data)] = []
        for file in files {
            let rel = file.path.replacingOccurrences(of: root.path + "/", with: "")
            entries.append((rel, try Data(contentsOf: file)))
        }
        try ZipStore.write(entries: entries, to: zipURL)
        return zipURL
    }

    static func collectFiles(under directory: URL) throws -> [URL] {
        guard let enumerator = FileManager.default.enumerator(at: directory, includingPropertiesForKeys: [.isRegularFileKey]) else {
            return []
        }
        var files: [URL] = []
        for case let url as URL in enumerator {
            let values = try url.resourceValues(forKeys: [.isRegularFileKey])
            if values.isRegularFile == true {
                files.append(url)
            }
        }
        return files.sorted { $0.path < $1.path }
    }

    enum PackError: Error, Equatable {
        case missingNameplatePhoto
    }
}

enum ZipStore {
    static func write(entries: [(String, Data)], to url: URL) throws {
        var output = Data()
        var central = Data()
        var offset: UInt32 = 0
        for (name, payload) in entries {
            let nameData = Data(name.utf8)
            let crc = crc32(payload)
            var local = Data()
            local.append(contentsOf: [0x50, 0x4b, 0x03, 0x04])
            local.append(u16: 20)
            local.append(u16: 0)
            local.append(u16: 0)
            local.append(u16: 0)
            local.append(u16: 0)
            local.append(u32: crc)
            local.append(u32: UInt32(payload.count))
            local.append(u32: UInt32(payload.count))
            local.append(u16: UInt16(nameData.count))
            local.append(u16: 0)
            local.append(nameData)
            local.append(payload)
            output.append(local)

            var dir = Data()
            dir.append(contentsOf: [0x50, 0x4b, 0x01, 0x02])
            dir.append(u16: 20)
            dir.append(u16: 20)
            dir.append(u16: 0)
            dir.append(u16: 0)
            dir.append(u16: 0)
            dir.append(u16: 0)
            dir.append(u32: crc)
            dir.append(u32: UInt32(payload.count))
            dir.append(u32: UInt32(payload.count))
            dir.append(u16: UInt16(nameData.count))
            dir.append(u16: 0)
            dir.append(u16: 0)
            dir.append(u16: 0)
            dir.append(u16: 0)
            dir.append(u32: 0)
            dir.append(u32: offset)
            dir.append(nameData)
            central.append(dir)
            offset += UInt32(local.count)
        }
        let centralOffset = UInt32(output.count)
        output.append(central)
        var end = Data()
        end.append(contentsOf: [0x50, 0x4b, 0x05, 0x06])
        end.append(u16: 0)
        end.append(u16: 0)
        end.append(u16: UInt16(entries.count))
        end.append(u16: UInt16(entries.count))
        end.append(u32: UInt32(central.count))
        end.append(u32: centralOffset)
        end.append(u16: 0)
        output.append(end)
        try output.write(to: url)
    }

    static func crc32(_ data: Data) -> UInt32 {
        var crc: UInt32 = 0xffffffff
        for byte in data {
            crc ^= UInt32(byte)
            for _ in 0..<8 {
                if crc & 1 == 1 {
                    crc = (crc >> 1) ^ 0xedb88320
                } else {
                    crc >>= 1
                }
            }
        }
        return crc ^ 0xffffffff
    }
}

private extension Data {
    mutating func append(u16 value: UInt16) {
        var v = value.littleEndian
        Swift.withUnsafeBytes(of: &v) { append(contentsOf: $0) }
    }

    mutating func append(u32 value: UInt32) {
        var v = value.littleEndian
        Swift.withUnsafeBytes(of: &v) { append(contentsOf: $0) }
    }
}
