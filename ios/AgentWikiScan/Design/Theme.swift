import SwiftUI

enum Theme {
    static let paper = Color(red: 239 / 255, green: 232 / 255, blue: 220 / 255)
    static let paper2 = Color(red: 228 / 255, green: 220 / 255, blue: 203 / 255)
    static let ink = Color(red: 27 / 255, green: 25 / 255, blue: 20 / 255)
    static let muted = Color(red: 92 / 255, green: 86 / 255, blue: 76 / 255)
    static let rule = Color(red: 195 / 255, green: 184 / 255, blue: 164 / 255)
    static let accent = Color(red: 156 / 255, green: 52 / 255, blue: 24 / 255)
    static let panel = Color(red: 247 / 255, green: 242 / 255, blue: 232 / 255)
    static let best = Color(red: 31 / 255, green: 77 / 255, blue: 56 / 255)
    static let viewer = Color(red: 231 / 255, green: 226 / 255, blue: 216 / 255)

    static func display(_ size: CGFloat) -> Font {
        .custom("Fraunces", size: size)
    }

    static func sans(_ size: CGFloat, weight: Font.Weight = .regular) -> Font {
        switch weight {
        case .semibold, .bold:
            return .custom("IBMPlexSans-SemiBold", size: size)
        case .medium:
            return .custom("IBMPlexSans-Medium", size: size)
        default:
            return .custom("IBMPlexSans", size: size)
        }
    }

    static func mono(_ size: CGFloat, medium: Bool = false) -> Font {
        .custom(medium ? "IBMPlexMono-Medium" : "IBMPlexMono", size: size)
    }
}

struct PaperBackground: ViewModifier {
    func body(content: Content) -> some View {
        content
            .background(Theme.paper.ignoresSafeArea())
            .tint(Theme.accent)
    }
}

extension View {
    func paperScreen() -> some View {
        modifier(PaperBackground())
    }
}
