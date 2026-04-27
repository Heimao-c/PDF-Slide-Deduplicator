import argparse
import re
from dataclasses import dataclass
from pathlib import Path

import fitz
from pypdf import PdfReader, PdfWriter

PAGE_PATTERN = re.compile(r"(\d+)\s*/\s*(\d+)")
BOTTOM_RIGHT_WIDTH_RATIO = 0.35
BOTTOM_RIGHT_HEIGHT_RATIO = 0.22


@dataclass
class DedupResult:
    input_pdf: Path
    output_pdf: Path
    total_pages: int
    kept_pages: int
    removed_pages: int
    recognized_page_numbers: int
    unnumbered_pages: int


def _normalize_text(text: str) -> str:
    return " ".join(text.replace("\n", " ").split())


def extract_page_number(page: fitz.Page) -> int | None:
    """从页面右下角文本中提取形如 "1 / 113" 的页码。"""
    rect = page.rect
    x0 = rect.x0 + rect.width * (1 - BOTTOM_RIGHT_WIDTH_RATIO)
    y0 = rect.y0 + rect.height * (1 - BOTTOM_RIGHT_HEIGHT_RATIO)
    clip = fitz.Rect(x0, y0, rect.x1, rect.y1)

    raw_text = page.get_text("text", clip=clip)
    text = _normalize_text(raw_text if isinstance(raw_text, str) else "")
    match = PAGE_PATTERN.search(text)
    if match:
        return int(match.group(1))

    # 回退方案：提取右下角单词再拼接，处理个别PDF的换行切分问题。
    raw_words = page.get_text("words")
    bottom_right_words: list[tuple[float, float, str]] = []

    if isinstance(raw_words, list):
        for item in raw_words:
            if not isinstance(item, (list, tuple)) or len(item) < 5:
                continue
            if not isinstance(item[0], (int, float)) or not isinstance(item[1], (int, float)):
                continue
            if not isinstance(item[4], str):
                continue

            word_x = float(item[0])
            word_y = float(item[1])
            if word_x >= clip.x0 and word_y >= clip.y0:
                bottom_right_words.append((word_x, word_y, item[4]))

    bottom_right_words.sort(key=lambda item: (round(item[1], 1), item[0]))
    fallback_text = _normalize_text(" ".join(word[2] for word in bottom_right_words))
    match = PAGE_PATTERN.search(fallback_text)
    if match:
        return int(match.group(1))

    return None


def collect_input_pdfs(input_args: list[str], default_dir: Path, output_dir: Path, recursive: bool) -> list[Path]:
    candidates: list[Path] = []

    if not input_args:
        candidates = sorted(default_dir.glob("*.pdf"))
    else:
        for raw_path in input_args:
            path = Path(raw_path).expanduser()
            if path.is_file() and path.suffix.lower() == ".pdf":
                candidates.append(path)
                continue

            if path.is_dir():
                pattern = "**/*.pdf" if recursive else "*.pdf"
                candidates.extend(sorted(path.glob(pattern)))
                continue

            print(f"跳过无效输入: {raw_path}")

    resolved_output_dir = output_dir.resolve()
    unique_files: list[Path] = []
    seen: set[Path] = set()

    for pdf_path in candidates:
        resolved_path = pdf_path.resolve()
        if resolved_output_dir in resolved_path.parents:
            continue
        if resolved_path in seen:
            continue
        seen.add(resolved_path)
        unique_files.append(resolved_path)

    return unique_files


def deduplicate_pdf(input_pdf: Path, output_dir: Path) -> DedupResult:
    output_dir.mkdir(parents=True, exist_ok=True)
    output_pdf = output_dir / f"{input_pdf.stem}_dedup.pdf"

    if output_pdf.resolve() == input_pdf.resolve():
        raise ValueError("输出文件不能与输入文件相同")

    with fitz.open(str(input_pdf)) as doc:
        total_pages = doc.page_count
        unnumbered_pages: list[int] = []
        last_page_index_by_page_number: dict[int, int] = {}

        for page_index in range(total_pages):
            page_number = extract_page_number(doc[page_index])
            if page_number is None:
                unnumbered_pages.append(page_index)
            else:
                # 相同页码不断覆盖，最终保留最后出现的一页。
                last_page_index_by_page_number[page_number] = page_index

    pages_to_keep = sorted(unnumbered_pages + list(last_page_index_by_page_number.values()))

    reader = PdfReader(str(input_pdf))
    writer = PdfWriter()
    for page_index in pages_to_keep:
        writer.add_page(reader.pages[page_index])

    with output_pdf.open("wb") as file_obj:
        writer.write(file_obj)

    return DedupResult(
        input_pdf=input_pdf,
        output_pdf=output_pdf,
        total_pages=total_pages,
        kept_pages=len(pages_to_keep),
        removed_pages=total_pages - len(pages_to_keep),
        recognized_page_numbers=len(last_page_index_by_page_number),
        unnumbered_pages=len(unnumbered_pages),
    )


def main() -> None:
    workspace_dir = Path(__file__).resolve().parent
    default_output_dir = workspace_dir / "processed"

    parser = argparse.ArgumentParser(
        description="识别PDF右下角页码(如 1 / 113)，同页码仅保留最后一页。"
    )
    parser.add_argument(
        "inputs",
        nargs="*",
        help="要处理的PDF文件或目录。省略时默认处理当前目录下全部PDF。",
    )
    parser.add_argument(
        "--output-dir",
        default=str(default_output_dir),
        help="输出目录，默认是脚本目录下的 processed 文件夹。",
    )
    parser.add_argument(
        "--recursive",
        action="store_true",
        help="当输入为目录时，递归处理子目录中的PDF。",
    )
    args = parser.parse_args()

    output_dir = Path(args.output_dir).expanduser()
    input_pdfs = collect_input_pdfs(args.inputs, workspace_dir, output_dir, args.recursive)

    if not input_pdfs:
        print("未找到可处理的PDF文件。")
        return

    print(f"找到 {len(input_pdfs)} 个PDF，开始处理...\n")
    succeeded = 0

    for index, input_pdf in enumerate(input_pdfs, start=1):
        print(f"[{index}/{len(input_pdfs)}] {input_pdf.name}")
        try:
            result = deduplicate_pdf(input_pdf, output_dir)
            print(f"  原始页数: {result.total_pages}")
            print(f"  保留页数: {result.kept_pages}")
            print(f"  删除页数: {result.removed_pages}")
            print(f"  识别到页码数量: {result.recognized_page_numbers}")
            print(f"  未识别页数: {result.unnumbered_pages}")
            print(f"  输出文件: {result.output_pdf}\n")
            succeeded += 1
        except Exception as exc:
            print(f"  处理失败: {exc}\n")

    print(f"完成：成功 {succeeded}/{len(input_pdfs)} 个文件。")


if __name__ == "__main__":
    main()
