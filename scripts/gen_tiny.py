#!/usr/bin/env python3
"""Generate ZeroLang hex sources for the tiny coreutils batch."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hexasm import (
    AT_FDCWD, O_NONBLOCK, O_RDONLY, O_WRONLY,
    RAX, RBX, RCX, RDI, RDX, RSI, RSP, R8, R9, R10, R11, R12, R13, R14, R15,
    SYS_CLOSE, SYS_EXIT_GROUP, SYS_FCNTL, SYS_FDATASYNC, SYS_FSYNC, SYS_GETCWD,
    SYS_GETDENTS64, SYS_GETEUID, SYS_NEWFSTATAT, SYS_OPENAT, SYS_READ,
    SYS_SCHED_GETAFFINITY, SYS_STAT, SYS_SYNC, SYS_SYNCFS, SYS_UNLINKAT,
    SYS_LINKAT, SYS_WRITE, Asm, Strings, finish_image,
)

ROOT = Path(__file__).resolve().parents[1]
UTILS = ROOT / "utils"

F_SCRATCH = 0x0000
F_PATH = 0x1000
F_BIG = 0x3000
F_STAT = 0x23000
F_STAT2 = 0x23090
F_ARGC = 0x23120
F_ARGV = 0x23128
F_ENVP = 0x23130
F_PROG = 0x23138
F_STATUS = 0x23140
F_FLAGS = 0x23148
F_TMP = 0x23150
F_TMP2 = 0x23158
F_TMP3 = 0x23160
FRAME = 0x24000
YES_BUF = 131072


class G:
    def __init__(self, name: str):
        self.name = name
        self.a = Asm()
        self.s = Strings()
        self.n = 0
        self.sys: set[str] = set()
        self.help_len = 0
        self.ver_len = 0

    def u(self, p: str) -> str:
        self.n += 1
        return f"{p}_{self.n}"

    def add(self, name: str, data: bytes) -> int:
        self.s.add(name, data)
        return len(data)

    def addz(self, name: str, text: str) -> None:
        self.s.addz(name, text)

    def common(self, help_txt: bytes, ver_txt: bytes) -> None:
        self.ver_len = self.add("ver", ver_txt)
        self.help_len = self.add("help", help_txt)
        self.addz("opt_help", "--help")
        self.addz("opt_ver", "--version")
        self.add("colon_sp", b": ")
        self.add("try_a", b"Try '")
        self.add("try_b", b" --help' for more information.\n")
        self.add("nl", b"\n")
        self.add("sp", b" ")

    def startup(self) -> None:
        a = self.a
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
        self.progname(RDI, RAX)
        a.store64(R15, RAX, F_PROG)

    def progname(self, src, dst) -> None:
        a = self.a
        loop, slash, done, keep = self.u("pn"), self.u("pns"), self.u("pnd"), self.u("pnk")
        a.mov_rr(dst, src)
        a.mov_rr(R8, src)
        a.label(loop)
        a.load8(RCX, R8)
        a.test_rr(RCX, RCX)
        a.jz(done)
        a.cmp_ri(RCX, 0x2F)
        a.jne(slash)
        a.lea_base_disp(dst, R8, 1)
        a.label(slash)
        a.inc(R8)
        a.jmp(loop)
        a.label(done)
        a.load8(RCX, dst)
        a.test_rr(RCX, RCX)
        a.jnz(keep)
        a.mov_rr(dst, src)
        a.label(keep)

    def exit_(self, status: int | None = None) -> None:
        a = self.a
        a.mov_ri32(RAX, SYS_EXIT_GROUP)
        self.sys.add("exit_group")
        if status is None:
            a.load64(RDI, R15, F_STATUS)
        else:
            a.mov_ri32(RDI, status)
        a.syscall("exit_group")

    def strlen_rsi_rdx(self) -> None:
        """rsi = cstr; rdx = length. Clobbers rax."""
        a = self.a
        loop, done = self.u("sl"), self.u("sld")
        a.mov_rr(RDX, RSI)
        a.label(loop)
        a.load8(RAX, RDX)
        a.test_rr(RAX, RAX)
        a.jz(done)
        a.inc(RDX)
        a.jmp(loop)
        a.label(done)
        a.sub_rr(RDX, RSI)

    def write_all_rsi_rdx(self, fd: int = 1) -> None:
        """Write rdx bytes from rsi to fd. Sets F_STATUS=1 on failure. Clobbers rax,rdi,r13,r14."""
        a = self.a
        loop, done, fail = self.u("wa"), self.u("wad"), self.u("waf")
        a.mov_rr(R13, RSI)
        a.mov_rr(R14, RDX)
        a.label(loop)
        a.test_rr(R14, R14)
        a.jz(done)
        a.mov_ri32(RAX, SYS_WRITE)
        self.sys.add("write")
        a.mov_ri32(RDI, fd)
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

    def write_label(self, name: str, length: int, fd: int = 1) -> None:
        self.a.lea_rip(RSI, name)
        self.a.mov_ri(RDX, length)
        self.write_all_rsi_rdx(fd)

    def write_cstr(self, ptr_reg, fd: int = 1) -> None:
        self.a.mov_rr(RSI, ptr_reg)
        self.strlen_rsi_rdx()
        self.a.mov_rr(RSI, ptr_reg)
        self.write_all_rsi_rdx(fd)

    def write_prog_err(self) -> None:
        a = self.a
        a.load64(RSI, R15, F_PROG)
        self.write_cstr(RSI, 2)
        self.write_label("colon_sp", 2, 2)

    def try_help(self) -> None:
        self.write_label("try_a", 5, 2)
        self.a.load64(RSI, R15, F_PROG)
        self.write_cstr(RSI, 2)
        self.write_label("try_b", 31, 2)

    def streq_rsi_rdi(self, yes: str, no: str) -> None:
        """rsi and rdi are C strings. Jump yes/no. Clobbers rax, rcx, r8, r9."""
        a = self.a
        loop = self.u("eq")
        a.mov_rr(R8, RDI)
        a.mov_rr(R9, RSI)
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

    def eq_opt(self, ptr, name: str, yes: str, no: str) -> None:
        self.a.mov_rr(RDI, ptr)
        self.a.lea_rip(RSI, name)
        self.streq_rsi_rdi(yes, no)

    def argv_i(self, idx_reg, dst) -> None:
        a = self.a
        a.load64(R12, R15, F_ARGV)
        a.mov_rr(RAX, idx_reg)
        a.shl_ri(RAX, 3)
        a.add_rr(RAX, R12)
        a.load64(dst, RAX)

    def getenv(self, cname: str, dst) -> None:
        if dst in (RAX, RCX, R8, R9, R10, R11):
            raise ValueError("getenv dst clobbers scratch registers")
        a = self.a
        loop, pref, hit, nxt, done = self.u("ev"), self.u("evp"), self.u("evh"), self.u("evn"), self.u("evd")
        a.load64(R10, R15, F_ENVP)
        a.xor32(dst)
        a.label(loop)
        a.load64(R11, R10)
        a.test_rr(R11, R11)
        a.jz(done)
        a.lea_rip(R9, cname)
        a.mov_rr(R8, R11)
        a.label(pref)
        a.load8(RCX, R9)
        a.test_rr(RCX, RCX)
        a.jz(hit)
        a.load8(RAX, R8)
        a.cmp_rr(RAX, RCX)
        a.jne(nxt)
        a.inc(R8)
        a.inc(R9)
        a.jmp(pref)
        a.label(hit)
        a.load8(RAX, R8)
        a.cmp_ri(RAX, 0x3D)
        a.jne(nxt)
        a.lea_base_disp(dst, R8, 1)
        a.jmp(done)
        a.label(nxt)
        a.add_ri(R10, 8)
        a.jmp(loop)
        a.label(done)

    def scan_help_version_all(self, help_status: int = 0, ver_status: int = 0) -> None:
        """Scan every argv for --help/--version. Fall through if neither appears."""
        a = self.a
        a.mov_ri(R13, 1)
        a.label("hv_scan")
        a.load64(RBX, R15, F_ARGC)
        a.cmp_rr(R13, RBX)
        a.jge("hv_done")
        self.argv_i(R13, RDI)
        self.eq_opt(RDI, "opt_help", "do_help", "hv_ver")
        a.label("hv_ver")
        self.eq_opt(RDI, "opt_ver", "do_ver", "hv_next")
        a.label("hv_next")
        a.inc(R13)
        a.jmp("hv_scan")
        a.label("do_help")
        self.write_label("help", self.help_len, 1)
        a.load64(RAX, R15, F_STATUS)
        a.test_rr(RAX, RAX)
        a.jnz("hv_fail")
        self.exit_(help_status)
        a.label("do_ver")
        self.write_label("ver", self.ver_len, 1)
        a.load64(RAX, R15, F_STATUS)
        a.test_rr(RAX, RAX)
        a.jnz("hv_fail")
        self.exit_(ver_status)
        a.label("hv_fail")
        self.exit_(None)
        a.label("hv_done")

    def finish(self, intent: str) -> None:
        finish_image(
            self.name, self.s, self.a, sorted(self.sys), intent, UTILS
        )


def intent(name: str, summary: str, syscalls: list[str]) -> str:
    sc = ", ".join(f"`{s}`" for s in syscalls)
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

## Out of scope

- Non-Linux and non-x86-64 hosts
- Dynamic linking
- Locale-specific quoting beyond the C locale used by the GNU tests

## Trade-offs

Direct syscalls and fixed buffers keep the binary small. Diagnostics use the last component of `argv[0]`. `--help` and `--version` text identify this implementation rather than copying the GNU wording.
"""


def emit_true_false(name: str, default_status: int) -> None:
    g = G(name)
    if name == "true":
        help_txt = (
            b"Usage: true [ignored command line arguments]\n"
            b"  or:  true OPTION\n"
            b"Exit with a status code indicating success.\n\n"
            b"      --help        display this help and exit\n"
            b"      --version     output version information and exit\n"
        )
        summary = "Exit 0. `--help` and `--version` are recognized only when they are the sole argument. A failed write of those texts exits 1."
    else:
        help_txt = (
            b"Usage: false [ignored command line arguments]\n"
            b"  or:  false OPTION\n"
            b"Exit with a status code indicating failure.\n\n"
            b"      --help        display this help and exit\n"
            b"      --version     output version information and exit\n"
        )
        summary = "Exit 1. `--help` and `--version` are recognized only when they are the sole argument, and the exit status remains 1."
    ver = f"{name} (zerolang-coreutils) 0.1.0\n".encode()
    g.common(help_txt, ver)
    g.startup()
    a = g.a
    a.load64(RBX, R15, F_ARGC)
    a.cmp_ri(RBX, 2)
    a.jne("tf_exit")
    g.argv_i_imm(1, RDI)
    g.eq_opt(RDI, "opt_help", "do_help", "tf_ver")
    a.label("tf_ver")
    g.eq_opt(RDI, "opt_ver", "do_ver", "tf_exit")
    a.label("do_help")
    g.write_label("help", g.help_len, 1)
    a.load64(RAX, R15, F_STATUS)
    a.test_rr(RAX, RAX)
    a.jnz("tf_fail")
    a.jmp("tf_exit")
    a.label("do_ver")
    g.write_label("ver", g.ver_len, 1)
    a.load64(RAX, R15, F_STATUS)
    a.test_rr(RAX, RAX)
    a.jnz("tf_fail")
    a.jmp("tf_exit")
    a.label("tf_fail")
    g.exit_(1)
    a.label("tf_exit")
    g.exit_(default_status)
    g.finish(intent(name, summary, sorted(g.sys)))


# patch argv_i_imm onto G
def _argv_i_imm(self, imm: int, dst) -> None:
    self.a.mov_ri(R13, imm)
    self.argv_i(R13, dst)

G.argv_i_imm = _argv_i_imm  # type: ignore


def emit_yes() -> None:
    g = G("yes")
    help_txt = (
        b"Usage: yes [STRING]...\n"
        b"  or:  yes OPTION\n"
        b"Repeatedly output a line with all specified STRING(s), or 'y'.\n\n"
        b"      --help        display this help and exit\n"
        b"      --version     output version information and exit\n"
    )
    g.common(help_txt, b"yes (zerolang-coreutils) 0.1.0\n")
    g.add("errmsg", b"standard output")
    g.addz("self_exe", "/proc/self/exe")
    # Fill the remaining free space in the 4 KiB read-only page with "y\n" pairs so
    # default `yes` can zero-copy splice directly from the resident page-cache page via sendfile().
    from hexasm import STRINGS_VA, SYS_SENDFILE
    yblock_len = ((0x1000 - (STRINGS_VA + len(g.s.buf))) // 2) * 2
    yblock_off = g.s.add("yblock", b"y\n" * (yblock_len // 2))
    g.startup()
    g.scan_help_version_all(0, 0)
    a = g.a
    yes_target = 4096
    a.load64(RBX, R15, F_ARGC)
    a.cmp_ri(RBX, 1)
    a.jne("yes_args")

    # Zero-copy fast path for default `yes`: sendfile() from /proc/self/exe's resident rodata page.
    F_SETPIPE_SZ = 1031
    g.sys.add("fcntl")
    g.sys.add("openat")
    g.sys.add("sendfile")
    g.sys.add("write")
    a.mov_ri32(RAX, SYS_OPENAT)
    a.mov_ri(RDI, AT_FDCWD)
    a.lea_rip(RSI, "self_exe")
    a.mov_ri32(RDX, O_RDONLY)
    a.xor32(R10)
    a.syscall("openat")
    a.test_rr(RAX, RAX)
    a.js("yes_def_write")
    a.mov_rr(R12, RAX)  # exe fd
    # Best-effort enlarge stdout pipe to 1 MiB to cut producer/consumer wakeups; ignore error if not a pipe.
    a.mov_ri32(RAX, SYS_FCNTL)
    a.mov_ri32(RDI, 1)
    a.mov_ri32(RSI, F_SETPIPE_SZ)
    a.mov_ri32(RDX, 1048576)
    a.syscall("fcntl")
    a.lea_base_disp(RDX, R15, F_TMP)  # &off
    a.mov_ri32(RDI, 1)
    a.mov_rr(RSI, R12)
    a.mov_ri32(R10, yblock_len)
    a.mov_ri32(R14, yblock_off)
    a.mov_ri32(R13, yblock_len)
    a.label("yes_sf_fast")
    a.store64(RDX, R14, 0)
    a.mov_ri32(RAX, SYS_SENDFILE)
    a.syscall("sendfile")
    a.cmp_rr(RAX, R13)
    a.je("yes_sf_fast")
    a.test_rr(RAX, RAX)
    a.jle("yes_sf_err")
    # Partial sendfile: kernel already updated [RDX]; finish remainder of yblock
    a.sub_rr(R10, RAX)
    a.label("yes_sf_part")
    a.mov_ri32(RAX, SYS_SENDFILE)
    a.syscall("sendfile")
    a.test_rr(RAX, RAX)
    a.jle("yes_err")
    a.sub_rr(R10, RAX)
    a.jnz("yes_sf_part")
    a.mov_rr(R10, R13)
    a.jmp("yes_sf_fast")

    a.label("yes_sf_err")
    # -EINVAL (-22) means stdout doesn't support sendfile (e.g. some char devices): fall back to write().
    a.cmp_ri(RAX, -22)
    a.jne("yes_err")

    a.label("yes_def_write")
    # Page-aligned fallback for default "y\n": broadcast 0x0a790a790a790a79 via SSE2 and fill 4096 bytes.
    a.lea_base_disp(R13, R15, F_BIG + 4095)
    a.and_ri(R13, -4096)
    a.mov_ri(RAX, 0x0A790A790A790A79)
    a.movq_to_xmm(0, RAX)
    a.pshufd(0, 0, 0x44)
    a.mov_rr(RDI, R13)
    a.mov_ri(RCX, yes_target)
    a.label("yes_fill_def")
    a.movdqu_store(RDI, 0, 0)
    a.movdqu_store(RDI, 0, 16)
    a.movdqu_store(RDI, 0, 32)
    a.movdqu_store(RDI, 0, 48)
    a.add_ri(RDI, 64)
    a.sub_ri(RCX, 64)
    a.jnz("yes_fill_def")
    a.mov_ri(R14, yes_target)
    a.jmp("yes_wr_init")

    a.label("yes_args")
    a.lea_base_disp(R13, R15, F_BIG + 4095)
    a.and_ri(R13, -4096)
    a.mov_rr(RDI, R13)
    a.mov_ri(R14, 1)
    a.label("yes_argloop")
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R14, RBX)
    a.jge("yes_endargs")
    a.cmp_ri(R14, 1)
    a.je("yes_nosp")
    a.store8_ri(RDI, 0x20)
    a.inc(RDI)
    a.label("yes_nosp")
    g.argv_i(R14, RSI)
    a.label("yes_cparg")
    a.load8(RAX, RSI)
    a.test_rr(RAX, RAX)
    a.jz("yes_argdone")
    a.store8_r(RDI, RAX)
    a.inc(RSI)
    a.inc(RDI)
    # keep line under 120000 bytes to fit safely inside page-aligned F_BIG
    a.mov_rr(RAX, RDI)
    a.sub_rr(RAX, R13)
    a.cmp_ri(RAX, 120000)
    a.jb("yes_cparg")
    a.label("yes_argdone")
    a.inc(R14)
    a.jmp("yes_argloop")
    a.label("yes_endargs")
    a.store8_ri(RDI, 0x0A)
    a.inc(RDI)
    # R14 = filled length (starts as single line length)
    a.mov_rr(R14, RDI)
    a.sub_rr(R14, R13)
    # Exponentially double the tiled buffer using SSE2 memcpy while 2 * filled <= yes_target.
    a.label("yes_double")
    a.mov_rr(RAX, R14)
    a.add_rr(RAX, R14)
    a.cmp_ri(RAX, yes_target)
    a.ja("yes_wr_init")
    a.mov_rr(RSI, R13)
    a.lea_idx(RDI, R13, R14, 1)
    a.mov_rr(RCX, R14)
    a.emit_memcpy_sse2(RDI, RSI, RCX, tmp_gpr=RAX, xmm0=0, xmm1=1, tag="ydbl")
    a.add_rr(R14, R14)
    a.jmp("yes_double")

    a.label("yes_wr_init")
    # Tight 4-instruction write() fast loop; handles partial writes and errors cleanly.
    a.mov_ri32(RDI, 1)
    a.mov_rr(RSI, R13)
    a.mov_rr(RDX, R14)
    a.label("yes_fast")
    a.mov_ri32(RAX, SYS_WRITE)
    a.syscall("write")
    a.cmp_rr(RAX, R14)
    a.je("yes_fast")
    a.test_rr(RAX, RAX)
    a.jle("yes_err")
    a.add_rr(RSI, RAX)
    a.sub_rr(RDX, RAX)
    a.label("yes_part")
    a.mov_ri32(RAX, SYS_WRITE)
    a.syscall("write")
    a.test_rr(RAX, RAX)
    a.jle("yes_err")
    a.add_rr(RSI, RAX)
    a.sub_rr(RDX, RAX)
    a.jnz("yes_part")
    a.mov_rr(RSI, R13)
    a.mov_rr(RDX, R14)
    a.jmp("yes_fast")

    a.label("yes_err")
    g.write_prog_err()
    g.write_label("errmsg", 15, 2)
    g.write_label("nl", 1, 2)
    g.exit_(1)
    g.finish(intent(
        "yes",
        "Repeatedly write the operand line, or `y`, using zero-copy `sendfile` from the resident read-only page for the default stream and a page-aligned SSE2-filled tiled `write` loop for custom operands or fallback. `--help` and `--version` are scanned across all arguments.",
        sorted(g.sys),
    ))


def main() -> None:
    emit_true_false("true", 0)
    emit_true_false("false", 1)
    emit_yes()
    from gen_tiny_more import emit_rest
    emit_rest()
    print("generated tiny batch")


if __name__ == "__main__":
    main()
