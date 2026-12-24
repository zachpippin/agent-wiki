import SwiftUI

struct SubmitView: View {
    @Environment(AppModel.self) private var model
    @State private var shareURL: URL?
    @State private var showShare = false

    var body: some View {
        @Bindable var model = model
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                Masthead(
                    kicker: "Step 4 · Submit",
                    title: "Open a pull request.",
                    subtitle: "The package follows submissions/<part-slug>/<submission-id>/ with model.usdz, photos/, and meta.json."
                )

                Panel {
                    VStack(alignment: .leading, spacing: 6) {
                        MetaLine(text: "\(model.manufacturerEntry) · \(model.partNumberEntry)")
                        MetaLine(text: "License CC-BY-4.0")
                        if let estimate = model.scoreEstimate {
                            MetaLine(text: "Estimated points \(estimate.estimatedPoints) · not final")
                        }
                    }
                }

                Panel {
                    VStack(alignment: .leading, spacing: 8) {
                        Text("GitHub username")
                            .font(Theme.display(20))
                        Text("meta.json records contributor_github. Use the account that will own the pull request.")
                            .font(Theme.sans(14))
                            .foregroundStyle(Theme.muted)
                        TextField("github-username", text: $model.githubUsernameEntry)
                            .font(Theme.mono(16))
                            .padding(10)
                            .background(Theme.paper)
                            .overlay(Rectangle().stroke(Theme.ink, lineWidth: 1))
                            .textInputAutocapitalization(.never)
                            .autocorrectionDisabled()
                            .accessibilityIdentifier("submit.github")
                    }
                }

                if AppConfig.isGitHubConfigured {
                    githubBlock
                } else {
                    Panel {
                        VStack(alignment: .leading, spacing: 8) {
                            Badge(text: "GitHub not configured", kind: .warn)
                            Text("No OAuth client id is set in Config.plist, so this build exports a zip through the share sheet. A maintainer can add a public client id later. No client secret belongs in the repo.")
                                .font(Theme.sans(15))
                                .foregroundStyle(Theme.muted)
                        }
                    }
                }

                AccentButton(title: "Export zip") {
                    do {
                        if model.resolvedGitHubUsername().isEmpty {
                            model.submitError = "Enter the GitHub username that should be credited on this scan."
                        } else {
                            shareURL = try model.exportZip()
                            showShare = true
                        }
                    } catch {
                        model.submitError = error.localizedDescription
                    }
                }
                .accessibilityIdentifier("submit.export")

                if let message = model.submitMessage {
                    NoteBanner(text: message)
                }
                if let error = model.submitError {
                    NoteBanner(text: error)
                }

                InkButton(title: "Start another scan", filled: false) {
                    model.resetScan()
                }
            }
            .padding(20)
        }
        .accessibilityIdentifier("screen.submit")
        .sheet(isPresented: $showShare) {
            if let shareURL {
                ShareSheet(items: [shareURL])
            }
        }
    }

    private var githubBlock: some View {
        Panel {
            VStack(alignment: .leading, spacing: 12) {
                if let login = model.githubLogin {
                    Text("Signed in as \(login)")
                        .font(Theme.sans(16, weight: .medium))
                    AccentButton(title: model.isSubmitting ? "Opening pull request…" : "Open pull request") {
                        Task { await model.submitPullRequest() }
                    }
                    .accessibilityIdentifier("submit.pr")
                    InkButton(title: "Sign out", filled: false) { model.signOut() }
                } else {
                    Text("Sign in with GitHub device flow. Enter the code at github.com/login/device.")
                        .font(Theme.sans(15))
                        .foregroundStyle(Theme.muted)
                    if let code = model.deviceCode {
                        Text(code.userCode)
                            .font(Theme.display(32))
                        MetaLine(text: code.verificationURI)
                    }
                    InkButton(title: "Sign in with GitHub") {
                        Task { await model.startGitHubLogin() }
                    }
                    .accessibilityIdentifier("submit.login")
                }
            }
        }
    }
}

struct ShareSheet: UIViewControllerRepresentable {
    var items: [Any]

    func makeUIViewController(context: Context) -> UIActivityViewController {
        UIActivityViewController(activityItems: items, applicationActivities: nil)
    }

    func updateUIViewController(_ uiViewController: UIActivityViewController, context: Context) {}
}
