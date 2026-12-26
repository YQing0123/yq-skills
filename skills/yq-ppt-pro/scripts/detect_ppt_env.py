#!/usr/bin/env python3
"""YQ PPT Pro - detect fonts and the PPTX rendering chain on macOS / Windows / Linux.

Use this before choosing design_tokens.fonts:
    python scripts/detect_ppt_env.py --json

The script is read-only with respect to the system and does not need network access.
It checks which common CJK/Latin font families are actually present and whether
LibreOffice + a PDF rasterizer (PyMuPDF or Poppler pdftoppm) can render a deck.
"""
from __future__ import annotations

import argparse
import importlib
import importlib.metadata
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Iterable

# ---------------------------------------------------------------------------
# Font candidates. Recommended defaults follow the current operating system,
# but only a family that is actually found on this machine can be chosen.
# (candidate family, filename fragments used on systems without fc-list)
# ---------------------------------------------------------------------------
CJK_CANDIDATES: list[tuple[str, tuple[str, ...]]] = [
    ("Microsoft YaHei", ("msyh", "microsoftyahei")),
    ("Microsoft YaHei UI", ("msyh", "microsoftyahei")),
    ("DengXian", ("deng", "dengxian")),
    ("SimHei", ("simhei",)),
    ("SimSun", ("simsun",)),
    ("PingFang SC", ("pingfang",)),
    ("Hiragino Sans GB", ("hiraginosansgb",)),
    ("Heiti SC", ("stheitilight", "stheitimedium", "heiti")),
    ("Songti SC", ("songti", "stson")),
    ("Arial Unicode MS", ("arialunicode",)),
    ("Noto Sans CJK SC", ("notosanscjk",)),
    ("Noto Sans SC", ("notosanssc",)),
    ("Source Han Sans SC", ("sourcehansanssc", "sourcehansans")),
    ("WenQuanYi Micro Hei", ("wqy-microhei", "wenquanyimicrohei")),
    ("WenQuanYi Zen Hei", ("wqy-zenhei",)),
    ("Droid Sans Fallback", ("droidsansfallback",)),
]
LATIN_CANDIDATES: list[tuple[str, tuple[str, ...]]] = [
    ("Arial", ("arial",)),
    ("Aptos", ("aptos",)),
    ("Helvetica Neue", ("helvetica neue", "helveticaneue")),
    ("Segoe UI", ("segoeui", "segoe ui")),
    ("Calibri", ("calibri",)),
    ("Liberation Sans", ("liberationsans",)),
    ("DejaVu Sans", ("dejavusans",)),
    ("Noto Sans", ("notosans-", "notosans")),
]
_CJK_PREFERENCES = {
    "Windows": ["Microsoft YaHei", "Microsoft YaHei UI", "DengXian", "SimHei", "SimSun", "Noto Sans CJK SC", "Noto Sans SC"],
    "Darwin": ["PingFang SC", "Hiragino Sans GB", "Heiti SC", "Songti SC", "Arial Unicode MS", "Noto Sans CJK SC"],
    "Linux": ["Noto Sans CJK SC", "Noto Sans SC", "Source Han Sans SC", "WenQuanYi Micro Hei", "WenQuanYi Zen Hei", "Droid Sans Fallback"],
}
_LATIN_PREFERENCES = {
    "Windows": ["Arial", "Segoe UI", "Aptos", "Calibri", "Liberation Sans", "DejaVu Sans", "Noto Sans"],
    "Darwin": ["Arial", "Helvetica Neue", "Liberation Sans", "DejaVu Sans", "Noto Sans"],
    "Linux": ["Liberation Sans", "DejaVu Sans", "Noto Sans"],
}


def _run(cmd: list[str], timeout: float = 20) -> str:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        return p.stdout if p.returncode == 0 else ""
    except Exception:
        return ""


def _dedupe(items: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for x in items:
        k = x.strip()
        if k and k.lower() not in seen:
            seen.add(k.lower())
            out.append(k)
    return out


def _fc_families() -> set[str]:
    exe = shutil.which("fc-list")
    if not exe:
        return set()
    out = _run([exe, ":", "family"], timeout=25)
    families: set[str] = set()
    for line in out.splitlines():
        for fam in line.split(","):
            fam = fam.strip().replace("\\", "")
            if fam:
                families.add(fam.lower())
    return families


def _font_file_stems(dirs: Iterable[Path]) -> set[str]:
    """Lowercased filenames (stem) in font folders; cheap fallback to fc-list."""
    stems: set[str] = set()
    for d in dirs:
        try:
            if not d.is_dir():
                continue
            for p in d.iterdir():
                if p.is_file() and p.suffix.lower() in {".ttf", ".ttc", ".otf", ".otc"}:
                    stems.add(p.stem.lower())
        except OSError:
            pass
    return stems


def _mac_font_stems() -> set[str]:
    dirs = [
        Path.home() / "Library/Fonts",
        Path("/Library/Fonts"),
        Path("/System/Library/Fonts"),
        Path("/System/Library/Fonts/Supplemental"),
    ]
    stems = _font_file_stems(dirs)
    # Since macOS ships some fonts (e.g. PingFang) as on-demand assets outside those folders.
    try:
        for p in Path("/System/Library/AssetsV2").glob("*Font*/*.asset/AssetData/*"):
            if p.is_file() and p.suffix.lower() in {".ttf", ".ttc", ".otf", ".otc"}:
                stems.add(p.stem.lower())
    except OSError:
        pass
    return stems


def _windows_font_families() -> set[str]:
    try:
        import winreg  # type: ignore
    except ImportError:
        return set()
    names: set[str] = set()
    for root_name in ("HKEY_LOCAL_MACHINE", "HKEY_CURRENT_USER"):
        root = getattr(winreg, root_name)
        for sub in (
            r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts",
            r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts (User)",
        ):
            try:
                with winreg.OpenKey(root, sub) as key:
                    i = 0
                    while True:
                        try:
                            name, _val, _typ = winreg.EnumValue(key, i)
                        except OSError:
                            break
                        i += 1
                        # "Microsoft YaHei & Microsoft YaHei UI (TrueType)" -> two families
                        cleaned = re.sub(r"\s*\((?:TrueType|OpenType|All res)\)\s*$", "", name, flags=re.I)
                        for fam in cleaned.split("&"):
                            fam = fam.strip()
                            if fam:
                                names.add(fam.lower())
            except OSError:
                continue
    return names


def _linux_font_stems() -> set[str]:
    dirs = [Path("/usr/share/fonts"), Path("/usr/local/share/fonts"), Path.home() / ".fonts", Path.home() / ".local/share/fonts"]
    return _font_file_stems(dirs)


def detect_fonts() -> dict[str, Any]:
    system = platform.system() or ""
    fc = _fc_families()
    if system == "Darwin":
        stems = _mac_font_stems()
        registry_families = set()
    elif system == "Windows":
        stems = set()
        registry_families = _windows_font_families()
    else:
        stems = _linux_font_stems()
        registry_families = set()
    seen_families = fc | registry_families

    def found(family: str, hints: tuple[str, ...]) -> bool:
        if family.lower() in seen_families:
            return True
        return any(h in stem for stem in stems for h in hints)

    cjk_found = [fam for fam, hints in CJK_CANDIDATES if found(fam, hints)]
    latin_found = [fam for fam, hints in LATIN_CANDIDATES if found(fam, hints)]

    def pick(prefs: list[str], found_list: list[str]) -> str | None:
        for p in prefs:
            if p in found_list:
                return p
        return found_list[0] if found_list else None

    cjk = pick(_CJK_PREFERENCES.get(system, []), cjk_found)
    latin = pick(_LATIN_PREFERENCES.get(system, []), latin_found)
    return {
        "recommended": {"cjk": cjk, "latin": latin},
        "cjk_available": cjk_found,
        "latin_available": latin_found,
        "detected_family_count": len(seen_families),
        "source": "fc-list + registry" if fc and registry_families else ("fc-list + font files" if fc else ("registry" if registry_families else "font files")),
    }


# ---------------------------------------------------------------------------
# Rendering-chain detection
# ---------------------------------------------------------------------------
def find_soffice(explicit: str | None = None) -> str | None:
    """Return the first executable LibreOffice path for this OS."""
    if explicit:
        p = Path(explicit).expanduser()
        return str(p) if p.is_file() else (shutil.which(explicit) or None)
    env_override = os.environ.get("YQ_PPT_SOFFICE")
    if env_override:
        p = Path(env_override).expanduser()
        if p.is_file():
            return str(p)
    names = ["soffice.exe", "soffice"] if platform.system() == "Windows" else ["soffice", "libreoffice"]
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    candidates: list[Path] = []
    system = platform.system()
    if system == "Darwin":
        candidates += [
            Path("/Applications/LibreOffice.app/Contents/MacOS/soffice"),
            Path.home() / "Applications/LibreOffice.app/Contents/MacOS/soffice",
        ]
    elif system == "Windows":
        pf = os.environ.get("ProgramFiles", r"C:\Program Files")
        pf86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
        local = os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData/Local"))
        candidates += [
            Path(pf) / "LibreOffice" / "program" / "soffice.exe",
            Path(pf86) / "LibreOffice" / "program" / "soffice.exe",
            Path(local) / "Programs" / "LibreOffice" / "program" / "soffice.exe",
        ]
    for c in candidates:
        if c.is_file():
            return str(c)
    return None


def _exe(name: str) -> str | None:
    return shutil.which(name)


def _module_version(module: str, dist: str | None = None) -> str | None:
    try:
        importlib.import_module(module)
    except Exception:
        return None
    try:
        return importlib.metadata.version(dist or module)
    except Exception:
        m = sys.modules.get(module)
        return str(getattr(m, "__version__", "unknown")) if m is not None else "unknown"


def detect_render(explicit_soffice: str | None = None) -> dict[str, Any]:
    soffice = find_soffice(explicit_soffice)
    pymupdf = _module_version("fitz", "PyMuPDF")
    pdftoppm = _exe("pdftoppm") or _exe("pdftoppm.exe")
    pdftocairo = _exe("pdftocairo")
    mutool = _exe("mutool")
    sips = _exe("sips")
    rasterizers: list[str] = []
    if pymupdf:
        rasterizers.append("pymupdf")
    if pdftoppm:
        rasterizers.append("pdftoppm")
    if pdftocairo:
        rasterizers.append("pdftocairo")
    preferred = rasterizers[0] if rasterizers else None
    warnings: list[str] = []
    if not soffice:
        warnings.append("未找到 LibreOffice：PPTX 无法自动转 PDF 预览。请安装 LibreOffice，或把 soffice 路径传给 --soffice / 设置 YQ_PPT_SOFFICE。")
    if not preferred:
        warnings.append("未找到 PDF 转图片工具：请安装 PyMuPDF（pip install pymupdf）或 Poppler（pdftoppm）。")
    if not pymupdf and pdftoppm:
        warnings.append("将使用 pdftoppm 栅格化 PDF；PyMuPDF 未安装。")
    return {
        "ready": bool(soffice and preferred),
        "libreoffice": {"path": soffice, "found": bool(soffice)},
        "rasterizer": {"preferred": preferred, "available": rasterizers},
        "executables": {"pdftoppm": pdftoppm, "pdftocairo": pdftocairo, "mutool": mutool, "sips": sips},
        "python_modules": {"pymupdf": pymupdf},
        "warnings": warnings,
    }


def detect_environment(explicit_soffice: str | None = None) -> dict[str, Any]:
    fonts = detect_fonts()
    render = detect_render(explicit_soffice)
    warnings: list[str] = list(render["warnings"])
    if not fonts["recommended"]["cjk"]:
        warnings.append("未找到常见中文字体族：请安装 Noto Sans CJK SC / 思源黑体，或在 design_tokens.fonts 中手动填写本机可用字体。")
    if not fonts["recommended"]["latin"]:
        warnings.append("未找到常见西文字体族：请在 design_tokens.fonts 中手动填写本机可用字体。")
    pptx = _module_version("pptx", "python-pptx")
    pillow = _module_version("PIL", "Pillow")
    if not pptx:
        warnings.append("未安装 python-pptx（pip install python-pptx）；当前无法生成或检查 PPTX。")
    if not pillow:
        warnings.append("未安装 Pillow（pip install Pillow）；图片/拼图功能不可用。")
    return {
        "schema_version": "1.0",
        "platform": {
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "is_macos": platform.system() == "Darwin",
            "is_windows": platform.system() == "Windows",
            "is_linux": platform.system() == "Linux",
        },
        "python": {"version": platform.python_version(), "executable": sys.executable},
        "packages": {"python_pptx": pptx, "pillow": pillow, "pymupdf": render["python_modules"]["pymupdf"]},
        "fonts": fonts,
        "render": render,
        "ready": bool(pptx and pillow and fonts["recommended"]["cjk"] and render["ready"]),
        "warnings": warnings,
    }


def _print_human(env: dict[str, Any]) -> None:
    p = env["platform"]
    f = env["fonts"]
    r = env["render"]
    print("YQ PPT Pro — 环境检测")
    print("=" * 58)
    print(f"系统      : {p['system']} {p['release']} / {p['machine']}")
    print(f"Python    : {env['python']['version']}  ({env['python']['executable']})")
    print("字体      :")
    print(f"  中文推荐: {f['recommended']['cjk'] or '未找到（请手动指定）'}")
    print(f"  西文推荐: {f['recommended']['latin'] or '未找到（请手动指定）'}")
    print(f"  可用中文候选: {', '.join(f['cjk_available']) or '无'}")
    print(f"  可用西文候选: {', '.join(f['latin_available']) or '无'}")
    print("渲染链    :")
    print(f"  LibreOffice: {r['libreoffice']['path'] or '未找到'}")
    print(f"  PDF→PNG   : {r['rasterizer']['preferred'] or '未找到'}   ({', '.join(r['rasterizer']['available']) or '无'})")
    print(f"  依赖      : python-pptx={env['packages']['python_pptx']}  Pillow={env['packages']['pillow']}  PyMuPDF={env['packages']['pymupdf']}")
    print(f"就绪      : {'是' if env['ready'] else '否'}")
    if env["warnings"]:
        print("提醒      :")
        for w in env["warnings"]:
            print(f"  - {w}")
    print("\n选字体时把上面的推荐值写入 design_tokens.fonts.cjk / .latin；不要复制别的系统的固定字体名。")


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description="检测 YQ PPT Pro 的本机字体和渲染链（macOS/Windows/Linux）")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--strict", action="store_true", help="环境不完整时返回非零（用于 CI / 交付前检查）")
    ap.add_argument("--soffice", help="手动指定 LibreOffice 可执行文件路径")
    args = ap.parse_args(argv)
    env = detect_environment(args.soffice)
    if args.json:
        print(json.dumps(env, ensure_ascii=False, indent=2))
    else:
        _print_human(env)
    if args.strict and not env["ready"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
