"""Local file storage. An S3 class with the same methods replaces it in Milestone 12."""
import uuid
from pathlib import Path


class LocalStorage:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)

    def save(self, upload):
        name = f"{uuid.uuid4().hex}.pdf"  # never trust the uploaded filename
        upload.save(self.folder / name)
        return name

    def path(self, name):
        return self.folder / name

    def delete(self, name):
        self.path(name).unlink(missing_ok=True)
