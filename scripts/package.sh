#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
swift build -c release
app="dist/梗场.app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
cp .build/release/GengStudio "$app/Contents/MacOS/"
ditto .build/release/GengStudio_GengStudio.bundle "$app/Contents/Resources/GengStudio_GengStudio.bundle"
cat > "$app/Contents/Info.plist" <<'PLIST'
<plist version="1.0"><dict>
<key>CFBundleName</key><string>梗场</string>
<key>CFBundleExecutable</key><string>GengStudio</string>
<key>CFBundleIdentifier</key><string>studio.geng.mac</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>0.5.0</string>
<key>CFBundleVersion</key><string>1</string>
<key>LSMinimumSystemVersion</key><string>13.0</string>
</dict></plist>
PLIST
codesign --force --deep --sign - "$app"
