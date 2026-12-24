import Foundation

struct DeviceCodeResponse: Equatable {
    var deviceCode: String
    var userCode: String
    var verificationURI: String
    var interval: Int
    var expiresIn: Int
}

enum GitHubAuth {
    static func requestDeviceCode(clientID: String, scope: String, session: URLSession = .shared) async throws -> DeviceCodeResponse {
        var request = URLRequest(url: URL(string: "https://github.com/login/device/code")!)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        request.setValue("application/x-www-form-urlencoded", forHTTPHeaderField: "Content-Type")
        let body = "client_id=\(urlEncode(clientID))&scope=\(urlEncode(scope))"
        request.httpBody = Data(body.utf8)
        let (data, response) = try await session.data(for: request)
        try throwIfNeeded(response, data: data)
        let obj = try JSONSerialization.jsonObject(with: data) as? [String: Any] ?? [:]
        guard let device = obj["device_code"] as? String,
              let user = obj["user_code"] as? String else {
            throw AuthError.badResponse
        }
        return DeviceCodeResponse(
            deviceCode: device,
            userCode: user,
            verificationURI: (obj["verification_uri"] as? String) ?? "https://github.com/login/device",
            interval: (obj["interval"] as? Int) ?? 5,
            expiresIn: (obj["expires_in"] as? Int) ?? 900
        )
    }

    static func pollToken(clientID: String, deviceCode: String, interval: Int, session: URLSession = .shared) async throws -> String {
        let deadline = Date().addingTimeInterval(15 * 60)
        var wait = max(interval, 5)
        while Date() < deadline {
            try await Task.sleep(nanoseconds: UInt64(wait) * 1_000_000_000)
            var request = URLRequest(url: URL(string: "https://github.com/login/oauth/access_token")!)
            request.httpMethod = "POST"
            request.setValue("application/json", forHTTPHeaderField: "Accept")
            request.setValue("application/x-www-form-urlencoded", forHTTPHeaderField: "Content-Type")
            let body = "client_id=\(urlEncode(clientID))&device_code=\(urlEncode(deviceCode))&grant_type=\(urlEncode("urn:ietf:params:oauth:grant-type:device_code"))"
            request.httpBody = Data(body.utf8)
            let (data, _) = try await session.data(for: request)
            let obj = try JSONSerialization.jsonObject(with: data) as? [String: Any] ?? [:]
            if let token = obj["access_token"] as? String, !token.isEmpty {
                return token
            }
            let error = obj["error"] as? String ?? ""
            if error == "authorization_pending" { continue }
            if error == "slow_down" {
                wait += 5
                continue
            }
            if error == "expired_token" || error == "access_denied" {
                throw AuthError.denied(error)
            }
        }
        throw AuthError.denied("expired_token")
    }

    static func currentLogin(token: String, session: URLSession = .shared) async throws -> String {
        var request = URLRequest(url: URL(string: "https://api.github.com/user")!)
        request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        request.setValue("application/vnd.github+json", forHTTPHeaderField: "Accept")
        let (data, response) = try await session.data(for: request)
        try throwIfNeeded(response, data: data)
        let obj = try JSONSerialization.jsonObject(with: data) as? [String: Any] ?? [:]
        guard let login = obj["login"] as? String else { throw AuthError.badResponse }
        return login
    }

    private static func throwIfNeeded(_ response: URLResponse, data: Data) throws {
        guard let http = response as? HTTPURLResponse, (200..<300).contains(http.statusCode) else {
            throw AuthError.http((response as? HTTPURLResponse)?.statusCode ?? -1)
        }
    }

    private static func urlEncode(_ value: String) -> String {
        value.addingPercentEncoding(withAllowedCharacters: .urlQueryAllowed) ?? value
    }

    enum AuthError: Error {
        case badResponse
        case http(Int)
        case denied(String)
    }
}
