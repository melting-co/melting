"""Module tests for ResumeParser"""
import pytest
from melting.core.utils.resume_parser import ResumeParser
from melting.core.exceptions import ValidationException, SystemOperationException


class TestResumeParser:
    """Test resume text extraction"""

    def setup_method(self):
        """Create a fresh ResumeParser for each test"""
        self.parser = ResumeParser()

    # ==========================================
    # _clean_text tests
    # ==========================================

    def test_clean_text_removes_extra_spaces(self):
        """Multiple spaces should be collapsed to single space"""
        text = "Hello    world   test"
        result = self.parser._clean_text(text)
        assert result == "Hello world test"

    def test_clean_text_removes_extra_newlines(self):
        """Multiple newlines should be collapsed to double newline"""
        text = "Section 1\n\n\n\nSection 2\n\n\n\n\nSection 3"
        result = self.parser._clean_text(text)
        assert result == "Section 1\n\nSection 2\n\nSection 3"

    def test_clean_text_strips_whitespace(self):
        """Leading/trailing whitespace should be stripped"""
        text = "   \n\n  Hello World  \n\n   "
        result = self.parser._clean_text(text)
        assert result == "Hello World"

    def test_clean_text_preserves_single_newlines(self):
        """Single newlines should be preserved"""
        text = "Line 1\nLine 2\nLine 3"
        result = self.parser._clean_text(text)
        assert result == "Line 1\nLine 2\nLine 3"

    # ==========================================
    # extract_text_from_bytes tests
    # ==========================================

    @pytest.mark.asyncio
    async def test_extract_unsupported_file_type(self):
        """Unsupported file type should raise ValidationException"""
        with pytest.raises(ValidationException, match="Unsupported file type"):
            await self.parser.extract_text_from_bytes(
                file_content=b"plain text content",
                content_type="text/plain"
            )

    @pytest.mark.asyncio
    async def test_extract_unsupported_image_type(self):
        """Image file should raise ValidationException"""
        with pytest.raises(ValidationException, match="Unsupported file type"):
            await self.parser.extract_text_from_bytes(
                file_content=b"\x89PNG\r\n\x1a\n",
                content_type="image/png"
            )

    @pytest.mark.asyncio
    async def test_extract_from_pdf_bytes_valid(self):
        """Valid PDF should extract text"""
        # Minimal valid PDF with text
        pdf_content = b"""%PDF-1.4
1 0 obj
<< /Type /Catalog /Pages 2 0 R >>
endobj
2 0 obj
<< /Type /Pages /Kids [3 0 R] /Count 1 >>
endobj
3 0 obj
<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>
endobj
4 0 obj
<< /Length 44 >>
stream
BT
/F1 12 Tf
100 700 Td
(Test Resume) Tj
ET
endstream
endobj
5 0 obj
<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>
endobj
xref
0 6
0000000000 65535 f
0000000009 00000 n
0000000058 00000 n
0000000115 00000 n
0000000266 00000 n
0000000362 00000 n
trailer
<< /Size 6 /Root 1 0 R >>
startxref
434
%%EOF"""

        result = await self.parser.extract_text_from_bytes(
            file_content=pdf_content,
            content_type="application/pdf"
        )

        assert isinstance(result, str)
        assert "Test Resume" in result

    @pytest.mark.asyncio
    async def test_extract_from_pdf_bytes_invalid(self):
        """Invalid PDF should raise SystemOperationException"""
        with pytest.raises(SystemOperationException, match="Failed to extract text from PDF"):
            await self.parser.extract_text_from_bytes(
                file_content=b"not a valid pdf",
                content_type="application/pdf"
            )

    @pytest.mark.asyncio
    async def test_extract_from_docx_bytes_invalid(self):
        """Invalid DOCX should raise SystemOperationException"""
        with pytest.raises(SystemOperationException, match="Failed to extract text from DOCX"):
            await self.parser.extract_text_from_bytes(
                file_content=b"not a valid docx",
                content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            )


class TestResumeParserDocx:
    """Test DOCX extraction with a real minimal DOCX file"""

    def setup_method(self):
        self.parser = ResumeParser()

    @pytest.mark.asyncio
    async def test_extract_from_docx_valid(self):
        """Valid DOCX should extract text"""
        # Create a minimal valid DOCX using python-docx
        import io
        from docx import Document

        # Create document in memory
        doc = Document()
        doc.add_paragraph("John Doe - Software Engineer")
        doc.add_paragraph("Skills: Python, JavaScript")

        # Save to bytes
        buffer = io.BytesIO()
        doc.save(buffer)
        docx_content = buffer.getvalue()

        result = await self.parser.extract_text_from_bytes(
            file_content=docx_content,
            content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )

        assert isinstance(result, str)
        assert "John Doe" in result
        assert "Software Engineer" in result
        assert "Python" in result
