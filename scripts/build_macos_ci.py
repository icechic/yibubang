"""用 v2.2.6 的 ad hoc 签名打包 GitHub macOS 产物，保留本地开发签名。

额外：在同一 job 里顺带打一个 iOS 无签名 IPA，放进 Release 目录随 artifact 上传。
"""

import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import traceback


def build_ios_unsigned(root: Path) -> None:
    # 1) 部署目标提到 14.0（Flutter 3.32+ / Xcode 16 对 12.0 会报警告/报错）
    podfile = root / "ios/Podfile"
    text = podfile.read_text()
    if "platform :ios" in text:
        text = re.sub(r"#?\s*platform :ios, '[^']+'", "platform :ios, '14.0'", text, count=1)
    else:
        text = "platform :ios, '14.0'\n" + text
    podfile.write_text(text)

    pbx = root / "ios/Runner.xcodeproj/project.pbxproj"
    pbx.write_text(
        pbx.read_text().replace("IPHONEOS_DEPLOYMENT_TARGET = 12.0;", "IPHONEOS_DEPLOYMENT_TARGET = 14.0;")
    )

    # 2) 补齐相册 / 相机权限文案，避免 permission_handler 请求时崩溃
    info = root / "ios/Runner/Info.plist"
    pl = plistlib.loads(info.read_bytes())
    pl.setdefault("NSPhotoLibraryUsageDescription", "访问相册以便选择图片、保存题目与闪卡图片")
    pl.setdefault("NSCameraUsageDescription", "使用相机拍照制作闪卡图片")
    info.write_bytes(plistlib.dumps(pl))

    # 3) 无签名构建
    subprocess.run(["flutter", "build", "ios", "--release", "--no-codesign"], cwd=root, check=True)

    app_dir = root / "build/ios/iphoneos/Runner.app"
    payload = root / "build/ios/Payload"
    if payload.exists():
        shutil.rmtree(payload)
    payload.mkdir(parents=True)
    shutil.copytree(app_dir, payload / "Runner.app", symlinks=True)

    ipa = root / "build/macos/Build/Products/Release/yibubang-unsigned.ipa"
    ipa.parent.mkdir(parents=True, exist_ok=True)
    if ipa.exists():
        ipa.unlink()
    subprocess.run(["zip", "-qry", str(ipa), "Payload"], cwd=payload.parent, check=True)
    print("unsigned ipa:", ipa, ipa.stat().st_size, flush=True)


def main():
    root = Path(__file__).resolve().parents[1]
    path = root / "macos/Runner/Release.entitlements"
    original = path.read_bytes()
    entitlements = plistlib.loads(original)
    # Xcode 对空的钥匙串共享组也要求开发描述文件。不可静默删除真实共享组。
    if entitlements.pop("keychain-access-groups", []) != []:
        raise SystemExit("已配置钥匙串共享组，请先为 CI 配置相应签名和描述文件。")

    try:
        path.write_bytes(plistlib.dumps(entitlements))
        subprocess.run(
            ["flutter", "build", "macos", "--release"],
            cwd=root,
            env={**os.environ, "FLUTTER_XCODE_CODE_SIGN_IDENTITY": "-"},
            check=True,
        )
    finally:
        path.write_bytes(original)

    app = root / "build/macos/Build/Products/Release/yibubang.app"
    subprocess.run(["codesign", "--verify", "--deep", "--strict", app], check=True)

    try:
        build_ios_unsigned(root)
    except Exception:
        traceback.print_exc()
        raise


if __name__ == "__main__":
    main()
