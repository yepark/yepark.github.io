// swift-tools-version: 6.4
import PackageDescription

let package = Package(
	name: "AlamofireStudy",
	platforms: [.macOS(.v12), .iOS(.v15)],
	dependencies: [
		.package(url: "https://github.com/Alamofire/Alamofire.git", exact: "5.12.2")
	],
	targets: [
		.executableTarget(
			name: "AlamofireStudy",
			dependencies: [.product(name: "Alamofire", package: "Alamofire")]
		)
	]
)
