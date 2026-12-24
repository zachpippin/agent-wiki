import Foundation

struct OpenedPullRequest: Equatable {
    var url: String
    var number: Int
}

enum GitHubSubmitter {
    static func openSubmissionPR(
        token: String,
        login: String,
        packaged: PackagedSubmission,
        session: URLSession = .shared
    ) async throws -> OpenedPullRequest {
        let owner = AppConfig.githubOwner
        let repo = AppConfig.githubRepo
        try await ensureFork(token: token, login: login, owner: owner, repo: repo, session: session)
        let headOwner = login
        let base = try await defaultBranch(owner: owner, repo: repo, token: token, session: session)
        let baseSHA = try await branchSHA(owner: owner, repo: repo, branch: base, token: token, session: session)
        let branch = "scan/\(packaged.partSlug)-\(packaged.submissionID)"
        try await createBranch(owner: headOwner, repo: repo, branch: branch, sha: baseSHA, token: token, session: session)

        let files = try SubmissionPackager.collectFiles(under: packaged.submissionDirectory)
        for file in files {
            let rel = "submissions/\(packaged.partSlug)/\(packaged.submissionID)/" + file.path.replacingOccurrences(of: packaged.submissionDirectory.path + "/", with: "")
            try await putFile(
                owner: headOwner,
                repo: repo,
                path: rel,
                branch: branch,
                data: try Data(contentsOf: file),
                message: "Add scan submission \(packaged.submissionID)",
                token: token,
                session: session
            )
        }

        return try await createPR(
            owner: owner,
            repo: repo,
            title: "Scan submission: \(packaged.meta.manufacturer) \(packaged.meta.part_number)",
            body: prBody(packaged),
            head: "\(headOwner):\(branch)",
            base: base,
            token: token,
            session: session
        )
    }

    static func pullStatus(token: String, number: Int, session: URLSession = .shared) async throws -> String {
        let url = URL(string: "https://api.github.com/repos/\(AppConfig.githubOwner)/\(AppConfig.githubRepo)/pulls/\(number)")!
        var request = URLRequest(url: url)
        request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        request.setValue("application/vnd.github+json", forHTTPHeaderField: "Accept")
        let (data, _) = try await session.data(for: request)
        let obj = try JSONSerialization.jsonObject(with: data) as? [String: Any] ?? [:]
        if (obj["merged"] as? Bool) == true { return "merged" }
        return (obj["state"] as? String) ?? "unknown"
    }

    private static func prBody(_ packaged: PackagedSubmission) -> String {
        """
        Phone scan submission for Agent Wiki.

        - Part: \(packaged.meta.manufacturer) \(packaged.meta.part_number)
        - Path: `submissions/\(packaged.partSlug)/\(packaged.submissionID)/`
        - Capture: \(packaged.meta.capture_method)
        - Device: \(packaged.meta.device)
        - License: \(packaged.meta.license)
        - USDZ sha256: `\(packaged.meta.sha256)`

        Points are bragging rights only. Final score comes from CI and maintainer review.
        """
    }

    private static func ensureFork(token: String, login: String, owner: String, repo: String, session: URLSession) async throws {
        if login.caseInsensitiveCompare(owner) == .orderedSame { return }
        var get = URLRequest(url: URL(string: "https://api.github.com/repos/\(login)/\(repo)")!)
        get.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        get.setValue("application/vnd.github+json", forHTTPHeaderField: "Accept")
        let (_, response) = try await session.data(for: get)
        if let http = response as? HTTPURLResponse, http.statusCode == 200 { return }

        var fork = URLRequest(url: URL(string: "https://api.github.com/repos/\(owner)/\(repo)/forks")!)
        fork.httpMethod = "POST"
        fork.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        fork.setValue("application/vnd.github+json", forHTTPHeaderField: "Accept")
        _ = try await session.data(for: fork)
        for _ in 0..<10 {
            try await Task.sleep(nanoseconds: 1_500_000_000)
            let (_, ready) = try await session.data(for: get)
            if let http = ready as? HTTPURLResponse, http.statusCode == 200 { return }
        }
        throw SubmitError.forkNotReady
    }

    private static func defaultBranch(owner: String, repo: String, token: String, session: URLSession) async throws -> String {
        let obj = try await getJSON(url: "https://api.github.com/repos/\(owner)/\(repo)", token: token, session: session)
        return (obj["default_branch"] as? String) ?? "main"
    }

    private static func branchSHA(owner: String, repo: String, branch: String, token: String, session: URLSession) async throws -> String {
        let obj = try await getJSON(url: "https://api.github.com/repos/\(owner)/\(repo)/git/ref/heads/\(branch)", token: token, session: session)
        guard let object = obj["object"] as? [String: Any], let sha = object["sha"] as? String else {
            throw SubmitError.badResponse
        }
        return sha
    }

    private static func createBranch(owner: String, repo: String, branch: String, sha: String, token: String, session: URLSession) async throws {
        var request = URLRequest(url: URL(string: "https://api.github.com/repos/\(owner)/\(repo)/git/refs")!)
        request.httpMethod = "POST"
        request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        request.setValue("application/vnd.github+json", forHTTPHeaderField: "Accept")
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpBody = try JSONSerialization.data(withJSONObject: [
            "ref": "refs/heads/\(branch)",
            "sha": sha
        ])
        let (data, response) = try await session.data(for: request)
        if let http = response as? HTTPURLResponse, http.statusCode == 422 {
            return
        }
        try throwIfNeeded(response, data: data)
    }

    private static func putFile(owner: String, repo: String, path: String, branch: String, data: Data, message: String, token: String, session: URLSession) async throws {
        let encodedPath = path.split(separator: "/").map { String($0).addingPercentEncoding(withAllowedCharacters: .urlPathAllowed) ?? String($0) }.joined(separator: "/")
        var request = URLRequest(url: URL(string: "https://api.github.com/repos/\(owner)/\(repo)/contents/\(encodedPath)")!)
        request.httpMethod = "PUT"
        request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        request.setValue("application/vnd.github+json", forHTTPHeaderField: "Accept")
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpBody = try JSONSerialization.data(withJSONObject: [
            "message": message,
            "content": data.base64EncodedString(),
            "branch": branch
        ])
        let (body, response) = try await session.data(for: request)
        try throwIfNeeded(response, data: body)
    }

    private static func createPR(owner: String, repo: String, title: String, body: String, head: String, base: String, token: String, session: URLSession) async throws -> OpenedPullRequest {
        var request = URLRequest(url: URL(string: "https://api.github.com/repos/\(owner)/\(repo)/pulls")!)
        request.httpMethod = "POST"
        request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        request.setValue("application/vnd.github+json", forHTTPHeaderField: "Accept")
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpBody = try JSONSerialization.data(withJSONObject: [
            "title": title,
            "body": body,
            "head": head,
            "base": base
        ])
        let (data, response) = try await session.data(for: request)
        try throwIfNeeded(response, data: data)
        let obj = try JSONSerialization.jsonObject(with: data) as? [String: Any] ?? [:]
        guard let url = obj["html_url"] as? String, let number = obj["number"] as? Int else {
            throw SubmitError.badResponse
        }
        return OpenedPullRequest(url: url, number: number)
    }

    private static func getJSON(url: String, token: String, session: URLSession) async throws -> [String: Any] {
        var request = URLRequest(url: URL(string: url)!)
        request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        request.setValue("application/vnd.github+json", forHTTPHeaderField: "Accept")
        let (data, response) = try await session.data(for: request)
        try throwIfNeeded(response, data: data)
        return (try JSONSerialization.jsonObject(with: data) as? [String: Any]) ?? [:]
    }

    private static func throwIfNeeded(_ response: URLResponse, data: Data) throws {
        guard let http = response as? HTTPURLResponse, (200..<300).contains(http.statusCode) else {
            throw SubmitError.http((response as? HTTPURLResponse)?.statusCode ?? -1, String(data: data, encoding: .utf8) ?? "")
        }
    }

    enum SubmitError: Error {
        case forkNotReady
        case badResponse
        case http(Int, String)
    }
}
