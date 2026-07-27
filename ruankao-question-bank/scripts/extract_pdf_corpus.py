from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import fitz
import numpy as np
from rapidocr_onnxruntime import RapidOCR


DEFAULT_SOURCE = Path(r"D:\BaiduNetdiskDownload\03、历年真题+答案解析")
DEFAULT_OUTPUT = Path(__file__).resolve().parents[1] / "data"
_OCR: RapidOCR | None = None


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Extract the local ruankao PDF corpus with OCR.")
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--workers", type=int, default=max(1, min(4, (os.cpu_count() or 2) // 2)))
    parser.add_argument("--engine", choices=("windows", "rapidocr"), default="windows")
    parser.add_argument("--all-pdfs", action="store_true", help="Include duplicate/non-canonical PDFs.")
    parser.add_argument("--source-id", action="append", help="Only extract selected source id(s).")
    parser.add_argument("--max-pages", type=int, default=None, help="Limit pages per PDF for sampling.")
    parser.add_argument(
        "--render-scale",
        type=float,
        default=1.5,
        help="PDF render scale used before OCR (default: 1.5).",
    )
    parser.add_argument(
        "--ocr-directory",
        help="Override the OCR output directory name below --output.",
    )
    return parser.parse_args()


def classify_subject(name: str) -> str:
    if "综合知识" in name or "科目一" in name:
        return "综合知识"
    if "案例分析" in name or "科目二" in name:
        return "案例分析"
    if "论文" in name or "科目三" in name:
        return "论文写作"
    if "答案详解" in name or "答案解析" in name or "真题及解析" in name or "真题回忆" in name:
        return "综合资料"
    return "待分类"


def is_canonical(relative_path: Path) -> bool:
    folder = relative_path.parts[0]
    name = relative_path.name
    year_match = re.search(r"20\d{2}", folder)
    year = int(year_match.group()) if year_match else 0

    if 2009 <= year <= 2018:
        return "答案详解" in name
    if year == 2019:
        return "+解析" in name
    if year == 2020:
        return True
    if year == 2021:
        return True
    if year == 2022:
        return name.startswith("2022年系统架构设计师真题-")
    if year >= 2023:
        return True
    return False


def build_manifest(source_root: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for pdf_path in sorted(source_root.rglob("*.pdf")):
        relative = pdf_path.relative_to(source_root)
        folder = relative.parts[0]
        year_match = re.search(r"20\d{2}", folder)
        year = int(year_match.group()) if year_match else None
        season = "上半年" if "上半年" in folder else "下半年" if "下半年" in folder else "未标注"
        is_recall = "回忆版" in str(relative) or "回忆" in pdf_path.name
        digest = hashlib.sha1(str(relative).encode("utf-8")).hexdigest()[:10]
        source_id = f"{year or 'unknown'}-{season}-{classify_subject(pdf_path.name)}-{digest}"
        try:
            with fitz.open(pdf_path) as doc:
                page_count = doc.page_count
        except Exception:
            page_count = None

        records.append(
            {
                "source_id": source_id,
                "year": year,
                "season": season,
                "subject": classify_subject(pdf_path.name),
                "is_recall": is_recall,
                "is_authentic_exam": True,
                "source_label": "历年真题（回忆整理）" if is_recall else "历年真题",
                "verification_note": (
                    "真实考试内容的考后回忆整理，题面措辞、选项顺序或题号可能与正式试卷存在差异。"
                    if is_recall
                    else "历年真题资料。"
                ),
                "canonical": is_canonical(relative),
                "relative_path": relative.as_posix(),
                "absolute_path": str(pdf_path),
                "file_name": pdf_path.name,
                "page_count": page_count,
                "size_bytes": pdf_path.stat().st_size,
            }
        )
    return records


def get_ocr() -> RapidOCR:
    global _OCR
    if _OCR is None:
        _OCR = RapidOCR(
            intra_op_num_threads=4,
            inter_op_num_threads=1,
            rec_batch_num=24,
        )
    return _OCR


def normalize_bbox(box: Any) -> list[list[float]]:
    return [[round(float(point[0]), 2), round(float(point[1]), 2)] for point in box]


def rectangle_bbox(words: Any) -> list[list[float]]:
    rectangles = [word.bounding_rect for word in words]
    if not rectangles:
        return []
    left = min(rect.x for rect in rectangles)
    top = min(rect.y for rect in rectangles)
    right = max(rect.x + rect.width for rect in rectangles)
    bottom = max(rect.y + rect.height for rect in rectangles)
    return [
        [round(left, 2), round(top, 2)],
        [round(right, 2), round(top, 2)],
        [round(right, 2), round(bottom, 2)],
        [round(left, 2), round(bottom, 2)],
    ]


async def windows_ocr(png_bytes: bytes) -> list[dict[str, Any]]:
    from winrt.windows.globalization import Language
    from winrt.windows.graphics.imaging import BitmapDecoder
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.storage.streams import DataWriter, InMemoryRandomAccessStream

    stream = InMemoryRandomAccessStream()
    writer = DataWriter(stream)
    writer.write_bytes(png_bytes)
    await writer.store_async()
    await writer.flush_async()
    writer.detach_stream()
    stream.seek(0)
    decoder = await BitmapDecoder.create_async(stream)
    bitmap = await decoder.get_software_bitmap_async()
    engine = OcrEngine.try_create_from_language(Language("zh-Hans-CN"))
    result = await engine.recognize_async(bitmap)
    return [
        {
            "bbox": rectangle_bbox(line.words),
            "text": "".join(line.text.split()),
            "confidence": None,
        }
        for line in result.lines
        if line.text.strip()
    ]


def extract_source(
    record: dict[str, Any],
    output_root: str,
    max_pages: int | None,
    engine_name: str,
    render_scale: float,
    ocr_directory: str | None,
) -> dict[str, Any]:
    started = time.time()
    engine_directory = ocr_directory or (
        "ocr-windows" if engine_name == "windows" else "ocr"
    )
    output_dir = Path(output_root) / engine_directory / record["source_id"]
    output_dir.mkdir(parents=True, exist_ok=True)
    errors: list[dict[str, Any]] = []
    extracted = 0
    skipped = 0
    engine = get_ocr() if engine_name == "rapidocr" else None

    with fitz.open(record["absolute_path"]) as doc:
        page_limit = min(doc.page_count, max_pages) if max_pages else doc.page_count
        for page_index in range(page_limit):
            output_file = output_dir / f"page-{page_index + 1:04d}.json"
            if output_file.exists():
                skipped += 1
                continue
            try:
                page = doc.load_page(page_index)
                pix = page.get_pixmap(
                    matrix=fitz.Matrix(render_scale, render_scale),
                    alpha=False,
                    colorspace=fitz.csRGB,
                )
                if engine_name == "windows":
                    ocr_started = time.time()
                    lines = asyncio.run(windows_ocr(pix.tobytes("png")))
                    elapsed = [round(time.time() - ocr_started, 6)]
                    confidence = None
                else:
                    image = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3)
                    result, elapsed = engine(image)
                    lines = []
                    for item in result or []:
                        lines.append(
                            {
                                "bbox": normalize_bbox(item[0]),
                                "text": item[1].strip(),
                                "confidence": round(float(item[2]), 6),
                            }
                        )
                    confidence = (
                        round(sum(x["confidence"] for x in lines) / len(lines), 6) if lines else 0
                    )
                payload = {
                    "source_id": record["source_id"],
                    "page_number": page_index + 1,
                    "width": pix.width,
                    "height": pix.height,
                    "method": "windows_media_ocr" if engine_name == "windows" else "rapidocr_onnxruntime",
                    "render_scale": render_scale,
                    "average_confidence": confidence,
                    "lines": lines,
                    "plain_text": "\n".join(x["text"] for x in lines),
                    "engine_elapsed": elapsed,
                }
                temporary = output_file.with_suffix(".json.tmp")
                temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
                temporary.replace(output_file)
                extracted += 1
            except Exception as exc:
                errors.append({"page": page_index + 1, "error": repr(exc)})

    return {
        "source_id": record["source_id"],
        "file_name": record["file_name"],
        "page_count": record["page_count"],
        "extracted": extracted,
        "skipped": skipped,
        "errors": errors,
        "elapsed_seconds": round(time.time() - started, 2),
    }


def main() -> int:
    args = parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    manifest = build_manifest(args.source)
    (args.output / "sources.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    selected = manifest if args.all_pdfs else [item for item in manifest if item["canonical"]]
    if args.source_id:
        requested = set(args.source_id)
        selected = [item for item in selected if item["source_id"] in requested]

    print(f"Found {len(manifest)} PDFs; extracting {len(selected)} selected sources with {args.workers} workers.")
    summaries: list[dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        futures = {
            executor.submit(
                extract_source,
                item,
                str(args.output),
                args.max_pages,
                args.engine,
                args.render_scale,
                args.ocr_directory,
            ): item
            for item in selected
        }
        for completed, future in enumerate(as_completed(futures), start=1):
            source = futures[future]
            try:
                summary = future.result()
            except Exception as exc:
                summary = {
                    "source_id": source["source_id"],
                    "file_name": source["file_name"],
                    "page_count": source["page_count"],
                    "extracted": 0,
                    "skipped": 0,
                    "errors": [{"page": None, "error": repr(exc)}],
                    "elapsed_seconds": 0,
                }
            summaries.append(summary)
            print(
                f"[{completed}/{len(futures)}] {summary['file_name']} | "
                f"new={summary['extracted']} cached={summary['skipped']} errors={len(summary['errors'])}"
            )

    summaries.sort(key=lambda item: item["source_id"])
    extraction_summary = {
        "source_root": str(args.source),
        "engine": args.engine,
        "render_scale": args.render_scale,
        "ocr_directory": args.ocr_directory,
        "selected_sources": len(selected),
        "expected_pages": sum((item["page_count"] or 0) for item in selected),
        "new_pages": sum(item["extracted"] for item in summaries),
        "cached_pages": sum(item["skipped"] for item in summaries),
        "error_pages": sum(len(item["errors"]) for item in summaries),
        "sources": summaries,
    }
    (args.output / "extraction-summary.json").write_text(
        json.dumps(extraction_summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({key: value for key, value in extraction_summary.items() if key != "sources"}, ensure_ascii=False))
    return 0 if extraction_summary["error_pages"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
