"""E02, E03 and E15: bounded local document, knowledge and image experiments."""
import io
import json
import re
import warnings
import zipfile
from xml.etree import ElementTree

from PIL import Image, ImageOps

from ..contracts.common import Lines, Page, Provenance, Slide, SourceReference
from ..contracts.concepts import ConceptSpec, ContentBlock
from .common import ExperimentError, run

MAX_PAGES = 50
MAX_TEXT = 200_000
MAX_PIXELS = 20_000_000
MAX_EXPANDED = 80_000_000
EXTRACT = {".pdf", ".pptx", ".docx", ".txt", ".md", ".png", ".jpg", ".jpeg", ".webp", ".bmp"}


def checked_zip(path):
    archive = zipfile.ZipFile(path)
    entries = archive.infolist()
    if (len(entries) > 2000 or sum(e.file_size for e in entries) > MAX_EXPANDED
            or any(e.file_size > max(1_000_000, e.compress_size * 200) for e in entries)):
        archive.close()
        raise ExperimentError("Document container exceeds expansion limits")
    return archive


def open_image(path):
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        try:
            image = Image.open(path)
            if image.width * image.height > MAX_PIXELS:
                image.close()
                raise ExperimentError("Image exceeds pixel limit")
            image.load()
            return image
        except (Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
            raise ExperimentError("Image exceeds pixel limit") from exc


def extract(request, context, publish, ocr_scans=False):
    blocks, images, limitations = [], [], []
    total = 0
    if not 1 <= len(request.payload.source_ids) <= 20:
        raise ExperimentError("Expected one to twenty source references")

    def add(text, ref):
        nonlocal total
        total += len(text)
        if total > MAX_TEXT:
            raise ExperimentError("Extracted text exceeds limit")
        if text.strip():
            blocks.append({"text": text, "source": ref.model_dump(mode="json")})

    for sid in request.payload.source_ids:
        path = context.source(sid)
        ext = path.suffix.lower()
        if ext not in EXTRACT:
            raise ExperimentError("Extraction format not supported", "unsupported_capability")
        ref = SourceReference(source_id=sid)
        if ext == ".pdf":
            from pypdf import PdfReader
            reader = PdfReader(path)
            if len(reader.pages) > MAX_PAGES:
                raise ExperimentError("Too many PDF pages")
            for number, page in enumerate(reader.pages, 1):
                text = page.extract_text() or ""
                add(text, SourceReference(source_id=sid, locator=Page(kind="page", number=number)))
                for item in page.images:
                    if len(images) >= 20:
                        raise ExperimentError("Embedded image limit exceeded")
                    with open_image(io.BytesIO(item.data)) as image:
                        out = context.destination("png")
                        image.convert("RGB").save(out)
                    images.append(publish(out, "image", "png", "image/png", sources=[
                        SourceReference(source_id=sid, locator=Page(kind="page", number=number))]))
                if not text.strip():
                    if ocr_scans:
                        import pypdfium2 as pdfium
                        with pdfium.PdfDocument(str(path)) as document:
                            raster_page = document[number-1]
                            width, height = raster_page.get_size()
                            scale = min(2, (4_000_000 / max(1, width*height)) ** 0.5)
                            bitmap = raster_page.render(scale=scale)
                            buffer = io.BytesIO()
                            bitmap.to_pil().save(buffer, format="PNG")
                            bitmap.close()
                            raster_page.close()
                        buffer.seek(0)
                        add(ocr(buffer), SourceReference(source_id=sid, locator=Page(kind="page", number=number)))
                        limitations.append(f"{sid} page {number}: OCR text may contain recognition errors")
                    else:
                        limitations.append(f"{sid} page {number}: no text layer; may be scanned")
        elif ext == ".pptx":
            from pptx import Presentation
            with checked_zip(path):
                pass
            deck = Presentation(path)
            if len(deck.slides) > MAX_PAGES:
                raise ExperimentError("Too many slides")
            for number, slide in enumerate(deck.slides, 1):
                texts = []
                for shape in slide.shapes:
                    if shape.has_text_frame:
                        texts.append(shape.text)
                    if shape.shape_type == 13:
                        blob = shape.image.blob
                        if len(blob) > 10_000_000 or len(images) >= 20:
                            raise ExperimentError("Embedded image limit exceeded")
                        out = context.destination("png")
                        with open_image(io.BytesIO(blob)) as image:
                            image.convert("RGB").save(out)
                        images.append(publish(out, "image", "png", "image/png", sources=[
                            SourceReference(source_id=sid, locator=Slide(kind="slide", number=number))]))
                add("\n".join(texts), SourceReference(source_id=sid, locator=Slide(kind="slide", number=number)))
        elif ext == ".docx":
            with checked_zip(path) as archive:
                xml = archive.read("word/document.xml")
            root = ElementTree.fromstring(xml)
            ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
            paragraphs = ["".join(p.itertext()) for p in root.findall(".//w:p", ns)]
            add("\n".join(paragraphs), ref)
            limitations.append("Word paragraphs only; layout, tables and embedded objects may differ")
        elif ext in {".txt", ".md"}:
            with path.open("rb") as stream:
                raw = stream.read(MAX_TEXT*4+1)
            if len(raw) > MAX_TEXT*4:
                raise ExperimentError("Text exceeds limit")
            text = raw.decode("utf-8")
            if len(text) > MAX_TEXT:
                raise ExperimentError("Text exceeds limit")
            if ext == ".md":
                from markdown_it import MarkdownIt
                MarkdownIt("commonmark").parse(text)
            add(text, ref)
        else:
            with open_image(path) as image:
                limitations.append(f"{sid}: image {image.format} {image.width}x{image.height}")
            if ocr_scans:
                add(ocr(path), ref)
                limitations.append("OCR text may contain recognition errors")
    return {"blocks": blocks, "embedded_asset_ids": images, "limitations": limitations}


def ocr(path, executable="tesseract"):
    """Explicit local OCR of a bounded raster; never execute document content."""
    import subprocess
    with open_image(path) as image:
        buffer = io.BytesIO()
        image.convert("RGB").save(buffer, format="PNG")
    try:
        result = subprocess.run([executable, "stdin", "stdout"], input=buffer.getvalue(),
                                capture_output=True, timeout=30, check=True)
    except FileNotFoundError as exc:
        raise ExperimentError("Tesseract is unavailable", "missing_dependency") from exc
    if len(result.stdout) > MAX_TEXT * 4:
        raise ExperimentError("OCR output exceeds limit")
    return result.stdout.decode("utf-8").strip()


def multimodal(request, context, ocr_scans=False):
    return run(request, context, "source_inventory",
               lambda req, ctx, publish: extract(req, ctx, publish, ocr_scans))


def knowledge(request, context, concepts: list[ConceptSpec], blocks, query=""):
    def operation(req, ctx, publish):
        ids = {c.concept_id for c in concepts}
        if len(ids) != len(concepts):
            raise ExperimentError("Duplicate concept identifiers")
        for concept in concepts:
            if not set(concept.prerequisites + concept.dependencies + concept.related_concepts) <= ids:
                raise ExperimentError("Unresolved concept relationship")
        sources = set(req.payload.source_ids)
        sections = []
        for block in blocks:
            ref = SourceReference.model_validate(block["source"])
            if ref.source_id not in sources:
                raise ExperimentError("Unknown source reference")
            for part in re.split(r"(?m)(?=^#{1,6} )", block["text"]):
                if part.strip():
                    sections.append({"text": part, "source": ref.model_dump(mode="json")})
        terms = set(re.findall(r"\w+", query.casefold()))
        hits = [s for s in sections if terms and terms <= set(re.findall(r"\w+", s["text"].casefold()))]
        return {"concepts": [c.model_dump(mode="json") for c in concepts], "sections": sections,
                "matches": hits, "source_catalog": sorted(sources)}
    return run(request, context, "knowledge_index", operation)


def source_asset(request, context, source_id, size=None, crop=None, format="png"):
    def operation(req, ctx, publish):
        if source_id not in req.payload.source_ids or format not in {"png", "jpeg", "webp"}:
            raise ExperimentError("Invalid image source or format")
        path = ctx.source(source_id)
        with open_image(path) as image:
            original = {"width": image.width, "height": image.height, "format": image.format}
            result = ImageOps.exif_transpose(image).copy()
        if crop is not None:
            if (len(crop) != 4 or any(type(v) is not int for v in crop)
                    or not 0 <= crop[0] < crop[2] <= result.width
                    or not 0 <= crop[1] < crop[3] <= result.height):
                raise ExperimentError("Invalid crop rectangle")
            result = result.crop(tuple(crop))
        if size is not None:
            if len(size) != 2 or any(type(v) is not int or not 1 <= v <= 4096 for v in size):
                raise ExperimentError("Invalid target dimensions")
            result.thumbnail(tuple(size), Image.Resampling.LANCZOS)
        if format == "jpeg":
            result = result.convert("RGB")
        out = ctx.destination("jpg" if format == "jpeg" else format)
        result.save(out, format=format.upper())
        aid = publish(out, "image", format, "image/" + format,
                      {"width": result.width, "height": result.height}, [SourceReference(source_id=source_id)])
        return {"source_id": source_id, "original": original, "derived_asset_id": aid,
                "width": result.width, "height": result.height}
    return run(request, context, "source_asset_specification", operation)
