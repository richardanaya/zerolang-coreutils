#!/usr/bin/env python3
"""Shared helpers for the file and directory ZeroLang coreutils."""
from __future__ import annotations

from gen_tiny import (
    F_ARGC, F_ARGV, F_ENVP, F_FLAGS, F_PROG, F_STATUS, F_TMP, F_TMP2, F_TMP3, G,
)
from hexasm import (
    AT_FDCWD, O_RDONLY, O_WRONLY,
    RAX, RBX, RCX, RDI, RDX, RSI, RSP, R8, R9, R10, R11, R12, R13, R14, R15,
    SYS_CLOSE, SYS_EXIT_GROUP, SYS_FSTAT, SYS_GETDENTS64, SYS_LSEEK, SYS_MMAP,
    SYS_NEWFSTATAT, SYS_OPENAT, SYS_READ, SYS_WRITE,
)

# Larger frame than the tiny batch. Keep the tiny slots so G helpers still work.
FRAME = 0x62000
F_IO = 0x00000          # 64 KiB I/O / getdents
F_PATH = 0x10000        # 4 KiB
F_PATH2 = 0x11000
F_PATH3 = 0x12000
F_STAT = 0x13000
F_STAT2 = 0x13090
F_STATFS = 0x13120
F_SCRATCH = 0x13200     # 256 bytes
F_OUT = 0x13300         # 1 KiB formatted output
F_FD = 0x13700
F_FD2 = 0x13708
F_FD3 = 0x13710
F_COUNT = 0x13718
F_SIZE = 0x13720
F_MODE = 0x13728
F_PTR = 0x13730
F_PTR2 = 0x13738
F_IDX = 0x13740
F_IDX2 = 0x13748
F_LEN = 0x13750
F_LEN2 = 0x13758
F_OFF = 0x13760
F_LIM = 0x13768
F_N = 0x13770
F_OPT = 0x13778
F_OPT2 = 0x13780
F_OPT3 = 0x13788
F_OPT4 = 0x13790
F_ARGI = 0x13798
F_HAVE = 0x137A0
F_ERRNO = 0x137A8
F_NOW = 0x137B0
F_MAP = 0x137B8
F_MAPN = 0x137C0
F_MAPC = 0x137C8
F_NAMEP = 0x137D0
F_WIDTH = 0x137D8
F_COLS = 0x137E0
F_ROWS = 0x137E8
F_TTY = 0x137F0
F_UID = 0x137F8
F_GID = 0x13800
F_PASS = 0x13808
F_RANDFD = 0x13810
F_RANDNUM = 0x13818
F_RANDMAX = 0x13820
F_PASSES = 0x13828      # up to 64 pass ints
F_NPASS = 0x13928
F_ZERO = 0x13930
F_EXACT = 0x13938
F_REMOVE = 0x13940
F_VERBOSE = 0x13948
F_FORCE = 0x13950
F_SIZEARG = 0x13958
F_SRC = 0x13960
F_DST = 0x13968
F_TDIR = 0x13970
F_FMT = 0x13978
F_DEREF = 0x13980
F_FS = 0x13988
F_TERSE = 0x13990
F_PRINTF = 0x13998
F_DEPTH = 0x139A0
F_STACK = 0x139A8
F_CHILD = 0x139B0
F_UMASK = 0x139B8
F_MODEARG = 0x139C0
F_STRIP = 0x139C8
F_BACKUP = 0x139D0
F_INTER = 0x139D8
F_NOCLOB = 0x139E0
F_UPDATE = 0x139E8
F_PRESERVE = 0x139F0
F_RECUR = 0x139F8
F_NODEREF = 0x13A00
F_ONEFS = 0x13A08
F_DIRONLY = 0x13A10
F_LEAD = 0x13A18
F_CMP = 0x13A20
F_OWNER = 0x13A28
F_GROUP = 0x13A30
F_TIMEP = 0x13A38
F_IGN = 0x13A40
F_QUOTE = 0x13A48
F_SORT = 0x13A50
F_REV = 0x13A58
F_LONG = 0x13A60
F_ALL = 0x13A68
F_ALMOST = 0x13A70
F_CLASS = 0x13A78
F_INODE = 0x13A80
F_BLOCKS = 0x13A88
F_HUMAN = 0x13A90
F_NUMERIC = 0x13A98
F_COLOR = 0x13AA0
F_DIRARG = 0x13AA8
F_COMMA = 0x13AB0
F_ACROSS = 0x13AB8
F_ESCAPE = 0x13AC0
F_HIDE = 0x13AC8
F_IGNBACK = 0x13AD0
F_GROUPDIR = 0x13AD8
F_FILETYPE = 0x13AE0
F_SLASH = 0x13AE8
F_FOLLOW = 0x13AF0
F_TIMESEL = 0x13AF8
F_FULLTIME = 0x13B00
F_KILO = 0x13B08
F_WIN = 0x13B10
F_FIRST = 0x13B18
F_SAWFILE = 0x13B20
F_SAWDIR = 0x13B28
F_MULTI = 0x13B30
F_OPND = 0x13B38
F_OPNDN = 0x13B40
F_DESTDIR = 0x13B48
F_NOTARG = 0x13B50
F_LINK = 0x13B58
F_SYMLINK = 0x13B60
F_PARENTS = 0x13B68
F_ATTR = 0x13B70
F_CTX = 0x13B78
F_TARGET = 0x13B80
F_HELPONLY = 0x13B88

O_CREAT = 0x40
O_EXCL = 0x80
O_TRUNC = 0x200
O_APPEND = 0x400
O_RDWR = 2
O_DIRECTORY = 0x10000
O_NOFOLLOW = 0x20000
O_NONBLOCK = 0x800
AT_SYMLINK_NOFOLLOW = 0x100
AT_REMOVEDIR = 0x200
AT_EMPTY_PATH = 0x1000

S_IFMT = 0xF000
S_IFIFO = 0x1000
S_IFCHR = 0x2000
S_IFDIR = 0x4000
S_IFBLK = 0x6000
S_IFREG = 0x8000
S_IFLNK = 0xA000
S_IFSOCK = 0xC000

SYS_STATFS = 137
SYS_FSTATFS = 138
SYS_IOCTL = 16
SYS_CHMOD = 90
SYS_FCHMOD = 91
SYS_FCHMODAT = 268
SYS_UTIMENSAT = 280
SYS_RENAME = 82
SYS_RENAMEAT = 264
SYS_RENAMEAT2 = 316
SYS_MKDIR = 83
SYS_RMDIR = 84
SYS_UNLINK = 87
SYS_SYMLINK = 88
SYS_READLINK = 89
SYS_LINK = 86
SYS_TRUNCATE = 76
SYS_FTRUNCATE = 77
SYS_FSYNC = 74
SYS_FDATASYNC = 75
SYS_GETRANDOM = 318
SYS_CLOCK_GETTIME = 228
SYS_UMASK = 95
SYS_GETUID = 102
SYS_GETGID = 104
SYS_GETEUID = 107
SYS_GETEGID = 108
SYS_COPY_FILE_RANGE = 326
SYS_STATX = 332
SYS_FACCESSAT = 269
SYS_FORK = 57
SYS_EXECVE = 59
SYS_WAIT4 = 61
SYS_DUP3 = 292
SYS_PIPE2 = 293

TIOCGWINSZ = 0x5413
CLOCK_REALTIME = 0
MAP_PRIVATE = 0x02
MAP_ANON = 0x20
PROT_RW = 3
RENAME_NOREPLACE = 1

# linux_dirent64
DIRENT_RECLEN = 16
DIRENT_TYPE = 18
DIRENT_NAME = 19

# struct stat offsets
ST_DEV = 0
ST_INO = 8
ST_NLINK = 16
ST_MODE = 24
ST_UID = 28
ST_GID = 32
ST_RDEV = 40
ST_SIZE = 48
ST_BLKSIZE = 56
ST_BLOCKS = 64
ST_ATIME = 72
ST_ATIME_NSEC = 80
ST_MTIME = 88
ST_MTIME_NSEC = 96
ST_CTIME = 104
ST_CTIME_NSEC = 112


def intent_fd(name: str, summary: str, syscalls: list[str], extra: str = "") -> str:
    sc = ", ".join(f"`{s}`" for s in syscalls)
    extra_block = f"\n{extra}\n" if extra else "\n"
    return f"""# Intent: {name}

## Purpose

Standalone Linux x86-64 `{name}` for zerolang-coreutils. The program is a static PIE ELF64 image authored as one instruction-framed hex file `src/x86_64/{name}.hex` (ELF headers, read-only strings, and `{name}_main`). It is packed with `zero pack` and checked with `zero catalog validate` and `zero verify-elf --layout standalone --require-guard-gaps`.

## Users

- Command-line callers that expect GNU coreutils 9.4 `{name}` behavior, diagnostics, and exit status
- Reviewers checking the verified ELF layout, syscall allowlist, and GNU tests or parity checks

## Behavior and priorities

1. {summary}
2. Match GNU coreutils 9.4 on the official tests when a dedicated suite exists, including `--help`, `--version`, operand checks, and error exits.
3. Static PIE layout: read-only `PT_LOAD` for headers and strings, a 4 KiB virtual guard gap, executable code at file offset 4096 / vaddr 8192, and a non-executable `PT_GNU_STACK`. Inline syscalls are limited to {sc}.
{extra_block}
## Out of scope

- Non-Linux and non-x86-64 hosts
- Dynamic linking
- Locale-specific quoting beyond the C locale used by the GNU tests

## Trade-offs

Direct syscalls and fixed buffers keep the binary small. Diagnostics use the last component of `argv[0]`. `--help` and `--version` text identify this implementation rather than copying the GNU wording.
"""


def add_errno_strings(g: G) -> None:
    pairs = [
        ("eperm", b"Operation not permitted\n"),
        ("enoent", b"No such file or directory\n"),
        ("eio", b"Input/output error\n"),
        ("enxio", b"No such device or address\n"),
        ("e2big", b"Argument list too long\n"),
        ("ebadf", b"Bad file descriptor\n"),
        ("eagain", b"Resource temporarily unavailable\n"),
        ("enomem", b"Cannot allocate memory\n"),
        ("eacces", b"Permission denied\n"),
        ("ebusy", b"Device or resource busy\n"),
        ("eexist", b"File exists\n"),
        ("exdev", b"Invalid cross-device link\n"),
        ("enodev", b"No such device\n"),
        ("enotdir", b"Not a directory\n"),
        ("eisdir", b"Is a directory\n"),
        ("einval", b"Invalid argument\n"),
        ("enfile", b"Too many open files in system\n"),
        ("emfile", b"Too many open files\n"),
        ("enotty", b"Inappropriate ioctl for device\n"),
        ("efbig", b"File too large\n"),
        ("enospc", b"No space left on device\n"),
        ("espipe", b"Illegal seek\n"),
        ("erofs", b"Read-only file system\n"),
        ("emlink", b"Too many links\n"),
        ("epipe", b"Broken pipe\n"),
        ("erange", b"Numerical result out of range\n"),
        ("enametoolong", b"File name too long\n"),
        ("enosys", b"Function not implemented\n"),
        ("enotempty", b"Directory not empty\n"),
        ("eloop", b"Too many levels of symbolic links\n"),
        ("eoverflow", b"Value too large for defined data type\n"),
        ("eunknown", b"Unknown error\n"),
    ]
    for name, msg in pairs:
        if name not in g.s.labels:
            g.add(name, msg)


def sysc(g: G, nr: int, name: str) -> None:
    g.a.mov_ri32(RAX, nr)
    g.sys.add(name)


def startup(g: G) -> None:
    a = g.a
    a.pop(RBX, "pop argc")
    a.mov_rr(R12, RSP, "argv")
    a.and_ri(RSP, -16)
    a.sub_ri(RSP, FRAME)
    a.mov_rr(R15, RSP, "frame")
    a.store64(R15, RBX, F_ARGC)
    a.store64(R15, R12, F_ARGV)
    a.mov_rr(RAX, RBX)
    a.shl_ri(RAX, 3)
    a.add_rr(RAX, R12)
    a.add_ri(RAX, 8)
    a.store64(R15, RAX, F_ENVP)
    a.xor32(RAX)
    a.store64(R15, RAX, F_STATUS)
    a.store64(R15, RAX, F_FLAGS)
    a.load64(RDI, R12, 0)
    g.progname(RDI, RAX)
    a.store64(R15, RAX, F_PROG)


def write_fd(g: G, fd_reg) -> None:
    """Write rdx bytes from rsi to fd_reg. Sets F_STATUS=1 on failure."""
    a = g.a
    loop, done, fail = g.u("wf"), g.u("wfd"), g.u("wff")
    a.mov_rr(R13, RSI)
    a.mov_rr(R14, RDX)
    a.label(loop)
    a.test_rr(R14, R14)
    a.jz(done)
    sysc(g, SYS_WRITE, "write")
    a.mov_rr(RDI, fd_reg)
    a.mov_rr(RSI, R13)
    a.mov_rr(RDX, R14)
    a.syscall("write")
    a.test_rr(RAX, RAX)
    a.jle(fail)
    a.add_rr(R13, RAX)
    a.sub_rr(R14, RAX)
    a.jmp(loop)
    a.label(fail)
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_STATUS)
    a.label(done)


def write_stdout(g: G) -> None:
    a = g.a
    a.mov_ri(RDI, 1)
    write_fd(g, RDI)


def write_stderr(g: G) -> None:
    a = g.a
    a.mov_ri(RDI, 2)
    write_fd(g, RDI)


def write_label_fd(g: G, name: str, length: int, fd: int) -> None:
    g.a.lea_rip(RSI, name)
    g.a.mov_ri(RDX, length)
    if fd == 1:
        g.write_all_rsi_rdx(1)
    elif fd == 2:
        g.write_all_rsi_rdx(2)
    else:
        g.a.mov_ri(RDI, fd)
        write_fd(g, RDI)


def write_cstr_reg(g: G, ptr, fd: int = 1) -> None:
    g.a.mov_rr(RSI, ptr)
    g.strlen_rsi_rdx()
    g.a.mov_rr(RSI, ptr)
    g.write_all_rsi_rdx(fd)


def write_prog_err(g: G) -> None:
    a = g.a
    a.load64(RSI, R15, F_PROG)
    write_cstr_reg(g, RSI, 2)
    g.write_label("colon_sp", 2, 2)


def try_help(g: G) -> None:
    g.write_label("try_a", 5, 2)
    g.a.load64(RSI, R15, F_PROG)
    write_cstr_reg(g, RSI, 2)
    g.write_label("try_b", 31, 2)


def emit_write_errno(g: G) -> None:
    add_errno_strings(g)
    a = g.a
    a.neg(RAX)
    lengths = {
        "eperm": 24, "enoent": 26, "eio": 19, "enxio": 26, "e2big": 23,
        "ebadf": 20, "eagain": 33, "enomem": 23, "eacces": 18, "ebusy": 24,
        "eexist": 12, "exdev": 26, "enodev": 15, "enotdir": 16, "eisdir": 15,
        "einval": 17, "enfile": 30, "emfile": 20, "enotty": 31, "efbig": 15,
        "enospc": 24, "espipe": 13, "erofs": 22, "emlink": 15, "epipe": 12,
        "erange": 30, "enametoolong": 19, "enosys": 25, "enotempty": 20,
        "eloop": 34, "eoverflow": 38, "eunknown": 14,
    }
    mapping = [
        (1, "eperm"), (2, "enoent"), (5, "eio"), (6, "enxio"),
        (7, "e2big"), (9, "ebadf"), (11, "eagain"), (12, "enomem"),
        (13, "eacces"), (16, "ebusy"), (17, "eexist"), (18, "exdev"),
        (19, "enodev"), (20, "enotdir"), (21, "eisdir"), (22, "einval"),
        (23, "enfile"), (24, "emfile"), (25, "enotty"), (27, "efbig"),
        (28, "enospc"), (29, "espipe"), (30, "erofs"), (31, "emlink"),
        (32, "epipe"), (34, "erange"), (36, "enametoolong"),
        (38, "enosys"), (39, "enotempty"), (40, "eloop"),
        (75, "eoverflow"),
    ]
    done = g.u("erd")
    for num, name in mapping:
        nxt = g.u("ern")
        a.cmp_ri(RAX, num)
        a.jne(nxt)
        g.write_label(name, lengths[name], 2)
        a.jmp(done)
        a.label(nxt)
    g.write_label("eunknown", lengths["eunknown"], 2)
    a.label(done)


def fail_status(g: G, code: int = 1) -> None:
    a = g.a
    a.load64(RAX, R15, F_STATUS)
    a.cmp_ri(RAX, code)
    skip = g.u("fs")
    a.jge(skip)
    a.mov_ri(RAX, code)
    a.store64(R15, RAX, F_STATUS)
    a.label(skip)


def exit_status(g: G) -> None:
    a = g.a
    a.load64(RAX, R15, F_STATUS)
    a.test_rr(RAX, RAX)
    ok = g.u("exok")
    a.jz(ok)
    g.exit_(None)
    a.label(ok)
    g.exit_(0)


def mmap_anon(g: G, size_reg) -> None:
    a = g.a
    sysc(g, SYS_MMAP, "mmap")
    a.xor32(RDI)
    a.mov_rr(RSI, size_reg)
    a.mov_ri(RDX, PROT_RW)
    a.mov_ri(R10, MAP_PRIVATE | MAP_ANON)
    a.mov_ri(R8, -1)
    a.xor32(R9)
    a.syscall("mmap")


def open_path(g: G, path_reg, flags, mode: int = 0) -> None:
    a = g.a
    sysc(g, SYS_OPENAT, "openat")
    a.mov_ri(RDI, AT_FDCWD)
    a.mov_rr(RSI, path_reg)
    if isinstance(flags, int):
        a.mov_ri32(RDX, flags)
    else:
        a.mov_rr(RDX, flags)
    a.mov_ri32(R10, mode)
    a.syscall("openat")


def close_reg(g: G, fd_reg) -> None:
    a = g.a
    sysc(g, SYS_CLOSE, "close")
    a.mov_rr(RDI, fd_reg)
    a.syscall("close")


def stat_path(g: G, path_reg, buf_disp: int, flags: int = 0) -> None:
    a = g.a
    sysc(g, SYS_NEWFSTATAT, "newfstatat")
    a.mov_ri(RDI, AT_FDCWD)
    a.mov_rr(RSI, path_reg)
    a.lea_base_disp(RDX, R15, buf_disp)
    a.mov_ri32(R10, flags)
    a.syscall("newfstatat")


def fstat_fd(g: G, fd_reg, buf_disp: int) -> None:
    a = g.a
    sysc(g, SYS_FSTAT, "fstat")
    a.mov_rr(RDI, fd_reg)
    a.lea_base_disp(RSI, R15, buf_disp)
    a.syscall("fstat")


def strlen_reg(g: G, src, dst) -> None:
    a = g.a
    loop, done = g.u("slr"), g.u("slrd")
    tmp = R11 if dst == RAX else RAX
    a.mov_rr(dst, src)
    a.label(loop)
    a.load8(tmp, dst)
    a.test_rr(tmp, tmp)
    a.jz(done)
    a.inc(dst)
    a.jmp(loop)
    a.label(done)
    a.sub_rr(dst, src)


def copy_cstr(g: G, src, dst) -> None:
    a = g.a
    loop, done = g.u("cp"), g.u("cpd")
    a.mov_rr(R8, src)
    a.mov_rr(R9, dst)
    a.label(loop)
    a.load8(RAX, R8)
    a.store8_r(R9, RAX)
    a.test_rr(RAX, RAX)
    a.jz(done)
    a.inc(R8)
    a.inc(R9)
    a.jmp(loop)
    a.label(done)


def copy_bytes(g: G, src, dst, nreg) -> None:
    a = g.a
    loop, done = g.u("cb"), g.u("cbd")
    a.mov_rr(R8, src)
    a.mov_rr(R9, dst)
    a.mov_rr(RCX, nreg)
    a.label(loop)
    a.test_rr(RCX, RCX)
    a.jz(done)
    a.load8(RAX, R8)
    a.store8_r(R9, RAX)
    a.inc(R8)
    a.inc(R9)
    a.dec(RCX)
    a.jmp(loop)
    a.label(done)


def streq(g: G, left, right, yes: str, no: str) -> None:
    a = g.a
    loop = g.u("seq")
    a.mov_rr(R8, left)
    a.mov_rr(R9, right)
    a.label(loop)
    a.load8(RAX, R8)
    a.load8(RCX, R9)
    a.cmp_rr(RAX, RCX)
    a.jne(no)
    a.test_rr(RAX, RAX)
    a.jz(yes)
    a.inc(R8)
    a.inc(R9)
    a.jmp(loop)


def starts_with_label(g: G, text, prefix_label: str, yes: str, no: str) -> None:
    a = g.a
    loop = g.u("sw")
    a.mov_rr(R8, text)
    a.lea_rip(R9, prefix_label)
    a.label(loop)
    a.load8(RCX, R9)
    a.test_rr(RCX, RCX)
    a.jz(yes)
    a.load8(RAX, R8)
    a.cmp_rr(RAX, RCX)
    a.jne(no)
    a.inc(R8)
    a.inc(R9)
    a.jmp(loop)


def prefix_eq(g: G, text, prefix_label: str, yes: str, no: str) -> None:
    """True when text is a non-empty prefix of the NUL-terminated label."""
    a = g.a
    loop, empty = g.u("pe"), g.u("pee")
    a.mov_rr(R8, text)
    a.lea_rip(R9, prefix_label)
    a.load8(RAX, R8)
    a.test_rr(RAX, RAX)
    a.jz(no)
    a.label(loop)
    a.load8(RAX, R8)
    a.test_rr(RAX, RAX)
    a.jz(yes)
    a.load8(RCX, R9)
    a.cmp_rr(RAX, RCX)
    a.jne(no)
    a.inc(R8)
    a.inc(R9)
    a.jmp(loop)
    a.label(empty)
    a.jmp(no)


def last_component(g: G, path, dst) -> None:
    a = g.a
    loop, slash, done, keep = g.u("lc"), g.u("lcs"), g.u("lcd"), g.u("lck")
    a.mov_rr(dst, path)
    a.mov_rr(R8, path)
    a.label(loop)
    a.load8(RCX, R8)
    a.test_rr(RCX, RCX)
    a.jz(done)
    a.cmp_ri(RCX, 0x2F)
    a.jne(slash)
    a.lea_base_disp(R9, R8, 1)
    a.load8(RAX, R9)
    a.test_rr(RAX, RAX)
    a.jz(slash)
    a.mov_rr(dst, R9)
    a.label(slash)
    a.inc(R8)
    a.jmp(loop)
    a.label(done)
    a.load8(RCX, dst)
    a.test_rr(RCX, RCX)
    a.jnz(keep)
    a.mov_rr(dst, path)
    a.label(keep)


def join_path(g: G, dir_reg, name_reg, dst_disp: int) -> None:
    """Write dir/name into frame dst_disp. dst is a frame offset."""
    a = g.a
    a.lea_base_disp(RDI, R15, dst_disp)
    copy_cstr(g, dir_reg, RDI)
    strlen_reg(g, dir_reg, RAX)
    a.lea_base_disp(RDI, R15, dst_disp)
    a.add_rr(RDI, RAX)
    a.test_rr(RAX, RAX)
    noslash = g.u("jns")
    a.jz(noslash)
    a.lea_base_disp(R8, RDI, -1)
    a.load8(RCX, R8)
    a.cmp_ri(RCX, 0x2F)
    a.je(noslash)
    a.store8_ri(RDI, 0x2F)
    a.inc(RDI)
    a.label(noslash)
    copy_cstr(g, name_reg, RDI)


def print_u64(g: G, val_reg, fd: int = 1, newline: bool = False) -> None:
    a = g.a
    a.mov_rr(RAX, val_reg)
    a.lea_base_disp(RDI, R15, F_SCRATCH + 64)
    if newline:
        a.store8_ri(RDI, 0x0A)
    else:
        a.store8_ri(RDI, 0)
    a.mov_ri(R8, 10)
    loop = g.u("utoa")
    a.label(loop)
    a.xor32(RDX)
    a.div(R8)
    a.add_ri(RDX, ord("0"))
    a.dec(RDI)
    a.store8_r(RDI, RDX)
    a.test_rr(RAX, RAX)
    a.jnz(loop)
    a.mov_rr(RSI, RDI)
    a.lea_base_disp(RDX, R15, F_SCRATCH + 64 + (1 if newline else 0))
    a.sub_rr(RDX, RSI)
    g.write_all_rsi_rdx(fd)


def print_u64_pad(g: G, val_reg, width_reg, fd: int = 1) -> None:
    """Print unsigned val_reg, left-padded with spaces to width_reg."""
    a = g.a
    a.store64(R15, width_reg, F_WIDTH)
    a.mov_rr(RAX, val_reg)
    a.lea_base_disp(RDI, R15, F_SCRATCH + 64)
    a.store8_ri(RDI, 0)
    a.mov_ri(R8, 10)
    loop = g.u("utp")
    a.label(loop)
    a.xor32(RDX)
    a.div(R8)
    a.add_ri(RDX, ord("0"))
    a.dec(RDI)
    a.store8_r(RDI, RDX)
    a.test_rr(RAX, RAX)
    a.jnz(loop)
    a.store64(R15, RDI, F_PTR)
    strlen_reg(g, RDI, RAX)
    a.load64(RCX, R15, F_WIDTH)
    a.cmp_rr(RAX, RCX)
    nopad = g.u("utpn")
    a.jae(nopad)
    a.sub_rr(RCX, RAX)
    a.store64(R15, RCX, F_COUNT)
    pad = g.u("utpp")
    a.label(pad)
    a.load64(RCX, R15, F_COUNT)
    a.test_rr(RCX, RCX)
    a.jz(nopad)
    a.lea_base_disp(RSI, R15, F_SCRATCH)
    a.store8_ri(RSI, 0x20)
    a.mov_ri(RDX, 1)
    g.write_all_rsi_rdx(fd)
    a.load64(RCX, R15, F_COUNT)
    a.dec(RCX)
    a.store64(R15, RCX, F_COUNT)
    a.jmp(pad)
    a.label(nopad)
    a.load64(RSI, R15, F_PTR)
    strlen_reg(g, RSI, RDX)
    a.load64(RSI, R15, F_PTR)
    g.write_all_rsi_rdx(fd)


def parse_u64(g: G, ptr_reg, dst_slot: int, ok: str, bad: str) -> None:
    """Parse unsigned decimal/octal/hex at ptr_reg into dst_slot."""
    a = g.a
    a.mov_rr(R8, ptr_reg)
    a.xor32(RAX)
    a.store64(R15, RAX, dst_slot)
    a.load8(RCX, R8)
    a.test_rr(RCX, RCX)
    a.jz(bad)
    a.mov_ri(R9, 10)
    a.cmp_ri(RCX, ord("0"))
    dec = g.u("pud")
    a.jne(dec)
    a.inc(R8)
    a.load8(RCX, R8)
    a.cmp_ri(RCX, ord("x"))
    hexp = g.u("puh")
    a.je(hexp)
    a.cmp_ri(RCX, ord("X"))
    a.je(hexp)
    a.test_rr(RCX, RCX)
    a.jz(ok)
    a.mov_ri(R9, 8)
    a.jmp(dec)
    a.label(hexp)
    a.inc(R8)
    a.mov_ri(R9, 16)
    a.label(dec)
    loop, done = g.u("pul"), g.u("pue")
    a.label(loop)
    a.load8(RCX, R8)
    a.test_rr(RCX, RCX)
    a.jz(done)
    a.cmp_ri(RCX, ord("0"))
    a.jb(bad)
    a.cmp_ri(RCX, ord("9"))
    digit = g.u("pudg")
    a.jbe(digit)
    a.cmp_ri(R9, 16)
    a.jne(bad)
    a.cmp_ri(RCX, ord("a"))
    hexlo = g.u("puhl")
    a.jae(hexlo)
    a.cmp_ri(RCX, ord("A"))
    a.jb(bad)
    a.cmp_ri(RCX, ord("F"))
    a.ja(bad)
    a.sub_ri(RCX, ord("A") - 10)
    a.jmp(digit + "v")
    a.label(hexlo)
    a.cmp_ri(RCX, ord("f"))
    a.ja(bad)
    a.sub_ri(RCX, ord("a") - 10)
    a.jmp(digit + "v")
    a.label(digit)
    a.sub_ri(RCX, ord("0"))
    a.cmp_rr(RCX, R9)
    a.jae(bad)
    a.label(digit + "v")
    a.load64(RAX, R15, dst_slot)
    a.mul64(R9)
    a.add_rr(RAX, RCX)
    a.store64(R15, RAX, dst_slot)
    a.inc(R8)
    a.jmp(loop)
    a.label(done)
    a.jmp(ok)


def help_ver_scan(g: G) -> None:
    g.scan_help_version_all(0, 0)


def common_strings(g: G, help_txt: bytes, ver_txt: bytes) -> None:
    g.common(help_txt, ver_txt)
    add_errno_strings(g)


def short_help(name: str, usage: str) -> bytes:
    return (
        f"Usage: {name} {usage}\n"
        f"      --help        display this help and exit\n"
        f"      --version     output version information and exit\n"
    ).encode()


def version_line(name: str) -> bytes:
    return f"{name} (zerolang-coreutils) 0.1.0\n".encode()


def missing_operand(g: G) -> None:
    write_prog_err(g)
    if "missop" not in g.s.labels:
        g.add("missop", b"missing operand\n")
    g.write_label("missop", 16, 2)
    try_help(g)
    g.exit_(1)


def extra_operand(g: G, ptr) -> None:
    write_prog_err(g)
    if "extraop" not in g.s.labels:
        g.add("extraop", b"extra operand '")
        g.add("quote_nl", b"'\n")
    g.write_label("extraop", 15, 2)
    write_cstr_reg(g, ptr, 2)
    g.write_label("quote_nl", 2, 2)
    try_help(g)
    g.exit_(1)


def diag_cannot(g: G, verb_label: str, verb_len: int, path_reg, err_rax_saved: bool = False) -> None:
    """prog: verb 'path': errno"""
    a = g.a
    if not err_rax_saved:
        a.store64(R15, RAX, F_ERRNO)
    write_prog_err(g)
    g.write_label(verb_label, verb_len, 2)
    if "q1" not in g.s.labels:
        g.add("q1", b"'")
        g.add("q2", b"': ")
    g.write_label("q1", 1, 2)
    write_cstr_reg(g, path_reg, 2)
    g.write_label("q2", 3, 2)
    a.load64(RAX, R15, F_ERRNO)
    emit_write_errno(g)
    fail_status(g, 1)
