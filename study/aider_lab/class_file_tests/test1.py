class Book:
    def __init__(self, title: str, author: str, pages: int):
        self.title = title
        self.author = author
        self.pages = pages

    def summary(self) -> str:
        return f"{self.title} by {self.author}, {self.pages} pages"
