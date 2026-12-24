import SceneKit
import SwiftUI

struct ModelPreview: UIViewRepresentable {
    var url: URL

    func makeUIView(context: Context) -> SCNView {
        let view = SCNView()
        view.backgroundColor = UIColor(red: 231 / 255, green: 226 / 255, blue: 216 / 255, alpha: 1)
        view.allowsCameraControl = true
        view.autoenablesDefaultLighting = true
        view.antialiasingMode = .multisampling4X
        if let scene = try? SCNScene(url: url, options: nil) {
            view.scene = scene
        }
        return view
    }

    func updateUIView(_ uiView: SCNView, context: Context) {}
}
