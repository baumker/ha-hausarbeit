"""Ablehnungen, die die App als verständliche Meldung an die Oberfläche gibt."""


class Rejected(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status
