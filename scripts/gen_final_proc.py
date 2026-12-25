#!/usr/bin/env python3
"""Emit kill and stty for zerolang-coreutils."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gen_tiny import (
    F_ARGC, F_ARGV, F_BIG, F_FLAGS, F_PATH, F_PROG, F_SCRATCH, F_STATUS,
    F_TMP, F_TMP2, F_TMP3, FRAME, G, UTILS,
)
from hexasm import (
    AT_FDCWD, O_NONBLOCK, O_RDONLY,
    RAX, RBX, RCX, RDI, RDX, RSI, RSP, R8, R9, R10, R11, R12, R13, R14, R15,
    SYS_CLOSE, SYS_EXIT_GROUP, SYS_IOCTL, SYS_KILL, SYS_OPENAT, SYS_WRITE,
)

# Extra frame slots inside FRAME (0x24000)
F_SIG = 0x23168
F_MODE = 0x23170
F_IDX = 0x23178
F_FD = 0x23180
F_DEV = 0x23188
F_DIRTY = 0x23190
F_HAS_ARGS = 0x23198
F_PASS = 0x231A0
F_TCSET_REQ = 0x231A8
F_OLD_MODE = 0x231B0
F_CC_OFF = 0x231B8
F_TERMIOS = 0x23200  # 64 bytes
F_WINSZ = 0x23240    # 16 bytes
F_NUMBUF = 0x23260   # 64 bytes
F_UPBUF = 0x232A0    # 64 bytes
F_RECOVER = 0x23300  # 64 bytes

# ioctl requests (Linux x86-64)
TCGETS = 0x5401
TCSETS = 0x5402
TCSETSW = 0x5403
TIOCGWINSZ = 0x5413
TIOCSWINSZ = 0x5414

# termios flag bits (Linux x86-64)
# c_iflag
IGNBRK = 0x0001
BRKINT = 0x0002
IGNPAR = 0x0004
PARMRK = 0x0008
INPCK = 0x0010
ISTRIP = 0x0020
INLCR = 0x0040
IGNCR = 0x0080
ICRNL = 0x0100
IXON = 0x0400
IXOFF = 0x1000
IMAXBEL = 0x2000
IUTF8 = 0x4000

# c_oflag
OPOST = 0x0001
ONLCR = 0x0004

# c_cflag
CBAUD = 0x100F
CSIZE = 0x0030
CS8 = 0x0030
CREAD = 0x0080
PARENB = 0x0100
HUPCL = 0x0400
CLOCAL = 0x0800

# c_lflag
ISIG = 0x0001
ICANON = 0x0002
ECHO = 0x0008
ECHOE = 0x0010
ECHOK = 0x0020
ECHONL = 0x0040
NOFLSH = 0x0080
TOSTOP = 0x0100
IEXTEN = 0x8000

# Signals 0..31 and real-time signals 34..64 (Linux x86-64 glibc)
SIGNALS: list[tuple[int, str]] = [
    (0, "EXIT"),
    (1, "HUP"),
    (2, "INT"),
    (3, "QUIT"),
    (4, "ILL"),
    (5, "TRAP"),
    (6, "ABRT"),
    (7, "BUS"),
    (8, "FPE"),
    (9, "KILL"),
    (10, "USR1"),
    (11, "SEGV"),
    (12, "USR2"),
    (13, "PIPE"),
    (14, "ALRM"),
    (15, "TERM"),
    (16, "STKFLT"),
    (17, "CHLD"),
    (18, "CONT"),
    (19, "STOP"),
    (20, "TSTP"),
    (21, "TTIN"),
    (22, "TTOU"),
    (23, "URG"),
    (24, "XCPU"),
    (25, "XFSZ"),
    (26, "VTALRM"),
    (27, "PROF"),
    (28, "WINCH"),
    (29, "IO"),
    (30, "PWR"),
    (31, "SYS"),
    (34, "RTMIN"),
    *[(34 + i, f"RTMIN+{i}") for i in range(1, 16)],
    *[(64 - i, f"RTMAX-{i}") for i in range(14, 0, -1)],
    (64, "RTMAX"),
]

SIGNAL_ALIASES: list[tuple[str, int]] = [
    ("IOT", 6),
    ("CLD", 17),
    ("POLL", 29),
]

BAUD_MAP: list[tuple[int, str]] = [
    (0o000000, "0"),
    (0o000001, "50"),
    (0o000002, "75"),
    (0o000003, "110"),
    (0o000004, "134"),
    (0o000005, "150"),
    (0o000006, "200"),
    (0o000007, "300"),
    (0o000010, "600"),
    (0o000011, "1200"),
    (0o000012, "1800"),
    (0o000013, "2400"),
    (0o000014, "4800"),
    (0o000015, "9600"),
    (0o000016, "19200"),
    (0o000017, "38400"),
    (0o010001, "57600"),
    (0o010002, "115200"),
    (0o010003, "230400"),
    (0o010004, "460800"),
    (0o010005, "500000"),
    (0o010006, "576000"),
    (0o010007, "921600"),
    (0o010010, "1000000"),
    (0o010011, "1152000"),
    (0o010012, "1500000"),
    (0o010013, "2000000"),
    (0o010014, "2500000"),
    (0o010015, "3000000"),
    (0o010016, "3500000"),
    (0o010017, "4000000"),
]

BAUD_ALIASES: list[tuple[int, str, str]] = [
    (0o000004, "134_5", "134.5"),
    (0o000016, "exta", "exta"),
    (0o000017, "extb", "extb"),
]

# Linux x86-64 c_cc control character names and indices
CONTROL_CHARS: list[tuple[str, int, bool]] = [
    # (name, cc_index, is_numeric_only)
    ("intr", 0, False),
    ("quit", 1, False),
    ("erase", 2, False),
    ("kill", 3, False),
    ("eof", 4, False),
    ("time", 5, True),
    ("min", 6, True),
    ("swtch", 7, False),
    ("start", 8, False),
    ("stop", 9, False),
    ("susp", 10, False),
    ("eol", 11, False),
    ("rprnt", 12, False),
    ("discard", 13, False),
    ("flush", 13, False),
    ("werase", 14, False),
    ("lnext", 15, False),
    ("eol2", 16, False),
]


def intent_doc(name: str, summary: str, syscalls: list[str], extra: str = "") -> str:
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
3. Static PIE layout: read-only `PT_LOAD` for headers and strings, a 4 KiB virtual guard gap, executable code at file offset 4096 / vaddr 8192, and a non-executable `PT_GNU_STACK`. Inline syscalls are limited to {sc}.{extra_block}
## Out of scope

- Non-Linux and non-x86-64 hosts
- Dynamic linking
- Locale-specific quoting beyond the C locale used by the GNU tests

## Trade-offs

Direct syscalls and fixed buffers keep the binary small. Diagnostics use the last component of `argv[0]`. `--help` and `--version` text identify this implementation rather than copying the GNU wording.
"""


def emit_write_u64(g: G, val_reg, fd: int = 1) -> None:
    """Format unsigned 64-bit integer in val_reg as decimal and write to fd."""
    a = g.a
    loop = g.u("u64l")
    a.mov_rr(RAX, val_reg)
    a.lea_base_disp(R8, R15, F_NUMBUF + 32)
    a.mov_rr(R9, R8)
    a.mov_ri(RCX, 10)
    a.label(loop)
    a.xor32(RDX)
    a.div(RCX)
    a.add_ri(RDX, 0x30)
    a.dec(R8)
    a.store8_r(R8, RDX)
    a.test_rr(RAX, RAX)
    a.jnz(loop)
    a.mov_rr(RSI, R8)
    a.mov_rr(RDX, R9)
    a.sub_rr(RDX, R8)
    g.write_all_rsi_rdx(fd)


def emit_write_hex(g: G, val_reg, fd: int = 1) -> None:
    """Format unsigned 64-bit integer in val_reg as lowercase hex and write to fd."""
    a = g.a
    loop, digit, store = g.u("hxl"), g.u("hxd"), g.u("hxs")
    a.mov_rr(RAX, val_reg)
    a.lea_base_disp(R8, R15, F_NUMBUF + 32)
    a.mov_rr(R9, R8)
    a.label(loop)
    a.mov_rr(RDX, RAX)
    a.and_ri(RDX, 0xF)
    a.cmp_ri(RDX, 10)
    a.jb(digit)
    a.add_ri(RDX, 0x61 - 10)  # 'a' - 10
    a.jmp(store)
    a.label(digit)
    a.add_ri(RDX, 0x30)
    a.label(store)
    a.dec(R8)
    a.store8_r(R8, RDX)
    a.shr_ri(RAX, 4)
    a.test_rr(RAX, RAX)
    a.jnz(loop)
    a.mov_rr(RSI, R8)
    a.mov_rr(RDX, R9)
    a.sub_rr(RDX, R8)
    g.write_all_rsi_rdx(fd)


def emit_parse_pid(g: G, ptr_reg, out_reg, ok_lbl: str, bad_lbl: str) -> None:
    """Parse signed 32-bit decimal pid_t from C string in ptr_reg into out_reg."""
    a = g.a
    loop, neg_check, done, finish, check_pos = (
        g.u("pp_l"), g.u("pp_nc"), g.u("pp_d"), g.u("pp_f"), g.u("pp_cp")
    )
    a.mov_rr(R8, ptr_reg)
    a.xor32(R9)   # sign flag: 0=pos, 1=neg
    a.xor32(R10)  # accumulator
    a.load8(RAX, R8)
    a.test_rr(RAX, RAX)
    a.jz(bad_lbl)
    a.cmp_ri(RAX, 0x2D)  # '-'
    a.jne(neg_check)
    a.mov_ri(R9, 1)
    a.inc(R8)
    a.load8(RAX, R8)
    a.test_rr(RAX, RAX)
    a.jz(bad_lbl)
    a.jmp(loop)
    a.label(neg_check)
    a.cmp_ri(RAX, 0x2B)  # '+'
    a.jne(loop)
    a.inc(R8)
    a.load8(RAX, R8)
    a.test_rr(RAX, RAX)
    a.jz(bad_lbl)
    a.label(loop)
    a.load8(RAX, R8)
    a.test_rr(RAX, RAX)
    a.jz(done)
    a.sub_ri(RAX, 0x30)
    a.cmp_ri(RAX, 9)
    a.ja(bad_lbl)
    a.imul_ri(R10, 10)
    a.add_rr(R10, RAX)
    a.mov_ri(RCX, 0x80000000)
    a.cmp_rr(R10, RCX)
    a.ja(bad_lbl)
    a.inc(R8)
    a.jmp(loop)
    a.label(done)
    a.test_rr(R9, R9)
    a.jz(check_pos)
    a.neg(R10)
    a.jmp(finish)
    a.label(check_pos)
    a.mov_ri(RCX, 0x7FFFFFFF)
    a.cmp_rr(R10, RCX)
    a.ja(bad_lbl)
    a.label(finish)
    a.mov_rr(out_reg, R10)
    a.jmp(ok_lbl)


def emit_parse_c_u64(g: G, ptr_reg, max_val: int, out_reg, ok_lbl: str, bad_lbl: str) -> None:
    """Parse unsigned C-style integer (decimal, 0x hex, 0 octal) <= max_val."""
    a = g.a
    chk_oct, dec_loop, oct_loop, hex_loop, hd_low, hd_up, hd_add, done = (
        g.u("cu_co"), g.u("cu_dl"), g.u("cu_ol"), g.u("cu_hl"),
        g.u("cu_hlw"), g.u("cu_hup"), g.u("cu_had"), g.u("cu_dn"),
    )
    a.mov_rr(R8, ptr_reg)
    a.xor32(R10)
    a.mov_ri(R11, max_val)
    a.load8(RAX, R8, 0)
    a.test_rr(RAX, RAX)
    a.jz(bad_lbl)
    a.cmp_ri(RAX, 0x30)  # '0'
    a.jne(dec_loop)
    a.load8(RAX, R8, 1)
    a.test_rr(RAX, RAX)
    a.jz(done)  # literal "0"
    a.cmp_ri(RAX, 0x78)  # 'x'
    a.je(chk_oct)
    a.cmp_ri(RAX, 0x58)  # 'X'
    a.je(chk_oct)
    # Octal starting at R8 + 1
    a.inc(R8)
    a.label(oct_loop)
    a.load8(RAX, R8, 0)
    a.test_rr(RAX, RAX)
    a.jz(done)
    a.sub_ri(RAX, 0x30)
    a.cmp_ri(RAX, 7)
    a.ja(bad_lbl)
    a.shl_ri(R10, 3)
    a.or_rr(R10, RAX)
    a.cmp_rr(R10, R11)
    a.ja(bad_lbl)
    a.inc(R8)
    a.jmp(oct_loop)

    # Hex starting at R8 + 2
    a.label(chk_oct)
    a.add_ri(R8, 2)
    a.load8(RAX, R8, 0)
    a.test_rr(RAX, RAX)
    a.jz(bad_lbl)
    a.label(hex_loop)
    a.load8(RAX, R8, 0)
    a.test_rr(RAX, RAX)
    a.jz(done)
    a.cmp_ri(RAX, 0x30)
    a.jb(bad_lbl)
    a.cmp_ri(RAX, 0x39)
    a.ja(hd_up)
    a.sub_ri(RAX, 0x30)
    a.jmp(hd_add)
    a.label(hd_up)
    a.cmp_ri(RAX, 0x41)
    a.jb(bad_lbl)
    a.cmp_ri(RAX, 0x46)
    a.ja(hd_low)
    a.sub_ri(RAX, 0x41 - 10)
    a.jmp(hd_add)
    a.label(hd_low)
    a.cmp_ri(RAX, 0x61)
    a.jb(bad_lbl)
    a.cmp_ri(RAX, 0x66)
    a.ja(bad_lbl)
    a.sub_ri(RAX, 0x61 - 10)
    a.label(hd_add)
    a.shl_ri(R10, 4)
    a.or_rr(R10, RAX)
    a.cmp_rr(R10, R11)
    a.ja(bad_lbl)
    a.inc(R8)
    a.jmp(hex_loop)

    # Decimal
    a.label(dec_loop)
    a.load8(RAX, R8, 0)
    a.test_rr(RAX, RAX)
    a.jz(done)
    a.sub_ri(RAX, 0x30)
    a.cmp_ri(RAX, 9)
    a.ja(bad_lbl)
    a.imul_ri(R10, 10)
    a.add_rr(R10, RAX)
    a.cmp_rr(R10, R11)
    a.ja(bad_lbl)
    a.inc(R8)
    a.jmp(dec_loop)

    a.label(done)
    a.mov_rr(out_reg, R10)
    a.jmp(ok_lbl)


def emit_uppercase_strip_sig(g: G, src_reg) -> None:
    """Copy C string in src_reg to F_UPBUF uppercased, stripping leading 'SIG'."""
    a = g.a
    loop, nextc, done, nosig = g.u("up_l"), g.u("up_n"), g.u("up_d"), g.u("up_ns")
    a.mov_rr(R8, src_reg)
    a.lea_base_disp(R9, R15, F_UPBUF)
    a.xor32(R10)  # count
    a.label(loop)
    a.load8(RAX, R8)
    a.test_rr(RAX, RAX)
    a.jz(done)
    a.cmp_ri(R10, 60)
    a.jae(done)
    a.cmp_ri(RAX, 0x61)  # 'a'
    a.jb(nextc)
    a.cmp_ri(RAX, 0x7A)  # 'z'
    a.ja(nextc)
    a.sub_ri(RAX, 32)
    a.label(nextc)
    a.store8_r(R9, RAX)
    a.inc(R8)
    a.inc(R9)
    a.inc(R10)
    a.jmp(loop)
    a.label(done)
    a.store8_ri(R9, 0)
    # Check if starts with "SIG" and has at least 4 chars
    a.lea_base_disp(R8, R15, F_UPBUF)
    a.load8(RAX, R8, 0)
    a.cmp_ri(RAX, 0x53)  # 'S'
    a.jne(nosig)
    a.load8(RAX, R8, 1)
    a.cmp_ri(RAX, 0x49)  # 'I'
    a.jne(nosig)
    a.load8(RAX, R8, 2)
    a.cmp_ri(RAX, 0x47)  # 'G'
    a.jne(nosig)
    a.load8(RAX, R8, 3)
    a.test_rr(RAX, RAX)
    a.jz(nosig)
    a.add_ri(R8, 3)
    a.label(nosig)
    # Result pointer in R8


def emit_operand2sig(g: G, ptr_reg, out_num_reg, out_isdigit_reg, ok_lbl: str, bad_lbl: str) -> None:
    """GNU coreutils operand2sig: convert signal name or number/status to signum."""
    a = g.a
    by_name, num_loop, num_done, mask_7f, mask_done, chk_rt, num_valid = (
        g.u("o2s_nm"), g.u("o2s_nl"), g.u("o2s_nd"), g.u("o2s_7f"),
        g.u("o2s_md"), g.u("o2s_rt"), g.u("o2s_ok"),
    )
    a.mov_rr(R8, ptr_reg)
    a.load8(RAX, R8, 0)
    a.cmp_ri(RAX, 0x30)  # '0'
    a.jb(by_name)
    a.cmp_ri(RAX, 0x39)  # '9'
    a.ja(by_name)

    # Numeric signal or exit status (starts with '0'..'9')
    a.xor32(R10)
    a.mov_ri(R11, 0x7FFFFFFF)
    a.label(num_loop)
    a.load8(RAX, R8, 0)
    a.test_rr(RAX, RAX)
    a.jz(num_done)
    a.sub_ri(RAX, 0x30)
    a.cmp_ri(RAX, 9)
    a.ja(bad_lbl)
    a.imul_ri(R10, 10)
    a.add_rr(R10, RAX)
    a.cmp_rr(R10, R11)
    a.ja(bad_lbl)
    a.inc(R8)
    a.jmp(num_loop)

    a.label(num_done)
    # signum &= signum >= 0xFF ? 0xFF : 0x7F
    a.cmp_ri(R10, 0xFF)
    a.jb(mask_7f)
    a.and_ri(R10, 0xFF)
    a.jmp(mask_done)
    a.label(mask_7f)
    a.and_ri(R10, 0x7F)
    a.label(mask_done)
    a.cmp_ri(R10, 31)
    a.jbe(num_valid)
    a.label(chk_rt)
    a.cmp_ri(R10, 34)
    a.jb(bad_lbl)
    a.cmp_ri(R10, 64)
    a.ja(bad_lbl)
    a.label(num_valid)
    a.mov_rr(out_num_reg, R10)
    a.mov_ri(out_isdigit_reg, 1)
    a.jmp(ok_lbl)

    # Signal name lookup (case-insensitive, optional leading "SIG")
    a.label(by_name)
    emit_uppercase_strip_sig(g, ptr_reg)
    a.store64(R15, R8, F_TMP2)
    for num, _ in SIGNALS:
        hit, nxt = g.u("o2sn_h"), g.u("o2sn_n")
        a.load64(RDI, R15, F_TMP2)
        g.eq_opt(RDI, f"sig_{num}", hit, nxt)
        a.label(hit)
        a.mov_ri(out_num_reg, num)
        a.xor32(out_isdigit_reg)
        a.jmp(ok_lbl)
        a.label(nxt)
    for alias, num in SIGNAL_ALIASES:
        hit, nxt = g.u("o2sa_h"), g.u("o2sa_n")
        a.load64(RDI, R15, F_TMP2)
        g.eq_opt(RDI, f"siga_{alias}", hit, nxt)
        a.label(hit)
        a.mov_ri(out_num_reg, num)
        a.xor32(out_isdigit_reg)
        a.jmp(ok_lbl)
        a.label(nxt)
    a.jmp(bad_lbl)


def gen_kill() -> None:
    g = G("kill")
    a = g.a

    help_txt = (
        b"Usage: kill [-s SIGNAL | -SIGNAL] PID...\n"
        b"  or:  kill -l [SIGNAL]...\n"
        b"  or:  kill -t [SIGNAL]...\n"
        b"Send signals to processes, or list signals.\n\n"
        b"  -s, --signal=SIGNAL  specify the name or number of the signal to be sent\n"
        b"  -l, --list           list signal names, or convert signal names to/from numbers\n"
        b"  -t, --table          print a table of signal information\n"
        b"      --help           display this help and exit\n"
        b"      --version        output version information and exit\n"
    )
    ver_txt = b"kill (zerolang-coreutils) 0.1\n"
    g.common(help_txt, ver_txt)

    g.addz("opt_dashdash", "--")
    g.addz("opt_signal", "--signal")
    g.addz("opt_list", "--list")
    g.addz("opt_table", "--table")
    g.add("err_noargs", b"no process ID specified\n")
    g.add("err_invsig_a", b"'")
    g.add("err_invsig_b", b"': invalid signal\n")
    g.add("err_invpid_a", b"'")
    g.add("err_invpid_b", b"': invalid process id\n")
    g.add("err_invopt_a", b"invalid option -- '")
    g.add("err_invopt_b", b"'\n")
    g.add("err_mult_list", b"multiple -l or -t options specified\n")
    g.add("err_mult_sig", b"multiple signals specified\n")
    g.add("err_comb_list", b"cannot combine signal with -l or -t\n")
    g.add("err_esrch", b": No such process\n")
    g.add("err_eperm", b": Operation not permitted\n")
    g.add("err_einval", b": Invalid argument\n")
    g.add("err_other", b": kill failed\n")
    g.add("err_reqarg", b"option requires an argument\n")

    # Add signal name and table row strings
    for num, name in SIGNALS:
        g.addz(f"sig_{num}", name)
        g.add(f"trow_{num}", f"{num:2d} {name}\n".encode())
    for alias, _ in SIGNAL_ALIASES:
        g.addz(f"siga_{alias}", alias)

    # Pre-formatted full list and table strings
    list_all = ("\n".join(name for num, name in SIGNALS if num >= 1) + "\n").encode()
    table_all = ("".join(f"{num:2d} {name}\n" for num, name in SIGNALS if num >= 1)).encode()
    g.add("list_all", list_all)
    g.add("table_all", table_all)

    g.startup()

    # Defaults: F_SIG = -1 (unset), F_MODE = 0 (0=send, 1=list, 2=table)
    a.mov_ri(RAX, -1)
    a.store64(R15, RAX, F_SIG)
    a.xor32(RAX)
    a.store64(R15, RAX, F_MODE)

    # Option parsing loop: R13 = arg index (starts at 1)
    a.mov_ri(R13, 1)
    a.label("opt_loop")
    a.store64(R15, R13, F_IDX)
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("opts_done")
    g.argv_i(R13, RDI)
    a.store64(R15, RDI, F_TMP)

    # Check --help / --version / --
    g.eq_opt(RDI, "opt_help", "do_help", "chk_ver")
    a.label("chk_ver")
    a.load64(RDI, R15, F_TMP)
    g.eq_opt(RDI, "opt_ver", "do_ver", "chk_dd")
    a.label("chk_dd")
    a.load64(RDI, R15, F_TMP)
    g.eq_opt(RDI, "opt_dashdash", "eat_dd", "chk_dash")
    a.label("eat_dd")
    a.load64(R13, R15, F_IDX)
    a.inc(R13)
    a.jmp("opts_done")

    a.label("chk_dash")
    a.load64(RDI, R15, F_TMP)
    a.load8(RAX, RDI, 0)
    a.cmp_ri(RAX, 0x2D)  # '-'
    a.jne("opts_done")
    a.load8(RAX, RDI, 1)
    a.test_rr(RAX, RAX)
    a.jz("opts_done")

    # Long options (--...)
    a.cmp_ri(RAX, 0x2D)  # '-'
    a.jne("chk_short")
    g.eq_opt(RDI, "opt_list", "set_long_list", "chk_table_long")
    a.label("set_long_list")
    a.load64(RAX, R15, F_MODE)
    a.test_rr(RAX, RAX)
    a.jnz("err_mult_list_opt")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_MODE)
    a.load64(R13, R15, F_IDX)
    a.inc(R13)
    a.jmp("opt_loop")

    a.label("chk_table_long")
    a.load64(RDI, R15, F_TMP)
    g.eq_opt(RDI, "opt_table", "set_long_table", "chk_sig_long")
    a.label("set_long_table")
    a.load64(RAX, R15, F_MODE)
    a.test_rr(RAX, RAX)
    a.jnz("err_mult_list_opt")
    a.mov_ri(RAX, 2)
    a.store64(R15, RAX, F_MODE)
    a.load64(R13, R15, F_IDX)
    a.inc(R13)
    a.jmp("opt_loop")

    a.label("chk_sig_long")
    a.load64(RDI, R15, F_TMP)
    g.eq_opt(RDI, "opt_signal", "need_sig_arg", "chk_sig_eq")

    a.label("need_sig_arg")
    a.load64(R13, R15, F_IDX)
    a.inc(R13)
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("err_missing_opt_arg")
    g.argv_i(R13, R12)
    a.inc(R13)
    a.store64(R15, R13, F_IDX)
    a.jmp("parse_opt_sig")

    # Check --signal=VALUE
    a.label("chk_sig_eq")
    a.load64(R8, R15, F_TMP)
    a.lea_rip(R9, "opt_signal")
    a.label("sigeq_cmp")
    a.load8(RCX, R9)
    a.test_rr(RCX, RCX)
    a.jz("sigeq_hit")
    a.load8(RAX, R8)
    a.cmp_rr(RAX, RCX)
    a.jne("err_bad_opt")
    a.inc(R8)
    a.inc(R9)
    a.jmp("sigeq_cmp")
    a.label("sigeq_hit")
    a.load8(RAX, R8)
    a.cmp_ri(RAX, 0x3D)  # '='
    a.jne("err_bad_opt")
    a.lea_base_disp(R12, R8, 1)
    a.load64(R13, R15, F_IDX)
    a.inc(R13)
    a.store64(R15, R13, F_IDX)
    a.jmp("parse_opt_sig")

    # Short options: arg[0] == '-', arg[1] in RAX (non-zero, non-'-')
    a.label("chk_short")
    a.load64(RDI, R15, F_TMP)
    a.load8(RAX, RDI, 1)
    # Check -<DIGIT>: only valid as a signal option when R13 == 1 (argv[1]);
    # otherwise it is a negative PID or signal operand!
    a.cmp_ri(RAX, 0x30)  # '0'
    a.jb("chk_short_upper")
    a.cmp_ri(RAX, 0x39)  # '9'
    a.ja("chk_short_upper")
    a.load64(R13, R15, F_IDX)
    a.cmp_ri(R13, 1)
    a.jne("opts_done")
    a.lea_base_disp(R12, RDI, 1)
    a.inc(R13)
    a.store64(R15, R13, F_IDX)
    a.jmp("parse_opt_sig")

    # Check -<UPPER> (A..Z except 'L'): -SIGNAL (e.g. -TERM, -CONT, -Cont)
    a.label("chk_short_upper")
    a.cmp_ri(RAX, 0x41)  # 'A'
    a.jb("short_flags_start")
    a.cmp_ri(RAX, 0x5A)  # 'Z'
    a.ja("short_flags_start")
    a.cmp_ri(RAX, 0x4C)  # 'L'
    a.je("short_flags_start")
    a.lea_base_disp(R12, RDI, 1)
    a.load64(R13, R15, F_IDX)
    a.inc(R13)
    a.store64(R15, R13, F_IDX)
    a.jmp("parse_opt_sig")

    # Short flag characters loop: -l, -t, -L, -s[SIG], -n[SIG]
    a.label("short_flags_start")
    a.lea_base_disp(R11, RDI, 1)
    a.store64(R15, R11, F_TMP3)
    a.label("short_char_loop")
    a.load64(R11, R15, F_TMP3)
    a.load8(RAX, R11, 0)
    a.test_rr(RAX, RAX)
    a.jz("short_word_done")

    a.cmp_ri(RAX, 0x6C)  # 'l'
    a.jne("chk_sf_t")
    a.load64(RCX, R15, F_MODE)
    a.test_rr(RCX, RCX)
    a.jnz("err_mult_list_opt")
    a.mov_ri(RCX, 1)
    a.store64(R15, RCX, F_MODE)
    a.inc(R11)
    a.store64(R15, R11, F_TMP3)
    a.jmp("short_char_loop")

    a.label("chk_sf_t")
    a.cmp_ri(RAX, 0x74)  # 't'
    a.je("set_sf_table")
    a.cmp_ri(RAX, 0x4C)  # 'L'
    a.je("set_sf_table")
    a.jmp("chk_sf_sn")
    a.label("set_sf_table")
    a.load64(RCX, R15, F_MODE)
    a.test_rr(RCX, RCX)
    a.jnz("err_mult_list_opt")
    a.mov_ri(RCX, 2)
    a.store64(R15, RCX, F_MODE)
    a.inc(R11)
    a.store64(R15, R11, F_TMP3)
    a.jmp("short_char_loop")

    a.label("chk_sf_sn")
    a.cmp_ri(RAX, 0x73)  # 's'
    a.je("do_sf_sn")
    a.cmp_ri(RAX, 0x6E)  # 'n'
    a.je("do_sf_sn")
    a.jmp("err_bad_opt")

    a.label("do_sf_sn")
    a.inc(R11)
    a.load8(RCX, R11, 0)
    a.test_rr(RCX, RCX)
    a.jz("need_sig_arg")  # separate argv
    # Bundled -s<SIG> or -n<SIG>
    a.mov_rr(R12, R11)
    a.load64(R13, R15, F_IDX)
    a.inc(R13)
    a.store64(R15, R13, F_IDX)
    a.jmp("parse_opt_sig")

    a.label("short_word_done")
    a.load64(R13, R15, F_IDX)
    a.inc(R13)
    a.jmp("opt_loop")

    # Parse signal spec in R12 -> F_SIG, then continue opt_loop
    a.label("parse_opt_sig")
    a.store64(R15, R12, F_TMP)
    a.load64(RAX, R15, F_SIG)
    a.cmp_ri(RAX, 0)
    a.jge("err_mult_sig_opt")
    emit_operand2sig(g, R12, RAX, RCX, "opt_sig_ok", "err_bad_sig_usage")
    a.label("opt_sig_ok")
    a.store64(R15, RAX, F_SIG)
    a.load64(R13, R15, F_IDX)
    a.jmp("opt_loop")

    # --help / --version handlers
    a.label("do_help")
    g.write_label("help", g.help_len, 1)
    g.exit_(None)
    a.label("do_ver")
    g.write_label("ver", g.ver_len, 1)
    g.exit_(None)

    a.label("err_missing_opt_arg")
    g.write_prog_err()
    g.write_label("err_reqarg", len(b"option requires an argument\n"), 2)
    g.try_help()
    g.exit_(1)

    a.label("err_bad_opt")
    g.write_prog_err()
    g.write_label("err_invopt_a", len(b"invalid option -- '"), 2)
    a.load64(RSI, R15, F_TMP)
    g.write_cstr(RSI, 2)
    g.write_label("err_invopt_b", len(b"'\n"), 2)
    g.try_help()
    g.exit_(1)

    a.label("err_mult_list_opt")
    g.write_prog_err()
    g.write_label("err_mult_list", len(b"multiple -l or -t options specified\n"), 2)
    g.try_help()
    g.exit_(1)

    a.label("err_mult_sig_opt")
    g.write_prog_err()
    g.write_label("err_mult_sig", len(b"multiple signals specified\n"), 2)
    g.try_help()
    g.exit_(1)

    a.label("err_comb_list_opt")
    g.write_prog_err()
    g.write_label("err_comb_list", len(b"cannot combine signal with -l or -t\n"), 2)
    g.try_help()
    g.exit_(1)

    a.label("err_bad_sig_usage")
    g.write_prog_err()
    g.write_label("err_invsig_a", 1, 2)
    a.load64(RSI, R15, F_TMP)
    g.write_cstr(RSI, 2)
    g.write_label("err_invsig_b", len(b"': invalid signal\n"), 2)
    g.try_help()
    g.exit_(1)

    # Done parsing options; R13 = first operand index
    a.label("opts_done")
    a.store64(R15, R13, F_IDX)
    a.load64(RAX, R15, F_SIG)
    a.cmp_ri(RAX, 0)
    a.jge("sig_was_set")
    a.mov_ri(RAX, 15)
    a.store64(R15, RAX, F_SIG)
    a.jmp("dispatch_mode")
    a.label("sig_was_set")
    a.load64(RCX, R15, F_MODE)
    a.test_rr(RCX, RCX)
    a.jnz("err_comb_list_opt")

    a.label("dispatch_mode")
    a.load64(RAX, R15, F_MODE)
    a.cmp_ri(RAX, 1)
    a.je("mode_list")
    a.cmp_ri(RAX, 2)
    a.je("mode_table")

    # === MODE 0: SEND SIGNALS ===
    a.load64(R13, R15, F_IDX)
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jl("send_loop")
    g.write_prog_err()
    g.write_label("err_noargs", len(b"no process ID specified\n"), 2)
    g.try_help()
    g.exit_(1)

    a.label("send_loop")
    a.load64(R13, R15, F_IDX)
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("all_done")
    g.argv_i(R13, R12)
    a.store64(R15, R12, F_TMP)
    emit_parse_pid(g, R12, RDI, "pid_ok", "pid_bad")

    a.label("pid_bad")
    g.write_prog_err()
    g.write_label("err_invpid_a", 1, 2)
    a.load64(RSI, R15, F_TMP)
    g.write_cstr(RSI, 2)
    g.write_label("err_invpid_b", len(b"': invalid process id\n"), 2)
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_STATUS)
    a.jmp("send_next")

    a.label("pid_ok")
    a.load64(RSI, R15, F_SIG)
    a.mov_ri32(RAX, SYS_KILL)
    g.sys.add("kill")
    a.syscall("kill")
    a.test_rr(RAX, RAX)
    a.jns("send_next")
    # kill failed: RAX = -errno
    a.store64(R15, RAX, F_TMP2)
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_STATUS)
    g.write_prog_err()
    a.load64(RSI, R15, F_TMP)
    g.write_cstr(RSI, 2)
    a.load64(RAX, R15, F_TMP2)
    a.cmp_ri(RAX, -3)  # ESRCH
    a.je("kerr_esrch")
    a.cmp_ri(RAX, -1)  # EPERM
    a.je("kerr_eperm")
    a.cmp_ri(RAX, -22)  # EINVAL
    a.je("kerr_einval")
    g.write_label("err_other", len(b": kill failed\n"), 2)
    a.jmp("send_next")
    a.label("kerr_esrch")
    g.write_label("err_esrch", len(b": No such process\n"), 2)
    a.jmp("send_next")
    a.label("kerr_eperm")
    g.write_label("err_eperm", len(b": Operation not permitted\n"), 2)
    a.jmp("send_next")
    a.label("kerr_einval")
    g.write_label("err_einval", len(b": Invalid argument\n"), 2)

    a.label("send_next")
    a.load64(R13, R15, F_IDX)
    a.inc(R13)
    a.store64(R15, R13, F_IDX)
    a.jmp("send_loop")

    # === MODE 1: LIST (-l) ===
    a.label("mode_list")
    a.load64(R13, R15, F_IDX)
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jl("list_args_loop")
    g.write_label("list_all", len(list_all), 1)
    a.jmp("all_done")

    a.label("list_args_loop")
    a.load64(R13, R15, F_IDX)
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("all_done")
    g.argv_i(R13, R12)
    a.store64(R15, R12, F_TMP)
    emit_operand2sig(g, R12, RAX, RCX, "list_resolved", "list_bad")

    a.label("list_resolved")
    a.store64(R15, RAX, F_TMP2)
    a.test_rr(RCX, RCX)
    a.jz("list_print_num")
    for num, name in SIGNALS:
        nxt = g.u("ln")
        a.load64(RAX, R15, F_TMP2)
        a.cmp_ri(RAX, num)
        a.jne(nxt)
        g.write_label(f"sig_{num}", len(name), 1)
        g.write_label("nl", 1, 1)
        a.jmp("list_next")
        a.label(nxt)
    a.jmp("list_bad")

    a.label("list_print_num")
    a.load64(RAX, R15, F_TMP2)
    emit_write_u64(g, RAX, 1)
    g.write_label("nl", 1, 1)
    a.jmp("list_next")

    a.label("list_bad")
    g.write_prog_err()
    g.write_label("err_invsig_a", 1, 2)
    a.load64(RSI, R15, F_TMP)
    g.write_cstr(RSI, 2)
    g.write_label("err_invsig_b", len(b"': invalid signal\n"), 2)
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_STATUS)

    a.label("list_next")
    a.load64(R13, R15, F_IDX)
    a.inc(R13)
    a.store64(R15, R13, F_IDX)
    a.jmp("list_args_loop")

    # === MODE 2: TABLE (-t / -L) ===
    a.label("mode_table")
    a.load64(R13, R15, F_IDX)
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jl("table_args_loop")
    g.write_label("table_all", len(table_all), 1)
    a.jmp("all_done")

    a.label("table_args_loop")
    a.load64(R13, R15, F_IDX)
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("all_done")
    g.argv_i(R13, R12)
    a.store64(R15, R12, F_TMP)
    emit_operand2sig(g, R12, RAX, RCX, "table_resolved", "table_bad")

    a.label("table_resolved")
    a.store64(R15, RAX, F_TMP2)
    for num, name in SIGNALS:
        nxt = g.u("tn")
        row_len = len(f"{num:2d} {name}\n")
        a.load64(RAX, R15, F_TMP2)
        a.cmp_ri(RAX, num)
        a.jne(nxt)
        g.write_label(f"trow_{num}", row_len, 1)
        a.jmp("table_next")
        a.label(nxt)

    a.label("table_bad")
    g.write_prog_err()
    g.write_label("err_invsig_a", 1, 2)
    a.load64(RSI, R15, F_TMP)
    g.write_cstr(RSI, 2)
    g.write_label("err_invsig_b", len(b"': invalid signal\n"), 2)
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_STATUS)

    a.label("table_next")
    a.load64(R13, R15, F_IDX)
    a.inc(R13)
    a.store64(R15, R13, F_IDX)
    a.jmp("table_args_loop")

    a.label("all_done")
    g.exit_(None)

    g.finish(intent_doc(
        "kill",
        "Send signals to processes by PID (`-s SIGNAL`, `-n SIGNAL`, `-SIGNAL`, `--`), list signal names (`-l`), or print the signal table (`-t`, `-L`).",
        sorted(g.sys),
    ))


def emit_clear_argv_i(a, idx_reg) -> None:
    """Clear argv[idx_reg] = 0 (NULL). Clobbers RAX, R8."""
    a.load64(R8, R15, F_ARGV)
    a.mov_rr(RAX, idx_reg)
    a.shl_ri(RAX, 3)
    a.add_rr(R8, RAX)
    a.xor32(RAX)
    a.store64(R8, RAX, 0)


def gen_stty() -> None:
    g = G("stty")
    a = g.a

    help_txt = (
        b"Usage: stty [-F DEVICE | --file=DEVICE] [SETTING]...\n"
        b"  or:  stty [-F DEVICE | --file=DEVICE] [-a|--all]\n"
        b"  or:  stty [-F DEVICE | --file=DEVICE] [-g|--save]\n"
        b"Print or change terminal characteristics.\n\n"
        b"  -a, --all          print all current settings in human-readable form\n"
        b"  -g, --save         print all current settings in a stty-readable form\n"
        b"  -F, --file=DEVICE  open and use DEVICE instead of standard input\n"
        b"      --help         display this help and exit\n"
        b"      --version      output version information and exit\n"
    )
    ver_txt = b"stty (zerolang-coreutils) 0.1\n"
    g.common(help_txt, ver_txt)

    g.addz("opt_all", "--all")
    g.addz("opt_save", "--save")
    g.addz("opt_file", "--file")
    g.addz("opt_dd", "--")
    g.addz("stdin_name", "standard input")
    g.addz("kw_size", "size")
    g.addz("kw_speed", "speed")
    g.addz("kw_ispeed", "ispeed")
    g.addz("kw_ospeed", "ospeed")
    g.addz("kw_rows", "rows")
    g.addz("kw_cols", "cols")
    g.addz("kw_columns", "columns")
    g.addz("kw_drain", "drain")
    g.addz("kw_ndrain", "-drain")
    g.addz("kw_raw", "raw")
    g.addz("kw_nraw", "-raw")
    g.addz("kw_cooked", "cooked")
    g.addz("kw_ncooked", "-cooked")
    g.addz("kw_sane", "sane")
    g.addz("kw_undef", "undef")
    g.addz("kw_cundef", "^-")

    # Individual boolean flags: (name, field_offset, bitmask)
    BOOL_FLAGS: list[tuple[str, int, int]] = [
        ("ignbrk", 0, IGNBRK),
        ("brkint", 0, BRKINT),
        ("ignpar", 0, IGNPAR),
        ("parmrk", 0, PARMRK),
        ("inpck", 0, INPCK),
        ("istrip", 0, ISTRIP),
        ("inlcr", 0, INLCR),
        ("igncr", 0, IGNCR),
        ("icrnl", 0, ICRNL),
        ("ixon", 0, IXON),
        ("ixoff", 0, IXOFF),
        ("imaxbel", 0, IMAXBEL),
        ("iutf8", 0, IUTF8),
        ("opost", 4, OPOST),
        ("onlcr", 4, ONLCR),
        ("cread", 8, CREAD),
        ("parenb", 8, PARENB),
        ("hupcl", 8, HUPCL),
        ("clocal", 8, CLOCAL),
        ("isig", 12, ISIG),
        ("icanon", 12, ICANON),
        ("echo", 12, ECHO),
        ("echoe", 12, ECHOE),
        ("echok", 12, ECHOK),
        ("echonl", 12, ECHONL),
        ("noflsh", 12, NOFLSH),
        ("tostop", 12, TOSTOP),
        ("iexten", 12, IEXTEN),
    ]

    for fname, _, _ in BOOL_FLAGS:
        g.addz(f"f_{fname}", fname)
        g.addz(f"fn_{fname}", f"-{fname}")

    for cname, _, _ in CONTROL_CHARS:
        g.addz(f"cc_{cname}", cname)

    for bval, bstr in BAUD_MAP:
        g.addz(f"baud_{bval}", bstr)
    for _, key, bstr in BAUD_ALIASES:
        g.addz(f"bauda_{key}", bstr)
    g.addz("baud_unk", "38400")

    SPEED_SPECS: list[tuple[int, str]] = [
        *[(bval, f"baud_{bval}") for bval, _ in BAUD_MAP],
        *[(bval, f"bauda_{key}") for bval, key, _ in BAUD_ALIASES],
    ]

    g.add("s_speed_pre", b"speed ")
    g.add("s_baud_line", b" baud; line = ")
    g.add("s_semi_nl", b";\n")
    g.add("s_rows_pre", b" baud; rows ")
    g.add("s_cols_pre", b"; columns ")
    g.add("s_line_pre", b"; line = ")
    g.add("s_colon", b":")
    g.add("s_dash", b"-")
    g.add("err_enotty", b": Inappropriate ioctl for device\n")
    g.add("err_open", b": cannot open device\n")
    g.add("err_inv_a", b"invalid argument '")
    g.add("err_inv_b", b"'\n")
    g.add("err_miss_a", b"missing argument to '")
    g.add("err_reqarg", b"option requires an argument\n")
    g.add("err_mult_dev", b"only one device may be specified\n")
    g.add("err_conflict", b"the options for verbose and stty-readable output styles are mutually exclusive\n")
    g.add("err_mode_set", b"when specifying an output style, modes may not be set\n")

    g.startup()

    # Initialize state
    a.xor32(RAX)
    a.store64(R15, RAX, F_FD)
    a.store64(R15, RAX, F_DEV)       # 0 = none specified yet
    a.store64(R15, RAX, F_MODE)      # bitmask: 1=-a, 2=-g
    a.store64(R15, RAX, F_DIRTY)
    a.store64(R15, RAX, F_HAS_ARGS)
    a.store64(R15, RAX, F_PASS)
    for off in range(0, 64, 8):
        a.store64(R15, RAX, F_TERMIOS + off)
    a.mov_ri(RAX, TCSETSW)
    a.store64(R15, RAX, F_TCSET_REQ)

    # First pass across ALL argv[1..argc-1], matching GNU stty getopt_long("-agF:"):
    # parsed options (-a/--all, -g/--save, -F/--file, --) are cleared to NULL in argv[]
    # so they cannot merge surrounding operands (e.g. `stty eol -F/dev/tty eol`).
    a.mov_ri(R13, 1)
    a.label("opt_loop")
    a.store64(R15, R13, F_IDX)
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("opts_done")
    g.argv_i(R13, RDI)
    a.store64(R15, RDI, F_TMP)

    g.eq_opt(RDI, "opt_help", "do_help", "chk_ver")
    a.label("chk_ver")
    a.load64(RDI, R15, F_TMP)
    g.eq_opt(RDI, "opt_ver", "do_ver", "chk_dd")
    a.label("chk_dd")
    a.load64(RDI, R15, F_TMP)
    g.eq_opt(RDI, "opt_dd", "eat_dd", "chk_all")
    a.label("eat_dd")
    a.load64(R13, R15, F_IDX)
    emit_clear_argv_i(a, R13)
    a.inc(R13)
    # After "--", remaining arguments are all operands (not options)
    a.label("after_dd_loop")
    a.store64(R15, R13, F_IDX)
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("opts_done")
    g.argv_i(R13, RDI)
    a.store64(R15, RDI, F_TMP)
    g.eq_opt(RDI, "kw_drain", "after_dd_next", "after_dd_ndrain")
    a.label("after_dd_ndrain")
    a.load64(RDI, R15, F_TMP)
    g.eq_opt(RDI, "kw_ndrain", "after_dd_next", "after_dd_mark")
    a.label("after_dd_mark")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_HAS_ARGS)
    a.label("after_dd_next")
    a.load64(R13, R15, F_IDX)
    a.inc(R13)
    a.jmp("after_dd_loop")

    a.label("chk_all")
    a.load64(RDI, R15, F_TMP)
    g.eq_opt(RDI, "opt_all", "set_long_a", "chk_save")
    a.label("set_long_a")
    a.load64(RAX, R15, F_MODE)
    a.or_ri(RAX, 1)
    a.store64(R15, RAX, F_MODE)
    a.load64(R13, R15, F_IDX)
    emit_clear_argv_i(a, R13)
    a.inc(R13)
    a.jmp("opt_loop")

    a.label("chk_save")
    a.load64(RDI, R15, F_TMP)
    g.eq_opt(RDI, "opt_save", "set_long_g", "chk_file")
    a.label("set_long_g")
    a.load64(RAX, R15, F_MODE)
    a.or_ri(RAX, 2)
    a.store64(R15, RAX, F_MODE)
    a.load64(R13, R15, F_IDX)
    emit_clear_argv_i(a, R13)
    a.inc(R13)
    a.jmp("opt_loop")

    a.label("chk_file")
    a.load64(RDI, R15, F_TMP)
    g.eq_opt(RDI, "opt_file", "need_F_arg", "chk_file_eq")
    a.label("need_F_arg")
    a.load64(RAX, R15, F_DEV)
    a.test_rr(RAX, RAX)
    a.jnz("err_only_one_dev")
    a.load64(R13, R15, F_IDX)
    emit_clear_argv_i(a, R13)
    a.inc(R13)
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("err_missing_opt_arg")
    g.argv_i(R13, RDI)
    a.store64(R15, RDI, F_DEV)
    emit_clear_argv_i(a, R13)
    a.inc(R13)
    a.jmp("opt_loop")

    a.label("chk_file_eq")
    a.load64(R8, R15, F_TMP)
    a.lea_rip(R9, "opt_file")
    a.label("feq_cmp")
    a.load8(RCX, R9)
    a.test_rr(RCX, RCX)
    a.jz("feq_hit")
    a.load8(RAX, R8)
    a.cmp_rr(RAX, RCX)
    a.jne("chk_short_agF")
    a.inc(R8)
    a.inc(R9)
    a.jmp("feq_cmp")
    a.label("feq_hit")
    a.load8(RAX, R8)
    a.cmp_ri(RAX, 0x3D)  # '='
    a.jne("chk_short_agF")
    a.load64(RAX, R15, F_DEV)
    a.test_rr(RAX, RAX)
    a.jnz("err_only_one_dev")
    a.lea_base_disp(RDI, R8, 1)
    a.store64(R15, RDI, F_DEV)
    a.load64(R13, R15, F_IDX)
    emit_clear_argv_i(a, R13)
    a.inc(R13)
    a.jmp("opt_loop")

    # Short options -a, -g, -F[DEV] (possibly bundled, e.g. -F/dev/tty, -ag)
    a.label("chk_short_agF")
    a.load64(RDI, R15, F_TMP)
    a.load8(RAX, RDI, 0)
    a.cmp_ri(RAX, 0x2D)  # '-'
    a.jne("not_an_opt")
    a.load8(RAX, RDI, 1)
    a.cmp_ri(RAX, 0x61)  # 'a'
    a.je("start_short_agF")
    a.cmp_ri(RAX, 0x67)  # 'g'
    a.je("start_short_agF")
    a.cmp_ri(RAX, 0x46)  # 'F'
    a.je("start_short_agF")
    a.jmp("not_an_opt")

    a.label("start_short_agF")
    a.load64(RAX, R15, F_MODE)
    a.store64(R15, RAX, F_OLD_MODE)
    a.lea_base_disp(R11, RDI, 1)
    a.label("stty_short_loop")
    a.load8(RAX, R11, 0)
    a.test_rr(RAX, RAX)
    a.jz("stty_short_done")
    a.cmp_ri(RAX, 0x61)  # 'a'
    a.jne("stty_chk_g")
    a.load64(RCX, R15, F_MODE)
    a.or_ri(RCX, 1)
    a.store64(R15, RCX, F_MODE)
    a.inc(R11)
    a.jmp("stty_short_loop")
    a.label("stty_chk_g")
    a.cmp_ri(RAX, 0x67)  # 'g'
    a.jne("stty_chk_F")
    a.load64(RCX, R15, F_MODE)
    a.or_ri(RCX, 2)
    a.store64(R15, RCX, F_MODE)
    a.inc(R11)
    a.jmp("stty_short_loop")
    a.label("stty_chk_F")
    a.cmp_ri(RAX, 0x46)  # 'F'
    a.jne("stty_short_abort")
    a.load64(RCX, R15, F_DEV)
    a.test_rr(RCX, RCX)
    a.jnz("err_only_one_dev")
    a.inc(R11)
    a.load8(RCX, R11, 0)
    a.test_rr(RCX, RCX)
    a.jz("need_F_arg")
    # Bundled -F<DEVICE>
    a.store64(R15, R11, F_DEV)
    a.load64(R13, R15, F_IDX)
    emit_clear_argv_i(a, R13)
    a.inc(R13)
    a.jmp("opt_loop")

    a.label("stty_short_abort")
    a.load64(RAX, R15, F_OLD_MODE)
    a.store64(R15, RAX, F_MODE)
    a.jmp("not_an_opt")

    a.label("stty_short_done")
    a.load64(R13, R15, F_IDX)
    emit_clear_argv_i(a, R13)
    a.inc(R13)
    a.jmp("opt_loop")

    # Non-option operand: keep in argv[]; mark F_HAS_ARGS unless "drain" or "-drain"
    a.label("not_an_opt")
    a.load64(RDI, R15, F_TMP)
    g.eq_opt(RDI, "kw_drain", "non_opt_next", "chk_non_opt_ndrain")
    a.label("chk_non_opt_ndrain")
    a.load64(RDI, R15, F_TMP)
    g.eq_opt(RDI, "kw_ndrain", "non_opt_next", "mark_has_args")
    a.label("mark_has_args")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_HAS_ARGS)
    a.label("non_opt_next")
    a.load64(R13, R15, F_IDX)
    a.inc(R13)
    a.jmp("opt_loop")

    a.label("do_help")
    g.write_label("help", g.help_len, 1)
    g.exit_(None)
    a.label("do_ver")
    g.write_label("ver", g.ver_len, 1)
    g.exit_(None)

    a.label("err_missing_opt_arg")
    g.write_prog_err()
    g.write_label("err_reqarg", len(b"option requires an argument\n"), 2)
    g.try_help()
    g.exit_(1)

    a.label("err_only_one_dev")
    g.write_prog_err()
    g.write_label("err_mult_dev", len(b"only one device may be specified\n"), 2)
    g.exit_(1)

    a.label("err_mode_conflict")
    g.write_prog_err()
    g.write_label("err_conflict", len(b"the options for verbose and stty-readable output styles are mutually exclusive\n"), 2)
    g.exit_(1)

    a.label("err_mode_with_args")
    g.write_prog_err()
    g.write_label("err_mode_set", len(b"when specifying an output style, modes may not be set\n"), 2)
    g.exit_(1)

    # Validate option combinations
    a.label("opts_done")
    a.load64(RAX, R15, F_MODE)
    a.cmp_ri(RAX, 3)
    a.je("err_mode_conflict")
    a.test_rr(RAX, RAX)
    a.jz("chk_pass0")
    a.load64(RCX, R15, F_HAS_ARGS)
    a.test_rr(RCX, RCX)
    a.jnz("err_mode_with_args")

    a.label("chk_pass0")
    a.load64(RCX, R15, F_HAS_ARGS)
    a.test_rr(RCX, RCX)
    a.jz("open_and_tcgets")
    # Pass 0: validate all setting operands BEFORE opening device or calling ioctl
    a.xor32(RAX)
    a.store64(R15, RAX, F_PASS)
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_IDX)
    a.jmp("apply_loop")

    # Open device (if F_DEV != 0) and fetch termios via TCGETS
    a.label("open_and_tcgets")
    a.load64(R8, R15, F_DEV)
    a.test_rr(R8, R8)
    a.jnz("do_open_dev")
    a.lea_rip(R8, "stdin_name")
    a.store64(R15, R8, F_DEV)
    a.xor32(RAX)
    a.store64(R15, RAX, F_FD)
    a.jmp("dev_ready")

    a.label("do_open_dev")
    a.mov_ri32(RAX, SYS_OPENAT)
    g.sys.add("openat")
    a.mov_ri(RDI, AT_FDCWD)
    a.mov_rr(RSI, R8)
    a.mov_ri(RDX, O_RDONLY | O_NONBLOCK)
    a.xor32(R10)
    a.syscall("openat")
    a.test_rr(RAX, RAX)
    a.jns("dev_opened")
    g.write_prog_err()
    a.load64(RSI, R15, F_DEV)
    g.write_cstr(RSI, 2)
    g.write_label("err_open", len(b": cannot open device\n"), 2)
    g.exit_(1)
    a.label("dev_opened")
    a.store64(R15, RAX, F_FD)

    a.label("dev_ready")
    # Zero F_TERMIOS (64 bytes) so bytes 17+19..17+31 are clean zeros
    a.xor32(RAX)
    for off in range(0, 64, 8):
        a.store64(R15, RAX, F_TERMIOS + off)

    # Fetch current termios via ioctl(fd, TCGETS, &termios)
    a.mov_ri32(RAX, SYS_IOCTL)
    g.sys.add("ioctl")
    a.load64(RDI, R15, F_FD)
    a.mov_ri(RSI, TCGETS)
    a.lea_base_disp(RDX, R15, F_TERMIOS)
    a.syscall("ioctl")
    a.test_rr(RAX, RAX)
    a.jns("tcgets_ok")
    a.jmp("err_ioctl_dev")

    a.label("tcgets_ok")
    a.load64(RAX, R15, F_HAS_ARGS)
    a.test_rr(RAX, RAX)
    a.jz("display_mode")
    # Start Pass 1 (apply settings to real termios)
    a.xor32(RAX)
    a.store64(R15, RAX, F_DIRTY)
    a.mov_ri(RAX, TCSETSW)
    a.store64(R15, RAX, F_TCSET_REQ)
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_PASS)
    a.store64(R15, RAX, F_IDX)
    a.jmp("apply_loop")

    # === DISPLAY MODES (no setting operands) ===
    a.label("display_mode")
    a.load64(RAX, R15, F_MODE)
    a.cmp_ri(RAX, 2)
    a.je("print_save")
    a.cmp_ri(RAX, 1)
    a.je("print_all")

    # Default brief output: "speed <baud> baud; line = <line>;\n"
    g.write_label("s_speed_pre", len(b"speed "), 1)
    a.load32(RAX, R15, F_TERMIOS + 8)  # c_cflag
    a.and_ri(RAX, CBAUD)
    a.store64(R15, RAX, F_TMP)
    for bval, bstr in BAUD_MAP:
        nxt = g.u("bd")
        a.load64(RAX, R15, F_TMP)
        a.cmp_ri(RAX, bval)
        a.jne(nxt)
        g.write_label(f"baud_{bval}", len(bstr), 1)
        a.jmp("brief_baud_done")
        a.label(nxt)
    g.write_label("baud_unk", 5, 1)
    a.label("brief_baud_done")
    g.write_label("s_baud_line", len(b" baud; line = "), 1)
    a.load8(RAX, R15, F_TERMIOS + 16)  # c_line
    emit_write_u64(g, RAX, 1)
    g.write_label("s_semi_nl", 2, 1)
    a.jmp("cleanup_exit")

    # -a / --all output
    a.label("print_all")
    a.xor32(RAX)
    a.store64(R15, RAX, F_WINSZ)
    a.mov_ri32(RAX, SYS_IOCTL)
    a.load64(RDI, R15, F_FD)
    a.mov_ri(RSI, TIOCGWINSZ)
    a.lea_base_disp(RDX, R15, F_WINSZ)
    a.syscall("ioctl")

    g.write_label("s_speed_pre", len(b"speed "), 1)
    a.load32(RAX, R15, F_TERMIOS + 8)
    a.and_ri(RAX, CBAUD)
    a.store64(R15, RAX, F_TMP)
    for bval, bstr in BAUD_MAP:
        nxt = g.u("bda")
        a.load64(RAX, R15, F_TMP)
        a.cmp_ri(RAX, bval)
        a.jne(nxt)
        g.write_label(f"baud_{bval}", len(bstr), 1)
        a.jmp("all_baud_done")
        a.label(nxt)
    g.write_label("baud_unk", 5, 1)
    a.label("all_baud_done")
    g.write_label("s_rows_pre", len(b" baud; rows "), 1)
    a.load32(RAX, R15, F_WINSZ)
    a.and_ri(RAX, 0xFFFF)
    emit_write_u64(g, RAX, 1)
    g.write_label("s_cols_pre", len(b"; columns "), 1)
    a.load32(RAX, R15, F_WINSZ)
    a.shr_ri(RAX, 16)
    a.and_ri(RAX, 0xFFFF)
    emit_write_u64(g, RAX, 1)
    g.write_label("s_line_pre", len(b"; line = "), 1)
    a.load8(RAX, R15, F_TERMIOS + 16)
    emit_write_u64(g, RAX, 1)
    g.write_label("s_semi_nl", 2, 1)

    for idx, (fname, foff, fbit) in enumerate(BOOL_FLAGS):
        isset, done = g.u("pf_s"), g.u("pf_d")
        a.load32(RAX, R15, F_TERMIOS + foff)
        a.test_ri(RAX, fbit)
        a.jnz(isset)
        g.write_label("s_dash", 1, 1)
        a.label(isset)
        g.write_label(f"f_{fname}", len(fname), 1)
        if idx in (6, 12, 14, 18, 25, len(BOOL_FLAGS) - 1):
            g.write_label("nl", 1, 1)
        else:
            g.write_label("sp", 1, 1)
        a.label(done)
    a.jmp("cleanup_exit")

    # -g / --save output: iflag:oflag:cflag:lflag:cc[0]:...:cc[31]\n
    a.label("print_save")
    for foff in (0, 4, 8, 12):
        a.load32(RAX, R15, F_TERMIOS + foff)
        emit_write_hex(g, RAX, 1)
        g.write_label("s_colon", 1, 1)
    a.xor32(R12)
    a.label("save_cc_loop")
    a.cmp_ri(R12, 32)
    a.jge("save_cc_done")
    a.test_rr(R12, R12)
    a.jz("save_cc_nocol")
    g.write_label("s_colon", 1, 1)
    a.label("save_cc_nocol")
    a.lea_base_disp(R8, R15, F_TERMIOS + 17)
    a.add_rr(R8, R12)
    a.load8(RAX, R8)
    emit_write_hex(g, RAX, 1)
    a.inc(R12)
    a.jmp("save_cc_loop")
    a.label("save_cc_done")
    g.write_label("nl", 1, 1)
    a.jmp("cleanup_exit")

    # === APPLY OPERANDS (Pass 0 = check, Pass 1 = execute) ===
    a.label("apply_loop")
    a.load64(R13, R15, F_IDX)
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("apply_finish")
    g.argv_i(R13, RDI)
    a.test_rr(RDI, RDI)
    a.jz("apply_next")  # Skip NULL slots cleared during option scan
    a.store64(R15, RDI, F_TMP)

    # drain / -drain
    g.eq_opt(RDI, "kw_drain", "op_drain", "chk_ndrain")
    a.label("op_drain")
    a.mov_ri(RAX, TCSETSW)
    a.store64(R15, RAX, F_TCSET_REQ)
    a.jmp("apply_next")

    a.label("chk_ndrain")
    a.load64(RDI, R15, F_TMP)
    g.eq_opt(RDI, "kw_ndrain", "op_ndrain", "chk_size")
    a.label("op_ndrain")
    a.mov_ri(RAX, TCSETS)
    a.store64(R15, RAX, F_TCSET_REQ)
    a.jmp("apply_next")

    # size
    a.label("chk_size")
    a.load64(RDI, R15, F_TMP)
    g.eq_opt(RDI, "kw_size", "op_size", "chk_speed")
    a.label("op_size")
    a.load64(RAX, R15, F_PASS)
    a.test_rr(RAX, RAX)
    a.jz("apply_next")
    a.xor32(RAX)
    a.store64(R15, RAX, F_WINSZ)
    a.mov_ri32(RAX, SYS_IOCTL)
    a.load64(RDI, R15, F_FD)
    a.mov_ri(RSI, TIOCGWINSZ)
    a.lea_base_disp(RDX, R15, F_WINSZ)
    a.syscall("ioctl")
    a.load32(RAX, R15, F_WINSZ)
    a.and_ri(RAX, 0xFFFF)
    emit_write_u64(g, RAX, 1)
    g.write_label("sp", 1, 1)
    a.load32(RAX, R15, F_WINSZ)
    a.shr_ri(RAX, 16)
    a.and_ri(RAX, 0xFFFF)
    emit_write_u64(g, RAX, 1)
    g.write_label("nl", 1, 1)
    a.jmp("apply_next")

    # speed
    a.label("chk_speed")
    a.load64(RDI, R15, F_TMP)
    g.eq_opt(RDI, "kw_speed", "op_speed", "chk_ispeed")
    a.label("op_speed")
    a.load64(RAX, R15, F_PASS)
    a.test_rr(RAX, RAX)
    a.jz("apply_next")
    a.load32(RAX, R15, F_TERMIOS + 8)
    a.and_ri(RAX, CBAUD)
    a.store64(R15, RAX, F_TMP2)
    for bval, bstr in BAUD_MAP:
        nxt = g.u("bds")
        a.load64(RAX, R15, F_TMP2)
        a.cmp_ri(RAX, bval)
        a.jne(nxt)
        g.write_label(f"baud_{bval}", len(bstr), 1)
        g.write_label("nl", 1, 1)
        a.jmp("apply_next")
        a.label(nxt)
    g.write_label("baud_unk", 5, 1)
    g.write_label("nl", 1, 1)
    a.jmp("apply_next")

    # ispeed / ospeed <BAUD>
    a.label("chk_ispeed")
    a.load64(RDI, R15, F_TMP)
    g.eq_opt(RDI, "kw_ispeed", "op_iospeed", "chk_ospeed")
    a.label("chk_ospeed")
    a.load64(RDI, R15, F_TMP)
    g.eq_opt(RDI, "kw_ospeed", "op_iospeed", "chk_rows")
    a.label("op_iospeed")
    a.load64(R13, R15, F_IDX)
    a.inc(R13)
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("err_missing_arg")
    g.argv_i(R13, RDI)
    a.test_rr(RDI, RDI)
    a.jz("err_missing_arg")
    a.store64(R15, R13, F_IDX)
    a.store64(R15, RDI, F_TMP)
    for bval, blbl in SPEED_SPECS:
        hit, nxt = g.u("ios_h"), g.u("ios_n")
        a.load64(RDI, R15, F_TMP)
        g.eq_opt(RDI, blbl, hit, nxt)
        a.label(hit)
        a.load32(RAX, R15, F_TERMIOS + 8)
        a.and_ri(RAX, ~CBAUD)
        a.or_ri(RAX, bval)
        a.store32(R15, RAX, F_TERMIOS + 8)
        a.mov_ri(RAX, 1)
        a.store64(R15, RAX, F_DIRTY)
        a.jmp("apply_next")
        a.label(nxt)
    a.jmp("err_inv_arg")

    # rows / cols / columns <N>
    a.label("chk_rows")
    a.load64(RDI, R15, F_TMP)
    g.eq_opt(RDI, "kw_rows", "op_rows", "chk_cols")
    a.label("op_rows")
    a.xor32(RAX)
    a.store64(R15, RAX, F_TMP3)  # 0 = rows
    a.jmp("op_rowcol_arg")

    a.label("chk_cols")
    a.load64(RDI, R15, F_TMP)
    g.eq_opt(RDI, "kw_cols", "op_cols", "chk_columns")
    a.label("chk_columns")
    a.load64(RDI, R15, F_TMP)
    g.eq_opt(RDI, "kw_columns", "op_cols", "chk_raw")
    a.label("op_cols")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_TMP3)  # 1 = cols

    a.label("op_rowcol_arg")
    a.load64(R13, R15, F_IDX)
    a.inc(R13)
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("err_missing_arg")
    g.argv_i(R13, RDI)
    a.test_rr(RDI, RDI)
    a.jz("err_missing_arg")
    a.store64(R15, R13, F_IDX)
    a.store64(R15, RDI, F_TMP)
    emit_parse_c_u64(g, RDI, 0xFFFF, RAX, "rowcol_val_ok", "err_inv_arg")
    a.label("rowcol_val_ok")
    a.store64(R15, RAX, F_TMP2)
    a.load64(RCX, R15, F_PASS)
    a.test_rr(RCX, RCX)
    a.jz("apply_next")
    a.xor32(RAX)
    a.store64(R15, RAX, F_WINSZ)
    a.mov_ri32(RAX, SYS_IOCTL)
    a.load64(RDI, R15, F_FD)
    a.mov_ri(RSI, TIOCGWINSZ)
    a.lea_base_disp(RDX, R15, F_WINSZ)
    a.syscall("ioctl")
    a.load32(RAX, R15, F_WINSZ)
    a.load64(RCX, R15, F_TMP2)
    a.load64(R8, R15, F_TMP3)
    a.test_rr(R8, R8)
    a.jnz("set_ws_col")
    # ws_row is low 16 bits
    a.and_ri(RAX, ~0xFFFF)
    a.or_rr(RAX, RCX)
    a.jmp("do_swinsz")
    a.label("set_ws_col")
    # ws_col is bits 16..31
    a.and_ri(RAX, 0xFFFF)
    a.shl_ri(RCX, 16)
    a.or_rr(RAX, RCX)
    a.label("do_swinsz")
    a.store32(R15, RAX, F_WINSZ)
    a.mov_ri32(RAX, SYS_IOCTL)
    a.load64(RDI, R15, F_FD)
    a.mov_ri(RSI, TIOCSWINSZ)
    a.lea_base_disp(RDX, R15, F_WINSZ)
    a.syscall("ioctl")
    a.test_rr(RAX, RAX)
    a.js("err_ioctl_dev")
    a.jmp("apply_next")

    # raw / -cooked
    a.label("chk_raw")
    a.load64(RDI, R15, F_TMP)
    g.eq_opt(RDI, "kw_raw", "op_raw", "chk_ncooked")
    a.label("chk_ncooked")
    a.load64(RDI, R15, F_TMP)
    g.eq_opt(RDI, "kw_ncooked", "op_raw", "chk_nraw")
    a.label("op_raw")
    a.xor32(RAX)
    a.store32(R15, RAX, F_TERMIOS + 0)
    a.load32(RAX, R15, F_TERMIOS + 4)
    a.and_ri(RAX, ~OPOST)
    a.store32(R15, RAX, F_TERMIOS + 4)
    a.load32(RAX, R15, F_TERMIOS + 12)
    a.and_ri(RAX, ~(ISIG | ICANON | IEXTEN))
    a.store32(R15, RAX, F_TERMIOS + 12)
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_DIRTY)
    a.jmp("apply_next")

    # -raw / cooked
    a.label("chk_nraw")
    a.load64(RDI, R15, F_TMP)
    g.eq_opt(RDI, "kw_nraw", "op_cooked", "chk_cooked")
    a.label("chk_cooked")
    a.load64(RDI, R15, F_TMP)
    g.eq_opt(RDI, "kw_cooked", "op_cooked", "chk_sane")
    a.label("op_cooked")
    a.load32(RAX, R15, F_TERMIOS + 0)
    a.or_ri(RAX, BRKINT | IGNPAR | ISTRIP | ICRNL | IXON)
    a.store32(R15, RAX, F_TERMIOS + 0)
    a.load32(RAX, R15, F_TERMIOS + 4)
    a.or_ri(RAX, OPOST)
    a.store32(R15, RAX, F_TERMIOS + 4)
    a.load32(RAX, R15, F_TERMIOS + 12)
    a.or_ri(RAX, ISIG | ICANON)
    a.store32(R15, RAX, F_TERMIOS + 12)
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_DIRTY)
    a.jmp("apply_next")

    # sane
    a.label("chk_sane")
    a.load64(RDI, R15, F_TMP)
    g.eq_opt(RDI, "kw_sane", "op_sane", "chk_bools")
    a.label("op_sane")
    a.mov_ri(RAX, BRKINT | ICRNL | IMAXBEL | IXON)
    a.store32(R15, RAX, F_TERMIOS + 0)
    a.mov_ri(RAX, OPOST | ONLCR)
    a.store32(R15, RAX, F_TERMIOS + 4)
    a.load32(RAX, R15, F_TERMIOS + 8)
    a.or_ri(RAX, CREAD)
    a.store32(R15, RAX, F_TERMIOS + 8)
    a.mov_ri(RAX, ISIG | ICANON | ECHO | ECHOE | ECHOK | IEXTEN)
    a.store32(R15, RAX, F_TERMIOS + 12)
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_DIRTY)
    a.jmp("apply_next")

    # Boolean flags
    a.label("chk_bools")
    for fname, foff, fbit in BOOL_FLAGS:
        nxt1, nxt2 = g.u("bf1"), g.u("bf2")
        a.load64(RDI, R15, F_TMP)
        g.eq_opt(RDI, f"f_{fname}", f"set_{fname}", nxt1)
        a.label(f"set_{fname}")
        a.load32(RAX, R15, F_TERMIOS + foff)
        a.or_ri(RAX, fbit)
        a.store32(R15, RAX, F_TERMIOS + foff)
        a.mov_ri(RAX, 1)
        a.store64(R15, RAX, F_DIRTY)
        a.jmp("apply_next")
        a.label(nxt1)
        a.load64(RDI, R15, F_TMP)
        g.eq_opt(RDI, f"fn_{fname}", f"clr_{fname}", nxt2)
        a.label(f"clr_{fname}")
        a.load32(RAX, R15, F_TERMIOS + foff)
        a.and_ri(RAX, ~fbit)
        a.store32(R15, RAX, F_TERMIOS + foff)
        a.mov_ri(RAX, 1)
        a.store64(R15, RAX, F_DIRTY)
        a.jmp("apply_next")
        a.label(nxt2)

    # Control characters (intr, quit, erase, kill, eof, time, min, eol, ...)
    for cname, cc_idx, num_only in CONTROL_CHARS:
        hit, nxt = g.u("cc_h"), g.u("cc_n")
        a.load64(RDI, R15, F_TMP)
        g.eq_opt(RDI, f"cc_{cname}", hit, nxt)
        a.label(hit)
        a.mov_ri(RAX, cc_idx)
        a.store64(R15, RAX, F_CC_OFF)
        a.mov_ri(RAX, 1 if num_only else 0)
        a.store64(R15, RAX, F_TMP3)
        a.jmp("do_ctrl_char")
        a.label(nxt)
    a.jmp("chk_bare_speed")

    a.label("do_ctrl_char")
    a.load64(R13, R15, F_IDX)
    a.inc(R13)
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("err_missing_arg")
    g.argv_i(R13, RDI)
    a.test_rr(RDI, RDI)
    a.jz("err_missing_arg")  # Intervening cleared option like -F/dev/tty!
    a.store64(R15, R13, F_IDX)
    a.store64(R15, RDI, F_TMP)

    a.load64(RAX, R15, F_TMP3)
    a.test_rr(RAX, RAX)
    a.jnz("ctrl_parse_num")  # min and time always parse integer 0..255

    # Single-char or empty string -> literal byte
    a.load8(RAX, RDI, 0)
    a.test_rr(RAX, RAX)
    a.jz("ctrl_store")
    a.load8(RCX, RDI, 1)
    a.test_rr(RCX, RCX)
    a.jz("ctrl_store")

    # "^-" or "undef" -> _POSIX_VDISABLE (0 on Linux)
    g.eq_opt(RDI, "kw_cundef", "ctrl_undef", "ctrl_chk_undef")
    a.label("ctrl_chk_undef")
    a.load64(RDI, R15, F_TMP)
    g.eq_opt(RDI, "kw_undef", "ctrl_undef", "ctrl_chk_caret")
    a.label("ctrl_undef")
    a.xor32(RAX)
    a.jmp("ctrl_store")

    # "^c" -> 127 for '^?', else c & ~0x60
    a.label("ctrl_chk_caret")
    a.load64(RDI, R15, F_TMP)
    a.load8(RAX, RDI, 0)
    a.cmp_ri(RAX, 0x5E)  # '^'
    a.jne("ctrl_parse_num")
    a.load8(RAX, RDI, 1)
    a.cmp_ri(RAX, 0x3F)  # '?'
    a.jne("ctrl_caret_mask")
    a.mov_ri(RAX, 127)
    a.jmp("ctrl_store")
    a.label("ctrl_caret_mask")
    a.and_ri(RAX, ~0x60 & 0xFF)
    a.jmp("ctrl_store")

    a.label("ctrl_parse_num")
    a.load64(RDI, R15, F_TMP)
    emit_parse_c_u64(g, RDI, 0xFF, RAX, "ctrl_store", "err_inv_arg")

    a.label("ctrl_store")
    a.load64(RCX, R15, F_CC_OFF)
    a.lea_base_disp(R8, R15, F_TERMIOS + 17)
    a.add_rr(R8, RCX)
    a.store8_r(R8, RAX)
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_DIRTY)
    a.jmp("apply_next")

    # Bare baud rate operand (e.g. `stty 9600`)
    a.label("chk_bare_speed")
    for bval, blbl in SPEED_SPECS:
        hit, nxt = g.u("bsp_h"), g.u("bsp_n")
        a.load64(RDI, R15, F_TMP)
        g.eq_opt(RDI, blbl, hit, nxt)
        a.label(hit)
        a.load32(RAX, R15, F_TERMIOS + 8)
        a.and_ri(RAX, ~CBAUD)
        a.or_ri(RAX, bval)
        a.store32(R15, RAX, F_TERMIOS + 8)
        a.mov_ri(RAX, 1)
        a.store64(R15, RAX, F_DIRTY)
        a.jmp("apply_next")
        a.label(nxt)

    # Try recovering stty -g save-format string:
    # 36 colon-separated hex fields: 4 x tcflag_t (<= 0xFFFFFFFF) + 32 x cc_t (<= 0xFF)
    a.load64(R8, R15, F_TMP)
    a.xor32(R12)  # field index 0..35
    a.label("rec_field_loop")
    a.cmp_ri(R12, 4)
    a.jae("rec_cc_max")
    a.mov_ri32(R11, 0xFFFFFFFF)
    a.jmp("rec_parse_field")
    a.label("rec_cc_max")
    a.mov_ri32(R11, 0xFF)

    a.label("rec_parse_field")
    a.xor32(RAX)  # value accumulator
    a.xor32(R9)   # hex digit count
    a.label("rec_digit_loop")
    a.load8(RCX, R8, 0)
    a.cmp_ri(RCX, 0x30)  # '0'
    a.jb("rec_delim_chk")
    a.cmp_ri(RCX, 0x39)  # '9'
    a.ja("rec_chk_upper")
    a.sub_ri(RCX, 0x30)
    a.jmp("rec_add_digit")
    a.label("rec_chk_upper")
    a.cmp_ri(RCX, 0x41)  # 'A'
    a.jb("rec_delim_chk")
    a.cmp_ri(RCX, 0x46)  # 'F'
    a.ja("rec_chk_lower")
    a.sub_ri(RCX, 0x41 - 10)
    a.jmp("rec_add_digit")
    a.label("rec_chk_lower")
    a.cmp_ri(RCX, 0x61)  # 'a'
    a.jb("rec_delim_chk")
    a.cmp_ri(RCX, 0x66)  # 'f'
    a.ja("rec_delim_chk")
    a.sub_ri(RCX, 0x61 - 10)

    a.label("rec_add_digit")
    a.shl_ri(RAX, 4)
    a.or_rr(RAX, RCX)
    a.cmp_rr(RAX, R11)
    a.ja("err_inv_arg")  # Immediate range check prevents 64-bit wraparound!
    a.inc(R9)
    a.inc(R8)
    a.jmp("rec_digit_loop")

    a.label("rec_delim_chk")
    a.test_rr(R9, R9)
    a.jz("err_inv_arg")  # Empty field
    a.cmp_ri(R12, 35)
    a.je("rec_last_delim")
    a.cmp_ri(RCX, 0x3A)  # ':'
    a.jne("err_inv_arg")
    a.inc(R8)
    a.jmp("rec_store_field")
    a.label("rec_last_delim")
    a.test_rr(RCX, RCX)
    a.jnz("err_inv_arg")

    a.label("rec_store_field")
    a.cmp_ri(R12, 4)
    a.jae("rec_store_cc")
    a.lea_base_disp(R10, R15, F_RECOVER)
    a.mov_rr(RDX, R12)
    a.shl_ri(RDX, 2)
    a.add_rr(R10, RDX)
    a.store32(R10, RAX, 0)
    a.jmp("rec_next_field")
    a.label("rec_store_cc")
    a.lea_base_disp(R10, R15, F_RECOVER + 12)  # 16 + (R12 - 4) == 12 + R12
    a.add_rr(R10, R12)
    a.store8_r(R10, RAX, 0)

    a.label("rec_next_field")
    a.inc(R12)
    a.cmp_ri(R12, 36)
    a.jl("rec_field_loop")

    # Copy validated F_RECOVER into F_TERMIOS (preserving c_line at F_TERMIOS + 16)
    for foff in (0, 4, 8, 12):
        a.load32(RAX, R15, F_RECOVER + foff)
        a.store32(R15, RAX, F_TERMIOS + foff)
    for coff in range(0, 32, 8):
        a.load64(RAX, R15, F_RECOVER + 16 + coff)
        a.store64(R15, RAX, F_TERMIOS + 17 + coff)
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_DIRTY)
    a.jmp("apply_next")

    # Diagnostics
    a.label("err_missing_arg")
    g.write_prog_err()
    g.write_label("err_miss_a", len(b"missing argument to '"), 2)
    a.load64(RSI, R15, F_TMP)
    g.write_cstr(RSI, 2)
    g.write_label("err_inv_b", len(b"'\n"), 2)
    g.try_help()
    g.exit_(1)

    a.label("err_inv_arg")
    g.write_prog_err()
    g.write_label("err_inv_a", len(b"invalid argument '"), 2)
    a.load64(RSI, R15, F_TMP)
    g.write_cstr(RSI, 2)
    g.write_label("err_inv_b", len(b"'\n"), 2)
    g.try_help()
    g.exit_(1)

    a.label("err_ioctl_dev")
    g.write_prog_err()
    a.load64(RSI, R15, F_DEV)
    g.write_cstr(RSI, 2)
    g.write_label("err_enotty", len(b": Inappropriate ioctl for device\n"), 2)
    g.exit_(1)

    a.label("apply_next")
    a.load64(R13, R15, F_IDX)
    a.inc(R13)
    a.store64(R15, R13, F_IDX)
    a.jmp("apply_loop")

    a.label("apply_finish")
    a.load64(RAX, R15, F_PASS)
    a.test_rr(RAX, RAX)
    a.jz("open_and_tcgets")  # Pass 0 succeeded; now open device & run Pass 1!

    a.load64(RAX, R15, F_DIRTY)
    a.test_rr(RAX, RAX)
    a.jz("cleanup_exit")
    a.mov_ri32(RAX, SYS_IOCTL)
    a.load64(RDI, R15, F_FD)
    a.load64(RSI, R15, F_TCSET_REQ)
    a.lea_base_disp(RDX, R15, F_TERMIOS)
    a.syscall("ioctl")
    a.test_rr(RAX, RAX)
    a.jns("cleanup_exit")
    a.jmp("err_ioctl_dev")

    a.label("cleanup_exit")
    a.load64(RDI, R15, F_FD)
    a.test_rr(RDI, RDI)
    a.jz("do_exit")
    a.mov_ri32(RAX, SYS_CLOSE)
    g.sys.add("close")
    a.syscall("close")
    a.label("do_exit")
    g.exit_(None)

    g.finish(intent_doc(
        "stty",
        "Print or change terminal line settings (`-a`/`--all`, `-g`/`--save` and save-format recovery, `-F`/`--file`, `size`, `speed`, `ispeed`/`ospeed`, `rows`/`cols`, control characters, `raw`/`cooked`/`sane`, and boolean termios flags).",
        sorted(g.sys),
    ))


if __name__ == "__main__":
    gen_kill()
    gen_stty()
    print("Generated kill and stty")
