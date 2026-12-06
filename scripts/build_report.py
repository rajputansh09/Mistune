"""Render REPORT.md to REPORT.pdf using markdown-it-py and a headless browser."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent.parent
CSS = """
@page { size: Letter; margin: 2cm 2cm; }
body { font-family: 'Times New Roman', Times, serif; font-size: 11pt; line-height: 1.25; }
h1 { font-size: 15pt; margin: 0 0 4pt; } h2 { font-size: 12.5pt; margin: 10pt 0 3pt; }
h3 { font-size: 11pt; margin: 8pt 0 2pt; } p, li { margin: 2pt 0; text-align: justify; }
ul, ol { margin: 2pt 0; padding-left: 16pt; }
table { border-collapse: collapse; width: 100%; font-size: 8.5pt; margin: 4pt 0; page-break-inside: auto; }
th, td { border: 0.5pt solid #777; padding: 1.5pt 3pt; vertical-align: top; text-align: left; }
th { background: #eee; } code { font-family: Menlo, Consolas, monospace; font-size: 8pt; }
pre { font-size: 8pt; margin: 3pt 0; } blockquote { margin: 3pt 0; padding-left: 8pt; border-left: 2pt solid #999; }
"""


def find_browser():
    candidates = ["chrome", "google-chrome", "chromium", "chromium-browser", "msedge", "microsoft-edge"]
    if sys.platform == "win32":
        for browser in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe"):
            candidates.extend(
                str(Path(os.environ[folder]) / browser)
                for folder in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")
                if os.environ.get(folder)
            )
    elif sys.platform == "darwin":
        candidates.append("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")

    for candidate in candidates:
        browser = shutil.which(candidate)
        if browser:
            return browser
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("chrome_path", nargs="?", help="path to Chrome, Chromium, or Edge")
    args = parser.parse_args()
    if args.chrome_path:
        browser = shutil.which(args.chrome_path)
        if not browser:
            parser.error(f"could not find the browser executable: {args.chrome_path}")
    else:
        browser = find_browser()
        if not browser:
            parser.error("could not find Chrome, Chromium, or Edge. Pass the browser executable path.")

    try:
        from markdown_it import MarkdownIt
    except ImportError:
        sys.exit(f'Markdown renderer unavailable. Run "{sys.executable}" -m pip install markdown-it-py.')

    report = ROOT / "REPORT.md"
    html_path = ROOT / "results" / "REPORT.html"
    pdf_path = ROOT / "REPORT.pdf"

    try:
        body = MarkdownIt("commonmark").enable("table").render(report.read_text(encoding="utf-8"))
        html_path.parent.mkdir(exist_ok=True)
        html_path.write_text(
            f"<!doctype html><meta charset='utf-8'><title>ECE 322 Report</title><style>{CSS}</style>{body}",
            encoding="utf-8",
        )

        with TemporaryDirectory(dir=ROOT, ignore_cleanup_errors=True) as temp_dir:
            temp_pdf = Path(temp_dir) / "REPORT.pdf"
            result = subprocess.run(
                [browser, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                 f"--user-data-dir={Path(temp_dir) / 'profile'}", f"--print-to-pdf={temp_pdf}",
                 html_path.as_uri()],
                capture_output=True, encoding="utf-8", errors="replace", timeout=60,
            )
            if result.returncode or not temp_pdf.is_file() or not temp_pdf.stat().st_size:
                details = result.stderr.strip()[-2000:]
                sys.exit(f"Browser could not create the PDF (exit code {result.returncode}).\n{details}".rstrip())
            temp_pdf.replace(pdf_path)
    except subprocess.TimeoutExpired:
        sys.exit("Browser timed out while creating the PDF.")
    except (OSError, UnicodeError) as error:
        sys.exit(f"Could not build the report: {error}")

    try:
        from pypdf import PdfReader
    except ImportError:
        print(f"Written {pdf_path} (install pypdf to count pages)")
    else:
        print(f"Written {pdf_path} ({len(PdfReader(pdf_path).pages)} pages)")


if __name__ == "__main__":
    main()
