class OfflineError(Exception):
    def __init__(self, message, code="error"):
        super().__init__(message)
        self.code = code
