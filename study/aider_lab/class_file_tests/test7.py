class Playlist:
    def __init__(self):
        self.songs: list[str] = []

    def add(self, title: str) -> None:
        self.songs.append(title)

    def remove(self, title: str) -> None:
        self.songs.remove(title)
