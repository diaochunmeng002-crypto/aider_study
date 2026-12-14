class TodoItem:
    def __init__(self, title: str):
        self.title = title
        self.done = False

    def complete(self) -> None:
        self.done = True
