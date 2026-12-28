"""Where storage:migrate looks for the CVs of before."""

import os

from flask import Flask

from splent_framework import storage
from splent_io.splent_feature_careers import init_feature


def test_the_cvs_of_before_are_found_without_media(tmp_path, monkeypatch):
    """PROTECTED_UPLOADS_DIR reaches the app's config only through media, so
    a product that loads careers first has it in the environment alone."""
    monkeypatch.setattr(storage, "_moves", [])
    monkeypatch.setenv("PROTECTED_UPLOADS_DIR", str(tmp_path / "protected"))
    monkeypatch.setenv("SPLENT_STORAGE_DIR", str(tmp_path / "storage"))
    before = tmp_path / "protected" / "careers"
    before.mkdir(parents=True)
    (before / "cv.pdf").write_bytes(b"%PDF-1.7")

    app = Flask(__name__, instance_path=str(tmp_path / "instance"))
    init_feature(app)
    storage.migrate_storage(app)

    assert not (before / "cv.pdf").exists()
    assert os.listdir(tmp_path / "storage" / "careers" / "private") == ["cv.pdf"]
