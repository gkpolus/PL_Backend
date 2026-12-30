import contextvars


current_call = contextvars.ContextVar('mcp_call', default=None)


class CallContext:
    def __init__(self, connection, client_label=''):
        self.connection = connection
        self.client_label = (client_label or '')[:240]
