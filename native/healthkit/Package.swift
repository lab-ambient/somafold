// swift-tools-version: 5.9
import PackageDescription
let package = Package(name: "SomafoldHealthKit", platforms: [.iOS(.v16)],
    products: [.library(name: "SomafoldHealthKit", targets: ["SomafoldHealthKit"])],
    targets: [.target(name: "SomafoldHealthKit")])
