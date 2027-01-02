// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "Bramio",
    platforms: [.iOS(.v17)],
    products: [.library(name: "Bramio", targets: ["Bramio"])],   // xtool : une seule bibliothèque = l'app
    targets: [.target(name: "Bramio")]
)
