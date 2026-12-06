"""Produce a physical-scale cutting sheet from the current assemblable trial."""

from pathlib import Path
from tempfile import NamedTemporaryFile
from xml.etree import ElementTree as ET

from bookmend.job import Job


def _element(parent, tag, **attributes):
    attrs = {name.replace("_", "-"): str(value) for name, value in attributes.items()}
    return ET.SubElement(parent, tag, attrs)


def _label(parent, x, y, content, size):
    _element(parent, "text", x=x, y=y, font_size=size).text = content


def make_sheet(job: Job) -> str:
    fit = job.preview()
    if not fit.ready:
        raise ValueError("Resolve the trial conflicts before cutting stock.")

    width = max(140, 16 + sum(max(37, part.width + 8) for part in fit.parts))
    height = 60 + max((part.length for part in fit.parts), default=10)
    svg = ET.Element("svg", {
        "xmlns": "http://www.w3.org/2000/svg",
        "width": f"{width}mm",
        "height": f"{height}mm",
        "viewBox": f"0 0 {width} {height}",
        "font-family": "sans-serif",
    })
    _label(svg, 8, 10, fit.survey.name + " · Repair blanks", 5)
    summary = f"Spine {fit.survey.height} mm axis / {fit.survey.contact_position(fit.survey.height):.0f} mm taped"
    if job.tension:
        summary += f" / {job.tension} tension"
    if job.reversible:
        summary += " / reversible interface"
    _label(svg, 8, 17, summary, 3)
    _label(svg, 8, 21, "Rectangles use each blank's own taped length; spine positions use the straight-rule axis.", 2.6)
    x = 8
    eta = lambda value: str(round(value, 1)) if isinstance(value, float) else str(value)
    for part in fit.parts:
        group = _element(svg, "g", id=part.key, data_cut_mm=eta(part.cut_mm), data_axis_mm=part.axis_length)
        _label(group, x, 30, f"{part.key} · {part.material.key}", 3)
        _label(group, x, 35, f"{part.start}–{part.end} mm axis · {part.length} mm taped", 2.6)
        _element(group, "rect", x=x, y=38, width=part.width, height=part.length,
                 fill="none", stroke="#172d2c", stroke_width="0.25")
        tip = x + part.width / 2
        end = 38 + part.length - 2
        _element(group, "path", d=f"M {tip} 40 V {end} m -1 -1 l 1 1 l 1 -1",
                 fill="none", stroke="#2d6d62", stroke_width="0.3")
        x += max(37, part.width + 8)
    y = height - 7
    _element(svg, "line", x1=8, y1=y, x2=28, y2=y, stroke="#172d2c", stroke_width="0.3")
    for x in (8, 28):
        _element(svg, "line", x1=x, x2=x, y1=y - 1, y2=y + 1, stroke="#172d2c", stroke_width="0.3")
    _label(svg, 31, y + 1, "20 mm · print at actual size", 3)
    ET.indent(svg)
    return ET.tostring(svg, encoding="unicode") + "\n"


def write_sheet(job: Job, destination: Path) -> None:
    content = make_sheet(job)
    temporary = None
    try:
        with NamedTemporaryFile(
            dir=destination.parent, prefix=".bookmend-", delete=False, mode="w", encoding="utf-8",
        ) as target:
            temporary = Path(target.name)
            target.write(content)
        temporary.replace(destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
