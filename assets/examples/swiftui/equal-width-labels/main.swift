// macOS에서 ImageRenderer로 ComparisonSheet를 PNG로 저장한다.
// 실행: swiftc -swift-version 6 EqualWidthLabels.swift main.swift -o render && ./render
import SwiftUI
import ImageIO
import UniformTypeIdentifiers

@MainActor
@Observable
final class FieldSource {
    var fields: [Field]

    init(_ fields: [Field]) {
        self.fields = fields
    }
}

struct Harness: View {
    let source: FieldSource

    var body: some View {
        ComparisonSheet(fields: source.fields)
            .background(Color.white)
            .environment(\.colorScheme, .light)
    }
}

@MainActor
func savePNG(_ renderer: ImageRenderer<Harness>, as name: String) {
    guard let image = renderer.cgImage else {
        print("렌더링 실패: \(name)")
        return
    }
    let url = URL(fileURLWithPath: FileManager.default.currentDirectoryPath)
        .appendingPathComponent(name)
    guard let destination = CGImageDestinationCreateWithURL(
        url as CFURL, UTType.png.identifier as CFString, 1, nil
    ) else {
        print("파일을 만들 수 없음: \(name)")
        return
    }
    CGImageDestinationAddImage(destination, image, nil)
    CGImageDestinationFinalize(destination)
    print("저장: \(name) (\(image.width)×\(image.height) 픽셀)")
}

/// 메인 실행 루프를 잠깐 돌려 SwiftUI가 예약한 다음 갱신을 처리하게 한다.
@MainActor
func pumpRunLoop(seconds: TimeInterval = 0.3) {
    let keepAlive = Timer(timeInterval: seconds, repeats: false) { _ in }
    RunLoop.main.add(keepAlive, forMode: .default)
    RunLoop.main.run(until: Date(timeIntervalSinceNow: seconds))
}

let source = FieldSource(Field.samples)
let renderer = ImageRenderer(content: Harness(source: source))
renderer.scale = 2

print("== 1. 처음 렌더링")
savePNG(renderer, as: "1-first-pass.png")

print("== 2. 실행 루프를 돈 뒤 다시 렌더링")
pumpRunLoop()
savePNG(renderer, as: "2-settled.png")

print("== 3. 라벨을 짧게 바꾼 뒤 렌더링")
source.fields = Field.shortSamples
pumpRunLoop()
savePNG(renderer, as: "3-short-labels.png")
