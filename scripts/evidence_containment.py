"""Shared closed-world evidence symlink containment helpers."""
from pathlib import Path


def evidence_components(path):
    """Return the path components from the last ``evidence`` component onward.

    Symlinks inside repository evidence paths are containment violations even
    when the final evidence directory itself is not a symlink. The repository
    root may itself be reached through a symlink in a checkout environment, so
    only components at or below the evidence root are inspected.

    Limitation, deliberate: components above the last ``evidence`` component
    are not inspected, so a symlinked checkout or repository root is invisible
    to this scan. That is a containment-scope decision, not an oversight —
    checkout environments legitimately use symlinked paths, and the evidence
    boundary starts at the evidence root. Callers requiring whole-path
    scrutiny must layer it separately.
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
    # os.walk with followlinks=False: rglob would descend into symlinked
    # directories before flagging them, reading containment-external listings
    # — exactly what the check exists to prevent
    try:
        hits = []
        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            base = Path(dirpath)
            for name in dirnames + filenames:
                candidate = base / name
                if candidate.is_symlink():
                    hits.append(('entry', str(candidate.relative_to(root))))
        return hits
    except OSError:
        return [('unreadable root', str(root))]


def reject_symlink_contamination(root, label, problems):
    """Append fail-closed problems for symlinked evidence containment."""
    violations = symlink_contamination(root)
    for kind, path in violations:
        problems.append(f'{label}: evidence symlink containment violation ({kind}) {path}')
    return bool(violations)


def non_regular_contamination(root):
    """Return non-regular-file contamination (FIFOs, sockets, devices) without
    ever opening them. A vendored evidence bundle must contain only regular
    files and directories; anything else is a blocking-read or device-access
    trap for validators that read pin-controlled or lane-controlled paths.

    The scan never enters containment-external listings: if any path
    component of root is a symlink, or root itself is a symlink, no walk
    happens at all (symlink_contamination owns that report), and os.walk
    with followlinks=False never descends into symlinked directories.

    Scope note: "any path component" inherits the evidence_components()
    scope — components at and below the LAST 'evidence' path segment of the
    absolute root (or the whole absolute path when no 'evidence' segment
    exists). Ancestors above that segment are the deployer's controlled
    private directory tree by threat model, not part of the vendored
    evidence root."""
    root = Path(root)
    # path-component symlink pre-check: a symlinked ancestor means walking
    # root would list containment-external entries — refuse the scan entirely
    component_hits = [display for path, display in evidence_components(root) if path.is_symlink()]
    if component_hits:
        return []
    if root.is_symlink() or not root.is_dir():
        return []
    hits = []
    import stat as _st
    try:
        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            base = Path(dirpath)
            for name in filenames:
                candidate = base / name
                try:
                    st = os.lstat(candidate)
                except OSError:
                    continue
                if _st.S_ISLNK(st.st_mode):
                    continue  # symlinks are symlink_contamination's territory
                if not _st.S_ISREG(st.st_mode):
                    hits.append(('entry', str(candidate.relative_to(root))))
        return hits
    except OSError:
        return [('unreadable root', str(root))]


def reject_non_regular_contamination(root, label, problems):
    """Append fail-closed problems for non-regular evidence entries."""
    violations = non_regular_contamination(root)
    for kind, path in violations:
        problems.append(f'{label}: evidence non-regular-file contamination ({kind}) {path}')
    return bool(violations)


def bundle_entry_gate(root, label, problems):
    """Combined whole-bundle contamination pregate: symlink + non-regular.

    Returns True when the bundle is contaminated — callers must treat True as
    a hard stop: no byte inside the bundle may be read afterwards, because
    any read could follow the very carriers the gate detected. Detection is
    never 'read and judge invalid afterwards'; it is no-read."""
    contaminated = reject_symlink_contamination(root, label, problems)
    if reject_non_regular_contamination(root, label, problems):
        contaminated = True
    return contaminated


def pinlist_read_closure(root, rel="PINNED_SOURCE.json"):
    """Read-side closure for the pinlist itself: strict relpath + symlink /
    non-regular / escape refusal via pin_read_problems. Returns the problem
    list — non-empty means the pinlist must never be opened. An absent
    pinlist yields [] here (absence is the caller's schema-level problem,
    never a read)."""
    return pin_read_problems(root, rel)


def strict_pin_path_problems(path, index=None):
    """Lexical closure for one pin-entry path: strict POSIX relpath or a
    fail-closed problem string list. Empty list means clean."""
    label = f"PINNED_SOURCE files[{index}].path" if index is not None else "pin path"
    if strict_relpath(path) is None:
        return [f"{label} {path!r} is not a strict contained POSIX relpath"]
    return []


def safe_tar_members(members, problems, label="tar archive"):
    """Fail-closed lexical closure for in-memory tar consumption.

    Archive member names are untrusted carriers consumed as lookup keys even
    when extraction never touches the filesystem: absolute/traversal/
    backslash/non-normalized members and duplicates are reported and skipped
    before keying or extractfile. Yields only members that pass."""
    seen: set = set()
    for m in members:
        if strict_relpath(m.name) is None:
            problems.append(f"{label} member path is not a confined POSIX relative normalized path: {m.name!r}")
            continue
        if m.name in seen:
            problems.append(f"duplicate {label} member {m.name}")
            continue
        seen.add(m.name)
        yield m


def root_shape_problems(root, allowed_files, allowed_dirs, label="evidence tree root"):
    """Closed root-shape assertion: the direct entries of ``root`` must be
    exactly the allowed file names plus the allowed directory names — no
    stray entry of any kind, nothing missing. Entry *types* (symlink,
    non-regular) are the whole-root pregate's territory; this mechanism
    closes the regular-file name set that per-root fileset comparison
    cannot see when the pinlist lives at a wider tree root than pin_root.
    Scanning is name-listing only: no byte beneath the root is read."""
    root = Path(root)
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return [f"{label} unreadable — closed root shape unverifiable"]
    problems = []
    allowed = set(allowed_files) | set(allowed_dirs)
    for name in names:
        if name not in allowed:
            problems.append(f"{label} stray entry outside the closed root shape: {name}")
    for name in sorted(allowed - set(names)):
        problems.append(f"{label} required entry missing from the closed root shape: {name}")
    return problems


def consumer_pinlist_verify(pin_root, problems, *, gate_root=None, pinlist_path=None,
                            pinlist_name="CONSUMER_PINLIST.sha256", exempt=frozenset(),
                            fileset=True, label="consumer pinlist", verify=True,
                            shape=None):
    """Generic CONSUMER_PINLIST.sha256/MANIFEST.sha256-format pinlist validation
    and read closure. Format per line: ``<sha256> <byte_count> <relative path>``.

    Composition of independent mechanisms, never a decision/lane-c special case:

    1. whole-root symlink/non-regular pregate on ``gate_root`` — contamination
       raises ValueError before ANY byte under the root is read (hard-stop
       no-read; detection is never read-and-judge).
    2. pinlist read closure: the pinlist file itself is closed via
       pin_read_problems before its first byte read — a symlinked or
       non-regular pinlist raises, never parses.
    3. strict lexical validation of every entry path (strict POSIX relpath):
       absolute/traversal/backslash/drive/dot/empty/non-normalized carriers
       are fail-closed problems, never resolved.
    4. duplicate entry detection — ambiguous registrations never silently
       overwrite.
    5. optional file-set closedness: pin set must equal the actual regular
       file set (minus the pinlist itself and ``exempt`` names).
    6. per-entry pin_read_problems before every controlled byte read, then
       sha256/byte-count verification. Ordinary absence/drift degrades to
       problems (legacy semantics); planted carriers are problems and the
       bytes are never read.

    ``pin_root`` is the containment root entry paths resolve against.
    ``gate_root`` defaults to pin_root but may be wider when the pinlist lives
    outside pin_root inside a larger evidence tree (e.g. producer/ subtree
    with the pinlist at the tree root). ``pinlist_path`` defaults to
    pin_root/pinlist_name and must live inside gate_root.

    Returns dict mapping relpath -> (sha256_hex, byte_count). Raises
    ValueError on contamination/unreadable-pinlist — callers' existing
    exception handling surfaces that as not_established, matching the
    hard-stop no-read contract.
    """
    import hashlib as _hl

    pin_root = Path(pin_root)
    gate_root = Path(gate_root) if gate_root is not None else pin_root
    if pinlist_path is None:
        pinlist_path = pin_root / pinlist_name
    pinlist_path = Path(pinlist_path)

    # mechanism 1: whole-root pregate — hard-stop before any byte read
    gate_problems: list = []
    if bundle_entry_gate(gate_root, f"{label} tree", gate_problems):
        raise ValueError(f"{label} tree contamination — zero bytes read: " + "; ".join(gate_problems[:3]))

    # mechanism 1b (optional): closed root-shape assertion at gate_root —
    # direct entries must be exactly shape=(allowed_files, allowed_dirs).
    # Name-listing only, no byte reads; violations are fail-closed problems
    # consistent with file-set mismatch handling.
    if shape is not None:
        shape_files, shape_dirs = shape
        problems.extend(root_shape_problems(gate_root, shape_files, shape_dirs, label=f"{label} tree root"))

    # mechanism 2: pinlist read closure relative to the pinlist's own parent
    plp = pin_read_problems(pinlist_path.parent, pinlist_path.name)
    if plp:
        raise ValueError(f"{label} unreadable fail-closed: " + "; ".join(plp))
    if not pinlist_path.is_file():
        raise ValueError(f"{label} absent — pinned evidence boundary missing")

    entries: dict = {}
    for line in pinlist_path.read_text().splitlines():
        if not line.strip():
            continue
        parts = line.split(maxsplit=2)
        if len(parts) != 3:
            problems.append(f"{label} malformed line — fail closed")
            continue
        h, b, rel = parts
        # mechanism 3: strict lexical closure
        if strict_relpath(rel) is None:
            problems.append(f"{label} entry path is not a confined POSIX relative normalized path: {rel!r} — out-of-tree pins bind nothing")
            continue
        # mechanism 4: duplicate detection
        if rel in entries:
            problems.append(f"duplicate {label} entry {rel}")
            continue
        try:
            entries[rel] = (h, int(b))
        except ValueError:
            problems.append(f"{label} malformed byte count {rel}")
    # mechanism 5: file-set closedness
    if fileset:
        exempt_names = set(exempt) | {pinlist_path.name}
        actual = {
            str(p.relative_to(pin_root))
            for p in pin_root.rglob("*")
            if p.is_file() and p.name not in exempt_names
        }
        if set(entries) != actual:
            problems.append(f"{label} file set mismatch")
    # mechanism 6: per-entry read closure + digest verification — skipped when
    # entries use producer-virtual paths the caller resolves itself (verify=False);
    # lexical/duplicate/pinlist closures above always apply
    if verify:
        for rel, (h, b) in entries.items():
            erp = pin_read_problems(pin_root, rel)
            if erp:
                problems.extend(erp)
                continue
            p = pin_root / rel
            if not p.is_file():
                problems.append(f"{label} mismatch {rel}")
                continue
            data = p.read_bytes()
            if _hl.sha256(data).hexdigest() != h or len(data) != b:
                problems.append(f"{label} mismatch {rel}")
    return entries


def fixed_pack_shape_gate(root, required_files, optional_files=(), allowed_dirs=(), label="fixed evidence pack", problems=None):
    """Whole-root gate + closed-set shape scan for fixed-name flat evidence packs.

    Returns True = hard stop: contamination or a closed-set violation means no
    byte under root may be read and the caller must fail closed without
    constructing the pack. Returns False when the tree is clean — or absent,
    because ordinary absent evidence is the caller's legacy semantics domain,
    never a contamination hard-stop.

    Semantics:
    1. ``bundle_entry_gate`` first — one symlink/nonregular entry anywhere in
       the tree is a zero-byte hard-stop.
    2. shape scan is name-listing only (os.listdir); no byte is read.
    3. any direct entry outside required+optional+allowed_dirs — regular
       files included — is a closed-set violation: fail-closed hard-stop,
       never read.
    4. required file absent is ordinary absent evidence (not contamination);
       optional file absent is entirely non-error. Neither is decided here —
       the scan never treats missing names as violations.
    5. root binding is lexical; symlink identity is never resolved away.
    """
    if problems is None:
        problems = []
    root = Path(root)
    if not os.path.lexists(root):
        return False  # ordinary absence — legacy missing-evidence semantics
    if bundle_entry_gate(root, label, problems):
        return True
    if not root.is_dir():
        return False  # non-dir non-symlink root: legacy absent/malformed semantics
    allowed = set(required_files) | set(optional_files) | set(allowed_dirs)
    try:
        names = os.listdir(root)
    except OSError:
        problems.append(f"{label}: root unreadable — closed shape unverifiable")
        return True
    bad = sorted(name for name in names if name not in allowed)
    for name in bad:
        problems.append(f"{label}: closed-set violation — unknown entry {name!r} never read")
    return bool(bad)


def empty_pin_rows(expected, include_blob=False):
    """Return fail-closed pin rows when evidence must not be read."""
    rows = {}
    for rel in expected:
        row = {'sha256': None, 'bytes': None, 'pin_match': False, 'pinlist_match': False}
        if include_blob:
            row['git_blob_match'] = False
        rows[rel] = row
    return rows


# ---------------------------------------------------------------------------
# Canonical strict-relative-path and safe-write closure (F2/F3 migration).
#
# These helpers generalize the producer_path traversal fix from
# recheck_decision_application.py (#389) so every validator that reads pin
# entry paths or writes evidence/report output shares one implementation
# instead of re-growing its own. The semantics are fail-closed throughout:
# anything ambiguous is rejected, never sanitized into acceptance.
# ---------------------------------------------------------------------------

import os
import posixpath
import tempfile


def strict_relpath(value):
    """Return a validated confined POSIX relative path, or None when unsafe.

    Union of the containment rules that grew up per-script: the value must be
    a non-empty string without absolute/drive/tilde prefixes, backslashes or
    NUL bytes, no empty/``.``/``..`` components, and it must already be in
    normalized form (``posixpath.normpath`` is a no-op). Anything else — a
    traversal, a symlink-ambiguity carrier, or merely sloppy input — is
    rejected rather than repaired, because normalization decisions belong to
    the producer, not to the consumer guessing intent.
    """
    if not isinstance(value, str) or not value:
        return None
    if value.startswith(("/", "~")):
        return None
    if len(value) >= 2 and value[1] == ":":
        return None
    if "\\" in value or "\x00" in value:
        return None
    parts = value.split("/")
    if any(part in ("", ".", "..") for part in parts):
        return None
    if posixpath.normpath(value) != value:
        return None
    return value


def strict_relpath_prefixed(value, prefixes):
    """strict_relpath additionally confined to one of the allowed prefixes."""
    rel = strict_relpath(value)
    if rel is None:
        return None
    if not any(rel.startswith(prefix) for prefix in prefixes):
        return None
    return rel


import stat as _stat


def pin_read_problems(root, rel):
    """Return fail-closed problems for reading pinned bytes at ``root/rel``.

    Lexical strictness alone does not close the read side: a symlinked pin
    target or parent component silently redirects ``read_bytes`` outside the
    bundle, and a non-regular target (directory, FIFO, socket, device) either
    crashes the read or blocks it. Checks, in order, without reading a single
    byte of the target:

    - ``rel`` must be a strict contained POSIX relpath;
    - the resolved target must stay inside the resolved root;
    - no parent component inside the root may be a symlink;
    - the target itself must not be a symlink (``lstat``-based — ``is_file``
      follows symlinks and must not be trusted here);
    - the target must be a regular file per ``lstat``/``stat.S_ISREG``.

    Scope, consistent with the module threat model: pre-planted symlinks and
    non-regular files are always closed; an active attacker racing the check
    and the read inside the same directory is out of scope — pin consumers
    read from controlled bundle copies.
    """
    root = Path(root)
    if strict_relpath(rel) is None:
        return [f"pin read path is not a strict contained POSIX relpath: {rel!r}"]
    parts = rel.split("/")
    for depth in range(1, len(parts)):
        parent = root / "/".join(parts[:depth])
        if parent.is_symlink():
            return [f"pin read parent component is a symlink: {'/'.join(parts[:depth])!r}"]
    target = root / rel
    try:
        resolved_root = root.resolve()
        resolved = target.resolve()
    except (OSError, RuntimeError):
        return [f"pin read path unresolvable (symlink loop or IO error): {rel!r}"]
    if not str(resolved).startswith(str(resolved_root) + "/") and resolved != resolved_root:
        return [f"pin read target escapes the bundle root: {rel!r}"]
    try:
        st = os.lstat(target)
    except OSError:
        return []  # absence is the caller's problem to report, not contamination
    if _stat.S_ISLNK(st.st_mode):
        return [f"pin read target is a symlink — never followed: {rel!r}"]
    if not _stat.S_ISREG(st.st_mode):
        return [f"pin read target is not a regular file (directory/FIFO/socket/device): {rel!r}"]
    return []



def fixed_tree_root_problems(root, rel):
    """Return fail-closed problems for using ``root/rel`` as a fixed evidence
    tree root (directory), without reading any bytes beneath it.

    ``pin_read_problems`` closes single-file reads only (its final component
    must be a regular file). Tree roots need the same containment shape with a
    directory final component:

    - ``rel`` must be a strict contained POSIX relpath;
    - no parent component inside the root may be a symlink;
    - the final component itself must not be a symlink (a symlinked tree root
      silently redirects every read beneath it outside the bundle);
    - the resolved target must stay inside the resolved root;
    - the target, when it exists, must be a real directory per ``lstat``.

    Absence is ordinary missing evidence, not contamination — returns no
    problem and lets the caller apply its legacy missing-evidence degradation.
    """
    root = Path(root)
    if strict_relpath(rel) is None:
        return [f"fixed tree root is not a strict contained POSIX relpath: {rel!r}"]
    parts = rel.split("/")
    for depth in range(1, len(parts) + 1):
        component = root / "/".join(parts[:depth])
        if component.is_symlink():
            return [f"fixed tree root component is a symlink: {'/'.join(parts[:depth])!r}"]
    target = root / rel
    try:
        resolved_root = root.resolve()
        resolved = target.resolve()
    except (OSError, RuntimeError):
        return [f"fixed tree root unresolvable (symlink loop or IO error): {rel!r}"]
    if not str(resolved).startswith(str(resolved_root) + "/") and resolved != resolved_root:
        return [f"fixed tree root escapes the bundle root: {rel!r}"]
    try:
        st = os.lstat(target)
    except OSError:
        return []
    if not _stat.S_ISDIR(st.st_mode):
        return [f"fixed tree root is not a real directory: {rel!r}"]
    return []


def guarded_fixed_read_bytes(root, rel, label, problems):
    """Read ``root/rel`` only after the full pre-read containment closure.

    Returns the file bytes, or ``None`` without reading a single byte when the
    closure fails; each closure problem is recorded with the caller's ``label``
    prefix. Unreadable/absent files return ``None`` without a problem here —
    absence and legacy missing-evidence degradation stay the caller's
    semantics, exactly as before. The closure never follows symlinks and never
    opens FIFOs/sockets/devices, so a contaminated target yields zero bytes
    read and no blocking.
    """
    closure = pin_read_problems(root, rel)
    if closure:
        problems.extend(f"{label}: {x}" for x in closure)
        return None
    try:
        return (Path(root) / rel).read_bytes()
    except OSError:
        return None


def guarded_fixed_read_text(root, rel, label, problems, encoding="utf-8"):
    """``guarded_fixed_read_bytes`` decoded as text; same zero-byte closure."""
    data = guarded_fixed_read_bytes(root, rel, label, problems)
    if data is None:
        return None
    try:
        return data.decode(encoding)
    except (UnicodeDecodeError, ValueError):
        return None

def write_target_problems(root, rel):
    """Return fail-closed problem strings for writing ``rel`` inside ``root``.

    Checks, in order: the relative path itself is strict; the resolved target
    stays inside the resolved root (symlink-containing intermediate
    components cannot escape); the target does not already exist and is not
    a symlink; no existing file blocks a required parent directory. Returns
    an empty list when the write may proceed. Never writes anything.
    """
    problems = []
    root = Path(root)
    if strict_relpath(rel) is None:
        return [f"write target is not a strict contained POSIX relpath: {rel!r}"]
    try:
        resolved_root = root.resolve()
    except (OSError, RuntimeError) as exc:
        # RuntimeError: symlink loop; OSError: unreadable component — both are
        # fail-closed problems, never crashes
        return [f"output root unresolvable ({exc.__class__.__name__}): {root!r}"]
    target = root / rel
    try:
        resolved = target.resolve()
    except (OSError, RuntimeError) as exc:
        return [f"write target unresolvable ({exc.__class__.__name__}): {rel!r}"]
    if not str(resolved).startswith(str(resolved_root) + "/"):
        problems.append(f"write target escapes the output root: {rel!r}")
        return problems
    if target.is_symlink():
        problems.append(f"write target is a symlink — never followed: {rel!r}")
    elif target.exists():
        problems.append(f"write target already exists — overwrite refused: {rel!r}")
    # file/directory prefix conflict with existing bytes: a parent component
    # that is an existing file makes mkdir crash or, worse, silently writes
    # somewhere unintended after manual resolution
    parts = rel.split("/")
    for depth in range(1, len(parts)):
        parent = root / "/".join(parts[:depth])
        if parent.is_symlink():
            problems.append(f"write target parent component is a symlink: {'/'.join(parts[:depth])!r}")
            break
        if parent.exists() and not parent.is_dir():
            problems.append(f"write target parent component is an existing file: {'/'.join(parts[:depth])!r}")
            break
    return problems


def safe_write_bytes(root, rel, data, atomic=True):
    """Write ``data`` to ``root/rel`` with fail-closed closure.

    Returns None on success or a problem string on any violation. The write
    never overwrites, never follows a symlink, never escapes the root, and —
    with ``atomic=True`` — never leaves a partial file behind: the bytes are
    written to a temporary sibling and atomically linked into place, so a
    crash mid-write yields no target at all rather than truncated evidence.

    Threat-model limitation, explicit: this helper closes pre-planted
    filesystem state (existing symlinks, predictable-path pre-plants,
    traversal sequences, file/directory prefix conflicts) and crash
    partiality. It does NOT defend against an active concurrent filesystem
    adversary — a same-directory attacker process racing the write (for
    example renaming a replacement inode over the temporary path between
    creation and ``os.link``) can still inject bytes, because no portable
    mechanism closes that race without kernel-level cooperation. The output
    root is therefore assumed to be a private controlled directory:
    containment callers must place output roots where no untrusted process
    can write. Within that assumption the helper is fail-closed; outside it,
    no userspace write helper can be.
    """
    problems = write_target_problems(root, rel)
    if problems:
        return problems[0]
    root = Path(root)
    target = root / rel
    if atomic:
        tmp = None
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            # Random O_EXCL temporary creation: a predictable sibling name
            # would let an attacker pre-plant or race a symlink into the
            # exact path between unlink and open (TOCTOU), and unlinking a
            # pre-existing temp destroys bytes we do not own. mkstemp is
            # atomic exclusive creation with an unpredictable name.
            fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix=target.name + ".", suffix=".tmp-containment-write")
            tmp = Path(tmp_name)
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
            # os.link is an atomic exclusive create: it fails rather than
            # overwriting when the target appeared concurrently
            os.link(tmp, target)
        except FileExistsError:
            return f"write target appeared concurrently — overwrite refused: {rel!r}"
        except (OSError, RuntimeError) as exc:
            return f"write failed fail-closed: {rel!r} ({exc.__class__.__name__})"
        finally:
            if tmp is not None:
                try:
                    if tmp.exists() or tmp.is_symlink():
                        tmp.unlink()
                except OSError:
                    pass
    else:
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            with open(target, "xb") as handle:
                handle.write(data)
        except FileExistsError:
            return f"write target already exists — overwrite refused: {rel!r}"
        except (OSError, RuntimeError) as exc:
            return f"write failed fail-closed: {rel!r} ({exc.__class__.__name__})"
    return None


def safe_write_text(root, rel, text, atomic=True):
    """safe_write_bytes for UTF-8 text output."""
    return safe_write_bytes(root, rel, text.encode("utf-8"), atomic=atomic)

