import Foundation

struct ScanQuality: Equatable {
    var dims: MeasuredDims?
    var triangleCount: Int?
    var fileBytes: Int?
    var hasNameplatePhoto: Bool
    var captureMethod: String
}

struct ScoreEstimate: Equatable {
    var estimatedPoints: Int
    var wouldBeatBest: Bool
    var isNewPart: Bool
    var estimatedAutomatedScore: Double
    var currentBestScore: Double?
    var currentBestID: String?
    var explanation: String
    var disclaimer: String

    static let disclaimerText = "Estimate only. Final score and points come from CI and maintainer review. Points are bragging rights, with no money or prizes."
}

enum ScoreEstimator {
    static let pointsForNewPart = 150
    static let pointsForBeatingBest = 80

    static func estimate(
        part: CatalogPart?,
        detail: PartDetail?,
        quality: ScanQuality,
        catalog: CatalogIndex
    ) -> ScoreEstimate {
        let automated = estimatedAutomatedScore(quality: quality, spec: detail?.specEnvelope ?? part?.envelopeMM)
        let matched = part ?? detail?.part
        let isNew = matched == nil || catalog.parts.contains(where: { $0.id == matched?.id }) == false

        if isNew || matched == nil {
            let points = 100 + Int((automated / 2.0).rounded())
            return ScoreEstimate(
                estimatedPoints: min(150, max(100, points)),
                wouldBeatBest: true,
                isNewPart: true,
                estimatedAutomatedScore: automated,
                currentBestScore: nil,
                currentBestID: nil,
                explanation: "This manufacturer part number is not on the shelf. A verified first model is estimated at \(min(150, max(100, points))) points (100 + half the quality score).",
                disclaimer: ScoreEstimate.disclaimerText
            )
        }

        let currentBest = detail?.bestAutomatedScore ?? matched?.bestScore
        let currentBestID = matched?.bestSubmission
        let currentTriangles = detail?.bestTriangles ?? matched?.bestTriangles
        let beats = wouldBeat(
            estimatedScore: automated,
            currentBest: currentBest,
            triangleCount: quality.triangleCount,
            currentTriangles: currentTriangles
        )
        let qualityGap = automated - (currentBest ?? 0)
        let points = beats ? min(80, 20 + Int((qualityGap * 1.5).rounded())) : 0
        let explanation: String
        if beats {
            explanation = "This scan looks likely to beat the current best (\(currentBestID ?? "catalog model")). Estimated award: \(points) points if CI and a maintainer agree."
        } else {
            explanation = "This scan does not look likely to beat the current best (\(currentBestID ?? "catalog model")). Estimated points: 0 unless review finds a higher-detail win."
        }
        return ScoreEstimate(
            estimatedPoints: points,
            wouldBeatBest: beats,
            isNewPart: false,
            estimatedAutomatedScore: automated,
            currentBestScore: currentBest,
            currentBestID: currentBestID,
            explanation: explanation,
            disclaimer: ScoreEstimate.disclaimerText
        )
    }

    static func estimatedAutomatedScore(quality: ScanQuality, spec: MeasuredDims?) -> Double {
        var score = 0.0
        score += 35 * dimensionAccuracy(measured: quality.dims, spec: spec)
        score += 15 * scaleSanity(quality.dims)
        score += 15 * meshValidity(quality)
        score += 10 * budget(quality)
        score += 15 * (quality.hasNameplatePhoto ? 1.0 : 0.2)
        score += 10 * metadataCompleteness(quality)
        return (score * 100).rounded() / 100
    }

    static func wouldBeat(
        estimatedScore: Double,
        currentBest: Double?,
        triangleCount: Int?,
        currentTriangles: Int?
    ) -> Bool {
        if let currentBest {
            if estimatedScore > currentBest + 0.25 { return true }
            if estimatedScore + 0.25 < currentBest { return false }
        }
        if let triangleCount, let currentTriangles, currentTriangles > 0 {
            return Double(triangleCount) >= Double(currentTriangles) * 1.15
        }
        if currentBest == nil {
            return estimatedScore >= 70
        }
        return false
    }

    private static func dimensionAccuracy(measured: MeasuredDims?, spec: MeasuredDims?) -> Double {
        guard let measured else { return 0.35 }
        guard let spec else { return 0.7 }
        let errors = [
            relativeError(measured.w, spec.w),
            relativeError(measured.h, spec.h),
            relativeError(measured.d, spec.d)
        ]
        let mean = errors.reduce(0, +) / 3
        return max(0, 1 - mean)
    }

    private static func relativeError(_ measured: Double, _ spec: Double) -> Double {
        guard spec > 0 else { return 1 }
        return abs(measured - spec) / spec
    }

    private static func scaleSanity(_ dims: MeasuredDims?) -> Double {
        guard let dims else { return 0.4 }
        let longest = max(dims.w, dims.h, dims.d)
        if longest <= 0 { return 0 }
        // MeasuredDims are millimeters. A mesh left in meters would look tiny here.
        if longest < 1 { return 0.2 }
        if longest > 20_000 { return 0.3 }
        return 1
    }

    private static func meshValidity(_ quality: ScanQuality) -> Double {
        guard let triangles = quality.triangleCount else { return 0.5 }
        if triangles < 50 { return 0.2 }
        return 0.85
    }

    private static func budget(_ quality: ScanQuality) -> Double {
        var value = 1.0
        if let triangles = quality.triangleCount, triangles > 250_000 { value -= 0.4 }
        if let bytes = quality.fileBytes, bytes > 15_000_000 { value -= 0.3 }
        if let bytes = quality.fileBytes, bytes < 1_000 { value -= 0.5 }
        return max(0, value)
    }

    private static func metadataCompleteness(_ quality: ScanQuality) -> Double {
        var fields = 0
        if quality.dims != nil { fields += 1 }
        if quality.hasNameplatePhoto { fields += 1 }
        if !quality.captureMethod.isEmpty { fields += 1 }
        return Double(fields) / 3.0
    }
}
