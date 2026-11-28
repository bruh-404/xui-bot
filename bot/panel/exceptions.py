class PanelError(Exception):
    pass


class PanelUnavailable(PanelError):
    pass


class PanelAuthError(PanelError):
    pass


class PanelApiError(PanelError):
    def __init__(
        self, message: str, status_code: int | None = None, response_text: str | None = None
    ):
        super().__init__(message)
        self.status_code = status_code
        self.response_text = response_text


class UnsupportedPanelVersion(PanelError):
    pass
