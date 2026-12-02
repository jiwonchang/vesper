"""Reading a settings file strictly: every value is checked, and every key must be known.

A mistyped key in a file like these does harm quietly (a window that never opens, a path
that is not protected), so nothing is passed over. Everything wrong in a file is gathered
and said at once, each with where it is.
"""

import tomllib
from datetime import timedelta
from pathlib import Path

from vesper import VesperError, when


def read_toml(path: Path, text: str | None = None) -> dict:
    """The file's contents, or a VesperError that names the file and the line."""
    try:
        if text is None:
            text = path.read_text(encoding="utf-8")
        return tomllib.loads(text)
    except FileNotFoundError:
        raise VesperError(f"{path}: there is no such file.") from None
    except (OSError, UnicodeDecodeError) as error:
        raise VesperError(f"{path}: could not be read ({error}).") from None
    except tomllib.TOMLDecodeError as error:
        raise VesperError(f"{path}: is not valid TOML: {error}.") from None


class Problems:
    """What is wrong in one file."""

    def __init__(self, file: str):
        self.file = file
        self.found: list[str] = []

    def add(self, where: str, what: str) -> None:
        self.found.append(f"{where}: {what}" if where else what)

    def raise_if_any(self) -> None:
        if self.found:
            lines = "\n".join(f"  - {line}" for line in self.found)
            raise VesperError(f"{self.file}:\n{lines}")


class Table:
    """One table of a file. Each key is taken by the kind of value it must hold; `close`
    then reports whatever was never taken as a key Vesper does not know."""

    def __init__(self, data: dict, problems: Problems, where: str = ""):
        self.data = data
        self.problems = problems
        self.where = where
        self.taken: set[str] = set()

    def at(self, key: str) -> str:
        return f"{self.where}.{key}" if self.where else key

    def has(self, key: str) -> bool:
        return key in self.data

    def _take(self, key: str, kind: type, wanted: str, required: bool):
        self.taken.add(key)
        if key not in self.data:
            if required:
                self.problems.add(self.at(key), "is missing")
            return None
        value = self.data[key]
        # In Python a yes-or-no value also passes for a whole number; here it does not.
        if not isinstance(value, kind) or (kind is int and isinstance(value, bool)):
            self.problems.add(self.at(key), f"must be {wanted}, and is {value!r}")
            return None
        return value

    def text(self, key: str, required: bool = False, one_of: tuple[str, ...] = ()) -> str | None:
        value = self._take(key, str, "text in quotes", required)
        if value is not None and not value.strip():
            self.problems.add(self.at(key), "is empty")
            return None
        if value is not None and one_of and value not in one_of:
            self.problems.add(self.at(key), f"must be one of {', '.join(one_of)}, and is {value!r}")
            return None
        return value

    def whole(self, key: str, required: bool = False, least: int = 0) -> int | None:
        value = self._take(key, int, "a whole number", required)
        if value is not None and value < least:
            self.problems.add(self.at(key), f"must be {least} or more, and is {value}")
            return None
        return value

    def yes_no(self, key: str, required: bool = False) -> bool | None:
        return self._take(key, bool, "true or false", required)

    def texts(self, key: str, required: bool = False) -> tuple[str, ...] | None:
        value = self._take(key, list, "a list of texts", required)
        if value is None:
            return None
        if not all(isinstance(item, str) and item.strip() for item in value):
            self.problems.add(self.at(key), "must be a list of texts in quotes, none of them empty")
            return None
        return tuple(value)

    def span(self, key: str, required: bool = False) -> timedelta | None:
        value = self._take(key, str, 'a length of time such as "5m"', required)
        if value is None:
            return None
        try:
            return when.length(value)
        except ValueError as error:
            self.problems.add(self.at(key), f"must be {error}, and is {value!r}")
            return None

    def table(self, key: str, required: bool = False) -> "Table":
        value = self._take(key, dict, "a table", required)
        return Table(value or {}, self.problems, self.at(key))

    def tables(self, key: str) -> list["Table"]:
        """A list of tables, written [[key]]."""
        value = self._take(key, list, "a list of tables", False)
        if value is None:
            return []
        if not all(isinstance(item, dict) for item in value):
            self.problems.add(self.at(key), "must be a list of tables")
            return []
        return [Table(item, self.problems, f"{self.at(key)}[{n}]") for n, item in enumerate(value, 1)]

    def each(self, key: str) -> dict[str, "Table"]:
        """A table whose keys are names of the file's own choosing, each holding a table."""
        inner = self.table(key)
        found = {}
        for name, value in inner.data.items():
            inner.taken.add(name)
            if isinstance(value, dict):
                found[name] = Table(value, self.problems, inner.at(name))
            else:
                self.problems.add(inner.at(name), f"must be a table, and is {value!r}")
        return found

    def close(self, hint: dict[str, str] | None = None) -> None:
        for key in self.data:
            if key not in self.taken:
                why = (hint or {}).get(key, "is not a key Vesper knows")
                self.problems.add(self.at(key), why)
