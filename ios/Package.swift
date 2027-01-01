// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "JARVIS",
    platforms: [.iOS(.v17)],
    products: [.library(name: "JARVIS", targets: ["JARVIS"])],   // xtool : une seule bibliothèque = l'app
    targets: [.target(name: "JARVIS")]
)
