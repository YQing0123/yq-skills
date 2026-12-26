#!/usr/bin/env python3
"""YQ PPT Pro - cross-platform PPTX preview renderer.

Pipeline: PPTX --LibreOffice(headless)--> PDF --PyMuPDF/Poppler--> PNG (+ optional contact sheet).
This produces a preview only; never deliver the converted PDF in place of a requested PPTX.

Examples:
    python scripts/render_deck.py deliverables/deck.pptx --out build/renders
    python scripts/render_deck.py deck.pptx --out build/renders --slides 1,3-5 --dpi 150
    python scripts/render_deck.py deck.pptx --out build/renders --json
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Iterable, Sequence


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def parse_slide_spec(spec: str | None, total: int) -> list[int]:
    """Parse '1,3-5' into sorted unique 1-based page numbers; None means all."""
    if spec is None or str(spec).strip() == "":
        return list(range(1, total + 1))
    result: set[int] = set()
    for part in str(spec).split(","):
        part = part.strip()
        if not part:
            continue
        m = re.fullmatch(r"(\d+)(?:\s*-\s*(\d+))?", part)
        if not m:
            raise ValueError(f"bad slide selector {part!r}; use e.g. 1,3-5")
        a = int(m.group(1))
        b = int(m.group(2) or m.group(1))
        if a < 1 or b < a or b > total:
            raise ValueError(f"slide range {part!r} outside 1..{total}")
        result.update(range(a, b + 1))
    if not result:
        raise ValueError("slide selector is empty")
    return sorted(result)


def _soffice_path(explicit: str | None) -> str | None:
    try:
        from detect_ppt_env import find_soffice
    except Exception:
        return None
    return find_soffice(explicit)


def _convert_to_pdf(pptx: Path, out_pdf: Path, soffice: str, *, timeout: int = 300) -> None:
    """Convert via a throw-away LibreOffice profile (avoids lock conflicts across runs)."""
    import os

    with tempfile.TemporaryDirectory(prefix="yq-ppt-render-") as td:
        tmp = Path(td)
        profile = tmp / "lo-profile"
        profile.mkdir()
        outdir = tmp / "pdf"
        outdir.mkdir()
        profile_uri = profile.resolve().as_uri()
        cmd = [
            soffice, "--headless", "--norestore", "--nolockcheck", "--nodefault",
            f"-env:UserInstallation={profile_uri}",
            "--convert-to", "pdf", "--outdir", str(outdir), str(pptx.resolve()),
        ]
        env = dict(os.environ)
        # Avoid inheriting an unrelated GUI profile / PATH-dependent helpers
        env.setdefault("HOME", str(Path.home()))
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                  timeout=timeout, env=env)
        except subprocess.TimeoutExpired as e:
            raise RuntimeError(f"LibreOffice 转换超时（{timeout}s）：{pptx}") from e
        except OSError as e:
            raise RuntimeError(f"无法启动 LibreOffice（{soffice}）：{e}") from e
        produced = outdir / (pptx.stem + ".pdf")
        if proc.returncode != 0 or not produced.is_file() or produced.stat().st_size == 0:
            detail = (proc.stderr or proc.stdout or "").strip()
            raise RuntimeError(
                "LibreOffice 转 PDF 失败。"
                + (f"\n{detail[-1500:]}" if detail else "")
                + "\n请确认 PPTX 可打开、LibreOffice 可用；也可尝试命令行手动转换。"
            )
        out_pdf.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(produced, out_pdf)


def _render_with_pymupdf(pdf: Path, png_by_page: dict[int, Path], selected: Sequence[int], dpi: int) -> int:
    import fitz  # type: ignore

    doc = fitz.open(str(pdf))
    try:
        total = doc.page_count
        scale = dpi / 72.0
        for i in selected:
            page = doc.load_page(i - 1)
            pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
            pix.save(str(png_by_page[i]))
        return total
    finally:
        doc.close()


def _collect_numbered(directory: Path, pattern: str) -> dict[int, Path]:
    out: dict[int, Path] = {}
    for p in directory.glob(pattern):
        m = re.search(r"(\d+)$", p.stem)
        if m:
            out[int(m.group(1))] = p
    return out


def _render_with_poppler(pdf: Path, png_by_page: dict[int, Path], selected: Sequence[int], dpi: int,
                         exe: str, style: str) -> int:
    """Render all pages with pdftoppm or pdftocairo and move selected pages into place."""
    with tempfile.TemporaryDirectory(prefix="yq-ppt-raster-") as td:
        tmp = Path(td)
        prefix = tmp / "page"
        if style == "pdftoppm":
            cmd = [exe, "-png", "-r", str(dpi), str(pdf), str(prefix)]
        else:
            cmd = [exe, "-png", "-r", str(dpi), str(pdf), str(prefix)]
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
        if proc.returncode != 0:
            raise RuntimeError(f"{style} 渲染失败：{(proc.stderr or proc.stdout)[-1200:]}")
        numbered = _collect_numbered(tmp, "page-*.png")
        if not numbered:
            raise RuntimeError(f"{style} 没有生成 PNG（{pdf}）")
        total = max(numbered)
        for i in selected:
            if i not in numbered:
                raise RuntimeError(f"{style} 缺少第 {i} 页输出")
            shutil.move(str(numbered[i]), str(png_by_page[i]))
        return total


def _make_placeholder_contact_sheet(pngs: Sequence[tuple[int, Path]], out_png: Path, cols: int = 3,
                                    thumb_width: int = 480, gap: int = 20) -> None:
    from PIL import Image, ImageDraw, ImageFont  # type: ignore

    if not pngs:
        raise ValueError("no rendered pages for contact sheet")
    cols = max(1, int(cols))
    rows = int(math.ceil(len(pngs) / cols))
    pad = gap
    images = []
    for page, path in pngs:
        im = Image.open(path)
        im = im.convert("RGB")
        h = max(1, round(im.height * thumb_width / im.width))
        resample = getattr(Image, "Resampling", Image).LANCZOS
        im = im.resize((thumb_width, h), resample)
        images.append((page, im))
    cell_h = max(im.height for _, im in images)
    sheet_w = pad + cols * (thumb_width + pad)
    sheet_h = pad + rows * (cell_h + pad + 18)
    sheet = Image.new("RGB", (sheet_w, sheet_h), "#FFFFFF")
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.load_default()
    except Exception:
        font = None
    for idx, (page, im) in enumerate(images):
        r, c = divmod(idx, cols)
        x = pad + c * (thumb_width + pad)
        y = pad + r * (cell_h + pad + 18)
        sheet.paste(im, (x, y))
        draw.rectangle([x, y, x + thumb_width - 1, y + im.height - 1], outline="#CBD5E1", width=1)
        draw.text((x, y + im.height + 3), f"{page:02d}", fill="#334155", font=font)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(str(out_png))


def render_deck(pptx: str | Path, out_dir: str | Path | None = None, *, dpi: int = 130,
                slides: str | None = None, soffice: str | None = None,
                contact_sheet: bool = True, cols: int = 3, timeout: int = 300) -> dict[str, Any]:
    """Render a deck. Returns a JSON-serialisable result dict; raises RuntimeError/ValueError."""
    pptx = Path(pptx).expanduser().resolve()
    if not pptx.is_file():
        raise FileNotFoundError(f"PPTX 不存在：{pptx}")
    if pptx.suffix.lower() != ".pptx":
        raise ValueError(f"只接受 .pptx 文件：{pptx}")
    if not isinstance(dpi, int) or not 50 <= dpi <= 400:
        raise ValueError("dpi must be an integer in 50..400")
    if out_dir is None:
        out = pptx.parent / "renders"
    else:
        out = Path(out_dir).expanduser()
        if not out.is_absolute():
            out = (Path.cwd() / out).resolve()
    out.mkdir(parents=True, exist_ok=True)

    lo = _soffice_path(soffice)
    if not lo:
        raise RuntimeError("未找到 LibreOffice（soffice）。请先安装 LibreOffice，或用 --soffice 指定路径 / 设置 YQ_PPT_SOFFICE。")

    pdf = out / (pptx.stem + ".pdf")
    _convert_to_pdf(pptx, pdf, lo, timeout=timeout)

    # Determine total pages first with PyMuPDF if possible; external rasterizer renders all anyway.
    png_map: dict[int, Path] | None = None
    total: int | None = None
    renderer: str | None = None
    if importlib.util.find_spec("fitz") is not None:
        import fitz  # type: ignore
        try:
            doc = fitz.open(str(pdf))
            total = doc.page_count
            doc.close()
        except Exception:
            total = None
    if total is None:
        # Use pdfinfo when present; else derive from a full raster render.
        pdfinfo = shutil.which("pdfinfo")
        if pdfinfo:
            try:
                p = subprocess.run([pdfinfo, str(pdf)], capture_output=True, text=True, timeout=30)
                m = re.search(r"^Pages:\s*(\d+)", p.stdout, re.M)
                if m:
                    total = int(m.group(1))
            except Exception:
                pass
    if total is None:
        raise RuntimeError("无法读取 PDF 页数：请安装 PyMuPDF 或 poppler-utils(pdfinfo)。")

    selected = parse_slide_spec(slides, total)
    pad = max(2, len(str(total)))
    for old in out.glob("slide-*.png"):
        try:
            old.unlink()
        except OSError:
            pass
    png_by_page = {i: out / f"slide-{i:0{pad}d}.png" for i in selected}

    if importlib.util.find_spec("fitz") is not None:
        try:
            _render_with_pymupdf(pdf, png_by_page, selected, dpi)
            renderer = "pymupdf"
        except Exception as e:
            last_err = e
    else:
        last_err = None
    if renderer is None:
        pdftoppm = shutil.which("pdftoppm") or shutil.which("pdftoppm.exe")
        pdftocairo = shutil.which("pdftocairo") or shutil.which("pdftocairo.exe")
        for exe, style in ((pdftoppm, "pdftoppm"), (pdftocairo, "pdftocairo")):
            if not exe:
                continue
            try:
                n = _render_with_poppler(pdf, png_by_page, selected, dpi, exe, style)
                renderer = style
                if total is None:
                    total = n
                break
            except Exception as e:
                last_err = e
    if renderer is None:
        raise RuntimeError(
            "无法把 PDF 渲染为 PNG：请安装 PyMuPDF（pip install pymupdf）或 Poppler（提供 pdftoppm / pdftocairo）。"
            + (f"\n最近错误：{last_err}" if last_err else "")
        )

    rendered = [{"page": i, "png": str(png_by_page[i])} for i in selected]
    contact: str | None = None
    if contact_sheet and len(selected) >= 2:
        contact = str(out / "contact-sheet.png")
        _make_placeholder_contact_sheet([(i, png_by_page[i]) for i in selected], Path(contact), cols=cols)
    elif contact_sheet and len(selected) == 1:
        # a single-page deck still gets a predictable path for downstream links
        contact = str(out / "contact-sheet.png")
        _make_placeholder_contact_sheet([(selected[0], png_by_page[selected[0]])], Path(contact), cols=1)

    return {
        "ok": True,
        "pptx": str(pptx),
        "pdf": str(pdf),
        "out_dir": str(out),
        "renderer": renderer,
        "libreoffice": lo,
        "dpi": dpi,
        "pages_total": total,
        "slides_rendered": selected,
        "renders": rendered,
        "contact_sheet": contact,
    }


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    ap = argparse.ArgumentParser(description="YQ PPT Pro — 用 LibreOffice + PyMuPDF/Poppler 跨平台渲染 PPTX 预览")
    ap.add_argument("pptx", help="要渲染的 .pptx 文件")
    ap.add_argument("--out", help="输出目录（默认：pptx 同级的 renders/）")
    ap.add_argument("--dpi", type=int, default=130, help="PNG 分辨率，默认 130，可用 50..400")
    ap.add_argument("--slides", help="只渲染部分页，例如 1,3-5；默认全部")
    ap.add_argument("--soffice", help="手动指定 LibreOffice 可执行文件路径")
    ap.add_argument("--no-contact-sheet", action="store_true", help="不生成 contact-sheet.png")
    ap.add_argument("--cols", type=int, default=3, help="contact sheet 每行列数，默认 3")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--timeout", type=int, default=300, help="LibreOffice 转换超时秒数，默认 300")
    args = ap.parse_args(argv)
    try:
        result = render_deck(args.pptx, args.out, dpi=args.dpi, slides=args.slides, soffice=args.soffice,
                             contact_sheet=not args.no_contact_sheet, cols=args.cols, timeout=args.timeout)
    except Exception as e:
        if args.json:
            print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False, indent=2))
        else:
            print(f"❌ 渲染失败：{e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("✓ 预览渲染完成")
        print(f"  PPTX        : {result['pptx']}")
        print(f"  PDF 预览    : {result['pdf']}")
        print(f"  输出目录    : {result['out_dir']}")
        print(f"  总页数      : {result['pages_total']}；本次渲染 {len(result['slides_rendered'])} 页")
        print(f"  渲染器      : {result['renderer']} @ {result['dpi']} dpi")
        if result.get("contact_sheet"):
            print(f"  总览拼图    : {result['contact_sheet']}")
        print("  提醒：必须先看渲染大图，再下版式结论；脚本只生成预览，不替代人工逐页 QA。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
