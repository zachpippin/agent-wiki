import SwiftUI

struct BrowseView: View {
    @Environment(AppModel.self) private var model

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 22) {
                Masthead(
                    kicker: "Agent Wiki Scan",
                    title: "Scan the real part.",
                    subtitle: "Wanted manufacturer products, the current best model, and the public leaderboard. Points are bragging rights only."
                )

                if model.isLoadingShelf {
                    Text("Reading the live shelf…")
                        .font(Theme.mono(13))
                        .foregroundStyle(Theme.muted)
                }
                if let error = model.shelfError {
                    NoteBanner(text: error)
                    InkButton(title: "Retry") {
                        Task { await model.loadShelf() }
                    }
                }

                wantedSection
                bestSection
                leaderboardSection
            }
            .padding(20)
        }
        .accessibilityIdentifier("screen.browse")
        .refreshable { await model.loadShelf() }
    }

    private var wantedSection: some View {
        VStack(alignment: .leading, spacing: 12) {
            sectionTitle("Wanted", detail: wantedDetail)
            if let items = model.shelf?.wanted, !items.isEmpty {
                ForEach(items.prefix(16)) { item in
                    Panel {
                        VStack(alignment: .leading, spacing: 8) {
                            HStack {
                                Text(item.manufacturer.uppercased())
                                    .font(Theme.mono(11, medium: true))
                                    .foregroundStyle(Theme.accent)
                                Spacer()
                                Badge(text: "\(item.pointsAvailable) pts", kind: .warn)
                            }
                            Text(item.modelName)
                                .font(Theme.display(22))
                                .foregroundStyle(Theme.ink)
                            if item.modelName != item.partNumber {
                                MetaLine(text: item.partNumber)
                            }
                            Text(item.reason)
                                .font(Theme.sans(14))
                                .foregroundStyle(Theme.muted)
                            if let best = item.currentBest {
                                MetaLine(text: "Current best · \(best)")
                            }
                        }
                    }
                }
            } else if model.shelf != nil {
                EmptyShelf(title: "No wanted list yet", detail: "The site has not published wanted parts. Catalog parts still appear below with their current best.")
            }
        }
        .accessibilityIdentifier("browse.wanted")
    }

    private var wantedDetail: String {
        if model.shelf?.wantedSource == "catalog-fallback" {
            return "Wanted API is unpublished. Showing catalog parts where a better verified scan could earn points. A new unique part number is estimated at \(ScoreEstimator.pointsForNewPart) points."
        }
        return "Points available for a verified scan."
    }

    private var bestSection: some View {
        VStack(alignment: .leading, spacing: 12) {
            sectionTitle("Current best", detail: "Each published part and the submission that currently ranks first.")
            if let parts = model.shelf?.catalog.parts {
                ForEach(parts) { part in
                    Panel {
                        VStack(alignment: .leading, spacing: 6) {
                            HStack {
                                Text("\(part.manufacturerName) · \(part.mpn)")
                                    .font(Theme.mono(12, medium: true))
                                    .foregroundStyle(Theme.ink)
                                Spacer()
                                if part.bestSubmission != nil {
                                    Badge(text: "Best", kind: .best)
                                }
                            }
                            Text(part.modelName)
                                .font(Theme.display(20))
                                .foregroundStyle(Theme.ink)
                            MetaLine(text: "\(part.submissions.count) submission\(part.submissions.count == 1 ? "" : "s") · best \(part.bestSubmission ?? "none")")
                        }
                    }
                }
            }
        }
        .accessibilityIdentifier("browse.best")
    }

    private var leaderboardSection: some View {
        VStack(alignment: .leading, spacing: 12) {
            sectionTitle("Leaderboard", detail: "Verified scans only. No invented ranks.")
            if let board = model.shelf?.leaderboard, !board.isEmpty {
                ForEach(Array(board.enumerated()), id: \.element.id) { index, entry in
                    Panel {
                        HStack {
                            Text(String(format: "%02d", index + 1))
                                .font(Theme.mono(14, medium: true))
                                .foregroundStyle(Theme.accent)
                            VStack(alignment: .leading, spacing: 2) {
                                Text(entry.github)
                                    .font(Theme.sans(17, weight: .medium))
                                    .foregroundStyle(Theme.ink)
                                if let scans = entry.verifiedScans {
                                    MetaLine(text: "\(scans) verified scans")
                                }
                            }
                            Spacer()
                            Text("\(entry.points)")
                                .font(Theme.display(24))
                                .foregroundStyle(Theme.ink)
                        }
                    }
                }
            } else {
                EmptyShelf(
                    title: "No finalized scan points yet",
                    detail: "The leaderboard lists finalized scan points after merge and community review. It stays empty until those awards exist."
                )
            }
        }
        .accessibilityIdentifier("browse.leaderboard")
    }

    private func sectionTitle(_ title: String, detail: String) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(title)
                .font(Theme.display(26))
                .foregroundStyle(Theme.ink)
            Text(detail)
                .font(Theme.sans(14))
                .foregroundStyle(Theme.muted)
        }
    }
}
