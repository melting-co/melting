"""
Resume text extraction utility.

Extracts text from PDF and DOCX files for AI processing.
Pure utility - no external services or state.
"""

import io
import re

from melting.core.exceptions import SystemOperationException, ValidationException
from melting.core.infrastructure.logging import setup_logger

logger = setup_logger(__name__)


class ResumeParser:
    """
    Extract text from resume files.

    Supported formats: PDF, DOCX
    Future: Structured parsing (skills, experience, education)
    """

    async def extract_text_from_bytes(
        self,
        file_content: bytes,
        content_type: str,
    ) -> str:
        """
        Extract text from file bytes.

        Args:
            file_content: File bytes
            content_type: MIME type

        Returns:
            Extracted text content

        Raises:
            ValidationException: Unsupported file type
            SystemOperationException: Parsing error
        """
        if content_type == "application/pdf":
            return await self._extract_from_pdf_bytes(file_content)
        elif content_type in [
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/msword",
        ]:
            return await self._extract_from_docx_bytes(file_content)
        else:
            raise ValidationException(f"Unsupported file type: {content_type}")

    async def _extract_from_pdf_bytes(self, file_content: bytes) -> str:
        """Extract text from PDF bytes using pdfplumber."""
        try:
            import pdfplumber

            text_parts = []
            with pdfplumber.open(io.BytesIO(file_content)) as pdf:
                for page in pdf.pages:
                    text = page.extract_text()
                    if text:
                        text_parts.append(text)

            full_text = "\n\n".join(text_parts)
            cleaned_text = self._clean_text(full_text)

            logger.info(f"Extracted {len(cleaned_text)} characters from PDF")
            return cleaned_text

        except Exception as e:
            raise SystemOperationException("Failed to extract text from PDF", e)

    async def _extract_from_docx_bytes(self, file_content: bytes) -> str:
        """Extract text from DOCX bytes using python-docx."""
        try:
            from docx import Document

            doc = Document(io.BytesIO(file_content))
            text_parts = [
                paragraph.text for paragraph in doc.paragraphs if paragraph.text
            ]

            full_text = "\n\n".join(text_parts)
            cleaned_text = self._clean_text(full_text)

            logger.info(f"Extracted {len(cleaned_text)} characters from DOCX")
            return cleaned_text

        except Exception as e:
            raise SystemOperationException("Failed to extract text from DOCX", e)

    def _clean_text(self, text: str) -> str:
        """Clean extracted text (remove extra whitespace, etc.)."""
        # Replace multiple spaces with single space
        text = re.sub(r" +", " ", text)

        # Replace multiple newlines with double newline
        text = re.sub(r"\n\n+", "\n\n", text)

        # Strip leading/trailing whitespace
        text = text.strip()

        return text


# Singleton instance
resume_parser = ResumeParser()
