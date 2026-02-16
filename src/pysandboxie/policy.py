"""Sandboxie box policy (BoxConfig) and INI generation."""

from dataclasses import dataclass, field


@dataclass
class BoxConfig:
    """Declarative representation of a Sandboxie box configuration.

    Attributes:
        closed_paths: Paths to deny all access to (``ClosedFilePath``).
        read_paths: Paths to allow read-only access (``ReadFilePath``).
        open_paths: Paths to allow read-write access (``OpenFilePath``).
        extra_ini: Arbitrary extra INI keys to set for the box.
    """

    closed_paths: list[str] = field(default_factory=list)
    read_paths: list[str] = field(default_factory=list)
    open_paths: list[str] = field(default_factory=list)
    extra_ini: dict[str, list[str] | str] = field(default_factory=dict)

    def to_ini_lines(self) -> list[str]:
        """Convert the config to a list of ``key=value`` INI lines.

        Returns:
            List of INI-format strings suitable for passing to ``SbieIni.exe``.
        """
        lines: list[str] = []
        for p in self.closed_paths:
            lines.append(f"ClosedFilePath={p}")
        for p in self.read_paths:
            lines.append(f"ReadFilePath={p}")
        for p in self.open_paths:
            lines.append(f"OpenFilePath={p}")
        for key, value in self.extra_ini.items():
            if isinstance(value, list):
                for v in value:
                    lines.append(f"{key}={v}")
            else:
                lines.append(f"{key}={value}")
        return lines
