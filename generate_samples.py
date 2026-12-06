"""Rebuild the logo and the sample PDF/PNG reports from demo_report.txt.

Already generated files are included. Rebuilding needs:  pip install reportlab
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).parent
SAMPLES = BASE / "sample_reports"


def find_font():
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
              "/System/Library/Fonts/Menlo.ttc", "/System/Library/Fonts/Supplemental/Courier New.ttf"):
        if Path(p).exists():
            return p
    raise SystemExit("No monospace font found.")


def logo():
    img = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((8, 8, 248, 248), radius=56, fill="#FFFFFF")
    d.rounded_rectangle((104, 48, 152, 208), radius=14, fill="#1565C0")
    d.rounded_rectangle((48, 104, 208, 152), radius=14, fill="#1565C0")
    d.line([(60, 128), (98, 128), (113, 100), (137, 160), (153, 128), (196, 128)], fill="#FFFFFF", width=9,
           joint="curve")
    (BASE / "assets").mkdir(exist_ok=True)
    img.save(BASE / "assets" / "logo.png")


def samples():
    lines = (SAMPLES / "demo_report.txt").read_text(encoding="utf-8").splitlines()
    path = find_font()
    font = ImageFont.truetype(path, 26)
    img = Image.new("RGB", (1500, 80 + 38 * len(lines)), "white")
    draw = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        draw.text((60, 40 + 38 * i), line, font=font, fill="black")
    img.save(SAMPLES / "demo_report.png")
    img.save(SAMPLES / "demo_report_scanned.pdf", resolution=180)

    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas
    pdfmetrics.registerFont(TTFont("Mono", path))
    pdf = canvas.Canvas(str(SAMPLES / "demo_report.pdf"), pagesize=A4)
    pdf.setFont("Mono", 9)
    y = A4[1] - 50
    for line in lines:
        pdf.drawString(40, y, line)
        y -= 14
    pdf.save()


if __name__ == "__main__":
    logo()
    samples()
    print("Logo and sample reports created.")
