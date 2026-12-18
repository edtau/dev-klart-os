"""Sökning och nedladdning från lagliga källor.

Endast källor där spelen distribueras fritt av upphovspersonerna:
homebrew-releaser på GitHub och Aminet (fritt distribuerbar Amiga-mjukvara).
"""

from .models import RemoteFile, RemoteItem, SearchProvider

__all__ = ["RemoteFile", "RemoteItem", "SearchProvider"]
