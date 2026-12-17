// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "ArcLab",
    platforms: [.macOS(.v13)],
    targets: [
        .executableTarget(name: "ArcLab")
    ]
)
