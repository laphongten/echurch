"""Static PDF gate and output regression."""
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

    def test_embedded_document_and_resource_limit(self):
        writer=PdfWriter()
        writer.add_blank_page(width=300,height=400)
        writer.add_attachment("fixture.txt",b"fixture")
        buffer=BytesIO()
        writer.write(buffer)
        with self.assertRaises(ValidationError):
            validate_pdf(upload(buffer.getvalue()))
        writer=PdfWriter()
        for _ in range(201):
            writer.add_blank_page(width=300,height=400)
        buffer=BytesIO()
        writer.write(buffer)
        with self.assertRaises(ValidationError):
            validate_pdf(upload(buffer.getvalue()))

    def test_legacy_png_digest_shape(self):
        from hashlib import sha256
        from PIL import Image
        from .receipts import receipt_metadata
        output=BytesIO()
        Image.new("RGB",(2,2)).save(output,format="PNG")
        blob=output.getvalue()
        self.assertEqual(receipt_metadata([blob]),[{"size":len(blob),"digest":sha256(blob).hexdigest()}])

    def test_export_vietnamese_multipage(self):
        from pypdf import PdfReader
        from .pdf_export import render_pdf
        text="Hội Thánh — Tồn đầu kỳ / mang sang"
        amount="9223372036854775807"
        output=render_pdf([("name","Quỹ"),("amount","Số tiền")],
                          [{"name":text,"amount":amount} for _ in range(80)],
                          [("Hội Thánh","Hội Thánh thử nghiệm")])
        reader=PdfReader(BytesIO(output),strict=True)
        self.assertGreater(len(reader.pages),1)
        extracted="\n".join(page.extract_text() for page in reader.pages)
        self.assertIn(text,extracted)
        self.assertEqual(extracted.count(amount),80)
