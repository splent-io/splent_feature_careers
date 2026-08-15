"""
Unit tests for splent_feature_careers.

The CV validation and the service's create path are exercised in isolation.
External dependencies (DB, filesystem) are mocked or faked.
"""

import io
from unittest.mock import MagicMock

import pytest

from splent_io.splent_feature_careers.services import CareersService, is_pdf


class FakeUpload:
    """A minimal stand-in for werkzeug's FileStorage."""

    def __init__(self, filename, content=b"%PDF-1.7 fake"):
        self.filename = filename
        self.stream = io.BytesIO(content)

    def save(self, path):
        pass


def test_is_pdf_accepts_a_pdf():
    assert is_pdf("cv.pdf", io.BytesIO(b"%PDF-1.7 rest"))
    assert is_pdf("CV.PDF", io.BytesIO(b"%PDF-1.4"))


def test_is_pdf_rejects_wrong_extension_or_magic():
    assert not is_pdf("cv.exe", io.BytesIO(b"%PDF-1.7"))
    assert not is_pdf("cv.pdf", io.BytesIO(b"MZ\x90\x00"))
    assert not is_pdf("", io.BytesIO(b"%PDF-1.7"))
    assert not is_pdf(None, io.BytesIO(b"%PDF-1.7"))


def test_is_pdf_rewinds_the_stream():
    stream = io.BytesIO(b"%PDF-1.7 rest")
    is_pdf("cv.pdf", stream)
    assert stream.tell() == 0


def test_create_application_without_cv_persists_no_file():
    service = CareersService()
    service.repository = MagicMock()

    service.create_application(
        first_name="Ana", last_name="Diaz", email="ana@example.com", talent_pool=True
    )

    kwargs = service.repository.create.call_args.kwargs
    assert kwargs["cv_filename"] is None
    assert kwargs["cv_original_name"] is None
    assert kwargs["talent_pool"] is True
    assert kwargs["read"] is False


def test_create_application_rejects_a_non_pdf_cv():
    service = CareersService()
    service.repository = MagicMock()

    with pytest.raises(ValueError):
        service.create_application(
            first_name="Ana",
            last_name="Diaz",
            email="ana@example.com",
            cv_file=FakeUpload("malware.exe", b"MZ\x90\x00"),
        )
    service.repository.create.assert_not_called()
