import SwiftUI

struct ScanFlowView: View {
    @Environment(AppModel.self) private var model

    var body: some View {
        Group {
            switch model.step {
            case .identify:
                IdentifyView()
            case .scan:
                ScanCaptureView()
            case .preview:
                PreviewScanView()
            case .submit:
                SubmitView()
            }
        }
    }
}
