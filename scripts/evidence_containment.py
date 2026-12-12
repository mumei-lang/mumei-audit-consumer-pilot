"""Shared closed-world evidence symlink containment helpers."""
from pathlib import Path


def evidence_components(path):
    """Return the path components from the last ``evidence`` component onward.

    Symlinks inside repository evidence paths are containment violations even
    when the final evidence directory itself is not a symlink. The repository
    root may itself be reached through a symlink in a checkout environment, so
    only components at or below the evidence root are inspected.
    """
    absolute = Path(path).absolute()
    parts = absolute.parts
    indexes = [index for index, part in enumerate(parts) if part == 'evidence']
    if not indexes:
        return [(absolute, str(absolute))]
    start = indexes[-1]
    return [
        (Path(*parts[: index + 1]), '/'.join(parts[start : index + 1]))
        for index in range(start, len(parts))
    ]


def symlink_contamination(root):
    """Return symlink containment violations without following them knowingly."""
    root = Path(root)
    component_hits = [display for path, display in evidence_components(root) if path.is_symlink()]
    if component_hits:
        return [('path component', display) for display in component_hits]
    if root.is_symlink():
        return [('evidence root', str(root))]
    if not root.is_dir():
        return []
    try:
        return [
            ('entry', str(path.relative_to(root)))
            for path in root.rglob('*')
            if path.is_symlink()
        ]
    except OSError:
        return [('unreadable root', str(root))]


def reject_symlink_contamination(root, label, problems):
    """Append fail-closed problems for symlinked evidence containment."""
    violations = symlink_contamination(root)
    for kind, path in violations:
        problems.append(f'{label}: evidence symlink containment violation ({kind}) {path}')
    return bool(violations)


def empty_pin_rows(expected, include_blob=False):
    """Return fail-closed pin rows when evidence must not be read."""
    rows = {}
    for rel in expected:
        row = {'sha256': None, 'bytes': None, 'pin_match': False, 'pinlist_match': False}
        if include_blob:
            row['git_blob_match'] = False
        rows[rel] = row
    return rows
