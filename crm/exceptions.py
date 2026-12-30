class BitrixError(Exception):
    def __init__(self, code, message='', retryable=False, unclear=False):
        super().__init__(message or code)
        self.code = code
        self.retryable = retryable
        self.unclear = unclear


class ContactConflict(Exception):
    def __init__(self, contact_ids, reason):
        super().__init__(reason)
        self.contact_ids = contact_ids
        self.reason = reason
