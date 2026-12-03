#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p build
xcodegen generate
xcodebuild archive -project FrameworkLab.xcodeproj -scheme Greeter \
  -destination 'generic/platform=iOS' -archivePath "$PWD/build/device" \
  CODE_SIGNING_ALLOWED=NO
xcodebuild archive -project FrameworkLab.xcodeproj -scheme Greeter \
  -destination 'generic/platform=iOS Simulator' -archivePath "$PWD/build/simulator" \
  CODE_SIGNING_ALLOWED=NO
rm -rf "$PWD/build/Greeter.xcframework"
xcodebuild -create-xcframework \
  -framework "$PWD/build/device.xcarchive/Products/Library/Frameworks/Greeter.framework" \
  -framework "$PWD/build/simulator.xcarchive/Products/Library/Frameworks/Greeter.framework" \
  -output "$PWD/build/Greeter.xcframework"
xcodebuild build -project FrameworkLab.xcodeproj -scheme FrameworkConsumer \
  -destination 'generic/platform=iOS Simulator' -derivedDataPath "$PWD/build/DerivedData" \
  CODE_SIGNING_ALLOWED=NO
