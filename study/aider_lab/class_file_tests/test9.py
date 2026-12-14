class Matrix2D:
    def __init__(self, rows: list[list[float]]):
        self.rows = rows

    def get(self, row: int, column: int) -> float:
        return self.rows[row][column]
