"""Native Word equations (Office Math, OMML) from LaTeX, for python-docx builders.

Route: LaTeX -> MathML (latex2mathml) -> OMML (Microsoft's MML2OMML.XSL, applied with lxml).
Every function raises on any failure; there is no plain-text or image fallback.

Prerequisites (the builder's Python environment): python-docx, lxml, latex2mathml, and the file
MML2OMML.XSL from an installed Microsoft Office (standard path, or the environment variable
MML2OMML_XSL pointing at it).

Use:
    from word_equations import add_display_equation, add_inline_equation, verify_docx_equations
    add_display_equation(doc, r"\hat{y}_i = \sum_{j=1}^{3} \beta_j x_{ij}", number=1)
    p = doc.add_paragraph("The mean velocity ")
    add_inline_equation(p, r"x_1")
    p.add_run(" was used.")
    doc.save(out)
    verify_docx_equations(out, n_display=1, n_inline=1)
"""
import copy
import os
import re
import zipfile
from functools import lru_cache

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm
from lxml import etree

M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_XSL_NAME = "MML2OMML.XSL"
_OFFICE_ROOTS = (
    r"C:\Program Files\Microsoft Office",
    r"C:\Program Files (x86)\Microsoft Office",
)


class EquationError(RuntimeError):
    pass


@lru_cache(maxsize=1)
def _xslt():
    path = os.environ.get("MML2OMML_XSL")
    if not path:
        for root in _OFFICE_ROOTS:
            for dirpath, _dirs, files in os.walk(root):
                if _XSL_NAME in files:
                    path = os.path.join(dirpath, _XSL_NAME)
                    break
            if path:
                break
    if not path or not os.path.isfile(path):
        raise EquationError(f"{_XSL_NAME} not found: install Microsoft Office or set MML2OMML_XSL")
    return etree.XSLT(etree.parse(path))


def latex_to_omml(latex):
    """Return one m:oMath element for the LaTeX string, or raise EquationError."""
    if not latex or not latex.strip():
        raise EquationError("empty equation")
    try:
        import latex2mathml.converter as conv
    except ImportError as e:
        raise EquationError("package latex2mathml is missing (pip install latex2mathml)") from e
    try:
        mathml = conv.convert(latex)
    except Exception as e:
        raise EquationError(f"LaTeX not converted: {latex!r}: {e}") from e
    try:
        out = _xslt()(etree.fromstring(mathml.encode("utf-8")))
    except etree.LxmlError as e:
        raise EquationError(f"MathML not converted to OMML: {latex!r}: {e}") from e
    root = out.getroot()
    if root is None:
        raise EquationError(f"empty OMML for {latex!r}")
    omath = root if root.tag == f"{{{M_NS}}}oMath" else root.find(f".//{{{M_NS}}}oMath")
    if omath is None:
        raise EquationError(f"no m:oMath produced for {latex!r}")
    text = "".join(omath.itertext())
    if "\\" in text or "{" in text or "}" in text:
        raise EquationError(f"unconverted LaTeX left in the equation: {latex!r} -> {text!r}")
    if not text.strip():
        raise EquationError(f"equation has no content: {latex!r}")
    return copy.deepcopy(omath)


def add_inline_equation(paragraph, latex):
    """Append an inline native equation (m:oMath) at the end of the paragraph."""
    paragraph._p.append(latex_to_omml(latex))
    return paragraph


def _no_borders(table):
    tblPr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        b = OxmlElement(f"w:{side}")
        b.set(qn("w:val"), "nil")
        borders.append(b)
    tblPr.append(borders)


def add_display_equation(doc, latex, number=None, width_mm=166, number_mm=16):
    """Add a display equation. With a number: a borderless 3-column table, equation centred in
    the middle cell as m:oMathPara, "(n)" right-aligned in the last cell. Without: a centred
    m:oMathPara paragraph. width_mm is the text width of the page."""
    omath = latex_to_omml(latex)
    para = OxmlElement("m:oMathPara")
    para.append(omath)
    if number is None:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p._p.append(para)
        return p
    t = doc.add_table(rows=1, cols=3)
    t.autofit = False
    _no_borders(t)
    widths = (number_mm, width_mm - 2 * number_mm, number_mm)
    for cell, w in zip(t.rows[0].cells, widths):
        cell.width = Mm(w)
    mid = t.rows[0].cells[1].paragraphs[0]
    mid.alignment = WD_ALIGN_PARAGRAPH.CENTER
    mid._p.append(para)
    num = t.rows[0].cells[2].paragraphs[0]
    num.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    num.add_run(f"({number})")
    return t


def omml_text(omath):
    """Plain reading of one m:oMath, for number and banned-token checks done outside the OMML."""
    return "".join(omath.itertext())


def verify_docx_equations(path, n_display, n_inline):
    """Raise unless the saved docx holds exactly n_display m:oMathPara and n_inline further
    m:oMath, each with real structure, and no paragraph that looks like a plain-text equation."""
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml")
    root = etree.fromstring(xml)
    ns = {"m": M_NS, "w": W_NS}
    disp = root.xpath("//m:oMathPara", namespaces=ns)
    allm = root.xpath("//m:oMath", namespaces=ns)
    if len(disp) != n_display:
        raise EquationError(f"{len(disp)} display equations in the file, expected {n_display}")
    if len(allm) - len(disp) != n_inline:
        raise EquationError(f"{len(allm) - len(disp)} inline equations in the file, expected {n_inline}")
    for om in allm:
        if not om.xpath(".//m:r", namespaces=ns):
            raise EquationError("an m:oMath holds no math run")
    # plain-text equation: a w:t (outside any OMML) with an = sign between symbols, or a LaTeX command
    for t in root.xpath("//w:t[not(ancestor::m:oMath)]", namespaces=ns):
        s = t.text or ""
        if re.search(r"\[A-Za-z]+|[A-Za-z0-9\)\]]\s*=\s*[A-Za-z0-9\(\-]", s) and len(s) < 220 and re.search(r"[A-Za-z]\s*=", s):
            raise EquationError(f"plain-text equation in the document body: {s[:80]!r}")
    return len(disp), len(allm) - len(disp)
