from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Issue:
    """A single patch-usage finding."""

    filepath: Path
    line_num: int
    col: int
    message: str
    code_line: str

    def format(self) -> str:
        """GCC/flake8-style line that IDEs treat as a clickable link."""
        path = self.filepath.resolve()
        return (
            f"{path}:{self.line_num}:{self.col}: {self.message}: {self.code_line}"
        )
