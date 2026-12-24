import SwiftUI

struct ProfileView: View {
    @Environment(AppModel.self) private var model

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                Masthead(
                    kicker: "Profile",
                    title: model.githubLogin ?? "Your scans",
                    subtitle: "Submissions from this phone, pull request status, and points from the live site. Points are bragging rights only."
                )

                Panel {
                    VStack(alignment: .leading, spacing: 8) {
                        Text("Points")
                            .font(Theme.display(22))
                        if let points = model.profilePoints {
                            Text("\(points)")
                                .font(Theme.display(40))
                            MetaLine(text: "From the published leaderboard")
                        } else {
                            Text("No published points yet")
                                .font(Theme.sans(16))
                                .foregroundStyle(Theme.muted)
                            MetaLine(text: "The site has not published a score for this account, or you are not signed in.")
                        }
                    }
                }
                .accessibilityIdentifier("profile.points")

                if AppConfig.isGitHubConfigured {
                    if model.githubLogin == nil {
                        InkButton(title: "Sign in with GitHub") {
                            Task { await model.startGitHubLogin() }
                        }
                    } else {
                        InkButton(title: "Sign out", filled: false) { model.signOut() }
                    }
                } else {
                    NoteBanner(text: "GitHub sign-in stays off until a client id is configured. Exported zips still appear below.")
                }

                VStack(alignment: .leading, spacing: 10) {
                    Text("Submissions")
                        .font(Theme.display(24))
                    if model.localRecords.isEmpty {
                        EmptyShelf(title: "No submissions yet", detail: "Scan a manufacturer product and export or open a pull request. Records stay on this phone.")
                    } else {
                        ForEach(model.localRecords) { record in
                            Panel {
                                VStack(alignment: .leading, spacing: 6) {
                                    Text("\(record.manufacturer) \(record.partNumber)")
                                        .font(Theme.sans(17, weight: .medium))
                                    MetaLine(text: record.createdAt)
                                    HStack {
                                        Badge(text: record.status)
                                        Spacer()
                                        MetaLine(text: "est. \(record.estimatedPoints) pts")
                                    }
                                    if let url = record.prURL {
                                        MetaLine(text: url)
                                    }
                                }
                            }
                        }
                    }
                }
                .accessibilityIdentifier("profile.submissions")
            }
            .padding(20)
        }
        .accessibilityIdentifier("screen.profile")
        .task { await model.refreshProfile() }
        .refreshable { await model.refreshProfile() }
    }
}
