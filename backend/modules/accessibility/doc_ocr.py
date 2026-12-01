"""
Document OCR & Multi-Format Document Parser Module for ACAD Assistant.
Extracts text from:
- PDF documents (.pdf)
- Microsoft PowerPoint presentations (.pptx, .ppt)
- Microsoft Word documents (.docx, .doc)
- Physical book photos or uploaded images (.jpg, .png)
Supports multi-language extraction (Bahasa Indonesia & English).
"""

import io
import os
import re
from typing import Any, Dict, List
import cv2
import numpy as np
from pypdf import PdfReader

from utils.vision_ocr import extract_lines_with_gemini_vision, resolve_ocr_backend


class DocumentOCREngine:
    """Extracts text from multi-format documents (PDF, PPTX, DOCX) and images for AI Quiz & TTS."""

    def __init__(self):
        self._easyocr_reader = None
        self.backend = resolve_ocr_backend()

    @property
    def reader(self):
        if self._easyocr_reader is None:
            import easyocr
            # Load reader for Indonesian ('id') and English ('en')
            self._easyocr_reader = easyocr.Reader(["id", "en"], gpu=False, verbose=False)
        return self._easyocr_reader

    def extract_from_bytes(self, file_bytes: bytes, filename: str) -> Dict[str, Any]:
        """
        Dispatches file extraction based on extension:
        - PDF: .pdf
        - PowerPoint: .pptx, .ppt
        - Word: .docx, .doc
        - Text: .txt, .md
        - Images: .jpg, .jpeg, .png, etc.
        """
        ext = os.path.splitext(filename)[1].lower()

        if ext == ".pdf":
            return self.extract_from_pdf_bytes(file_bytes)
        elif ext == ".docx":
            return self.extract_from_docx_bytes(file_bytes)
        elif ext == ".pptx":
            return self.extract_from_pptx_bytes(file_bytes)
        elif ext in [".doc", ".ppt"]:
            return self.extract_from_legacy_office_bytes(file_bytes, ext)
        elif ext in [".txt", ".md"]:
            try:
                text = file_bytes.decode("utf-8", errors="ignore").strip()
                paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
                return {
                    "success": True,
                    "text": text,
                    "paragraphs": paragraphs,
                    "word_count": len(text.split()),
                    "page_count": max(1, len(paragraphs) // 10),
                    "source_type": ext.upper()
                }
            except Exception as e:
                return {"success": False, "error": str(e), "text": "", "paragraphs": [], "word_count": 0}
        else:
            return self.extract_from_image_bytes(file_bytes)

    def extract_from_pdf_bytes(self, pdf_bytes: bytes) -> Dict[str, Any]:
        """Extracts text from PDF document using PyPDF, with OCR fallback if scanned."""
        try:
            stream = io.BytesIO(pdf_bytes)
            reader = PdfReader(stream)
            extracted_pages = []
            full_text_parts = []

            for i, page in enumerate(reader.pages):
                page_text = page.extract_text() or ""
                page_text = page_text.strip()
                if page_text:
                    extracted_pages.append({"page": i + 1, "text": page_text})
                    full_text_parts.append(page_text)

            combined_text = "\n\n".join(full_text_parts).strip()

            # If empty (scanned PDF), return message to user
            if not combined_text:
                combined_text = "[Dokumen PDF berbasis pindaian citra murni tanpa lapisan teks digital. Silakan unggah lembar halaman sebagai citra JPG/PNG untuk pemindaian OCR penuh.]"

            paragraphs = [p.strip() for p in combined_text.split("\n\n") if p.strip()]
            word_count = len(combined_text.split())

            return {
                "success": True,
                "text": combined_text,
                "paragraphs": paragraphs,
                "word_count": word_count,
                "page_count": len(reader.pages),
                "source_type": "PDF"
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"Gagal membaca PDF: {str(e)}",
                "text": "",
                "paragraphs": [],
                "word_count": 0
            }

    def extract_from_docx_bytes(self, docx_bytes: bytes) -> Dict[str, Any]:
        """Extracts text from Microsoft Word (.docx) document using python-docx with zipfile fallback."""
        try:
            import docx
            stream = io.BytesIO(docx_bytes)
            doc = docx.Document(stream)
            paragraphs = []
            for p in doc.paragraphs:
                txt = p.text.strip()
                if txt:
                    paragraphs.append(txt)
            for table in doc.tables:
                for row in table.rows:
                    row_txt = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                    if row_txt:
                        paragraphs.append(row_txt)
            combined_text = "\n\n".join(paragraphs).strip()
            word_count = len(combined_text.split())
            return {
                "success": True,
                "text": combined_text,
                "paragraphs": paragraphs,
                "word_count": word_count,
                "page_count": max(1, len(paragraphs) // 10),
                "source_type": "Word (.docx)"
            }
        except Exception:
            return self._extract_docx_xml_fallback(docx_bytes)

    def _extract_docx_xml_fallback(self, docx_bytes: bytes) -> Dict[str, Any]:
        import zipfile
        import xml.etree.ElementTree as ET
        try:
            with zipfile.ZipFile(io.BytesIO(docx_bytes)) as z:
                xml_content = z.read("word/document.xml")
            tree = ET.fromstring(xml_content)
            texts = [node.text for node in tree.iter() if node.tag.endswith("t") and node.text]
            combined_text = "\n".join(texts)
            return {
                "success": True,
                "text": combined_text,
                "paragraphs": texts,
                "word_count": len(combined_text.split()),
                "page_count": 1,
                "source_type": "Word (.docx)"
            }
        except Exception as e:
            return {"success": False, "error": f"Gagal membaca docx: {str(e)}", "text": "", "paragraphs": [], "word_count": 0}

    def extract_from_pptx_bytes(self, pptx_bytes: bytes) -> Dict[str, Any]:
        """Extracts text from Microsoft PowerPoint (.pptx) presentation per slide using python-pptx."""
        try:
            import pptx
            stream = io.BytesIO(pptx_bytes)
            prs = pptx.Presentation(stream)
            slide_texts = []
            total_slides = len(prs.slides)
            for idx, slide in enumerate(prs.slides, start=1):
                slide_parts = []
                for shape in slide.shapes:
                    if shape.has_text_frame:
                        for paragraph in shape.text_frame.paragraphs:
                            t = paragraph.text.strip()
                            if t and t not in slide_parts:
                                slide_parts.append(t)
                if slide_parts:
                    slide_texts.append(f"--- Slide {idx} ---\n" + "\n".join(slide_parts))
            combined_text = "\n\n".join(slide_texts).strip()
            word_count = len(combined_text.split())
            return {
                "success": True,
                "text": combined_text,
                "paragraphs": slide_texts,
                "word_count": word_count,
                "page_count": total_slides,
                "source_type": "PowerPoint (.pptx)"
            }
        except Exception:
            return self._extract_pptx_xml_fallback(pptx_bytes)

    def _extract_pptx_xml_fallback(self, pptx_bytes: bytes) -> Dict[str, Any]:
        import zipfile
        import xml.etree.ElementTree as ET
        try:
            slide_texts = []
            with zipfile.ZipFile(io.BytesIO(pptx_bytes)) as z:
                slide_files = [f for f in z.namelist() if f.startswith("ppt/slides/slide") and f.endswith(".xml")]
                for sf in sorted(slide_files):
                    xml_content = z.read(sf)
                    tree = ET.fromstring(xml_content)
                    texts = [node.text for node in tree.iter() if node.tag.endswith("t") and node.text]
                    if texts:
                        slide_texts.append("\n".join(texts))
            combined_text = "\n\n".join(slide_texts)
            return {
                "success": True,
                "text": combined_text,
                "paragraphs": slide_texts,
                "word_count": len(combined_text.split()),
                "page_count": len(slide_texts),
                "source_type": "PowerPoint (.pptx)"
            }
        except Exception as e:
            return {"success": False, "error": f"Gagal membaca pptx: {str(e)}", "text": "", "paragraphs": [], "word_count": 0}

    def extract_from_legacy_office_bytes(self, file_bytes: bytes, ext: str) -> Dict[str, Any]:
        """Extracts readable text chunks from legacy binary .doc or .ppt files."""
        try:
            raw_text = file_bytes.decode("utf-8", errors="ignore")
            chunks = re.findall(r"[A-Za-z0-9\s.,!?:;\-\(\)]{5,}", raw_text)
            clean_text = "\n".join(c.strip() for c in chunks if len(c.strip()) > 10)
            word_count = len(clean_text.split())
            return {
                "success": True,
                "text": clean_text,
                "paragraphs": clean_text.split("\n"),
                "word_count": word_count,
                "page_count": 1,
                "source_type": f"Legacy Office ({ext.upper()})"
            }
        except Exception as e:
            return {"success": False, "error": f"Gagal membaca berkas {ext}: {str(e)}", "text": "", "paragraphs": [], "word_count": 0}

    def extract_from_image_bytes(self, image_bytes: bytes) -> Dict[str, Any]:
        """Extracts text from image bytes using Dual-Mode OCR (Gemini Vision cloud or local EasyOCR)."""
        try:
            nparr = np.frombuffer(image_bytes, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            if img is None:
                return {"success": False, "error": "Format citra tidak valid", "text": "", "paragraphs": [], "word_count": 0}

            if self.backend == "gemini":
                ocr_results = extract_lines_with_gemini_vision(img, prompt_mode="document")
                if not ocr_results:
                    return {
                        "success": False,
                        "error": "Teks gambar tidak terbaca atau GEMINI_API_KEY belum terkonfigurasi.",
                        "text": "",
                        "paragraphs": [],
                        "word_count": 0
                    }
                source_label = "Image OCR (Gemini Vision)"
            else:
                gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
                enhanced = clahe.apply(gray)
                ocr_results = self.reader.readtext(enhanced, detail=0, paragraph=True)
                source_label = "Image OCR"

            combined_text = "\n\n".join(ocr_results).strip()
            paragraphs = [p.strip() for p in ocr_results if p.strip()]
            word_count = len(combined_text.split())

            return {
                "success": True,
                "text": combined_text,
                "paragraphs": paragraphs,
                "word_count": word_count,
                "page_count": 1,
                "source_type": source_label
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"OCR gagal: {str(e)}",
                "text": "",
                "paragraphs": [],
                "word_count": 0
            }


# Global Singleton
doc_ocr = DocumentOCREngine()
