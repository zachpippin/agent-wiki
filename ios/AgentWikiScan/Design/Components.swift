import SwiftUI

struct Masthead: View {
    var kicker: String
    var title: String
    var subtitle: String? = nil

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(kicker.uppercased())
                .font(Theme.mono(11, medium: true))
                .tracking(1.8)
                .foregroundStyle(Theme.accent)
            Text(title)
                .font(Theme.display(34))
                .foregroundStyle(Theme.ink)
                .fixedSize(horizontal: false, vertical: true)
            if let subtitle {
                Text(subtitle)
                    .font(Theme.sans(16))
                    .foregroundStyle(Theme.muted)
                    .fixedSize(horizontal: false, vertical: true)
            }
            Rectangle()
                .fill(Theme.ink)
                .frame(height: 2)
        }
    }
}

struct InkButton: View {
    var title: String
    var filled: Bool = true
    var action: () -> Void

    var body: some View {
        Button(action: action) {
            Text(title.uppercased())
                .font(Theme.mono(13, medium: true))
                .tracking(1.1)
                .frame(maxWidth: .infinity)
                .padding(.vertical, 14)
                .foregroundStyle(filled ? Theme.panel : Theme.ink)
                .background(filled ? Theme.ink : Theme.panel)
                .overlay(Rectangle().stroke(Theme.ink, lineWidth: 1.5))
        }
        .buttonStyle(.plain)
    }
}

struct AccentButton: View {
    var title: String
    var action: () -> Void

    var body: some View {
        Button(action: action) {
            Text(title.uppercased())
                .font(Theme.mono(13, medium: true))
                .tracking(1.1)
                .frame(maxWidth: .infinity)
                .padding(.vertical, 14)
                .foregroundStyle(.white)
                .background(Theme.accent)
        }
        .buttonStyle(.plain)
    }
}

struct Panel<Content: View>: View {
    @ViewBuilder var content: Content

    var body: some View {
        content
            .padding(14)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(Theme.panel)
            .overlay(Rectangle().stroke(Theme.ink, lineWidth: 1))
    }
}

struct Badge: View {
    var text: String
    var kind: Kind = .plain

    enum Kind { case plain, best, warn }

    var body: some View {
        Text(text.uppercased())
            .font(Theme.mono(10, medium: true))
            .tracking(0.8)
            .padding(.horizontal, 7)
            .padding(.vertical, 3)
            .foregroundStyle(kind == .plain ? Theme.ink : Color.white)
            .background(background)
            .overlay(Rectangle().stroke(border, lineWidth: 1))
    }

    private var background: Color {
        switch kind {
        case .plain: return Theme.panel
        case .best: return Theme.best
        case .warn: return Theme.accent
        }
    }

    private var border: Color {
        switch kind {
        case .plain: return Theme.ink
        case .best: return Theme.best
        case .warn: return Theme.accent
        }
    }
}

struct NoteBanner: View {
    var text: String

    var body: some View {
        HStack(alignment: .top, spacing: 10) {
            Rectangle()
                .fill(Theme.accent)
                .frame(width: 3)
            Text(text)
                .font(Theme.sans(14))
                .foregroundStyle(Theme.muted)
                .fixedSize(horizontal: false, vertical: true)
        }
    }
}

struct MetaLine: View {
    var text: String

    var body: some View {
        Text(text)
            .font(Theme.mono(12))
            .foregroundStyle(Theme.muted)
    }
}

struct EmptyShelf: View {
    var title: String
    var detail: String

    var body: some View {
        Panel {
            VStack(alignment: .leading, spacing: 8) {
                Text(title)
                    .font(Theme.display(22))
                    .foregroundStyle(Theme.ink)
                Text(detail)
                    .font(Theme.sans(15))
                    .foregroundStyle(Theme.muted)
            }
        }
    }
}

struct DimReadout: View {
    var dims: MeasuredDims

    var body: some View {
        HStack(spacing: 0) {
            dimCell("W", dims.w)
            Rectangle().fill(Theme.rule).frame(width: 1)
            dimCell("H", dims.h)
            Rectangle().fill(Theme.rule).frame(width: 1)
            dimCell("D", dims.d)
        }
        .overlay(Rectangle().stroke(Theme.ink, lineWidth: 1))
        .background(Theme.panel)
    }

    private func dimCell(_ axis: String, _ value: Double) -> some View {
        VStack(spacing: 4) {
            Text(axis)
                .font(Theme.mono(11, medium: true))
                .foregroundStyle(Theme.muted)
            Text(String(format: "%.1f", value))
                .font(Theme.display(22))
                .foregroundStyle(Theme.ink)
            Text("mm")
                .font(Theme.mono(10))
                .foregroundStyle(Theme.muted)
        }
        .frame(maxWidth: .infinity)
        .padding(.vertical, 12)
    }
}
