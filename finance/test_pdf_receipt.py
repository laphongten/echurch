"""Validation gate regression; no PDF is exposed by the upload endpoints yet."""
from io import BytesIO

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase
from pypdf import PdfWriter
from pypdf.generic import NameObject, DictionaryObject, TextStringObject

from .pdf_receipt import validate_pdf, PDF_MAX_BYTES


def pdf_bytes(*, active=False, encrypted=False):
    writer=PdfWriter()
    writer.add_blank_page(width=300,height=400)
    if active:
        writer._root_object[NameObject("/OpenAction")]=DictionaryObject({
            NameObject("/S"):NameObject("/JavaScript"),
            NameObject("/JS"):TextStringObject("fixture")})
    if encrypted:
        writer.encrypt("fixture")
    buffer=BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def upload(blob,name="receipt.pdf",kind="application/pdf"):
    return SimpleUploadedFile(name,blob,content_type=kind)


class PDFReceiptValidationTests(SimpleTestCase):
    def test_static_pdf(self):
        blob=pdf_bytes()
        self.assertEqual(validate_pdf(upload(blob)),blob)

    def test_unsafe_or_invalid_pdf(self):
        for blob in (pdf_bytes(active=True),pdf_bytes(encrypted=True),
                     b"%PDF-1.4\ninvalid\n%%EOF",pdf_bytes()+b"trailing",
                     pdf_bytes()+b"\n%%EOF"):
            with self.subTest(size=len(blob)),self.assertRaises(ValidationError):
                validate_pdf(upload(blob))

    def test_size_and_declared_type(self):
        blob=pdf_bytes()
        for f in (upload(blob,"receipt.png"),upload(blob,kind="image/png"),
                  upload(b"x"*(PDF_MAX_BYTES+1))):
            with self.assertRaises(ValidationError):
                validate_pdf(f)
