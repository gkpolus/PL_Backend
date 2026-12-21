class MCPError(Exception):
    def __init__(self, message, code='error'):
        super().__init__(message)
        self.message = message
        self.code = code


class MCPDenied(MCPError):
    def __init__(self, message='Операция запрещена правами подключения'):
        super().__init__(message, code='denied')


class MCPLimitError(MCPError):
    def __init__(self, message):
        super().__init__(message, code='limit')
