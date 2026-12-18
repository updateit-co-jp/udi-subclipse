"""Check staged JavaHL DLLs/dylibs before packaging, without loading them."""

import argparse
import struct
from pathlib import Path

MAC_CPU = {"macosx-x86_64": 0x01000007, "macosx-aarch64": 0x0100000C}
WINDOWS = "win32-x86_64"
# OS dependencies assumed for the Windows candidate, not a list of allowed
# redistributions. Additional runtimes must not disappear on the build host's PATH.
WINDOWS_SYSTEM = {
    "advapi32.dll", "bcrypt.dll", "crypt32.dll", "kernel32.dll", "msvcrt.dll",
    "mswsock.dll", "ntdll.dll", "ole32.dll", "rpcrt4.dll", "secur32.dll",
    "shell32.dll", "shfolder.dll", "ucrtbase.dll", "user32.dll", "version.dll",
    "odbc32.dll", "wldap32.dll", "ws2_32.dll",
}
WINDOWS_REDISTRIBUTABLE = {"msvcp140.dll", "vcruntime140.dll", "vcruntime140_1.dll"}


def check_dll(data, names, *, reject_bundled_delay=False):
    # PE signature, COFF machine & DLL flag and PE32+ optional header.
    offset, = struct.unpack_from("<I", data, 0x3C)
    signature, cpu, count, size, flags, magic = struct.unpack_from("<4sHH12xHHH", data, offset)
    optional = offset + 24
    table = optional + size
    if (data[:2] != b"MZ" or signature != b"PE\0\0" or cpu != 0x8664
            or not flags & 0x2000 or magic != 0x20B
            or size < 112 or count > 96 or table + 40 * count > len(data)):
        raise ValueError("expected an x86_64 PE32+ DLL")

    # Import table addresses are relative to the loaded image. Only inspect
    # bytes present in the section's on-disk data, never zero-filled memory.
    sections = [struct.unpack_from("<III", data, table + 40 * i + 12) for i in range(count)]

    def locate(rva, length):
        for address, raw_size, start in sections:
            delta = rva - address
            if (rva and start and 0 <= delta and delta + length <= raw_size
                    and start + raw_size <= len(data)):
                return start + delta, start + raw_size
        raise ValueError("import reference outside DLL data")

    directories, = struct.unpack_from("<I", data, optional + 108)
    if 112 + directories * 8 > size:
        raise ValueError("truncated PE data directories")

    # IMAGE_IMPORT_DESCRIPTOR and ImgDelayDescr (RVA-based PE32+).
    for index, stride, name_offset in ((1, 20, 12), (13, 32, 4)):
        if index >= directories:
            continue
        rva, length = struct.unpack_from("<II", data, optional + 112 + 8 * index)
        if not rva and not length:
            continue
        start, _ = locate(rva, length)
        for pos in range(start, start + length - stride + 1, stride):
            if not any(data[pos:pos + stride]):
                break
            if index == 13 and struct.unpack_from("<I", data, pos)[0] != 1:
                raise ValueError("expected RVA-based delay imports")
            name_rva, = struct.unpack_from("<I", data, pos + name_offset)
            begin, end = locate(name_rva, 1)
            nul = data.find(b"\0", begin, end)
            if nul <= begin:
                raise ValueError("missing or unterminated DLL name")
            name = data[begin:nul].decode("ascii").lower()
            if not name.endswith(".dll") or any(c in name for c in "\\/:"):
                raise ValueError(f"unexpected DLL import name: {name}")
            if reject_bundled_delay and index == 13 and name in names:
                # The optional p2 loader only scopes dependency lookup to the
                # initial load. A bundled delay import could be resolved later.
                raise ValueError(f"unsupported delayed sibling: {name}")
            if (name not in names and name not in WINDOWS_SYSTEM
                    and name not in WINDOWS_REDISTRIBUTABLE
                    and not name.startswith(("api-ms-win-", "ext-ms-win-"))):
                kind = "delay-load" if index == 13 else "import"
                raise ValueError(f"missing {kind}: {name}")
        else:
            raise ValueError("unterminated DLL import table")


def check_dylib(data, target, names):
    # One CPU per fragment. Walk only the Mach-O load commands, not strings
    # embedded in debug info. Darwin's LC_REQ_DYLD is a flag, not a command.
    magic, cpu, _, kind, count, size = struct.unpack_from("<6I", data)
    if magic != 0xFEEDFACF or cpu != MAC_CPU[target] or kind != 6:
        raise ValueError(f"expected a thin {target} Mach-O dylib")
    pos, end = 32, 32 + size
    if not count or end > len(data):
        raise ValueError("missing or truncated Mach-O load commands")
    install_name = None
    has_rpath = needs_rpath = False
    for _ in range(count):
        cmd, length = struct.unpack_from("<II", data, pos)
        cmd &= 0x7FFFFFFF
        if length < 8 or length % 8 or pos + length > end:
            raise ValueError("invalid Mach-O command size")
        # LOAD_DYLIB, ID_DYLIB, LOAD_WEAK_DYLIB, REEXPORT_DYLIB,
        # LAZY_LOAD_DYLIB, LOAD_UPWARD_DYLIB and RPATH.
        if cmd in (0xC, 0xD, 0x18, 0x1F, 0x20, 0x23, 0x1C):
            offset, = struct.unpack_from("<I", data, pos + 8)
            if offset < (12 if cmd == 0x1C else 24) or offset >= length:
                raise ValueError("invalid Mach-O path offset")
            name, nul, _ = data[pos + offset:pos + length].partition(b"\0")
            if not name or not nul:
                raise ValueError("invalid Mach-O path")
            path = name.decode("utf-8")
            if cmd == 0xD:
                if install_name is not None:
                    raise ValueError("duplicate LC_ID_DYLIB")
                install_name = path
            elif path.startswith("@rpath/"):
                needs_rpath = True
            if cmd == 0x1C:
                has_rpath = True
                if path not in ("@loader_path", "@loader_path/"):
                    raise ValueError(f"unexpected LC_RPATH: {path}")
            elif (cmd != 0xD and path.startswith(("/usr/lib/", "/System/Library/"))
                  and ".." not in path.split("/")):
                pass
            elif not path.startswith(("@loader_path/", "@rpath/")):
                raise ValueError(f"non-relocatable install name: {path}")
            elif path.split("/", 1)[1] not in names:
                raise ValueError(f"missing sibling: {path}")
        pos += length
    if not install_name:
        raise ValueError("missing LC_ID_DYLIB")
    if needs_rpath and not has_rpath:
        raise ValueError("missing LC_RPATH @loader_path")
    if pos != end:
        raise ValueError("inconsistent Mach-O command count")
    return install_name.split("/", 1)[1]


def verify(target, directory, *, reject_bundled_delay=False):
    paths = sorted(p for p in directory.iterdir()
                   if p.suffix.lower() in (".dll", ".dylib", ".jnilib", ".so"))
    names = {p.name for p in paths}
    win_names = {name.lower() for name in names} if target == WINDOWS else set()
    for path in paths:
        try:
            if path.is_symlink() or not path.is_file():
                raise ValueError("stage real files, not links or directories")
            if target == WINDOWS and path.suffix.lower() == ".dll":
                check_dll(path.read_bytes(), win_names, reject_bundled_delay=reject_bundled_delay)
            elif target in MAC_CPU and path.suffix in (".dylib", ".jnilib"):
                data = path.read_bytes()
                identity = check_dylib(data, target, names)
                if identity != path.name:
                    # Allow a versioned file and its unversioned regular-file alias,
                    # but not a distinct library accidentally given the same identity.
                    sibling = directory / identity
                    if sibling.is_symlink() or not sibling.is_file() or sibling.read_bytes() != data:
                        raise ValueError(f"LC_ID_DYLIB identifies a different staged library: {identity}")
            else:
                raise ValueError(f"unexpected library for {target}")
        except (ValueError, struct.error) as e:
            raise ValueError(f"{path.name}: {e}") from e
    if target == WINDOWS:
        if len(win_names) != len(names):
            raise ValueError("duplicate case-insensitive Windows DLL name")
        required = {"libsvnjavahl-1.dll", "libsvn_client-1.dll"}
        missing = required - win_names
        if missing:
            raise ValueError(f"missing: {', '.join(sorted(missing))}")
    else:
        if not names.intersection(("libsvnjavahl-1.dylib", "libsvnjavahl-1.jnilib")):
            raise ValueError("missing JavaHL JNI library")
        if not any(n.startswith("libsvn_client-1.") and n.endswith(".dylib") for n in names):
            raise ValueError("missing libsvn_client dylib")
    return len(paths)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=[WINDOWS, *MAC_CPU])
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        count = verify(args.target, args.directory)
    except (ValueError, OSError) as error:
        parser.exit(1, f"{args.target}: {error}\n")
    print(f"{args.target}: checked headers of {count} files (not a runtime test)")
