# PDF Slide Deduplicator / PDF 幻灯片去重工具

Clean up PPT-exported PDFs that contain many transition frames.  
清理由 PPT 导出的 PDF 中大量“过程页/过渡页”。

The script reads the page number text at the bottom-right (for example, `1 / 113`), and for repeated page numbers keeps only the last occurrence.  
脚本会读取右下角页码文本（例如 `1 / 113`），同页码只保留最后一页。

## 中文说明

### 1. 解决的问题
从 PPT 转 PDF 后，经常会出现同一逻辑页被拆成多页动画过程页，导致 PDF 页数远多于实际课件页数。本工具按右下角页码去重，得到更适合复习的版本。

### 2. 识别规则
当前默认识别模式是 `X / Y`（`X`、`Y` 为数字，空格可有可无），例如：
- `1 / 113`
- `1/113`
- `001 / 113`

注意：
- 程序不是只识别 `1 / 113` 这个固定值，而是识别所有 `数字/数字` 形式。
- 去重时使用前面的 `X` 作为逻辑页码。

### 3. 算法流程
1. 收集输入 PDF 文件（可单文件、目录、递归目录）。
2. 对每一页取右下角区域（宽度后 35%，高度后 22%）。
3. 用 PyMuPDF 提取该区域文本并匹配页码模式。
4. 若页码重复，持续覆盖索引，最终只保留最后一次出现的页面。
5. 对未识别页码的页面，默认全部保留（避免误删）。
6. 用 pypdf 按保留索引重组新 PDF，输出到 `processed` 目录。

### 4. CPU / GPU
当前实现是纯文本解析流程：
- PyMuPDF 提取文本
- 正则匹配页码
- pypdf 重写 PDF

不使用 OCR、Torch、CUDA，所以是 CPU 运行。

### 5. 安装
```bash
python -m pip install -r requirements.txt
```

### 6. 使用
在项目目录下执行：

```bash
# 处理当前目录下所有 PDF（默认输出到 ./processed）
python process_pdf.py

# 处理单个 PDF
python process_pdf.py "C:/path/to/file.pdf"

# 处理目录（仅当前层）
python process_pdf.py "C:/path/to/folder"

# 处理目录并递归子目录
python process_pdf.py "C:/path/to/folder" --recursive

# 指定输出目录
python process_pdf.py "C:/path/to/file.pdf" --output-dir "C:/path/to/output"
```

### 7. 输出文件
输出文件名格式：`原文件名_dedup.pdf`  
默认输出目录：`./processed`

### 8. 已知限制与可调参数
- 若页码不是可提取文本（例如被转成矢量图形），可能无法识别，该页会被保留。
- 若页码不在右下角，识别率会下降。
- 可在 `process_pdf.py` 中调整：
  - `PAGE_PATTERN`：页码匹配规则
  - `BOTTOM_RIGHT_WIDTH_RATIO`、`BOTTOM_RIGHT_HEIGHT_RATIO`：右下角裁剪区域

---

## English

### 1. Problem It Solves
When PowerPoint is exported to PDF, animation/transition frames are often saved as separate pages. This makes the PDF much longer than the real slide deck. This tool deduplicates pages by slide number shown at the bottom-right.

### 2. Page Number Pattern
Default pattern is `X / Y` (`X` and `Y` are digits, spaces optional), e.g.:
- `1 / 113`
- `1/113`
- `001 / 113`

Notes:
- It is not hardcoded to `1 / 113`; it matches any `digits/digits` pattern.
- Deduplication key is `X` (the current slide number).

### 3. How the Algorithm Works
1. Collect input PDFs (single file, directory, or recursive directory).
2. For each page, clip the bottom-right area (last 35% width, last 22% height).
3. Extract text from that area using PyMuPDF and match page number via regex.
4. For duplicate numbers, keep overwriting index so the final one is the last occurrence.
5. Keep all unnumbered pages to avoid accidental deletion.
6. Rebuild output PDF with pypdf and save to `processed`.

### 4. CPU or GPU?
This implementation runs on CPU only:
- Text extraction via PyMuPDF
- Regex parsing
- PDF writing via pypdf

No OCR, no Torch, no CUDA.

### 5. Installation
```bash
python -m pip install -r requirements.txt
```

### 6. Usage
Run from project root:

```bash
# Process all PDFs in current folder (default output: ./processed)
python process_pdf.py

# Process a single PDF
python process_pdf.py "C:/path/to/file.pdf"

# Process a directory (non-recursive)
python process_pdf.py "C:/path/to/folder"

# Process a directory recursively
python process_pdf.py "C:/path/to/folder" --recursive

# Specify output directory
python process_pdf.py "C:/path/to/file.pdf" --output-dir "C:/path/to/output"
```

### 7. Output
Output naming: `input_filename_dedup.pdf`  
Default output directory: `./processed`

### 8. Limitations and Tuning
- If page labels are not real text (for example, converted to vector graphics), detection may fail and those pages are kept.
- If labels are not near the bottom-right corner, detection may drop.
- You can tune in `process_pdf.py`:
  - `PAGE_PATTERN`
  - `BOTTOM_RIGHT_WIDTH_RATIO`, `BOTTOM_RIGHT_HEIGHT_RATIO`
