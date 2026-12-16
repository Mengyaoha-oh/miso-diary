"""Shrink photos and strip their metadata (GPS location, camera info, dates).

    python scripts/images.py pre-commit   shrink + strip staged images under docs/ (run by the git hook)
    python scripts/images.py fix FILE...  shrink + strip these files in place
    python scripts/images.py check [DIR]  fail if any image under DIR (default docs) still has metadata or is too big
"""

import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageOps

MAX_EDGE = 1600            # 最长边像素
MAX_BYTES = 800 * 1024     # JPEG/WebP 超过这个大小会重新压缩
QUALITY = 82
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
BLOCKED_EXT = {".heic", ".heif"}   # 浏览器不支持，需要先导出成 JPG
GPS_IFD = 0x8825
XMP_KEYS = ("xmp", "XML:com.adobe.xmp")


def _inspect(path):
    """Return (problems that must be fixed, needs re-encode for size)."""
    with Image.open(path) as im:
        problems = []
        exif = im.getexif()
        if exif.get_ifd(GPS_IFD):
            problems.append("GPS 位置")
        elif len(exif):
            problems.append("照片信息 EXIF")
        if any(key in im.info for key in XMP_KEYS):
            problems.append("XMP 信息")
        if max(im.size) > MAX_EDGE:
            problems.append(f"尺寸 {im.size[0]}×{im.size[1]}")
        too_heavy = im.format in ("JPEG", "WEBP") and path.stat().st_size > MAX_BYTES
    return problems, too_heavy


def fix(path):
    """Shrink and strip one image in place. Returns True if the file changed."""
    problems, too_heavy = _inspect(path)
    if not problems and not too_heavy:
        return False
    with Image.open(path) as original:
        fmt = original.format
        icc = original.info.get("icc_profile")  # 色彩配置，不含个人信息，保留以免颜色变灰
        im = ImageOps.exif_transpose(original)  # 按手机记录的方向转正
        im.load()
    im.thumbnail((MAX_EDGE, MAX_EDGE), Image.LANCZOS)
    # 不传 exif / xmp，保存出来的文件就不带这些信息
    if fmt == "JPEG":
        im.convert("RGB").save(path, "JPEG", quality=QUALITY, optimize=True, progressive=True, icc_profile=icc)
    elif fmt == "WEBP":
        im.save(path, "WEBP", quality=QUALITY, icc_profile=icc)
    else:
        im.save(path, "PNG", optimize=True, icc_profile=icc)
    return True


def _images_in(root):
    return sorted(p for p in Path(root).rglob("*") if p.suffix.lower() in IMAGE_EXT | BLOCKED_EXT)


def _fail_on_blocked(paths):
    blocked = [p for p in paths if p.suffix.lower() in BLOCKED_EXT]
    for p in blocked:
        print(f"✗ {p}：HEIC 格式浏览器显示不了，请先导出成 JPG 再放进来。")
    return bool(blocked)


def _report_remaining(paths):
    bad = False
    for p in paths:
        problems, _ = _inspect(p)
        if problems:
            bad = True
            print(f"✗ {p}：还带有 {'、'.join(problems)}")
    return bad


def cmd_fix(paths):
    if _fail_on_blocked(paths):
        return 1
    for p in paths:
        before = p.stat().st_size
        if fix(p):
            print(f"✓ {p}：{before // 1024} KB → {p.stat().st_size // 1024} KB，已去掉位置等信息")
    return 1 if _report_remaining(paths) else 0


def cmd_pre_commit():
    staged = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "--diff-filter=AM", "-z", "--", "docs"],
        capture_output=True, check=True,
    ).stdout.decode("utf-8")
    paths = [Path(p) for p in staged.split("\0") if p and Path(p).suffix.lower() in IMAGE_EXT | BLOCKED_EXT]
    if not paths:
        return 0
    status = cmd_fix(paths)
    if status == 0:
        subprocess.run(["git", "add", "--", *map(str, paths)], check=True)
    return status


def cmd_check(root):
    paths = _images_in(root)
    readable = [p for p in paths if p.suffix.lower() in IMAGE_EXT]
    bad = _fail_on_blocked(paths) | _report_remaining(readable)
    if bad:
        print("\n有照片还没处理。在电脑上运行 .venv/bin/python scripts/images.py fix <照片> 后再提交。")
        return 1
    print(f"照片检查通过（{len(paths)} 张）。")
    return 0


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    command, rest = argv[0], argv[1:]
    if command == "pre-commit":
        return cmd_pre_commit()
    if command == "fix":
        return cmd_fix([Path(p) for p in rest])
    if command == "check":
        return cmd_check(rest[0] if rest else "docs")
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
