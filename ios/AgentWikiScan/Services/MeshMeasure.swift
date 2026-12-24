import Foundation
import ModelIO
import RealityKit

enum MeshMeasure {
    static func dimensionsMM(of usdz: URL) -> MeasuredDims? {
        if let fromMDL = dimensionsFromModelIO(usdz) {
            return fromMDL
        }
        return nil
    }

    static func triangleCount(of usdz: URL) -> Int? {
        let asset = MDLAsset(url: usdz)
        var triangles = 0
        for index in 0..<asset.count {
            guard let object = asset.object(at: index) as? MDLMesh else { continue }
            for submesh in object.submeshes as? [MDLSubmesh] ?? [] {
                triangles += submesh.indexCount / 3
            }
        }
        return triangles > 0 ? triangles : nil
    }

    private static func dimensionsFromModelIO(_ url: URL) -> MeasuredDims? {
        let asset = MDLAsset(url: url)
        let box = asset.boundingBox
        let extent = box.maxBounds - box.minBounds
        var w = Double(extent.x)
        var h = Double(extent.y)
        var d = Double(extent.z)
        let longest = max(w, h, d)
        // Photogrammetry USDZ is typically meters. Catalog meshes are also meters.
        if longest > 0, longest < 50 {
            w *= 1000
            h *= 1000
            d *= 1000
        }
        guard w > 0, h > 0, d > 0 else { return nil }
        return MeasuredDims(w: w, h: h, d: d)
    }
}
