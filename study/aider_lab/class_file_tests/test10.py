class Session:
    def __init__(self, username: str):
        self.username = username
        self.active = False

    def start(self) -> None:
        self.active = True

    def stop(self) -> None:
        self.active = False
