// swift-tools-version: 6.4
import PackageDescription

let package = Package(
    name: "StateFlowStudy",
    platforms: [.macOS(.v14), .iOS(.v17)],
    products: [
        .library(name: "StateFlowCore", targets: ["StateFlowCore"]),
        .executable(name: "StateFlowProbe", targets: ["StateFlowProbe"])
    ],
    targets: [
        .target(name: "StateFlowCore"),
        .executableTarget(name: "StateFlowProbe", dependencies: ["StateFlowCore"]),
        .testTarget(name: "StateFlowCoreTests", dependencies: ["StateFlowCore"])
    ]
)
