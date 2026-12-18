"""What can be wrong with a document. Messages name the problem, never the document's text."""

from __future__ import annotations


class DocumentError(Exception):
    """The file cannot be read; reading it again will not help."""


class UnsupportedDocument(DocumentError):
    """The file is of a type the bot does not read, or needs a password."""


class ArchiveFound(UnsupportedDocument):
    """The document is a ZIP: its files are the documents."""


class ConversionFailed(DocumentError):
    """LibreOffice or the OCR program gave no result."""


class ArchiveRefused(DocumentError):
    """The archive is damaged, too large, or tries to write outside its folder."""


class InfectedFile(DocumentError):
    """The virus scanner found something: the file is neither opened nor passed on."""


class ParserStopped(DocumentError):
    """The parser crashed, took too long or gave an answer that makes no sense."""
