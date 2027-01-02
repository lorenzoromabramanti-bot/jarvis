// L'app Bramio : l'interface « cartes » du PC (frontend/cartes.html), en plein écran, à travers Tailscale.
// Rien n'est réécrit ici : changer l'interface sur le PC change l'app. Aucun jeton n'est gardé sur le téléphone.
import SwiftUI
import WebKit

/// « mon-pc.tail1234.ts.net » → https://mon-pc.tail1234.ts.net:5443/cartes.html (port posé par ACCES_TELEPHONE.bat)
func lienCartes(_ saisie: String) -> URL? {
    let texte = saisie.trimmingCharacters(in: .whitespacesAndNewlines)
    guard var c = URLComponents(string: texte.contains("://") ? texte : "https://" + texte),
          let hote = c.host, hote.contains(".") else { return nil }
    c.scheme = "https"
    c.port = c.port ?? 5443
    c.path = "/cartes.html"
    c.query = nil
    c.fragment = nil
    return c.url
}

@main
struct JARVISApp: App {
    @AppStorage("adresse") private var adresse = ""
    @State private var panne: String?
    @State private var essai = 0

    var body: some Scene {
        WindowGroup {
            ZStack {
                Color.black.ignoresSafeArea()
                if let lien = lienCartes(adresse), panne == nil {
                    PageJarvis(lien: lien, panne: $panne)
                        .id(essai)
                        .ignoresSafeArea(.keyboard)   // la page gère elle-même le clavier
                } else {
                    Connexion(adresse: $adresse, panne: panne) {
                        panne = nil
                        essai += 1
                    }
                }
            }
            .preferredColorScheme(.dark)
        }
    }
}

/// Premier lancement, ou PC injoignable
struct Connexion: View {
    @Binding var adresse: String
    let panne: String?
    let connecter: () -> Void
    @State private var saisie = ""
    @State private var erreur: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            VStack(alignment: .leading, spacing: 0) {
                Text("Bramio").foregroundStyle(.white)
                Text(panne == nil ? "Ton PC" : "PC injoignable").foregroundStyle(Color(red: 1, green: 0.416, blue: 0))
            }
            .font(.system(size: 34, weight: .semibold).width(.condensed))

            Text(erreur ?? panne ?? "Lance ACCES_TELEPHONE.bat sur le PC : il affiche l’adresse à écrire ici.")
                .font(.subheadline)
                .foregroundStyle(.gray)

            TextField("mon-pc.tail1234.ts.net", text: $saisie)
                .keyboardType(.URL)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
                .submitLabel(.go)
                .onSubmit(valider)
                .padding(16)
                .background(Color(white: 0.09), in: RoundedRectangle(cornerRadius: 14))

            Button(panne == nil ? "Se connecter" : "Réessayer", action: valider)
                .font(.headline)
                .foregroundStyle(.black)
                .frame(maxWidth: .infinity, minHeight: 50)
                .background(.white, in: RoundedRectangle(cornerRadius: 14))
        }
        .padding(.horizontal, 32)
        .frame(maxWidth: 480)
        .onAppear { saisie = adresse }
    }

    private func valider() {
        guard lienCartes(saisie) != nil else {
            erreur = "Cette adresse n’est pas valide. Elle ressemble à mon-pc.tail1234.ts.net."
            return
        }
        erreur = nil
        adresse = saisie
        connecter()
    }
}

struct PageJarvis: UIViewRepresentable {
    let lien: URL
    @Binding var panne: String?

    func makeCoordinator() -> Gardien { Gardien(hote: lien.host ?? "", panne: $panne) }

    func makeUIView(context: Context) -> WKWebView {
        let vue = WKWebView()
        vue.navigationDelegate = context.coordinator
        vue.uiDelegate = context.coordinator
        vue.isOpaque = false
        vue.backgroundColor = .black
        vue.scrollView.backgroundColor = .black
        vue.scrollView.bounces = false
        vue.scrollView.contentInsetAdjustmentBehavior = .never
        vue.load(URLRequest(url: lien, timeoutInterval: 15))
        return vue
    }

    func updateUIView(_ vue: WKWebView, context: Context) {}
}

@MainActor
final class Gardien: NSObject, WKNavigationDelegate, WKUIDelegate {
    private let hote: String
    @Binding private var panne: String?

    init(hote: String, panne: Binding<String?>) {
        self.hote = hote
        _panne = panne
    }

    // Seul le PC s'affiche dans l'app ; un autre lien part dans Safari
    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction) async -> WKNavigationActionPolicy {
        guard let url = action.request.url, url.host != hote, url.scheme != "about" else { return .allow }
        if action.navigationType == .linkActivated { await UIApplication.shared.open(url) }
        return .cancel
    }

    // « Autoriser une fois ? » (réglages, activer une fonction) : sans ça, une WKWebView répond non toute seule
    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String, initiatedByFrame frame: WKFrameInfo) async -> Bool {
        guard let ecran = webView.window?.rootViewController, ecran.presentedViewController == nil else { return false }
        return await withCheckedContinuation { suite in
            let alerte = UIAlertController(title: nil, message: message, preferredStyle: .alert)
            alerte.addAction(UIAlertAction(title: "Annuler", style: .cancel) { _ in suite.resume(returning: false) })
            alerte.addAction(UIAlertAction(title: "Autoriser", style: .default) { _ in suite.resume(returning: true) })
            ecran.present(alerte, animated: true)
        }
    }

    // Tailscale répond 502 quand le PC est allumé mais que Bramio ne tourne pas
    func webView(_ webView: WKWebView, decidePolicyFor reponse: WKNavigationResponse) async -> WKNavigationResponsePolicy {
        guard let code = (reponse.response as? HTTPURLResponse)?.statusCode, code >= 400 else { return .allow }
        panne = "Le PC répond, mais pas Bramio. Lance-le, puis réessaie. (erreur \(code))"
        return .cancel
    }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        guard panne == nil, (error as NSError).code != NSURLErrorCancelled else { return }
        panne = "Vérifie que Tailscale est activé sur l’iPhone et que le PC est allumé. (\(error.localizedDescription))"
    }

    // iOS peut couper la page en arrière-plan : on la recharge au lieu d'un écran noir
    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) { webView.reload() }
}
