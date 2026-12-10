"""Leviton API."""


def version_tuple(version: str) -> tuple[int, ...]:
    """Version tuple."""
    version = version.split(";", maxsplit=1)[0]
    return tuple(map(int, (version.split("."))))
