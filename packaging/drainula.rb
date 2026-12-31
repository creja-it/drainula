cask "drainula" do
  version "@VERSION@"
  sha256 "@SHA256@"

  url "https://github.com/creja-it/drainula/releases/download/v#{version}/Drainula-#{version}.zip"
  name "Drainula"
  desc "Frees disk and memory on Macs where coding agents work"
  homepage "https://github.com/creja-it/drainula"

  depends_on arch: :arm64
  depends_on macos: :sequoia

  app "Drainula.app"
  binary "#{appdir}/Drainula.app/Contents/MacOS/drainula"

  uninstall quit: "it.creja.drainula"

  zap trash: [
    "~/.config/drainula",
    "~/Library/Application Support/Drainula",
  ]
end
