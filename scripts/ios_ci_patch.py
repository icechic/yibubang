#!/usr/bin/env python3
"""Patch the iOS project for an unsigned CI build.

- bump deployment target 12.0 -> 14.0 (Flutter 3.32+ / Xcode 16)
- add photo/camera usage descriptions (permission_handler)
"""
from pathlib import Path
import plistlib
import re

root = Path(__file__).resolve().parents[1]

podfile = root / "ios/Podfile"
text = podfile.read_text()
if "platform :ios" in text:
    text = re.sub(r"#?\s*platform :ios, '[^']+'", "platform :ios, '14.0'", text, count=1)
else:
    text = "platform :ios, '14.0'\n" + text
podfile.write_text(text)

pbx = root / "ios/Runner.xcodeproj/project.pbxproj"
pbx.write_text(pbx.read_text().replace("IPHONEOS_DEPLOYMENT_TARGET = 12.0;", "IPHONEOS_DEPLOYMENT_TARGET = 14.0;"))

info = root / "ios/Runner/Info.plist"
pl = plistlib.loads(info.read_bytes())
pl.setdefault("NSPhotoLibraryUsageDescription", "访问相册以便选择图片、保存题目与闪卡图片")
pl.setdefault("NSCameraUsageDescription", "使用相机拍照制作闪卡图片")
info.write_bytes(plistlib.dumps(pl))
print("iOS project patched")
