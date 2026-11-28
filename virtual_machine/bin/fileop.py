# fileop.py - tiny file handler for the kernel.
# keeps all the "where do programs live" stuff in one place.
# pathlib supremacy.

from pathlib import Path


class FileOpHandler:
    def read(self, path):
        # read a source/assembly file as utf-8 text
        # utf-8-sig because windows loves a sneaky BOM
        try:
            return Path(path).read_text(encoding="utf-8-sig")
        except FileNotFoundError:
            raise FileNotFoundError(f"can't find program: {path}")

    def write(self, path, data):
        # used if we ever want to save assembled output
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(data, encoding="utf-8")
        return target

    def read_bytes(self, path):
        return Path(path).read_bytes()

    def write_bytes(self, path, data):
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return target

    def exists(self, path):
        return Path(path).is_file()
