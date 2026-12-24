import PhotosUI
import SwiftUI

struct IdentifyView: View {
    @Environment(AppModel.self) private var model
    @State private var pickerItem: PhotosPickerItem?
    @State private var showCamera = false

    var body: some View {
        @Bindable var model = model
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                Masthead(
                    kicker: "Step 1 · Identify",
                    title: "Read the nameplate.",
                    subtitle: "Photograph the manufacturer label. Vision reads the part number, then you confirm the match."
                )

                NoteBanner(text: "Only a single manufacturer product counts. Personal setups, rooms, and one product mounted on another are not catalog parts. Crop serial numbers, addresses, and people out of the photo.")

                Panel {
                    VStack(alignment: .leading, spacing: 12) {
                        if let image = model.nameplateImage {
                            Image(uiImage: image)
                                .resizable()
                                .scaledToFit()
                                .frame(maxHeight: 220)
                                .overlay(Rectangle().stroke(Theme.ink, lineWidth: 1))
                        } else {
                            Text("No nameplate photo yet.")
                                .font(Theme.sans(15))
                                .foregroundStyle(Theme.muted)
                        }
                        HStack(spacing: 10) {
                            InkButton(title: "Camera") { showCamera = true }
                            PhotosPicker(selection: $pickerItem, matching: .images) {
                                Text("LIBRARY")
                                    .font(Theme.mono(13, medium: true))
                                    .tracking(1.1)
                                    .frame(maxWidth: .infinity)
                                    .padding(.vertical, 14)
                                    .foregroundStyle(Theme.ink)
                                    .background(Theme.panel)
                                    .overlay(Rectangle().stroke(Theme.ink, lineWidth: 1.5))
                            }
                        }
                        if AppConfig.isUITesting {
                            InkButton(title: "Use sample nameplate", filled: false) {
                                model.loadSampleNameplate()
                                Task { await model.runOCR() }
                            }
                            .accessibilityIdentifier("identify.sample")
                        }
                    }
                }

                if !model.ocrLines.isEmpty {
                    Panel {
                        VStack(alignment: .leading, spacing: 8) {
                            Text("Vision read")
                                .font(Theme.display(20))
                            ForEach(model.ocrLines, id: \.self) { line in
                                MetaLine(text: line)
                            }
                        }
                    }
                }

                if !model.matches.isEmpty {
                    VStack(alignment: .leading, spacing: 10) {
                        Text("Catalog matches")
                            .font(Theme.display(22))
                        ForEach(model.matches) { match in
                            Button {
                                model.select(part: match.part)
                            } label: {
                                Panel {
                                    VStack(alignment: .leading, spacing: 4) {
                                        Text(match.part.modelName)
                                            .font(Theme.sans(17, weight: .medium))
                                            .foregroundStyle(Theme.ink)
                                        MetaLine(text: "\(match.part.manufacturerName) · \(match.part.mpn) · matched \(match.matchedOn)")
                                    }
                                }
                            }
                            .buttonStyle(.plain)
                        }
                    }
                }

                Panel {
                    VStack(alignment: .leading, spacing: 10) {
                        Text("Confirm or enter a new part")
                            .font(Theme.display(20))
                        field("Manufacturer", text: $model.manufacturerEntry)
                        field("Part number", text: $model.partNumberEntry)
                            .accessibilityIdentifier("identify.partField")
                        InkButton(title: "Confirm part", filled: false) {
                            model.confirmManualPart()
                        }
                        .accessibilityIdentifier("identify.confirm")
                        if model.isNewPart {
                            Badge(text: "New part number", kind: .warn)
                        } else if let part = model.selectedPart {
                            Badge(text: "Matched \(part.id)", kind: .best)
                        }
                    }
                }

                if let error = model.identifyError {
                    NoteBanner(text: error)
                }

                AccentButton(title: "Continue to scan") {
                    model.confirmManualPart()
                    if model.identifyError == nil {
                        model.step = .scan
                    }
                }
                .accessibilityIdentifier("identify.continue")
            }
            .padding(20)
        }
        .accessibilityIdentifier("screen.identify")
        .sheet(isPresented: $showCamera) {
            CameraPicker(image: $model.nameplateImage)
                .ignoresSafeArea()
        }
        .onChange(of: pickerItem) { _, item in
            Task {
                if let data = try? await item?.loadTransferable(type: Data.self), let image = UIImage(data: data) {
                    model.nameplateImage = image
                    await model.runOCR()
                }
            }
        }
        .onChange(of: model.nameplateImage) { _, image in
            if image != nil, model.ocrLines.isEmpty {
                Task { await model.runOCR() }
            }
        }
    }

    private func field(_ title: String, text: Binding<String>) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(title.uppercased())
                .font(Theme.mono(11, medium: true))
                .foregroundStyle(Theme.muted)
            TextField(title, text: text)
                .font(Theme.mono(16))
                .padding(10)
                .background(Theme.paper)
                .overlay(Rectangle().stroke(Theme.ink, lineWidth: 1))
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
        }
    }
}

struct CameraPicker: UIViewControllerRepresentable {
    @Binding var image: UIImage?
    @Environment(\.dismiss) private var dismiss

    func makeUIViewController(context: Context) -> UIImagePickerController {
        let picker = UIImagePickerController()
        picker.sourceType = UIImagePickerController.isSourceTypeAvailable(.camera) ? .camera : .photoLibrary
        picker.delegate = context.coordinator
        return picker
    }

    func updateUIViewController(_ uiViewController: UIImagePickerController, context: Context) {}

    func makeCoordinator() -> Coordinator { Coordinator(self) }

    final class Coordinator: NSObject, UINavigationControllerDelegate, UIImagePickerControllerDelegate {
        let parent: CameraPicker
        init(_ parent: CameraPicker) { self.parent = parent }

        func imagePickerControllerDidCancel(_ picker: UIImagePickerController) {
            parent.dismiss()
        }

        func imagePickerController(_ picker: UIImagePickerController, didFinishPickingMediaWithInfo info: [UIImagePickerController.InfoKey: Any]) {
            parent.image = info[.originalImage] as? UIImage
            parent.dismiss()
        }
    }
}
