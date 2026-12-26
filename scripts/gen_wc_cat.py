#!/usr/bin/env python3
"""High-throughput ZeroLang generators for `cat` and `wc`.

Both images strictly follow zerolang-module-v1:
- Standalone static PIE ELF64 with W^X, NX stack, 4 KiB guard gap
- Baseline x86-64-v1 + SSE2 only (no bswap/pshufb/popcnt/AVX2)
- Zero `ret` instructions (compact local software-call dispatcher)
- <= 65535 B code, <= 4096 B read-only header+strings segment

Performance highlights:
- `cat`: zero-copy `copy_file_range` (reg->reg) and `sendfile` (reg->any,
  including `/dev/null` and pipes) with lazy 256 KiB `mmap` fallback and
  immediately-flushed buffered processed mode (`-n/-b/-s/-E/-T/-v`).
- `wc`:
  - `-c` fast path (`fstat` + `lseek`, preserving page-multiple `/proc`/`/sys`
    tail read and offset advancement).
  - `-l` (and `-l -c`) 64 B/iter SSE2 `pcmpeqb` + `psubb` + `psadbw` loop
    (255 iters = 16,320 B per horizontal flush, zero `pmovmskb`, zero bit-scan).
  - Default `-l -w -c` (and `-w`, `-l -w`, `-w -c`, `-l -w -m`) 32 B/iter SSE2
    bitmask word-start + `psubb` newline + 256 B `popcnt8` LUT loop, with
    `pmovmskb(v0 | v1) == 0` ASCII fast-path active even in UTF-8 locale.
  - Full UTF-8 NBSP (`U+00A0`, `U+2007`, `U+202F`, `U+2060`) + ISO-8859-1 /
    KOI8-R support, 64-bit unsigned total saturation with overflow reporting,
    single-open `nfiles == 1` fast path, atomic single-`write` line output.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from hexasm import (
    AT_FDCWD, O_RDONLY,
    RAX, RBX, RCX, RDI, RDX, RSI, RSP, RBP,
    R8, R9, R10, R11, R12, R13, R14, R15,
    XMM0, XMM1, XMM2, XMM3, XMM4, XMM5, XMM6, XMM7,
    XMM8, XMM9, XMM10, XMM11, XMM12, XMM13, XMM14, XMM15,
    SYS_CLOSE, SYS_COPY_FILE_RANGE, SYS_EXIT_GROUP, SYS_FSTAT,
    SYS_LSEEK, SYS_MMAP, SYS_MUNMAP, SYS_NEWFSTATAT, SYS_OPENAT, SYS_READ,
    SYS_SENDFILE, SYS_WRITE,
    Asm, Strings, finish_image,
)

ROOT = Path(__file__).resolve().parents[1]
UTILS = ROOT / "utils"

# Compact local software-call slots at the bottom of each 8 KiB frame.
F_VSP = 0x0000
F_VID = 0x0008
F_VSTACK = 0x0040  # up to 64 nested calls (0x0040..0x0240)
FRAME_SIZE = 0x2000


class LocalCalls:
    """Compact no-`ret` call/return dispatcher inside a small 8 KiB frame.
    Preserves ALL GPRs across call/ret (flags are NOT preserved).
    """

    def __init__(self, asm: Asm):
        self.a = asm
        self.sites: list[tuple[int, str]] = []
        self.n = 0
        self._callees: set[str] = set()
        self._ret_emitted = False

    def call(self, target: str, comment: str = "") -> None:
        a = self.a
        self.n += 1
        rid = self.n
        ret_lbl = f"_vret_{rid}"
        self.sites.append((rid, ret_lbl))
        a.push(RAX)
        a.mov_ri32(RAX, rid)
        if target not in self._callees:
            self._callees.add(target)
            a.label(f"_vc_{target}")
            a.push(RCX)
            a.push(RDX)
            a.load64(RCX, R15, F_VSP)
            a.lea_base_disp(RDX, R15, F_VSTACK)
            a.store64_idx(RDX, RCX, RAX, 8)
            a.inc(RCX)
            a.store64(R15, RCX, F_VSP)
            a.pop(RDX)
            a.pop(RCX)
            a.pop(RAX)
            a.jmp(target, comment or f"lcall {target}")
        else:
            a.jmp(f"_vc_{target}", comment or f"lcall {target}")
        a.label(ret_lbl)

    def ret(self, comment: str = "lret") -> None:
        a = self.a
        if not self._ret_emitted:
            self._ret_emitted = True
            a.label("_vret_body")
            a.push(RAX)
            a.push(RCX)
            a.push(RDX)
            a.load64(RCX, R15, F_VSP)
            a.dec(RCX)
            a.store64(R15, RCX, F_VSP)
            a.lea_base_disp(RDX, R15, F_VSTACK)
            a.load64_idx(RAX, RDX, RCX, 8)
            a.store64(R15, RAX, F_VID)
            a.pop(RDX)
            a.pop(RCX)
            a.pop(RAX)
            a.jmp("_vdispatch")
            return
        a.jmp("_vret_body", comment)

    def emit_dispatch(self) -> None:
        a = self.a
        a.label("_vdispatch")
        a.push(RCX)
        a.load64(RCX, R15, F_VID)

        def emit_tree(lo: int, hi: int) -> None:
            if lo == hi:
                _rid, ret_lbl = self.sites[lo]
                a.pop(RCX)
                a.jmp(ret_lbl)
                return
            mid = (lo + hi) // 2
            mid_rid = self.sites[mid][0]
            left_lbl = f"_vd_{lo}_{hi}"
            a.cmp_ri(RCX, mid_rid)
            a.jle(left_lbl)
            emit_tree(mid + 1, hi)
            a.label(left_lbl)
            emit_tree(lo, mid)

        if self.sites:
            emit_tree(0, len(self.sites) - 1)
        a.label("_vd_trap")
        a.jmp("_vd_trap")


def emit_mmap_anon(a: Asm, size: int, dst: int = RAX) -> None:
    """Anonymous RW mmap of `size` bytes -> pointer in `dst`."""
    a.xor32(RDI)
    a.mov_ri32(RSI, size)
    a.mov_ri32(RDX, 3)       # PROT_READ | PROT_WRITE
    a.mov_ri32(R10, 0x22)    # MAP_PRIVATE | MAP_ANONYMOUS
    a.mov_ri(R8, -1)
    a.xor32(R9)
    a.mov_ri32(RAX, SYS_MMAP)
    a.syscall("mmap anon")
    if dst != RAX:
        a.mov_rr(dst, RAX)


def emit_common_helpers(a: Asm, lc: LocalCalls) -> None:
    """Emit small shared helpers: streq, strlen, write_all, write_cstr_fd."""
    # streq(rdi, rsi) -> rax = 1 if equal else 0 (clobbers rdi, rsi, rcx)
    a.label("streq")
    a.label("_streq_lp")
    a.load8(RAX, RDI)
    a.load8(RCX, RSI)
    a.cmp_rr(RAX, RCX)
    a.jne("_streq_no")
    a.test8(RAX)
    a.jz("_streq_yes")
    a.inc(RDI)
    a.inc(RSI)
    a.jmp("_streq_lp")
    a.label("_streq_yes")
    a.mov_ri32(RAX, 1)
    lc.ret()
    a.label("_streq_no")
    a.xor32(RAX)
    lc.ret()

    # strlen(rdi) -> rax = len (preserves rdi; clobbers rcx)
    a.label("strlen")
    a.xor32(RAX)
    a.label("_strlen_lp")
    a.load8_idx(RCX, RDI, RAX)
    a.test8(RCX)
    a.jz("_strlen_dn")
    a.inc(RAX)
    a.jmp("_strlen_lp")
    a.label("_strlen_dn")
    lc.ret()

    # write_all(rdi=fd, rsi=buf, rdx=len) -> rax = 0 on ok, <0 on err
    # Preserves rbx, r12..r15.
    a.label("write_all")
    a.push(R8)
    a.push(R9)
    a.push(R10)
    a.mov_rr(R8, RDI)
    a.mov_rr(R9, RSI)
    a.mov_rr(R10, RDX)
    a.label("_wa_lp")
    a.test_rr(R10, R10)
    a.jz("_wa_ok")
    a.mov_rr(RDI, R8)
    a.mov_rr(RSI, R9)
    a.mov_rr(RDX, R10)
    a.mov_ri32(RAX, SYS_WRITE)
    a.syscall("write")
    a.cmp_ri(RAX, -4)  # EINTR
    a.je("_wa_lp")
    a.cmp_ri(RAX, 0)
    a.jl("_wa_err")
    a.add_rr(R9, RAX)
    a.sub_rr(R10, RAX)
    a.jmp("_wa_lp")
    a.label("_wa_ok")
    a.xor32(RAX)
    a.pop(R10)
    a.pop(R9)
    a.pop(R8)
    lc.ret()
    a.label("_wa_err")
    a.pop(R10)
    a.pop(R9)
    a.pop(R8)
    lc.ret()

    # write_cstr(rdi=fd, rsi=cstr) -> rax = 0 ok, <0 err
    a.label("write_cstr")
    a.push(RDI)
    a.push(RSI)
    a.mov_rr(RDI, RSI)
    lc.call("strlen")
    a.mov_rr(RDX, RAX)
    a.pop(RSI)
    a.pop(RDI)
    lc.call("write_all")
    lc.ret()


# ============================================================================
# 1. cat — copy_file_range + sendfile zero-copy + lazy 256 KiB read/write +
#          buffered processed mode (-n, -b, -s, -v, -E, -T, -A, -e, -t, -u)
# ============================================================================

def emit_cat() -> int:
    s = Strings()
    a = Asm()
    lc = LocalCalls(a)

    # Frame offsets (all within 8 KiB FRAME_SIZE)
    C_ARGC       = 0x0280
    C_ARGV       = 0x0288
    C_PROG       = 0x0290
    C_OPTS       = 0x0298   # 1=n, 2=b, 4=s, 8=v, 16=E, 32=T
    C_STATUS     = 0x02A0
    C_OUT_REG    = 0x02A8
    C_OUT_DEV    = 0x02B0
    C_OUT_INO    = 0x02B8
    C_IOBUF      = 0x02C0   # lazy mmap 512 KiB: [0..256K) inbuf, [256K..512K) outbuf
    C_OUTLEN     = 0x02C8
    C_LINENO     = 0x02D0
    C_AT_START   = 0x02D8
    C_PREV_BLANK = 0x02E0
    C_PEND_CR    = 0x02E8
    C_FD         = 0x02F0
    C_NAME       = 0x02F8
    C_ENDOPTS    = 0x0300
    C_ANY_FILE   = 0x0308
    C_COPIED     = 0x0310
    C_ERRNO      = 0x0318
    C_IN_REG     = 0x0320
    C_IN_SIZE    = 0x0328
    C_STAT_OUT   = 0x0380   # 144 bytes
    C_STAT_IN    = 0x0480   # 144 bytes
    C_NUMBUF     = 0x0580   # 64 bytes

    INBUF_SZ   = 262144     # 256 KiB
    OUTBUF_OFF = 262144
    OUTBUF_FL  = 245760     # flush threshold inside 256 KiB outbuf
    MMAP_SZ    = 524288     # 512 KiB (inbuf + outbuf)

    OPT_N = 1
    OPT_B = 2
    OPT_S = 4
    OPT_V = 8
    OPT_E = 16
    OPT_T = 32

    s.addz("version", "cat (zerolang-coreutils) 0.1.0\n")
    s.addz(
        "help",
        "Usage: cat [OPTION]... [FILE]...\n"
        "Concatenate FILE(s) to standard output.\n\n"
        "  -A, --show-all           equivalent to -vET\n"
        "  -b, --number-nonblank    number nonempty output lines, overrides -n\n"
        "  -e                       equivalent to -vE\n"
        "  -E, --show-ends          display $ at end of each line\n"
        "  -n, --number             number all output lines\n"
        "  -s, --squeeze-blank      suppress repeated empty output lines\n"
        "  -t                       equivalent to -vT\n"
        "  -T, --show-tabs          display TAB characters as ^I\n"
        "  -u                       (ignored)\n"
        "  -v, --show-nonprinting   use ^ and M- notation, except for LFD and TAB\n"
        "      --help        display this help and exit\n"
        "      --version     output version information and exit\n",
    )
    s.addz("s_try1", "Try '")
    s.addz("s_try2", " --help' for more information.\n")
    s.addz("s_unrec", ": unrecognized option '")
    s.addz("s_inval", ": invalid option -- '")
    s.addz("s_qnl", "'\n")
    s.addz("s_colon", ": ")
    s.addz("s_nl", "\n")
    s.addz("s_dash", "-")
    s.addz("s_noent", "No such file or directory")
    s.addz("s_isdir", "Is a directory")
    s.addz("s_eperm", "Permission denied")
    s.addz("s_eio", "Input/output error")
    s.addz("s_same", "input file is output file")
    s.addz("s_werr", ": write error\n")

    s.addz("o_help", "--help")
    s.addz("o_version", "--version")
    s.addz("o_show_all", "--show-all")
    s.addz("o_num_nb", "--number-nonblank")
    s.addz("o_show_ends", "--show-ends")
    s.addz("o_number", "--number")
    s.addz("o_squeeze", "--squeeze-blank")
    s.addz("o_show_tabs", "--show-tabs")
    s.addz("o_show_np", "--show-nonprinting")

    # ---- _start ----
    a.label("_start")
    a.pop(RBX, "argc")
    a.mov_rr(R12, RSP, "argv")
    a.and_ri(RSP, -16)
    a.sub_ri(RSP, FRAME_SIZE)
    a.mov_rr(R15, RSP, "frame")

    a.store64(R15, RBX, C_ARGC)
    a.store64(R15, R12, C_ARGV)
    a.load64(RAX, R12, 0)
    a.store64(R15, RAX, C_PROG)

    a.xor32(RAX)
    a.store64(R15, RAX, F_VSP)
    a.store64(R15, RAX, C_OPTS)
    a.store64(R15, RAX, C_STATUS)
    a.store64(R15, RAX, C_IOBUF)
    a.store64(R15, RAX, C_OUTLEN)
    a.store64(R15, RAX, C_PREV_BLANK)
    a.store64(R15, RAX, C_PEND_CR)
    a.store64(R15, RAX, C_OUT_REG)
    a.mov_ri32(RAX, 1)
    a.store64(R15, RAX, C_LINENO)
    a.store64(R15, RAX, C_AT_START)

    # fstat(1, &stat_out)
    a.mov_ri32(RDI, 1)
    a.lea_base_disp(RSI, R15, C_STAT_OUT)
    a.mov_ri32(RAX, SYS_FSTAT)
    a.syscall("fstat stdout")
    a.cmp_ri(RAX, 0)
    a.jl("cat_stat_out_done")
    a.load64(RAX, R15, C_STAT_OUT + 0)
    a.store64(R15, RAX, C_OUT_DEV)
    a.load64(RAX, R15, C_STAT_OUT + 8)
    a.store64(R15, RAX, C_OUT_INO)
    a.load32(RAX, R15, C_STAT_OUT + 24)
    a.and32_ri(RAX, 0xF000)
    a.cmp32_ri(RAX, 0x8000)
    a.jne("cat_stat_out_done")
    a.mov_ri32(RAX, 1)
    a.store64(R15, RAX, C_OUT_REG)
    a.label("cat_stat_out_done")

    # ---- Pass 1: parse all options (until "--") ----
    a.mov_ri32(R13, 1)
    a.label("c_opt_loop")
    a.load64(RAX, R15, C_ARGC)
    a.cmp_rr(R13, RAX)
    a.jge("c_opt_done")
    a.load64(RAX, R15, C_ARGV)
    a.load64_idx(R14, RAX, R13, 8)
    a.load8(RCX, R14, 0)
    a.cmp8_ri(RCX, ord("-"))
    a.jne("c_opt_next")
    a.load8(RCX, R14, 1)
    a.test8(RCX)
    a.jz("c_opt_next")
    a.cmp8_ri(RCX, ord("-"))
    a.je("c_long_opt")

    # Short options
    a.inc(R14)
    a.label("c_short_lp")
    a.load8(RCX, R14, 0)
    a.test8(RCX)
    a.jz("c_opt_next")
    short_map = [
        ("n", OPT_N),
        ("b", OPT_B),
        ("s", OPT_S),
        ("v", OPT_V),
        ("E", OPT_E),
        ("T", OPT_T),
        ("A", OPT_V | OPT_E | OPT_T),
        ("e", OPT_V | OPT_E),
        ("t", OPT_V | OPT_T),
        ("u", 0),
    ]
    for ch, bit in short_map:
        nxt = f"c_sh_n_{ord(ch)}"
        a.cmp8_ri(RCX, ord(ch))
        a.jne(nxt)
        if bit:
            a.load64(RAX, R15, C_OPTS)
            a.or_ri(RAX, bit)
            a.store64(R15, RAX, C_OPTS)
        a.inc(R14)
        a.jmp("c_short_lp")
        a.label(nxt)

    # Invalid short option
    a.mov_ri32(RDI, 2)
    a.load64(RSI, R15, C_PROG)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_inval")
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.mov_rr(RSI, R14)
    a.mov_ri32(RDX, 1)
    lc.call("write_all")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_qnl")
    lc.call("write_cstr")
    a.jmp("c_try_exit1")

    # Long option
    a.label("c_long_opt")
    a.load8(RCX, R14, 2)
    a.test8(RCX)
    a.jz("c_opt_done")  # "--" stops option parsing

    a.mov_rr(RDI, R14)
    a.lea_rip(RSI, "o_help")
    lc.call("streq")
    a.test_rr(RAX, RAX)
    a.jnz("c_do_help")

    a.mov_rr(RDI, R14)
    a.lea_rip(RSI, "o_version")
    lc.call("streq")
    a.test_rr(RAX, RAX)
    a.jnz("c_do_ver")

    long_map = [
        ("o_show_all", OPT_V | OPT_E | OPT_T),
        ("o_num_nb", OPT_B),
        ("o_show_ends", OPT_E),
        ("o_number", OPT_N),
        ("o_squeeze", OPT_S),
        ("o_show_tabs", OPT_T),
        ("o_show_np", OPT_V),
    ]
    for lbl, bit in long_map:
        nxt = f"c_lg_n_{lbl}"
        a.mov_rr(RDI, R14)
        a.lea_rip(RSI, lbl)
        lc.call("streq")
        a.test_rr(RAX, RAX)
        a.jz(nxt)
        a.load64(RAX, R15, C_OPTS)
        a.or_ri(RAX, bit)
        a.store64(R15, RAX, C_OPTS)
        a.jmp("c_opt_next")
        a.label(nxt)

    # Unrecognized long option
    a.mov_ri32(RDI, 2)
    a.load64(RSI, R15, C_PROG)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_unrec")
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.mov_rr(RSI, R14)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_qnl")
    lc.call("write_cstr")

    a.label("c_try_exit1")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_try1")
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.load64(RSI, R15, C_PROG)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_try2")
    lc.call("write_cstr")
    a.mov_ri32(RDI, 1)
    a.mov_ri32(RAX, SYS_EXIT_GROUP)
    a.syscall("exit 1")

    a.label("c_do_help")
    a.mov_ri32(RDI, 1)
    a.lea_rip(RSI, "help")
    lc.call("write_cstr")
    a.xor32(RDI)
    a.mov_ri32(RAX, SYS_EXIT_GROUP)
    a.syscall("exit 0")

    a.label("c_do_ver")
    a.mov_ri32(RDI, 1)
    a.lea_rip(RSI, "version")
    lc.call("write_cstr")
    a.xor32(RDI)
    a.mov_ri32(RAX, SYS_EXIT_GROUP)
    a.syscall("exit 0")

    a.label("c_opt_next")
    a.inc(R13)
    a.jmp("c_opt_loop")

    # ---- Pass 2: process file operands ----
    a.label("c_opt_done")
    a.xor32(RAX)
    a.store64(R15, RAX, C_ENDOPTS)
    a.store64(R15, RAX, C_ANY_FILE)
    a.mov_ri32(R13, 1)

    a.label("c_file_loop")
    a.load64(RAX, R15, C_ARGC)
    a.cmp_rr(R13, RAX)
    a.jge("c_files_done")
    a.load64(RAX, R15, C_ARGV)
    a.load64_idx(R14, RAX, R13, 8)
    a.load64(RAX, R15, C_ENDOPTS)
    a.test_rr(RAX, RAX)
    a.jnz("c_take_file")
    a.load8(RCX, R14, 0)
    a.cmp8_ri(RCX, ord("-"))
    a.jne("c_take_file")
    a.load8(RCX, R14, 1)
    a.test8(RCX)
    a.jz("c_take_file")  # "-" is stdin
    a.cmp8_ri(RCX, ord("-"))
    a.jne("c_file_next")
    a.load8(RCX, R14, 2)
    a.test8(RCX)
    a.jnz("c_file_next")
    a.mov_ri32(RAX, 1)
    a.store64(R15, RAX, C_ENDOPTS)
    a.jmp("c_file_next")

    a.label("c_take_file")
    a.mov_ri32(RAX, 1)
    a.store64(R15, RAX, C_ANY_FILE)
    a.mov_rr(RSI, R14)
    lc.call("cat_process_file")

    a.label("c_file_next")
    a.inc(R13)
    a.jmp("c_file_loop")

    a.label("c_files_done")
    a.load64(RAX, R15, C_ANY_FILE)
    a.test_rr(RAX, RAX)
    a.jnz("c_finish")
    a.lea_rip(RSI, "s_dash")
    lc.call("cat_process_file")

    # Flush trailing pending '\r' (for -E without -v) and outbuf
    a.label("c_finish")
    a.load64(RAX, R15, C_PEND_CR)
    a.test_rr(RAX, RAX)
    a.jz("c_flush_exit")
    a.mov_ri32(RDI, 13)
    lc.call("cat_emit_byte")
    a.label("c_flush_exit")
    lc.call("cat_flush_out")
    a.load64(RDI, R15, C_STATUS)
    a.mov_ri32(RAX, SYS_EXIT_GROUP)
    a.syscall("exit")

    # ---- cat_ensure_iobuf: lazy mmap 512 KiB ----
    a.label("cat_ensure_iobuf")
    a.load64(RAX, R15, C_IOBUF)
    a.test_rr(RAX, RAX)
    a.jnz("_ceb_ok")
    emit_mmap_anon(a, MMAP_SZ, RAX)
    a.store64(R15, RAX, C_IOBUF)
    a.label("_ceb_ok")
    lc.ret()

    # ---- cat_flush_out: flush outbuf if C_OUTLEN > 0 ----
    a.label("cat_flush_out")
    a.load64(RDX, R15, C_OUTLEN)
    a.test_rr(RDX, RDX)
    a.jz("_cfo_done")
    a.load64(RSI, R15, C_IOBUF)
    a.add_ri(RSI, OUTBUF_OFF)
    a.mov_ri32(RDI, 1)
    lc.call("write_all")
    a.cmp_ri(RAX, 0)
    a.jl("cat_write_err")
    a.xor32(RAX)
    a.store64(R15, RAX, C_OUTLEN)
    a.label("_cfo_done")
    lc.ret()

    # ---- cat_emit_byte(dil = byte) ----
    a.label("cat_emit_byte")
    a.load64(RAX, R15, C_IOBUF)
    a.load64(RCX, R15, C_OUTLEN)
    a.lea_idx(RDX, RAX, RCX, 1, OUTBUF_OFF)
    a.store8_r(RDX, RDI, 0)
    a.inc(RCX)
    a.store64(R15, RCX, C_OUTLEN)
    a.cmp_ri(RCX, OUTBUF_FL)
    a.jb("_ce_ok")
    lc.call("cat_flush_out")
    a.label("_ce_ok")
    lc.ret()

    # ---- cat_emit_lineno: format "%6llu\t" and increment C_LINENO ----
    a.label("cat_emit_lineno")
    a.load64(RAX, R15, C_LINENO)
    a.mov_rr(RCX, RAX)
    a.inc(RCX)
    a.store64(R15, RCX, C_LINENO)
    a.lea_base_disp(R8, R15, C_NUMBUF + 48)
    a.mov_rr(R9, R8)
    a.mov_ri32(R10, 10)
    a.label("_cln_div")
    a.xor32(RDX)
    a.div(R10)
    a.add_ri(RDX, ord("0"))
    a.dec(R9)
    a.store8_r(R9, RDX, 0)
    a.test_rr(RAX, RAX)
    a.jnz("_cln_div")
    # len = R8 - R9; pad with spaces to 6
    a.mov_rr(R10, R8)
    a.sub_rr(R10, R9)
    a.label("_cln_pad")
    a.cmp_ri(R10, 6)
    a.jae("_cln_copy")
    a.mov_ri32(RDI, ord(" "))
    lc.call("cat_emit_byte")
    a.inc(R10)
    a.jmp("_cln_pad")
    a.label("_cln_copy")
    a.cmp_rr(R9, R8)
    a.jae("_cln_tab")
    a.load8(RDI, R9, 0)
    lc.call("cat_emit_byte")
    a.inc(R9)
    a.jmp("_cln_copy")
    a.label("_cln_tab")
    a.mov_ri32(RDI, 9)
    lc.call("cat_emit_byte")
    lc.ret()

    # ---- cat_diag(rdi=name, rsi=msg) -> prints "<prog>: <name>: <msg>\n", sets status=1 ----
    a.label("cat_diag")
    a.push(RDI)
    a.push(RSI)
    a.mov_ri32(RAX, 1)
    a.store64(R15, RAX, C_STATUS)
    a.mov_ri32(RDI, 2)
    a.load64(RSI, R15, C_PROG)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_colon")
    lc.call("write_cstr")
    a.pop(RSI)
    a.pop(RDI)
    a.push(RSI)
    a.mov_rr(RSI, RDI)
    a.mov_ri32(RDI, 2)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_colon")
    lc.call("write_cstr")
    a.pop(RSI)
    a.mov_ri32(RDI, 2)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_nl")
    lc.call("write_cstr")
    lc.ret()

    # ---- cat_errno_str(rax = -errno) -> rsi = msg ----
    a.label("cat_errno_str")
    a.neg(RAX)
    a.cmp_ri(RAX, 2)
    a.jne("_ce_13")
    a.lea_rip(RSI, "s_noent")
    lc.ret()
    a.label("_ce_13")
    a.cmp_ri(RAX, 13)
    a.jne("_ce_21")
    a.lea_rip(RSI, "s_eperm")
    lc.ret()
    a.label("_ce_21")
    a.cmp_ri(RAX, 21)
    a.jne("_ce_io")
    a.lea_rip(RSI, "s_isdir")
    lc.ret()
    a.label("_ce_io")
    a.lea_rip(RSI, "s_eio")
    lc.ret()

    # ---- cat_write_err ----
    a.label("cat_write_err")
    a.mov_ri32(RDI, 2)
    a.load64(RSI, R15, C_PROG)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_werr")
    lc.call("write_cstr")
    a.mov_ri32(RDI, 1)
    a.mov_ri32(RAX, SYS_EXIT_GROUP)
    a.syscall("exit 1")

    # ---- cat_process_file(rsi = filename) ----
    a.label("cat_process_file")
    a.store64(R15, RSI, C_NAME)
    a.load8(RAX, RSI, 0)
    a.cmp8_ri(RAX, ord("-"))
    a.jne("_cpf_open")
    a.load8(RAX, RSI, 1)
    a.test8(RAX)
    a.jnz("_cpf_open")
    a.xor32(RAX)
    a.store64(R15, RAX, C_FD)
    a.jmp("_cpf_opened")

    a.label("_cpf_open")
    a.mov_ri(RDI, AT_FDCWD)
    # rsi already filename
    a.xor32(RDX)
    a.xor32(R10)
    a.mov_ri32(RAX, SYS_OPENAT)
    a.syscall("openat")
    a.cmp_ri(RAX, 0)
    a.jl("_cpf_open_err")
    a.store64(R15, RAX, C_FD)

    a.label("_cpf_opened")
    a.xor32(RAX)
    a.store64(R15, RAX, C_IN_REG)
    a.store64(R15, RAX, C_IN_SIZE)

    a.load64(RDI, R15, C_FD)
    a.lea_base_disp(RSI, R15, C_STAT_IN)
    a.mov_ri32(RAX, SYS_FSTAT)
    a.syscall("fstat in")
    a.cmp_ri(RAX, 0)
    a.jl("_cpf_read_err")

    a.load32(RAX, R15, C_STAT_IN + 24)
    a.and32_ri(RAX, 0xF000)
    a.cmp32_ri(RAX, 0x4000)  # S_IFDIR
    a.je("_cpf_isdir")
    a.cmp32_ri(RAX, 0x8000)  # S_IFREG
    a.jne("_cpf_check_mode")
    a.mov_ri32(RAX, 1)
    a.store64(R15, RAX, C_IN_REG)
    a.load64(RAX, R15, C_STAT_IN + 48)
    a.store64(R15, RAX, C_IN_SIZE)

    # Same-file check when stdout is regular file
    a.load64(RAX, R15, C_OUT_REG)
    a.test_rr(RAX, RAX)
    a.jz("_cpf_check_mode")
    a.load64(RAX, R15, C_STAT_IN + 0)
    a.load64(RCX, R15, C_OUT_DEV)
    a.cmp_rr(RAX, RCX)
    a.jne("_cpf_check_mode")
    a.load64(RAX, R15, C_STAT_IN + 8)
    a.load64(RCX, R15, C_OUT_INO)
    a.cmp_rr(RAX, RCX)
    a.jne("_cpf_check_mode")
    # Check lseek(fd, 0, SEEK_CUR) < st_size
    a.load64(RDI, R15, C_FD)
    a.xor32(RSI)
    a.mov_ri32(RDX, 1)  # SEEK_CUR
    a.mov_ri32(RAX, SYS_LSEEK)
    a.syscall("lseek cur")
    a.cmp_ri(RAX, 0)
    a.jl("_cpf_check_mode")
    a.load64(RCX, R15, C_IN_SIZE)
    a.cmp_rr(RAX, RCX)
    a.jge("_cpf_check_mode")
    # Same file with unread bytes!
    a.load64(RDI, R15, C_NAME)
    a.lea_rip(RSI, "s_same")
    lc.call("cat_diag")
    a.jmp("_cpf_close")

    # ---- Dispatch plain vs processed mode ----
    a.label("_cpf_check_mode")
    a.load64(RAX, R15, C_OPTS)
    a.test_rr(RAX, RAX)
    a.jnz("_cpf_processed")

    # Plain mode: try zero-copy copy_file_range (reg->reg) and sendfile (reg->any)
    # Only when input is S_ISREG and st_size > 0 (avoids virtual /proc st_size==0 traps).
    a.load64(RAX, R15, C_IN_REG)
    a.test_rr(RAX, RAX)
    a.jz("_cpf_rw_loop")
    a.load64(RAX, R15, C_IN_SIZE)
    a.cmp_ri(RAX, 0)
    a.jle("_cpf_rw_loop")

    # Try copy_file_range when stdout is also regular file
    a.load64(RAX, R15, C_OUT_REG)
    a.test_rr(RAX, RAX)
    a.jz("_cpf_try_sendfile")
    a.xor32(RAX)
    a.store64(R15, RAX, C_COPIED)
    a.label("_cpf_cfr_lp")
    a.load64(RDI, R15, C_FD)
    a.xor32(RSI)
    a.mov_ri32(RDX, 1)
    a.xor32(R10)
    a.mov_ri32(R8, 0x7FFFF000)
    a.xor32(R9)
    a.mov_ri32(RAX, SYS_COPY_FILE_RANGE)
    a.syscall("copy_file_range")
    a.cmp_ri(RAX, -4)
    a.je("_cpf_cfr_lp")
    a.cmp_ri(RAX, 0)
    a.jg("_cpf_cfr_more")
    a.jl("_cpf_cfr_fail")
    # rax == 0: EOF if we already copied >= 1 byte; otherwise fall back
    a.load64(RAX, R15, C_COPIED)
    a.test_rr(RAX, RAX)
    a.jnz("_cpf_close")
    a.jmp("_cpf_try_sendfile")
    a.label("_cpf_cfr_more")
    a.mov_ri32(RAX, 1)
    a.store64(R15, RAX, C_COPIED)
    a.jmp("_cpf_cfr_lp")
    a.label("_cpf_cfr_fail")
    a.load64(RAX, R15, C_COPIED)
    a.test_rr(RAX, RAX)
    a.jnz("_cpf_rw_loop")  # fallback directly to read/write if partial error

    # Try sendfile(1, fd, NULL, 0x7ffff000) — works for /dev/null, pipes, sockets, reg files!
    a.label("_cpf_try_sendfile")
    a.xor32(RAX)
    a.store64(R15, RAX, C_COPIED)
    a.label("_cpf_sf_lp")
    a.mov_ri32(RDI, 1)
    a.load64(RSI, R15, C_FD)
    a.xor32(RDX)
    a.mov_ri32(R10, 0x7FFFF000)
    a.mov_ri32(RAX, SYS_SENDFILE)
    a.syscall("sendfile")
    a.cmp_ri(RAX, -4)
    a.je("_cpf_sf_lp")
    a.cmp_ri(RAX, 0)
    a.jg("_cpf_sf_more")
    a.jl("_cpf_rw_loop")  # fallback on EINVAL/O_APPEND/ENOSYS/EPIPE/ENOSPC
    a.load64(RAX, R15, C_COPIED)
    a.test_rr(RAX, RAX)
    a.jnz("_cpf_close")
    a.jmp("_cpf_rw_loop")
    a.label("_cpf_sf_more")
    a.mov_ri32(RAX, 1)
    a.store64(R15, RAX, C_COPIED)
    a.jmp("_cpf_sf_lp")

    # Plain read/write fallback (256 KiB lazy mmap buffer)
    a.label("_cpf_rw_loop")
    lc.call("cat_ensure_iobuf")
    a.label("_cpf_rw_next")
    a.load64(RDI, R15, C_FD)
    a.load64(RSI, R15, C_IOBUF)
    a.mov_ri32(RDX, INBUF_SZ)
    a.mov_ri32(RAX, SYS_READ)
    a.syscall("read")
    a.cmp_ri(RAX, -4)
    a.je("_cpf_rw_next")
    a.cmp_ri(RAX, 0)
    a.jl("_cpf_read_err")
    a.je("_cpf_close")
    a.mov_ri32(RDI, 1)
    a.load64(RSI, R15, C_IOBUF)
    a.mov_rr(RDX, RAX)
    lc.call("write_all")
    a.cmp_ri(RAX, 0)
    a.jl("cat_write_err")
    a.jmp("_cpf_rw_next")

    # ---- Processed mode (-n, -b, -s, -v, -E, -T) ----
    a.label("_cpf_processed")
    lc.call("cat_ensure_iobuf")
    a.label("_cp_read")
    a.load64(RDI, R15, C_FD)
    a.load64(RSI, R15, C_IOBUF)
    a.mov_ri32(RDX, INBUF_SZ)
    a.mov_ri32(RAX, SYS_READ)
    a.syscall("read")
    a.cmp_ri(RAX, -4)
    a.je("_cp_read")
    a.cmp_ri(RAX, 0)
    a.jl("_cpf_read_err")
    a.je("_cpf_close")

    # Process RAX bytes in [C_IOBUF .. C_IOBUF + RAX)
    a.push(R12)
    a.push(R13)
    a.load64(R12, R15, C_IOBUF)
    a.mov_rr(R13, RAX)
    a.label("_cp_byte_lp")
    a.test_rr(R13, R13)
    a.jz("_cp_chunk_done")
    a.load8(RBX, R12, 0)
    a.inc(R12)
    a.dec(R13)

    # Check if byte == '\n'
    a.cmp8_ri(RBX, 10)
    a.jne("_cp_not_nl")

    # Byte is '\n'
    a.load64(RAX, R15, C_PEND_CR)
    a.test_rr(RAX, RAX)
    a.jz("_cp_nl_nocr")
    # Pending CR + LF with -E (without -v) -> "^M$\n"
    a.xor32(RAX)
    a.store64(R15, RAX, C_PEND_CR)
    a.store64(R15, RAX, C_PREV_BLANK)
    a.mov_ri32(RDI, ord("^"))
    lc.call("cat_emit_byte")
    a.mov_ri32(RDI, ord("M"))
    lc.call("cat_emit_byte")
    a.mov_ri32(RDI, ord("$"))
    lc.call("cat_emit_byte")
    a.mov_ri32(RDI, 10)
    lc.call("cat_emit_byte")
    a.mov_ri32(RAX, 1)
    a.store64(R15, RAX, C_AT_START)
    a.jmp("_cp_byte_lp")

    a.label("_cp_nl_nocr")
    a.load64(RAX, R15, C_AT_START)
    a.test_rr(RAX, RAX)
    a.jz("_cp_nl_nonempty")

    # Empty line!
    a.load64(RAX, R15, C_OPTS)
    a.test_ri(RAX, OPT_S)
    a.jz("_cp_empty_keep")
    a.load64(RCX, R15, C_PREV_BLANK)
    a.test_rr(RCX, RCX)
    a.jnz("_cp_byte_lp")  # squeeze repeated blank line!
    a.label("_cp_empty_keep")
    a.mov_ri32(RAX, 1)
    a.store64(R15, RAX, C_PREV_BLANK)
    # Number empty line only if -n AND NOT -b
    a.load64(RAX, R15, C_OPTS)
    a.test_ri(RAX, OPT_B)
    a.jnz("_cp_nl_maybe_E")
    a.test_ri(RAX, OPT_N)
    a.jz("_cp_nl_maybe_E")
    lc.call("cat_emit_lineno")
    a.jmp("_cp_nl_maybe_E")

    a.label("_cp_nl_nonempty")
    a.xor32(RAX)
    a.store64(R15, RAX, C_PREV_BLANK)
    a.label("_cp_nl_maybe_E")
    a.load64(RAX, R15, C_OPTS)
    a.test_ri(RAX, OPT_E)
    a.jz("_cp_nl_emit")
    a.mov_ri32(RDI, ord("$"))
    lc.call("cat_emit_byte")
    a.label("_cp_nl_emit")
    a.mov_ri32(RDI, 10)
    lc.call("cat_emit_byte")
    a.mov_ri32(RAX, 1)
    a.store64(R15, RAX, C_AT_START)
    a.jmp("_cp_byte_lp")

    # Byte != '\n'
    a.label("_cp_not_nl")
    a.load64(RAX, R15, C_PEND_CR)
    a.test_rr(RAX, RAX)
    a.jz("_cp_no_pcr")
    a.xor32(RAX)
    a.store64(R15, RAX, C_PEND_CR)
    a.mov_ri32(RDI, 13)
    lc.call("cat_emit_byte")
    a.label("_cp_no_pcr")

    a.load64(RAX, R15, C_AT_START)
    a.test_rr(RAX, RAX)
    a.jz("_cp_mid_line")
    a.xor32(RAX)
    a.store64(R15, RAX, C_AT_START)
    a.store64(R15, RAX, C_PREV_BLANK)
    a.load64(RAX, R15, C_OPTS)
    a.test_ri(RAX, OPT_N | OPT_B)
    a.jz("_cp_mid_line")
    lc.call("cat_emit_lineno")

    a.label("_cp_mid_line")
    # If byte == '\r' and OPT_E and NOT OPT_V -> defer in C_PEND_CR
    a.cmp8_ri(RBX, 13)
    a.jne("_cp_chk_tab")
    a.load64(RAX, R15, C_OPTS)
    a.test_ri(RAX, OPT_E)
    a.jz("_cp_chk_tab")
    a.test_ri(RAX, OPT_V)
    a.jnz("_cp_chk_tab")
    a.mov_ri32(RAX, 1)
    a.store64(R15, RAX, C_PEND_CR)
    a.jmp("_cp_byte_lp")

    a.label("_cp_chk_tab")
    a.cmp8_ri(RBX, 9)
    a.jne("_cp_chk_v")
    a.load64(RAX, R15, C_OPTS)
    a.test_ri(RAX, OPT_T)
    a.jz("_cp_emit_raw")
    a.mov_ri32(RDI, ord("^"))
    lc.call("cat_emit_byte")
    a.mov_ri32(RDI, ord("I"))
    lc.call("cat_emit_byte")
    a.jmp("_cp_byte_lp")

    a.label("_cp_chk_v")
    a.load64(RAX, R15, C_OPTS)
    a.test_ri(RAX, OPT_V)
    a.jz("_cp_emit_raw")
    # -v transformation
    a.cmp_ri(RBX, 128)
    a.jb("_cp_v_low")
    a.mov_ri32(RDI, ord("M"))
    lc.call("cat_emit_byte")
    a.mov_ri32(RDI, ord("-"))
    lc.call("cat_emit_byte")
    a.sub_ri(RBX, 128)
    a.label("_cp_v_low")
    a.cmp_ri(RBX, 32)
    a.jb("_cp_v_ctrl")
    a.cmp_ri(RBX, 127)
    a.je("_cp_v_del")
    a.jmp("_cp_emit_raw")
    a.label("_cp_v_ctrl")
    a.mov_ri32(RDI, ord("^"))
    lc.call("cat_emit_byte")
    a.mov_rr(RDI, RBX)
    a.add_ri(RDI, 64)
    lc.call("cat_emit_byte")
    a.jmp("_cp_byte_lp")
    a.label("_cp_v_del")
    a.mov_ri32(RDI, ord("^"))
    lc.call("cat_emit_byte")
    a.mov_ri32(RDI, ord("?"))
    lc.call("cat_emit_byte")
    a.jmp("_cp_byte_lp")

    a.label("_cp_emit_raw")
    a.mov_rr(RDI, RBX)
    lc.call("cat_emit_byte")
    a.jmp("_cp_byte_lp")

    # End of chunk: flush immediately (required by cat-buf.sh!)
    a.label("_cp_chunk_done")
    a.pop(R13)
    a.pop(R12)
    lc.call("cat_flush_out")
    a.jmp("_cp_read")

    # Errors & close
    a.label("_cpf_isdir")
    a.load64(RDI, R15, C_NAME)
    a.lea_rip(RSI, "s_isdir")
    lc.call("cat_diag")
    a.jmp("_cpf_close")

    a.label("_cpf_open_err")
    lc.call("cat_errno_str")
    a.load64(RDI, R15, C_NAME)
    lc.call("cat_diag")
    lc.ret()

    a.label("_cpf_read_err")
    lc.call("cat_errno_str")
    a.load64(RDI, R15, C_NAME)
    lc.call("cat_diag")

    a.label("_cpf_close")
    a.load64(RDI, R15, C_FD)
    a.test_rr(RDI, RDI)
    a.jz("_cpf_ret")
    a.mov_ri32(RAX, SYS_CLOSE)
    a.syscall("close")
    a.label("_cpf_ret")
    lc.ret()

    emit_common_helpers(a, lc)
    lc.emit_dispatch()

    syscalls = [
        "read", "write", "close", "fstat", "lseek",
        "mmap", "sendfile", "copy_file_range", "openat", "exit_group",
    ]
    intent = (
        "# Intent: cat\n\n"
        "## Purpose\n\n"
        "Standalone Linux x86-64 `cat` in ZeroLang for zerolang-coreutils. "
        "The complete ELF64 image is the instruction-framed hex file `src/x86_64/cat.hex`. "
        "It is packed with `zero pack --file` and checked with `zero catalog validate` "
        "and `zero verify-elf --layout standalone --require-guard-gaps`.\n\n"
        "## Behavior\n\n"
        "Concatenate files or standard input to standard output. Options: `-A`, `-b`, `-e`, "
        "`-E`, `-n`, `-s`, `-t`, `-T`, `-u`, `-v`, `--help`, `--version`. "
        "Plain copies use zero-copy `copy_file_range` (regular-to-regular) and `sendfile` "
        "(regular-to-any) with a lazy 256 KiB `mmap` read/write fallback. "
        "Processed output is flushed as soon as each input chunk is transformed. "
        "Copying a file onto itself is rejected. Diagnostics and exit status follow GNU coreutils 9.4 `cat`.\n\n"
        "## Layout\n\n"
        "Read-only `PT_LOAD` for headers and strings, 4 KiB guard gap, executable code at file offset 4096 / "
        "vaddr 8192, non-executable stack. Syscalls: `read`, `write`, `close`, `fstat`, `lseek`, "
        "`mmap`, `sendfile`, `copy_file_range`, `openat`, `exit_group`.\n"
    )
    return finish_image("cat", s, a, syscalls, intent, UTILS)


# ============================================================================
# 2. wc — 64B SSE2 psadbw (-l), 32B SSE2 bitmask+LUT (-l -w -c), O(1) -c,
#         full UTF-8 NBSP + saturation + files0 + atomic writes
# ============================================================================

def emit_wc() -> int:
    s = Strings()
    a = Asm()
    lc = LocalCalls(a)

    # Frame offsets (all within 8 KiB FRAME_SIZE)
    W_ARGC        = 0x0280
    W_ARGV        = 0x0288
    W_ENVP        = 0x0290
    W_PROG        = 0x0298
    W_FLAGS       = 0x02A0   # 1=l, 2=w, 4=m, 8=c, 16=L
    W_TOT_MODE    = 0x02A8   # 0=auto, 1=always, 2=only, 3=never
    W_F0_PATH     = 0x02B0
    W_F0_STDIN    = 0x02B8
    W_F0_NONREG   = 0x02C0
    W_LOCALE      = 0x02C8   # 0=C, 1=UTF-8, 2=ISO-8859-1, 3=KOI8-R
    W_STATUS      = 0x02D0
    W_NFILES      = 0x02D8
    W_FILES_PTR   = 0x02E0
    W_FILES_CAP   = 0x02E8
    W_WIDTH       = 0x02F0
    W_IOBUF       = 0x02F8   # lazy mmap 256 KiB read buffer
    W_LINES       = 0x0300
    W_WORDS       = 0x0308
    W_CHARS       = 0x0310
    W_BYTES       = 0x0318
    W_MAXL        = 0x0320
    W_TOT_LINES   = 0x0328
    W_TOT_WORDS   = 0x0330
    W_TOT_CHARS   = 0x0338
    W_TOT_BYTES   = 0x0340
    W_TOT_MAXL    = 0x0348
    W_OVF_LINES   = 0x0350
    W_OVF_WORDS   = 0x0358
    W_OVF_CHARS   = 0x0360
    W_OVF_BYTES   = 0x0368
    W_IN_WORD     = 0x0370
    W_COL         = 0x0378
    W_MAXCOL      = 0x0380
    W_UTF_STATE   = 0x0388
    W_FD          = 0x0390
    W_NAME        = 0x0398
    W_IDX         = 0x03A0
    W_SINGLE_FD   = 0x03A8   # -1 if not pre-opened
    W_SINGLE_ST   = 0x03B0   # 1 if pre-fstat succeeded
    W_F0_BUF      = 0x03B8
    W_F0_LEN      = 0x03C0
    W_F0_CUR      = 0x03C8
    W_F0_LINE     = 0x03D0
    W_SIZESUM     = 0x03D8
    W_NONREG      = 0x03E0
    W_LC_SEEN     = 0x03E8   # bit0=LC_ALL, bit1=LC_CTYPE
    W_ENDOPTS     = 0x03F0
    W_FIRST_COL   = 0x03F8
    W_STAT        = 0x0400   # 144 bytes (0x0400..0x0490)
    W_MMAP_BASE   = 0x04A0   # mmap'd file pointer (or 0)
    W_MMAP_LEN    = 0x04A8   # mmap'd file length
    W_CUR_BUF     = 0x04B0   # active read buffer ptr (W_SMALLBUF or W_IOBUF)
    W_CUR_BUFSZ   = 0x04B8   # active read buffer size (4096 or 262144)
    W_STAT_OK     = 0x04C0   # 1 if W_STAT is valid for current file
    W_NUMBUF      = 0x0500   # 64 bytes
    W_LINEBUF     = 0x0600   # 6 KiB atomic output line buffer (0x0600..0x1DF0)
    W_INLINE_FL   = 0x1E00   # 64 inline char* slots (0x1E00..0x2000)
    W_SMALLBUF    = 0x2000   # 4 KiB inline read buffer for small files (0x2000..0x3000)
    WC_FRAME_SIZE = 0x3000

    INLINE_FL_CAP = 64
    MMAP_FL_CAP   = 262144   # 2 MiB -> 262,144 files
    MMAP_F0_CAP   = 4194304  # 4 MiB files0 buffer
    READ_BUF_SZ   = 262144   # 256 KiB

    FL_LINES = 1
    FL_WORDS = 2
    FL_CHARS = 4
    FL_BYTES = 8
    FL_MAXL  = 16

    TOT_AUTO   = 0
    TOT_ALWAYS = 1
    TOT_ONLY   = 2
    TOT_NEVER  = 3

    SKIP_SENTINEL = 1

    # ---- Read-only strings & SIMD constants ----
    s.addz("version", "wc (zerolang-coreutils) 0.1.0\n")
    s.addz(
        "help",
        "Usage: wc [OPTION]... [FILE]...\n"
        "  or:  wc [OPTION]... --files0-from=F\n"
        "Print newline, word, and byte counts for each FILE, and a total line if\n"
        "more than one FILE is specified.  A word is a non-zero-length sequence of\n"
        "characters delimited by white space.\n\n"
        "  -c, --bytes            print the byte counts\n"
        "  -m, --chars            print the character counts\n"
        "  -l, --lines            print the newline counts\n"
        "  -L, --max-line-length  print the maximum display width\n"
        "  -w, --words            print the word counts\n"
        "      --files0-from=F    read input from the files specified by\n"
        "                           NUL-terminated names in file F;\n"
        "                           If F is - then read names from standard input\n"
        "      --total=WHEN       when to print a line with total counts;\n"
        "                           WHEN can be: auto, always, only, never\n"
        "      --help        display this help and exit\n"
        "      --version     output version information and exit\n",
    )
    s.addz("s_total", "total")
    s.addz("s_colon", ": ")
    s.addz("s_col1", ":")
    s.addz("s_nl", "\n")
    s.addz("s_qnl", "'\n")
    s.addz("s_try1", "Try '")
    s.addz("s_try2", " --help' for more information.\n")
    s.addz("s_inval", ": invalid option -- '")
    s.addz("s_unrec", ": unrecognized option '")
    s.addz("s_extra", ": extra operand '")
    s.addz("s_f0_combo", "'\nfile operands cannot be combined with --files0-from\n")
    s.addz("s_cant_open", ": cannot open '")
    s.addz("s_for_read", "' for reading: ")
    s.addz("s_noent", "No such file or directory")
    s.addz("s_eperm", "Permission denied")
    s.addz("s_isdir", "Is a directory")
    s.addz("s_eio", "Input/output error")
    s.addz("s_f0_dash", ": when reading file names from stdin, no file name of '-' allowed\n")
    s.addz("s_zero_len", ": invalid zero-length file name\n")
    s.addz("s_req_f0", ": option '--files0-from' requires an argument\n")
    s.addz("s_req_tot", ": option '--total' requires an argument\n")
    s.addz("s_inv_tot1", ": invalid argument '")
    s.addz(
        "s_inv_tot2",
        "' for '--total'\nValid arguments are:\n"
        "  - 'auto'\n  - 'always'\n  - 'only'\n  - 'never'\n",
    )
    s.addz("s_ovf_l", ": total lines: Value too large for defined data type\n")
    s.addz("s_ovf_w", ": total words: Value too large for defined data type\n")
    s.addz("s_ovf_m", ": total chars: Value too large for defined data type\n")
    s.addz("s_ovf_c", ": total bytes: Value too large for defined data type\n")

    s.addz("o_bytes", "--bytes")
    s.addz("o_chars", "--chars")
    s.addz("o_lines", "--lines")
    s.addz("o_words", "--words")
    s.addz("o_maxl", "--max-line-length")
    s.addz("o_help", "--help")
    s.addz("o_version", "--version")
    s.addz("o_auto", "auto")
    s.addz("o_always", "always")
    s.addz("o_only", "only")
    s.addz("o_never", "never")

    # 16-byte SSE2 vector constants + 256-byte popcnt8 LUT
    s.add("vec_nl", bytes([0x0A] * 16))
    s.add("vec_sp", bytes([0x20] * 16))
    s.add("vec_09", bytes([0x09] * 16))
    s.add("vec_04", bytes([0x04] * 16))
    s.add("popcnt8", bytes(bin(i).count("1") for i in range(256)))

    # ---- _start ----
    a.label("_start")
    a.pop(RBX, "argc")
    a.mov_rr(R12, RSP, "argv")
    a.and_ri(RSP, -16)
    a.sub_ri(RSP, WC_FRAME_SIZE)
    a.mov_rr(R15, RSP, "frame")

    a.store64(R15, RBX, W_ARGC)
    a.store64(R15, R12, W_ARGV)
    a.load64(RAX, R12, 0)
    a.store64(R15, RAX, W_PROG)

    # envp = argv + (argc + 1) * 8
    a.mov_rr(RAX, RBX)
    a.shl_ri(RAX, 3)
    a.add_rr(RAX, R12)
    a.add_ri(RAX, 8)
    a.store64(R15, RAX, W_ENVP)

    # Zero scalars
    a.xor32(RAX)
    for off in [
        F_VSP, W_FLAGS, W_TOT_MODE, W_F0_PATH, W_F0_STDIN, W_F0_NONREG,
        W_LOCALE, W_STATUS, W_NFILES, W_IOBUF,
        W_TOT_LINES, W_TOT_WORDS, W_TOT_CHARS, W_TOT_BYTES, W_TOT_MAXL,
        W_OVF_LINES, W_OVF_WORDS, W_OVF_CHARS, W_OVF_BYTES,
        W_LC_SEEN, W_ENDOPTS, W_SINGLE_ST,
    ]:
        a.store64(R15, RAX, off)

    a.mov_ri(RAX, -1)
    a.store64(R15, RAX, W_SINGLE_FD)
    a.lea_base_disp(RAX, R15, W_INLINE_FL)
    a.store64(R15, RAX, W_FILES_PTR)
    a.mov_ri32(RAX, INLINE_FL_CAP)
    a.store64(R15, RAX, W_FILES_CAP)

    # ---- Detect locale from envp (LC_ALL > LC_CTYPE > LANG) ----
    a.load64(RSI, R15, W_ENVP)
    a.label("w_env_lp")
    a.load64(RDI, RSI, 0)
    a.test_rr(RDI, RDI)
    a.jz("w_env_done")
    # Check "LC_ALL="
    a.load32(RAX, RDI, 0)
    a.cmp32_ri(RAX, 0x415F434C)  # "LC_A"
    a.jne("w_env_ctype")
    a.load32(RAX, RDI, 3)
    a.cmp32_ri(RAX, 0x3D4C4C41)  # "ALL="
    a.jne("w_env_ctype")
    a.load8(RAX, RDI, 7)
    a.test8(RAX)
    a.jz("w_env_next")  # empty LC_ALL= ignored
    a.mov_ri32(RAX, 3)  # blocks LC_CTYPE and LANG
    a.store64(R15, RAX, W_LC_SEEN)
    a.add_ri(RDI, 7)
    lc.call("wc_parse_locale")
    a.jmp("w_env_next")

    a.label("w_env_ctype")
    a.load64(RAX, R15, W_LC_SEEN)
    a.test_ri(RAX, 1)
    a.jnz("w_env_next")
    a.load32(RAX, RDI, 0)
    a.cmp32_ri(RAX, 0x435F434C)  # "LC_C"
    a.jne("w_env_lang")
    a.load32(RAX, RDI, 4)
    a.cmp32_ri(RAX, 0x45505954)  # "TYPE"
    a.jne("w_env_lang")
    a.load8(RAX, RDI, 8)
    a.cmp8_ri(RAX, ord("="))
    a.jne("w_env_lang")
    a.load8(RAX, RDI, 9)
    a.test8(RAX)
    a.jz("w_env_next")
    a.mov_ri32(RAX, 2)  # blocks LANG
    a.store64(R15, RAX, W_LC_SEEN)
    a.add_ri(RDI, 9)
    lc.call("wc_parse_locale")
    a.jmp("w_env_next")

    a.label("w_env_lang")
    a.load64(RAX, R15, W_LC_SEEN)
    a.test_rr(RAX, RAX)
    a.jnz("w_env_next")
    a.load32(RAX, RDI, 0)
    a.cmp32_ri(RAX, 0x474E414C)  # "LANG"
    a.jne("w_env_next")
    a.load8(RAX, RDI, 4)
    a.cmp8_ri(RAX, ord("="))
    a.jne("w_env_next")
    a.load8(RAX, RDI, 5)
    a.test8(RAX)
    a.jz("w_env_next")
    a.add_ri(RDI, 5)
    lc.call("wc_parse_locale")

    a.label("w_env_next")
    a.add_ri(RSI, 8)
    a.jmp("w_env_lp")
    a.label("w_env_done")

    # ---- Parse CLI arguments ----
    a.mov_ri32(R13, 1)  # arg index
    a.label("w_arg_lp")
    a.load64(RAX, R15, W_ARGC)
    a.cmp_rr(R13, RAX)
    a.jge("w_arg_done")
    a.load64(RAX, R15, W_ARGV)
    a.load64_idx(R14, RAX, R13, 8)

    a.load64(RAX, R15, W_ENDOPTS)
    a.test_rr(RAX, RAX)
    a.jnz("w_take_op")
    a.load8(RCX, R14, 0)
    a.cmp8_ri(RCX, ord("-"))
    a.jne("w_take_op")
    a.load8(RCX, R14, 1)
    a.test8(RCX)
    a.jz("w_take_op")  # "-" operand
    a.cmp8_ri(RCX, ord("-"))
    a.je("w_long_opt")

    # Short options
    a.inc(R14)
    a.label("w_sh_lp")
    a.load8(RCX, R14, 0)
    a.test8(RCX)
    a.jz("w_arg_next")
    for ch, bit in [
        ("l", FL_LINES),
        ("w", FL_WORDS),
        ("m", FL_CHARS),
        ("c", FL_BYTES),
        ("L", FL_MAXL),
    ]:
        nxt = f"w_sh_n_{ord(ch)}"
        a.cmp8_ri(RCX, ord(ch))
        a.jne(nxt)
        a.load64(RAX, R15, W_FLAGS)
        a.or_ri(RAX, bit)
        a.store64(R15, RAX, W_FLAGS)
        a.inc(R14)
        a.jmp("w_sh_lp")
        a.label(nxt)

    # Invalid short option
    a.mov_ri32(RDI, 2)
    a.load64(RSI, R15, W_PROG)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_inval")
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.mov_rr(RSI, R14)
    a.mov_ri32(RDX, 1)
    lc.call("write_all")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_qnl")
    lc.call("write_cstr")
    a.jmp("w_try_exit1")

    # Long options
    a.label("w_long_opt")
    a.load8(RCX, R14, 2)
    a.test8(RCX)
    a.jnz("w_lg_not_dd")
    a.mov_ri32(RAX, 1)
    a.store64(R15, RAX, W_ENDOPTS)
    a.jmp("w_arg_next")

    a.label("w_lg_not_dd")
    a.mov_rr(RDI, R14)
    a.lea_rip(RSI, "o_help")
    lc.call("streq")
    a.test_rr(RAX, RAX)
    a.jnz("w_do_help")

    a.mov_rr(RDI, R14)
    a.lea_rip(RSI, "o_version")
    lc.call("streq")
    a.test_rr(RAX, RAX)
    a.jnz("w_do_ver")

    for lbl, bit in [
        ("o_lines", FL_LINES),
        ("o_words", FL_WORDS),
        ("o_chars", FL_CHARS),
        ("o_bytes", FL_BYTES),
        ("o_maxl", FL_MAXL),
    ]:
        nxt = f"w_lg_n_{lbl}"
        a.mov_rr(RDI, R14)
        a.lea_rip(RSI, lbl)
        lc.call("streq")
        a.test_rr(RAX, RAX)
        a.jz(nxt)
        a.load64(RAX, R15, W_FLAGS)
        a.or_ri(RAX, bit)
        a.store64(R15, RAX, W_FLAGS)
        a.jmp("w_arg_next")
        a.label(nxt)

    # --files0-from=F or --files0-from F
    # Compare "--files0-from" (13 bytes at R14)
    a.load32(RAX, R14, 2)
    a.cmp32_ri(RAX, 0x656C6966)  # "file"
    a.jne("w_chk_total")
    a.load32(RAX, R14, 6)
    a.cmp32_ri(RAX, 0x662D3073)  # "s0-f"
    a.jne("w_chk_total")
    a.load8(RAX, R14, 10)
    a.cmp8_ri(RAX, ord("r"))
    a.jne("w_chk_total")
    a.load8(RAX, R14, 11)
    a.cmp8_ri(RAX, ord("o"))
    a.jne("w_chk_total")
    a.load8(RAX, R14, 12)
    a.cmp8_ri(RAX, ord("m"))
    a.jne("w_chk_total")
    a.load8(RAX, R14, 13)
    a.cmp8_ri(RAX, ord("="))
    a.je("w_f0_eq")
    a.test8(RAX)
    a.jne("w_chk_total")
    # Need next argv
    a.inc(R13)
    a.load64(RAX, R15, W_ARGC)
    a.cmp_rr(R13, RAX)
    a.jge("w_err_f0_arg")
    a.load64(RAX, R15, W_ARGV)
    a.load64_idx(RAX, RAX, R13, 8)
    a.store64(R15, RAX, W_F0_PATH)
    a.jmp("w_arg_next")
    a.label("w_f0_eq")
    a.lea_base_disp(RAX, R14, 14)
    a.store64(R15, RAX, W_F0_PATH)
    a.jmp("w_arg_next")

    # --total=WHEN (note: `--total` without `=` is rejected with exit 1 per wc-total.sh!)
    a.label("w_chk_total")
    a.load32(RAX, R14, 2)
    a.cmp32_ri(RAX, 0x61746F74)  # "tota"
    a.jne("w_bad_long")
    a.load8(RAX, R14, 6)
    a.cmp8_ri(RAX, ord("l"))
    a.jne("w_bad_long")
    a.load8(RAX, R14, 7)
    a.test8(RAX)
    a.jz("w_err_tot_arg")
    a.cmp8_ri(RAX, ord("="))
    a.jne("w_bad_long")
    a.lea_base_disp(R14, R14, 8)  # R14 = WHEN value
    for lbl, val in [
        ("o_auto", TOT_AUTO),
        ("o_always", TOT_ALWAYS),
        ("o_only", TOT_ONLY),
        ("o_never", TOT_NEVER),
    ]:
        nxt = f"w_tot_n_{lbl}"
        a.mov_rr(RDI, R14)
        a.lea_rip(RSI, lbl)
        lc.call("streq")
        a.test_rr(RAX, RAX)
        a.jz(nxt)
        a.mov_ri32(RAX, val)
        a.store64(R15, RAX, W_TOT_MODE)
        a.jmp("w_arg_next")
        a.label(nxt)
    # Invalid --total value
    a.mov_ri32(RDI, 2)
    a.load64(RSI, R15, W_PROG)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_inv_tot1")
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.mov_rr(RSI, R14)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_inv_tot2")
    lc.call("write_cstr")
    a.jmp("w_try_exit1")

    a.label("w_err_f0_arg")
    a.mov_ri32(RDI, 2)
    a.load64(RSI, R15, W_PROG)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_req_f0")
    lc.call("write_cstr")
    a.jmp("w_try_exit1")

    a.label("w_err_tot_arg")
    a.mov_ri32(RDI, 2)
    a.load64(RSI, R15, W_PROG)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_req_tot")
    lc.call("write_cstr")
    a.jmp("w_try_exit1")

    a.label("w_bad_long")
    a.mov_ri32(RDI, 2)
    a.load64(RSI, R15, W_PROG)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_unrec")
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.mov_rr(RSI, R14)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_qnl")
    lc.call("write_cstr")

    a.label("w_try_exit1")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_try1")
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.load64(RSI, R15, W_PROG)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_try2")
    lc.call("write_cstr")
    a.mov_ri32(RDI, 1)
    a.mov_ri32(RAX, SYS_EXIT_GROUP)
    a.syscall("exit 1")

    a.label("w_do_help")
    a.mov_ri32(RDI, 1)
    a.lea_rip(RSI, "help")
    lc.call("write_cstr")
    a.xor32(RDI)
    a.mov_ri32(RAX, SYS_EXIT_GROUP)
    a.syscall("exit 0")

    a.label("w_do_ver")
    a.mov_ri32(RDI, 1)
    a.lea_rip(RSI, "version")
    lc.call("write_cstr")
    a.xor32(RDI)
    a.mov_ri32(RAX, SYS_EXIT_GROUP)
    a.syscall("exit 0")

    # Add file operand R14 to list
    a.label("w_take_op")
    a.mov_rr(RDI, R14)
    lc.call("wc_push_file")

    a.label("w_arg_next")
    a.inc(R13)
    a.jmp("w_arg_lp")

    # ---- Post-parse setup ----
    a.label("w_arg_done")
    # Default flags = -l -w -c (1 | 2 | 8 = 11)
    a.load64(RAX, R15, W_FLAGS)
    a.test_rr(RAX, RAX)
    a.jnz("w_flags_ok")
    a.mov_ri32(RAX, FL_LINES | FL_WORDS | FL_BYTES)
    a.store64(R15, RAX, W_FLAGS)
    a.label("w_flags_ok")

    # Check --files0-from
    a.load64(RAX, R15, W_F0_PATH)
    a.test_rr(RAX, RAX)
    a.jz("w_no_f0")
    # Cannot combine with CLI file operands
    a.load64(RCX, R15, W_NFILES)
    a.test_rr(RCX, RCX)
    a.jz("w_load_f0")
    # Error: extra operand '<first>'
    a.mov_ri32(RDI, 2)
    a.load64(RSI, R15, W_PROG)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_extra")
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.load64(RAX, R15, W_FILES_PTR)
    a.load64(RSI, RAX, 0)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_f0_combo")
    lc.call("write_cstr")
    a.jmp("w_try_exit1")

    a.label("w_no_f0")
    a.load64(RAX, R15, W_NFILES)
    a.test_rr(RAX, RAX)
    a.jnz("w_have_files")
    # No operands -> stdin (name = NULL)
    a.xor32(RDI)
    lc.call("wc_push_file")
    a.jmp("w_have_files")

    # ---- Load --files0-from=F ----
    a.label("w_load_f0")
    a.load64(RSI, R15, W_F0_PATH)
    a.load8(RAX, RSI, 0)
    a.cmp8_ri(RAX, ord("-"))
    a.jne("w_f0_open")
    a.load8(RAX, RSI, 1)
    a.test8(RAX)
    a.jnz("w_f0_open")
    a.xor32(RAX)
    a.store64(R15, RAX, W_FD)
    a.mov_ri32(RAX, 1)
    a.store64(R15, RAX, W_F0_STDIN)
    a.jmp("w_f0_fstat")

    a.label("w_f0_open")
    a.mov_ri(RDI, AT_FDCWD)
    a.xor32(RDX)
    a.xor32(R10)
    a.mov_ri32(RAX, SYS_OPENAT)
    a.syscall("openat files0")
    a.cmp_ri(RAX, 0)
    a.jl("w_f0_open_err")
    a.store64(R15, RAX, W_FD)

    a.label("w_f0_fstat")
    a.load64(RDI, R15, W_FD)
    a.lea_base_disp(RSI, R15, W_STAT)
    a.mov_ri32(RAX, SYS_FSTAT)
    a.syscall("fstat files0")
    a.cmp_ri(RAX, 0)
    a.jl("w_f0_nonreg")
    a.load32(RAX, R15, W_STAT + 24)
    a.and32_ri(RAX, 0xF000)
    a.cmp32_ri(RAX, 0x8000)
    a.je("w_f0_read_init")
    a.label("w_f0_nonreg")
    a.mov_ri32(RAX, 1)
    a.store64(R15, RAX, W_F0_NONREG)

    a.label("w_f0_read_init")
    emit_mmap_anon(a, MMAP_F0_CAP, RAX)
    a.store64(R15, RAX, W_F0_BUF)
    a.xor32(RAX)
    a.store64(R15, RAX, W_F0_LEN)

    a.label("w_f0_read_lp")
    a.load64(RCX, R15, W_F0_LEN)
    a.mov_ri32(RDX, MMAP_F0_CAP - 1)
    a.sub_rr(RDX, RCX)
    a.jbe("w_f0_read_done")
    a.load64(RDI, R15, W_FD)
    a.load64(RSI, R15, W_F0_BUF)
    a.add_rr(RSI, RCX)
    a.mov_ri32(RAX, SYS_READ)
    a.syscall("read files0")
    a.cmp_ri(RAX, -4)
    a.je("w_f0_read_lp")
    a.cmp_ri(RAX, 0)
    a.jle("w_f0_read_done")
    a.load64(RCX, R15, W_F0_LEN)
    a.add_rr(RCX, RAX)
    a.store64(R15, RCX, W_F0_LEN)
    a.jmp("w_f0_read_lp")

    a.label("w_f0_read_done")
    # NUL-terminate end of buffer
    a.load64(RAX, R15, W_F0_BUF)
    a.load64(RCX, R15, W_F0_LEN)
    a.add_rr(RAX, RCX)
    a.store8_ri(RAX, 0, 0)
    # Close files0 fd if != 0
    a.load64(RDI, R15, W_FD)
    a.test_rr(RDI, RDI)
    a.jz("w_f0_parse")
    a.mov_ri32(RAX, SYS_CLOSE)
    a.syscall("close files0")

    a.label("w_f0_parse")
    a.xor32(RAX)
    a.store64(R15, RAX, W_F0_CUR)
    a.mov_ri32(RAX, 1)
    a.store64(R15, RAX, W_F0_LINE)

    a.label("w_f0_name_lp")
    a.load64(RAX, R15, W_F0_CUR)
    a.load64(RCX, R15, W_F0_LEN)
    a.cmp_rr(RAX, RCX)
    a.jae("w_have_files")
    a.load64(R12, R15, W_F0_BUF)
    a.add_rr(R12, RAX)  # R12 = start of name
    a.mov_rr(R13, RAX)  # R13 = cursor
    a.label("w_f0_scan")
    a.cmp_rr(R13, RCX)
    a.jae("w_f0_endname")
    a.load64(RDX, R15, W_F0_BUF)
    a.load8_idx(RAX, RDX, R13)
    a.test8(RAX)
    a.jz("w_f0_endname")
    a.inc(R13)
    a.jmp("w_f0_scan")

    a.label("w_f0_endname")
    # Check zero-length name: R13 == old cursor (W_F0_CUR)
    a.load64(RAX, R15, W_F0_CUR)
    a.cmp_rr(R13, RAX)
    a.je("w_f0_zero")
    # Advance cursor past NUL if R13 < W_F0_LEN
    a.load64(RCX, R15, W_F0_LEN)
    a.cmp_rr(R13, RCX)
    a.jae("w_f0_save_cur")
    a.inc(R13)
    a.label("w_f0_save_cur")
    a.store64(R15, R13, W_F0_CUR)

    # Check if stdin files0 and name == "-"
    a.load64(RAX, R15, W_F0_STDIN)
    a.test_rr(RAX, RAX)
    a.jz("w_f0_push_ok")
    a.load8(RAX, R12, 0)
    a.cmp8_ri(RAX, ord("-"))
    a.jne("w_f0_push_ok")
    a.load8(RAX, R12, 1)
    a.test8(RAX)
    a.jnz("w_f0_push_ok")
    # Disallowed '-' in stdin files0
    a.mov_ri32(RAX, 1)
    a.store64(R15, RAX, W_STATUS)
    a.mov_ri32(RDI, 2)
    a.load64(RSI, R15, W_PROG)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_f0_dash")
    lc.call("write_cstr")
    a.mov_ri32(RDI, SKIP_SENTINEL)
    lc.call("wc_push_file")
    a.jmp("w_f0_next_ln")

    a.label("w_f0_zero")
    # Advance cursor past NUL
    a.inc(R13)
    a.store64(R15, R13, W_F0_CUR)
    a.mov_ri32(RAX, 1)
    a.store64(R15, RAX, W_STATUS)
    # "<prog>: <F>:<line>: invalid zero-length file name\n"
    a.mov_ri32(RDI, 2)
    a.load64(RSI, R15, W_PROG)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_colon")
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.load64(RSI, R15, W_F0_PATH)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_col1")
    lc.call("write_cstr")
    # Format W_F0_LINE to stderr
    a.load64(RAX, R15, W_F0_LINE)
    lc.call("wc_fmt_u64_numbuf")  # returns RSI=ptr, RDX=len
    a.mov_ri32(RDI, 2)
    lc.call("write_all")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_zero_len")
    lc.call("write_cstr")
    a.mov_ri32(RDI, SKIP_SENTINEL)
    lc.call("wc_push_file")
    a.jmp("w_f0_next_ln")

    a.label("w_f0_push_ok")
    a.mov_rr(RDI, R12)
    lc.call("wc_push_file")

    a.label("w_f0_next_ln")
    a.load64(RAX, R15, W_F0_LINE)
    a.inc(RAX)
    a.store64(R15, RAX, W_F0_LINE)
    a.jmp("w_f0_name_lp")

    a.label("w_f0_open_err")
    a.push(RAX)
    a.mov_ri32(RDI, 2)
    a.load64(RSI, R15, W_PROG)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_cant_open")
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.load64(RSI, R15, W_F0_PATH)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_for_read")
    lc.call("write_cstr")
    a.pop(RAX)
    lc.call("wc_errno_str")
    a.mov_ri32(RDI, 2)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_nl")
    lc.call("write_cstr")
    a.mov_ri32(RDI, 1)
    a.mov_ri32(RAX, SYS_EXIT_GROUP)
    a.syscall("exit 1")

    # ---- Compute column width ----
    a.label("w_have_files")
    a.mov_ri32(RAX, 1)
    a.store64(R15, RAX, W_WIDTH)

    # total=only -> width 1
    a.load64(RAX, R15, W_TOT_MODE)
    a.cmp_ri(RAX, TOT_ONLY)
    a.je("w_width_done")

    # files0 from non-regular file -> width 1
    a.load64(RAX, R15, W_F0_NONREG)
    a.test_rr(RAX, RAX)
    a.jnz("w_width_done")

    # Count number of requested fields (popcount of lower 5 bits of W_FLAGS)
    a.load64(RAX, R15, W_FLAGS)
    a.and_ri(RAX, 31)
    a.xor32(RCX)
    a.label("w_popf_lp")
    a.test_rr(RAX, RAX)
    a.jz("w_popf_dn")
    a.mov_rr(RDX, RAX)
    a.dec(RDX)
    a.and_rr(RAX, RDX)
    a.inc(RCX)
    a.jmp("w_popf_lp")
    a.label("w_popf_dn")

    # If nfiles == 0 -> width 1
    a.load64(RAX, R15, W_NFILES)
    a.test_rr(RAX, RAX)
    a.jz("w_width_done")

    # If nfiles == 1:
    a.cmp_ri(RAX, 1)
    a.jne("w_width_multi")
    # Single file! If only 1 field and total_mode != ALWAYS -> width 1 (zero extra syscalls!)
    a.cmp_ri(RCX, 1)
    a.jne("w_width_single_open")
    a.load64(RAX, R15, W_TOT_MODE)
    a.cmp_ri(RAX, TOT_ALWAYS)
    a.jne("w_width_done")

    # Single file with >1 field (or total=always): open ONCE and cache fd + fstat!
    a.label("w_width_single_open")
    a.load64(RAX, R15, W_FILES_PTR)
    a.load64(RSI, RAX, 0)
    a.cmp_ri(RSI, SKIP_SENTINEL)
    a.je("w_width_done")
    a.test_rr(RSI, RSI)
    a.jz("w_ws_stdin")
    a.load8(RAX, RSI, 0)
    a.cmp8_ri(RAX, ord("-"))
    a.jne("w_ws_open")
    a.load8(RAX, RSI, 1)
    a.test8(RAX)
    a.jz("w_ws_stdin")

    a.label("w_ws_open")
    a.mov_ri(RDI, AT_FDCWD)
    a.xor32(RDX)
    a.xor32(R10)
    a.mov_ri32(RAX, SYS_OPENAT)
    a.syscall("openat single")
    a.cmp_ri(RAX, 0)
    a.jl("w_width_done")  # error will be reported in file loop
    a.store64(R15, RAX, W_SINGLE_FD)
    a.mov_rr(RDI, RAX)
    a.jmp("w_ws_fstat")

    a.label("w_ws_stdin")
    a.xor32(RDI)
    a.store64(R15, RDI, W_SINGLE_FD)

    a.label("w_ws_fstat")
    a.lea_base_disp(RSI, R15, W_STAT)
    a.mov_ri32(RAX, SYS_FSTAT)
    a.syscall("fstat single")
    a.cmp_ri(RAX, 0)
    a.jl("w_ws_nonreg")
    a.mov_ri32(RAX, 1)
    a.store64(R15, RAX, W_SINGLE_ST)
    a.load32(RAX, R15, W_STAT + 24)
    a.and32_ri(RAX, 0xF000)
    a.cmp32_ri(RAX, 0x8000)
    a.jne("w_ws_nonreg")
    # S_ISREG: width = digits(st_size) (and if stdin, still nonreg? GNU checks S_ISREG on stdin too!)
    a.load64(RAX, R15, W_STAT + 48)
    lc.call("wc_digits_u64")
    a.store64(R15, RAX, W_WIDTH)
    a.jmp("w_width_done")

    a.label("w_ws_nonreg")
    a.mov_ri32(RAX, 7)
    a.store64(R15, RAX, W_WIDTH)
    a.jmp("w_width_done")

    # Multiple files: stat each with newfstatat (1 syscall per file!)
    a.label("w_width_multi")
    a.xor32(RAX)
    a.store64(R15, RAX, W_SIZESUM)
    a.store64(R15, RAX, W_NONREG)
    a.xor32(R13)  # index
    a.label("w_wm_lp")
    a.load64(RAX, R15, W_NFILES)
    a.cmp_rr(R13, RAX)
    a.jae("w_wm_calc")
    a.load64(RAX, R15, W_FILES_PTR)
    a.load64_idx(RSI, RAX, R13, 8)
    a.cmp_ri(RSI, SKIP_SENTINEL)
    a.je("w_wm_next")
    a.test_rr(RSI, RSI)
    a.jz("w_wm_nonreg")
    a.load8(RAX, RSI, 0)
    a.cmp8_ri(RAX, ord("-"))
    a.jne("w_wm_stat")
    a.load8(RAX, RSI, 1)
    a.test8(RAX)
    a.jz("w_wm_nonreg")
    a.label("w_wm_stat")
    a.mov_ri(RDI, AT_FDCWD)
    a.lea_base_disp(RDX, R15, W_STAT)
    a.xor32(R10)
    a.mov_ri32(RAX, SYS_NEWFSTATAT)
    a.syscall("newfstatat")
    a.cmp_ri(RAX, 0)
    a.jl("w_wm_next")
    a.load32(RAX, R15, W_STAT + 24)
    a.and32_ri(RAX, 0xF000)
    a.cmp32_ri(RAX, 0x8000)
    a.jne("w_wm_nonreg")
    # Saturating add st_size to W_SIZESUM
    a.load64(RAX, R15, W_STAT + 48)
    a.load64(RCX, R15, W_SIZESUM)
    a.add_rr(RCX, RAX)
    a.jae("w_wm_no_ovf")
    a.mov_ri(RCX, -1)
    a.label("w_wm_no_ovf")
    a.store64(R15, RCX, W_SIZESUM)
    a.jmp("w_wm_next")
    a.label("w_wm_nonreg")
    a.mov_ri32(RAX, 1)
    a.store64(R15, RAX, W_NONREG)
    a.label("w_wm_next")
    a.inc(R13)
    a.jmp("w_wm_lp")

    a.label("w_wm_calc")
    a.load64(RAX, R15, W_SIZESUM)
    lc.call("wc_digits_u64")
    a.load64(RCX, R15, W_NONREG)
    a.test_rr(RCX, RCX)
    a.jz("w_wm_store")
    a.cmp_ri(RAX, 7)
    a.jae("w_wm_store")
    a.mov_ri32(RAX, 7)
    a.label("w_wm_store")
    a.store64(R15, RAX, W_WIDTH)

    a.label("w_width_done")

    # ---- Main file counting loop ----
    a.xor32(RAX)
    a.store64(R15, RAX, W_IDX)

    a.label("w_file_lp")
    a.load64(RAX, R15, W_IDX)
    a.load64(RCX, R15, W_NFILES)
    a.cmp_rr(RAX, RCX)
    a.jae("w_maybe_total")

    # Reset per-file counters
    a.xor32(RDX)
    for off in [
        W_LINES, W_WORDS, W_CHARS, W_BYTES, W_MAXL, W_IN_WORD,
        W_COL, W_MAXCOL, W_UTF_STATE, W_MMAP_BASE, W_MMAP_LEN, W_STAT_OK,
    ]:
        a.store64(R15, RDX, off)

    a.load64(RCX, R15, W_FILES_PTR)
    a.load64_idx(RSI, RCX, RAX, 8)
    a.cmp_ri(RSI, SKIP_SENTINEL)
    a.je("w_file_next")
    a.store64(R15, RSI, W_NAME)

    # Check if we pre-opened single fd
    a.load64(RAX, R15, W_SINGLE_FD)
    a.cmp_ri(RAX, 0)
    a.jl("w_need_open")
    a.store64(R15, RAX, W_FD)
    a.mov_ri(RAX, -1)
    a.store64(R15, RAX, W_SINGLE_FD)
    a.load64(RAX, R15, W_SINGLE_ST)
    a.test_rr(RAX, RAX)
    a.jnz("w_have_stat")
    a.jmp("w_do_read")

    a.label("w_need_open")
    a.test_rr(RSI, RSI)
    a.jz("w_open_stdin")
    a.load8(RAX, RSI, 0)
    a.cmp8_ri(RAX, ord("-"))
    a.jne("w_open_path")
    a.load8(RAX, RSI, 1)
    a.test8(RAX)
    a.jz("w_open_stdin")

    a.label("w_open_path")
    a.mov_ri(RDI, AT_FDCWD)
    a.xor32(RDX)
    a.xor32(R10)
    a.mov_ri32(RAX, SYS_OPENAT)
    a.syscall("openat file")
    a.cmp_ri(RAX, 0)
    a.jl("w_open_err")
    a.store64(R15, RAX, W_FD)
    a.jmp("w_do_fstat")

    a.label("w_open_stdin")
    a.xor32(RAX)
    a.store64(R15, RAX, W_FD)

    a.label("w_do_fstat")
    a.load64(RDI, R15, W_FD)
    a.lea_base_disp(RSI, R15, W_STAT)
    a.mov_ri32(RAX, SYS_FSTAT)
    a.syscall("fstat file")
    a.cmp_ri(RAX, 0)
    a.jl("w_do_read")

    a.label("w_have_stat")
    a.mov_ri32(RAX, 1)
    a.store64(R15, RAX, W_STAT_OK)
    a.load32(RAX, R15, W_STAT + 24)
    a.and32_ri(RAX, 0xF000)
    a.cmp32_ri(RAX, 0x4000)  # S_IFDIR
    a.je("w_isdir_err")

    # ---- Fast Path 0: -c only (or -m / -c -m in non-UTF8 locale) ----
    a.cmp32_ri(RAX, 0x8000)  # S_ISREG?
    a.jne("w_do_read")
    a.load64(R14, R15, W_FLAGS)
    # Check if only FL_BYTES (or FL_CHARS when locale != 1)
    a.test_ri(R14, FL_LINES | FL_WORDS | FL_MAXL)
    a.jnz("w_do_read")
    a.test_ri(R14, FL_CHARS)
    a.jz("w_bytes_fast")
    a.load64(RAX, R15, W_LOCALE)
    a.cmp_ri(RAX, 1)  # UTF-8 needs real char count
    a.je("w_do_read")

    a.label("w_bytes_fast")
    a.load64(R12, R15, W_STAT + 48)  # st_size
    # lseek(fd, 0, SEEK_CUR)
    a.load64(RDI, R15, W_FD)
    a.xor32(RSI)
    a.mov_ri32(RDX, 1)  # SEEK_CUR
    a.mov_ri32(RAX, SYS_LSEEK)
    a.syscall("lseek cur")
    a.cmp_ri(RAX, 0)
    a.jl("w_do_read")
    a.mov_rr(R13, RAX)  # cur pos

    # If st_size is NOT a multiple of 4096 -> seek directly to end (no read!)
    a.mov_rr(RAX, R12)
    a.and_ri(RAX, 4095)
    a.jnz("w_bf_direct")

    # st_size IS multiple of 4096 (e.g., 0, 4096, 1M, 1T, 2E, /proc, /sys):
    # Seek to hi = st_size - (st_size % (blksize + 1)), then read tail!
    a.load64(RCX, R15, W_STAT + 56)  # st_blksize
    a.cmp_ri(RCX, 0)
    a.jg("w_bf_blk_ok")
    a.mov_ri32(RCX, 512)
    a.label("w_bf_blk_ok")
    a.inc(RCX)  # blksize + 1
    a.mov_rr(RAX, R12)
    a.xor32(RDX)
    a.div(RCX)  # rdx = st_size % (blksize + 1)
    a.mov_rr(RAX, R12)
    a.sub_rr(RAX, RDX)  # hi
    a.cmp_rr(RAX, R13)
    a.jbe("w_do_read")
    a.sub_rr(RAX, R13)  # delta
    a.mov_rr(R12, RAX)  # save delta
    a.load64(RDI, R15, W_FD)
    a.mov_rr(RSI, RAX)
    a.mov_ri32(RDX, 1)  # SEEK_CUR
    a.mov_ri32(RAX, SYS_LSEEK)
    a.syscall("lseek hi")
    a.cmp_ri(RAX, 0)
    a.jl("w_do_read")
    a.store64(R15, R12, W_BYTES)
    a.store64(R15, R12, W_CHARS)
    a.jmp("w_do_read")

    a.label("w_bf_direct")
    a.cmp_rr(R13, R12)
    a.jae("w_bf_zero")
    a.sub_rr(R12, R13)  # remaining = st_size - cur
    a.store64(R15, R12, W_BYTES)
    a.store64(R15, R12, W_CHARS)
    a.load64(RDI, R15, W_FD)
    a.mov_rr(RSI, R12)
    a.mov_ri32(RDX, 1)  # SEEK_CUR
    a.mov_ri32(RAX, SYS_LSEEK)
    a.syscall("lseek end")
    a.jmp("w_count_done")
    a.label("w_bf_zero")
    a.xor32(RAX)
    a.store64(R15, RAX, W_BYTES)
    a.store64(R15, RAX, W_CHARS)
    a.jmp("w_count_done")

    # ---- Dispatch read-based counting loops ----
    a.label("w_do_read")
    a.load64(R14, R15, W_FLAGS)

    # Decide if we can use the small 4 KiB stack buffer (zero mmap!) vs 256 KiB mmap buffer,
    # or try MAP_PRIVATE|MAP_POPULATE file mmap for large regular files (>= 64 KiB, <= 512 MiB).
    # First check bytes-only read loop (-c on pipe/page-tail, or -m non-UTF8)
    a.test_ri(R14, FL_LINES | FL_WORDS | FL_MAXL)
    a.jnz("w_chk_fast_lines")
    a.test_ri(R14, FL_CHARS)
    a.jz("w_prep_bytes_only")
    a.load64(RAX, R15, W_LOCALE)
    a.cmp_ri(RAX, 1)
    a.jne("w_prep_bytes_only")

    # Check Fast Path 1: lines-only (or -l -c, or -l -m non-UTF8)
    a.label("w_chk_fast_lines")
    a.test_ri(R14, FL_WORDS | FL_MAXL)
    a.jnz("w_chk_fast_words")
    a.test_ri(R14, FL_CHARS)
    a.jz("w_loop_sse_lines")
    a.load64(RAX, R15, W_LOCALE)
    a.cmp_ri(RAX, 1)
    a.jne("w_loop_sse_lines")

    # Check Fast Path 2: words + optional lines/bytes/chars (NO -L!)
    a.label("w_chk_fast_words")
    a.test_ri(R14, FL_MAXL)
    a.jz("w_loop_sse_words")
    lc.call("wc_prep_readbuf")
    a.jmp("w_loop_scalar")

    a.label("w_prep_bytes_only")
    lc.call("wc_prep_readbuf")

    # ================================================================
    # Loop 0: Bytes-only read loop (for pipes / page-multiple tails)
    # ================================================================
    a.label("w_loop_bytes_only")
    a.load64(RDI, R15, W_FD)
    a.load64(RSI, R15, W_CUR_BUF)
    a.load64(RDX, R15, W_CUR_BUFSZ)
    a.mov_ri32(RAX, SYS_READ)
    a.syscall("read bytes")
    a.cmp_ri(RAX, -4)
    a.je("w_loop_bytes_only")
    a.cmp_ri(RAX, 0)
    a.jl("w_read_err")
    a.je("w_read_eof")
    a.load64(RCX, R15, W_BYTES)
    a.add_rr(RCX, RAX)
    a.store64(R15, RCX, W_BYTES)
    a.jmp("w_loop_bytes_only")

    # ================================================================
    # Loop 1: ULTRA-FAST 64 B/iter SSE2 `psubb` + `psadbw` newline loop
    # Uses file mmap (MAP_PRIVATE|MAP_POPULATE) for regular files 64K..512M,
    # falling back to small 4K stack buf or 256K mmap read buf!
    # ================================================================
    a.label("w_loop_sse_lines")
    a.movdqu_load_rip(XMM0, "vec_nl")
    a.pxor(XMM1, XMM1)      # zero vector for psadbw
    a.load64(R12, R15, W_LINES)

    lc.call("wc_try_mmap_file")
    a.test_rr(RAX, RAX)
    a.jz("w_sl_use_read")
    # mmap fast path!
    a.load64(RSI, R15, W_MMAP_BASE)
    a.load64(RCX, R15, W_MMAP_LEN)
    a.store64(R15, RCX, W_BYTES)
    lc.call("wc_scan_lines_buf")
    lc.call("wc_finish_mmap")
    a.jmp("w_sl_eof")

    a.label("w_sl_use_read")
    lc.call("wc_prep_readbuf")
    a.label("w_sl_read")
    a.load64(RDI, R15, W_FD)
    a.load64(RSI, R15, W_CUR_BUF)
    a.load64(RDX, R15, W_CUR_BUFSZ)
    a.mov_ri32(RAX, SYS_READ)
    a.syscall("read sse_lines")
    a.cmp_ri(RAX, -4)
    a.je("w_sl_read")
    a.cmp_ri(RAX, 0)
    a.jl("w_read_err")
    a.je("w_sl_eof")

    a.load64(RCX, R15, W_BYTES)
    a.add_rr(RCX, RAX)
    a.store64(R15, RCX, W_BYTES)

    a.load64(RSI, R15, W_CUR_BUF)
    a.mov_rr(RCX, RAX)
    lc.call("wc_scan_lines_buf")
    a.jmp("w_sl_read")

    a.label("w_sl_eof")
    a.store64(R15, R12, W_LINES)
    a.jmp("w_read_eof")

    # ================================================================
    # Loop 2: ULTRA-FAST 32 B/iter SSE2 bitmask + 256 B popcnt8 LUT
    # Uses file mmap (MAP_PRIVATE|MAP_POPULATE) for regular files 64K..512M,
    # falling back to small 4K stack buf or 256K mmap read buf!
    # ================================================================
    a.label("w_loop_sse_words")
    a.movdqu_load_rip(XMM0, "vec_sp")   # 0x20
    a.movdqu_load_rip(XMM1, "vec_09")   # 0x09
    a.movdqu_load_rip(XMM2, "vec_04")   # 0x04
    a.movdqu_load_rip(XMM3, "vec_nl")   # 0x0A

    lc.call("wc_try_mmap_file")
    a.test_rr(RAX, RAX)
    a.jz("w_sw_use_read")
    # mmap fast path!
    a.load64(RSI, R15, W_MMAP_BASE)
    a.load64(R13, R15, W_MMAP_LEN)
    a.store64(R15, R13, W_BYTES)
    lc.call("wc_scan_words_buf")
    lc.call("wc_finish_mmap")
    a.jmp("w_read_eof")

    a.label("w_sw_use_read")
    lc.call("wc_prep_readbuf")
    a.label("w_sw_read")
    a.load64(RDI, R15, W_FD)
    a.load64(RSI, R15, W_CUR_BUF)
    a.load64(RDX, R15, W_CUR_BUFSZ)
    a.mov_ri32(RAX, SYS_READ)
    a.syscall("read sse_words")
    a.cmp_ri(RAX, -4)
    a.je("w_sw_read")
    a.cmp_ri(RAX, 0)
    a.jl("w_read_err")
    a.je("w_read_eof")

    a.load64(RCX, R15, W_BYTES)
    a.add_rr(RCX, RAX)
    a.store64(R15, RCX, W_BYTES)

    a.load64(RSI, R15, W_CUR_BUF)
    a.mov_rr(R13, RAX)
    lc.call("wc_scan_words_buf")
    a.jmp("w_sw_read")

    # ================================================================
    # Loop 3: Full scalar loop (when -L is requested)
    # ================================================================
    a.label("w_loop_scalar")
    a.load64(RDI, R15, W_FD)
    a.load64(RSI, R15, W_CUR_BUF)
    a.load64(RDX, R15, W_CUR_BUFSZ)
    a.mov_ri32(RAX, SYS_READ)
    a.syscall("read scalar")
    a.cmp_ri(RAX, -4)
    a.je("w_loop_scalar")
    a.cmp_ri(RAX, 0)
    a.jl("w_read_err")
    a.je("w_read_eof")
    a.load64(RCX, R15, W_BYTES)
    a.add_rr(RCX, RAX)
    a.store64(R15, RCX, W_BYTES)
    a.load64(RSI, R15, W_CUR_BUF)
    a.mov_rr(R13, RAX)
    a.mov_rr(RDX, RAX)
    lc.call("wc_scalar_span")
    a.jmp("w_loop_scalar")

    # ---- EOF finalize ----
    a.label("w_read_eof")
    # If UTF-8 state was pending at EOF, flush that pending lead byte as a word char + col++
    a.load64(RAX, R15, W_UTF_STATE)
    a.test_rr(RAX, RAX)
    a.jz("w_eof_col")
    a.xor32(RAX)
    a.store64(R15, RAX, W_UTF_STATE)
    a.load64(RAX, R15, W_COL)
    a.inc(RAX)
    a.store64(R15, RAX, W_COL)
    a.load64(RAX, R15, W_IN_WORD)
    a.test_rr(RAX, RAX)
    a.jnz("w_eof_col")
    a.mov_ri32(RAX, 1)
    a.store64(R15, RAX, W_IN_WORD)
    a.load64(RAX, R15, W_WORDS)
    a.inc(RAX)
    a.store64(R15, RAX, W_WORDS)

    a.label("w_eof_col")
    a.load64(RAX, R15, W_COL)
    a.load64(RCX, R15, W_MAXCOL)
    a.cmp_rr(RAX, RCX)
    a.jbe("w_eof_max")
    a.mov_rr(RCX, RAX)
    a.label("w_eof_max")
    a.store64(R15, RCX, W_MAXL)

    # In non-UTF8 locale, chars == bytes
    a.load64(RAX, R15, W_LOCALE)
    a.cmp_ri(RAX, 1)
    a.je("w_count_done")
    a.load64(RAX, R15, W_BYTES)
    a.store64(R15, RAX, W_CHARS)

    # ---- Close fd, accumulate totals (saturating!), print line ----
    a.label("w_count_done")
    a.load64(RDI, R15, W_FD)
    a.test_rr(RDI, RDI)
    a.jz("w_accum")
    a.mov_ri32(RAX, SYS_CLOSE)
    a.syscall("close file")

    a.label("w_accum")
    for cur_off, tot_off, ovf_off, tag in [
        (W_LINES, W_TOT_LINES, W_OVF_LINES, "l"),
        (W_WORDS, W_TOT_WORDS, W_OVF_WORDS, "w"),
        (W_CHARS, W_TOT_CHARS, W_OVF_CHARS, "m"),
        (W_BYTES, W_TOT_BYTES, W_OVF_BYTES, "c"),
    ]:
        a.load64(RAX, R15, cur_off)
        a.load64(RCX, R15, tot_off)
        a.add_rr(RCX, RAX)
        a.jae(f"w_ac_ok_{tag}")
        a.mov_ri(RCX, -1)
        a.mov_ri32(RDX, 1)
        a.store64(R15, RDX, ovf_off)
        a.label(f"w_ac_ok_{tag}")
        a.store64(R15, RCX, tot_off)

    a.load64(RAX, R15, W_MAXL)
    a.load64(RCX, R15, W_TOT_MAXL)
    a.cmp_rr(RAX, RCX)
    a.jbe("w_ac_max_ok")
    a.store64(R15, RAX, W_TOT_MAXL)
    a.label("w_ac_max_ok")

    # Print individual file line unless total_mode == ONLY
    a.load64(RAX, R15, W_TOT_MODE)
    a.cmp_ri(RAX, TOT_ONLY)
    a.je("w_file_next")
    lc.call("wc_print_line")
    a.jmp("w_file_next")

    # File open / isdir / read errors
    a.label("w_open_err")
    a.push(RAX)
    a.mov_ri32(RAX, 1)
    a.store64(R15, RAX, W_STATUS)
    a.mov_ri32(RDI, 2)
    a.load64(RSI, R15, W_PROG)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_colon")
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.load64(RSI, R15, W_NAME)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_colon")
    lc.call("write_cstr")
    a.pop(RAX)
    lc.call("wc_errno_str")
    a.mov_ri32(RDI, 2)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_nl")
    lc.call("write_cstr")
    a.jmp("w_file_next")

    a.label("w_isdir_err")
    a.mov_ri32(RAX, 1)
    a.store64(R15, RAX, W_STATUS)
    a.mov_ri32(RDI, 2)
    a.load64(RSI, R15, W_PROG)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_colon")
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.load64(RSI, R15, W_NAME)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_colon")
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_isdir")
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_nl")
    lc.call("write_cstr")
    # GNU wc closes dir and still prints zero counts for the directory!
    a.jmp("w_count_done")

    a.label("w_read_err")
    a.push(RAX)
    a.mov_ri32(RAX, 1)
    a.store64(R15, RAX, W_STATUS)
    a.load64(RDI, R15, W_FD)
    a.test_rr(RDI, RDI)
    a.jz("w_re_msg")
    a.mov_ri32(RAX, SYS_CLOSE)
    a.syscall("close err")
    a.label("w_re_msg")
    a.mov_ri32(RDI, 2)
    a.load64(RSI, R15, W_PROG)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_colon")
    lc.call("write_cstr")
    a.load64(RSI, R15, W_NAME)
    a.test_rr(RSI, RSI)
    a.jz("w_re_errtxt")
    a.mov_ri32(RDI, 2)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_colon")
    lc.call("write_cstr")
    a.label("w_re_errtxt")
    a.pop(RAX)
    lc.call("wc_errno_str")
    a.mov_ri32(RDI, 2)
    lc.call("write_cstr")
    a.mov_ri32(RDI, 2)
    a.lea_rip(RSI, "s_nl")
    lc.call("write_cstr")

    a.label("w_file_next")
    a.load64(RAX, R15, W_IDX)
    a.inc(RAX)
    a.store64(R15, RAX, W_IDX)
    a.jmp("w_file_lp")

    # ---- Print total line if required ----
    a.label("w_maybe_total")
    a.load64(RAX, R15, W_TOT_MODE)
    a.cmp_ri(RAX, TOT_NEVER)
    a.je("w_exit")
    a.cmp_ri(RAX, TOT_AUTO)
    a.jne("w_do_total")
    a.load64(RCX, R15, W_NFILES)
    a.cmp_ri(RCX, 1)
    a.jbe("w_exit")

    a.label("w_do_total")
    # Report any overflowed totals (only for requested fields!) and set status=1
    a.load64(R14, R15, W_FLAGS)
    for bit, ovf_off, msg_lbl, tag in [
        (FL_LINES, W_OVF_LINES, "s_ovf_l", "l"),
        (FL_WORDS, W_OVF_WORDS, "s_ovf_w", "w"),
        (FL_CHARS, W_OVF_CHARS, "s_ovf_m", "m"),
        (FL_BYTES, W_OVF_BYTES, "s_ovf_c", "c"),
    ]:
        a.test_ri(R14, bit)
        a.jz(f"w_ovf_sk_{tag}")
        a.load64(RAX, R15, ovf_off)
        a.test_rr(RAX, RAX)
        a.jz(f"w_ovf_sk_{tag}")
        a.mov_ri32(RAX, 1)
        a.store64(R15, RAX, W_STATUS)
        a.mov_ri32(RDI, 2)
        a.load64(RSI, R15, W_PROG)
        lc.call("write_cstr")
        a.mov_ri32(RDI, 2)
        a.lea_rip(RSI, msg_lbl)
        lc.call("write_cstr")
        a.label(f"w_ovf_sk_{tag}")

    for cur_off, tot_off in [
        (W_LINES, W_TOT_LINES),
        (W_WORDS, W_TOT_WORDS),
        (W_CHARS, W_TOT_CHARS),
        (W_BYTES, W_TOT_BYTES),
        (W_MAXL, W_TOT_MAXL),
    ]:
        a.load64(RAX, R15, tot_off)
        a.store64(R15, RAX, cur_off)

    a.load64(RAX, R15, W_TOT_MODE)
    a.cmp_ri(RAX, TOT_ONLY)
    a.je("w_tot_nolbl")
    a.lea_rip(RAX, "s_total")
    a.jmp("w_tot_setname")
    a.label("w_tot_nolbl")
    a.xor32(RAX)
    a.label("w_tot_setname")
    a.store64(R15, RAX, W_NAME)
    lc.call("wc_print_line")

    a.label("w_exit")
    a.load64(RDI, R15, W_STATUS)
    a.mov_ri32(RAX, SYS_EXIT_GROUP)
    a.syscall("exit")

    # ================================================================
    # Helper subroutines for `wc`
    # ================================================================

    # wc_prep_readbuf: choose inline 4 KiB W_SMALLBUF for small regular files
    # (st_size <= 4096) to avoid mmap overhead on startup; else lazy 256 KiB mmap.
    a.label("wc_prep_readbuf")
    a.load64(RAX, R15, W_STAT_OK)
    a.test_rr(RAX, RAX)
    a.jz("_wpr_big")
    a.load32(RAX, R15, W_STAT + 24)
    a.and32_ri(RAX, 0xF000)
    a.cmp32_ri(RAX, 0x8000)
    a.jne("_wpr_big")
    a.load64(RAX, R15, W_STAT + 48)
    a.cmp_ri(RAX, 0)
    a.jle("_wpr_big")       # st_size == 0 (e.g. /proc) -> use big buffer
    a.cmp_ri(RAX, 4096)
    a.ja("_wpr_big")
    a.lea_base_disp(RAX, R15, W_SMALLBUF)
    a.store64(R15, RAX, W_CUR_BUF)
    a.mov_ri32(RAX, 4096)
    a.store64(R15, RAX, W_CUR_BUFSZ)
    lc.ret()
    a.label("_wpr_big")
    a.load64(RAX, R15, W_IOBUF)
    a.test_rr(RAX, RAX)
    a.jnz("_wpr_have_big")
    emit_mmap_anon(a, READ_BUF_SZ, RAX)
    a.store64(R15, RAX, W_IOBUF)
    a.label("_wpr_have_big")
    a.store64(R15, RAX, W_CUR_BUF)
    a.mov_ri32(RAX, READ_BUF_SZ)
    a.store64(R15, RAX, W_CUR_BUFSZ)
    lc.ret()

    # wc_try_mmap_file: if S_ISREG and 65536 <= st_size <= 512 MiB and lseek==0,
    # mmap(NULL, st_size, PROT_READ, MAP_PRIVATE|MAP_POPULATE, fd, 0).
    # Returns RAX=1 on success (W_MMAP_BASE, W_MMAP_LEN set), else RAX=0.
    a.label("wc_try_mmap_file")
    a.load64(RAX, R15, W_STAT_OK)
    a.test_rr(RAX, RAX)
    a.jz("_wtm_no")
    a.load32(RAX, R15, W_STAT + 24)
    a.and32_ri(RAX, 0xF000)
    a.cmp32_ri(RAX, 0x8000)
    a.jne("_wtm_no")
    a.load64(RCX, R15, W_STAT + 48)
    a.cmp_ri(RCX, 65536)
    a.jl("_wtm_no")
    a.cmp_ri(RCX, 0x20000000)  # <= 512 MiB
    a.jg("_wtm_no")
    # Ensure fd is at offset 0
    a.load64(RDI, R15, W_FD)
    a.xor32(RSI)
    a.mov_ri32(RDX, 1)  # SEEK_CUR
    a.mov_ri32(RAX, SYS_LSEEK)
    a.syscall("lseek cur mmap")
    a.test_rr(RAX, RAX)
    a.jnz("_wtm_no")
    # mmap(NULL, st_size, PROT_READ=1, MAP_PRIVATE|MAP_POPULATE=0x8002, fd, 0)
    a.xor32(RDI)
    a.load64(RSI, R15, W_STAT + 48)
    a.mov_ri32(RDX, 1)       # PROT_READ
    a.mov_ri32(R10, 0x8002)  # MAP_PRIVATE | MAP_POPULATE
    a.load64(R8, R15, W_FD)
    a.xor32(R9)
    a.mov_ri32(RAX, SYS_MMAP)
    a.syscall("mmap file")
    a.cmp_ri(RAX, 0)
    a.jl("_wtm_no")
    a.store64(R15, RAX, W_MMAP_BASE)
    a.load64(RCX, R15, W_STAT + 48)
    a.store64(R15, RCX, W_MMAP_LEN)
    a.mov_ri32(RAX, 1)
    lc.ret()
    a.label("_wtm_no")
    a.xor32(RAX)
    lc.ret()

    # wc_finish_mmap: advance fd offset if stdin; munmap if nfiles > 1
    a.label("wc_finish_mmap")
    a.load64(RDI, R15, W_FD)
    a.test_rr(RDI, RDI)
    a.jnz("_wfm_chk_unmap")
    a.load64(RSI, R15, W_MMAP_LEN)
    a.mov_ri32(RDX, 1)  # SEEK_CUR
    a.mov_ri32(RAX, SYS_LSEEK)
    a.syscall("lseek stdin mmap")
    a.label("_wfm_chk_unmap")
    a.load64(RAX, R15, W_NFILES)
    a.cmp_ri(RAX, 1)
    a.jbe("_wfm_done")
    a.load64(RDI, R15, W_MMAP_BASE)
    a.load64(RSI, R15, W_MMAP_LEN)
    a.mov_ri32(RAX, SYS_MUNMAP)
    a.syscall("munmap file")
    a.label("_wfm_done")
    lc.ret()

    # wc_scan_lines_buf(rsi=ptr, rcx=len, r12=line_sum, xmm0=vec_nl, xmm1=0)
    a.label("wc_scan_lines_buf")
    a.label("_wsl_blk")
    a.cmp_ri(RCX, 64)
    a.jb("_wsl_tail")
    a.mov_rr(RDX, RCX)
    a.shr_ri(RDX, 6)
    a.cmp_ri(RDX, 255)
    a.jbe("_wsl_cnt_ok")
    a.mov_ri32(RDX, 255)
    a.label("_wsl_cnt_ok")
    a.mov_rr(R8, RDX)
    a.shl_ri(R8, 6)
    a.sub_rr(RCX, R8)
    a.pxor(XMM2, XMM2)
    a.pxor(XMM3, XMM3)
    a.pxor(XMM4, XMM4)
    a.pxor(XMM5, XMM5)
    a.label("_wsl_inner")
    a.movdqu_load(XMM6, RSI, 0)
    a.movdqu_load(XMM7, RSI, 16)
    a.pcmpeqb(XMM6, XMM0)
    a.pcmpeqb(XMM7, XMM0)
    a.psubb(XMM2, XMM6)
    a.psubb(XMM3, XMM7)
    a.movdqu_load(XMM6, RSI, 32)
    a.movdqu_load(XMM7, RSI, 48)
    a.pcmpeqb(XMM6, XMM0)
    a.pcmpeqb(XMM7, XMM0)
    a.psubb(XMM4, XMM6)
    a.psubb(XMM5, XMM7)
    a.add_ri(RSI, 64)
    a.dec(RDX)
    a.jnz("_wsl_inner")
    a.psadbw(XMM2, XMM1)
    a.psadbw(XMM3, XMM1)
    a.psadbw(XMM4, XMM1)
    a.psadbw(XMM5, XMM1)
    a.paddq(XMM2, XMM3)
    a.paddq(XMM4, XMM5)
    a.paddq(XMM2, XMM4)
    a.movdqa_rr(XMM6, XMM2)
    a.psrldq(XMM6, 8)
    a.paddq(XMM2, XMM6)
    a.movq_from_xmm(RAX, XMM2)
    a.add_rr(R12, RAX)
    a.jmp("_wsl_blk")
    a.label("_wsl_tail")
    a.test_rr(RCX, RCX)
    a.jz("_wsl_ret")
    a.load8(RAX, RSI, 0)
    a.cmp8_ri(RAX, 10)
    a.jne("_wsl_t_nx")
    a.inc(R12)
    a.label("_wsl_t_nx")
    a.inc(RSI)
    a.dec(RCX)
    a.jmp("_wsl_tail")
    a.label("_wsl_ret")
    lc.ret()

    # wc_scan_words_buf(rsi=ptr, r13=len, xmm0..xmm3=consts)
    a.label("wc_scan_words_buf")
    a.lea_rip(R11, "popcnt8")
    a.load64(R9, R15, W_WORDS)
    a.load64(R10, R15, W_IN_WORD)
    a.load64(R12, R15, W_CHARS)
    a.load64(R14, R15, W_LOCALE)

    a.label("_wsw_resume")
    a.load64(RAX, R15, W_UTF_STATE)
    a.test_rr(RAX, RAX)
    a.jz("_wsw_blk")
    a.test_rr(R13, R13)
    a.jz("_wsw_done")
    a.store64(R15, R9, W_WORDS)
    a.store64(R15, R10, W_IN_WORD)
    a.store64(R15, R12, W_CHARS)
    a.mov_ri32(RDX, 1)
    lc.call("wc_scalar_span")
    a.load64(R9, R15, W_WORDS)
    a.load64(R10, R15, W_IN_WORD)
    a.load64(R12, R15, W_CHARS)
    a.jmp("_wsw_resume")

    a.label("_wsw_blk")
    a.cmp_ri(R13, 32)
    a.jb("_wsw_tail")
    a.mov_rr(RBX, R13)
    a.shr_ri(RBX, 5)
    a.cmp_ri(RBX, 127)
    a.jbe("_wsw_cnt_ok")
    a.mov_ri32(RBX, 127)
    a.label("_wsw_cnt_ok")
    a.mov_rr(R8, RBX)
    a.pxor(XMM4, XMM4)
    a.test_rr(R14, R14)
    a.jnz("_wsw_inner_loc")

    a.label("_wsw_inner_c")
    a.movdqu_load(XMM5, RSI, 0)
    a.movdqa_rr(XMM6, XMM5)
    a.movdqa_rr(XMM7, XMM5)
    a.pcmpeqb(XMM6, XMM0)
    a.psubb(XMM7, XMM1)
    a.pcmpeqb(XMM5, XMM3)
    a.psubb(XMM4, XMM5)
    a.movdqa_rr(XMM5, XMM7)
    a.pminub(XMM5, XMM2)
    a.pcmpeqb(XMM5, XMM7)
    a.por(XMM5, XMM6)
    a.pmovmskb(RAX, XMM5)
    a.movdqu_load(XMM5, RSI, 16)
    a.movdqa_rr(XMM6, XMM5)
    a.movdqa_rr(XMM7, XMM5)
    a.pcmpeqb(XMM6, XMM0)
    a.psubb(XMM7, XMM1)
    a.pcmpeqb(XMM5, XMM3)
    a.psubb(XMM4, XMM5)
    a.movdqa_rr(XMM5, XMM7)
    a.pminub(XMM5, XMM2)
    a.pcmpeqb(XMM5, XMM7)
    a.por(XMM5, XMM6)
    a.pmovmskb(RDX, XMM5)
    a.shl32_ri(RDX, 16)
    a.or32_rr(RAX, RDX)
    a.not32(RAX)
    a.mov32_rr(RCX, RAX)
    a.shl32_ri(RCX, 1)
    a.or32_rr(RCX, R10)
    a.not32(RCX)
    a.and32_rr(RCX, RAX)
    a.shr32_ri(RAX, 31)
    a.mov32_rr(R10, RAX)
    a.mov32_rr(RAX, RCX)
    a.and32_ri(RAX, 0xFF)
    a.load8_idx(RAX, R11, RAX)
    a.add_rr(R9, RAX)
    a.shr32_ri(RCX, 8)
    a.mov32_rr(RAX, RCX)
    a.and32_ri(RAX, 0xFF)
    a.load8_idx(RAX, R11, RAX)
    a.add_rr(R9, RAX)
    a.shr32_ri(RCX, 8)
    a.mov32_rr(RAX, RCX)
    a.and32_ri(RAX, 0xFF)
    a.load8_idx(RAX, R11, RAX)
    a.add_rr(R9, RAX)
    a.shr32_ri(RCX, 8)
    a.load8_idx(RAX, R11, RCX)
    a.add_rr(R9, RAX)
    a.add_ri(RSI, 32)
    a.dec(RBX)
    a.jnz("_wsw_inner_c")
    a.jmp("_wsw_blk_flush")

    a.label("_wsw_inner_loc")
    a.movdqu_load(XMM5, RSI, 0)
    a.movdqu_load(XMM6, RSI, 16)
    a.movdqa_rr(XMM7, XMM5)
    a.por(XMM7, XMM6)
    a.pmovmskb(RDX, XMM7)
    a.test_rr(RDX, RDX)
    a.jnz("_wsw_nonascii")
    a.movdqa_rr(XMM6, XMM5)
    a.movdqa_rr(XMM7, XMM5)
    a.pcmpeqb(XMM6, XMM0)
    a.psubb(XMM7, XMM1)
    a.pcmpeqb(XMM5, XMM3)
    a.psubb(XMM4, XMM5)
    a.movdqa_rr(XMM5, XMM7)
    a.pminub(XMM5, XMM2)
    a.pcmpeqb(XMM5, XMM7)
    a.por(XMM5, XMM6)
    a.pmovmskb(RAX, XMM5)
    a.movdqu_load(XMM5, RSI, 16)
    a.movdqa_rr(XMM6, XMM5)
    a.movdqa_rr(XMM7, XMM5)
    a.pcmpeqb(XMM6, XMM0)
    a.psubb(XMM7, XMM1)
    a.pcmpeqb(XMM5, XMM3)
    a.psubb(XMM4, XMM5)
    a.movdqa_rr(XMM5, XMM7)
    a.pminub(XMM5, XMM2)
    a.pcmpeqb(XMM5, XMM7)
    a.por(XMM5, XMM6)
    a.pmovmskb(RDX, XMM5)
    a.shl32_ri(RDX, 16)
    a.or32_rr(RAX, RDX)
    a.not32(RAX)
    a.mov32_rr(RCX, RAX)
    a.shl32_ri(RCX, 1)
    a.or32_rr(RCX, R10)
    a.not32(RCX)
    a.and32_rr(RCX, RAX)
    a.shr32_ri(RAX, 31)
    a.mov32_rr(R10, RAX)
    a.mov32_rr(RAX, RCX)
    a.and32_ri(RAX, 0xFF)
    a.load8_idx(RAX, R11, RAX)
    a.add_rr(R9, RAX)
    a.shr32_ri(RCX, 8)
    a.mov32_rr(RAX, RCX)
    a.and32_ri(RAX, 0xFF)
    a.load8_idx(RAX, R11, RAX)
    a.add_rr(R9, RAX)
    a.shr32_ri(RCX, 8)
    a.mov32_rr(RAX, RCX)
    a.and32_ri(RAX, 0xFF)
    a.load8_idx(RAX, R11, RAX)
    a.add_rr(R9, RAX)
    a.shr32_ri(RCX, 8)
    a.load8_idx(RAX, R11, RCX)
    a.add_rr(R9, RAX)
    a.add_ri(RSI, 32)
    a.dec(RBX)
    a.jnz("_wsw_inner_loc")

    a.label("_wsw_blk_flush")
    a.pxor(XMM5, XMM5)
    a.psadbw(XMM4, XMM5)
    a.movdqa_rr(XMM6, XMM4)
    a.psrldq(XMM6, 8)
    a.paddq(XMM4, XMM6)
    a.movq_from_xmm(RAX, XMM4)
    a.load64(RCX, R15, W_LINES)
    a.add_rr(RCX, RAX)
    a.store64(R15, RCX, W_LINES)
    a.shl_ri(R8, 5)
    a.sub_rr(R13, R8)
    a.add_rr(R12, R8)
    a.jmp("_wsw_blk")

    a.label("_wsw_nonascii")
    a.pxor(XMM5, XMM5)
    a.psadbw(XMM4, XMM5)
    a.movdqa_rr(XMM6, XMM4)
    a.psrldq(XMM6, 8)
    a.paddq(XMM4, XMM6)
    a.movq_from_xmm(RAX, XMM4)
    a.load64(RCX, R15, W_LINES)
    a.add_rr(RCX, RAX)
    a.store64(R15, RCX, W_LINES)
    a.sub_rr(R8, RBX)
    a.shl_ri(R8, 5)
    a.sub_rr(R13, R8)
    a.add_rr(R12, R8)
    a.store64(R15, R9, W_WORDS)
    a.store64(R15, R10, W_IN_WORD)
    a.store64(R15, R12, W_CHARS)
    a.mov_ri32(RDX, 32)
    lc.call("wc_scalar_span")
    a.load64(R9, R15, W_WORDS)
    a.load64(R10, R15, W_IN_WORD)
    a.load64(R12, R15, W_CHARS)
    a.jmp("_wsw_resume")

    a.label("_wsw_tail")
    a.store64(R15, R9, W_WORDS)
    a.store64(R15, R10, W_IN_WORD)
    a.store64(R15, R12, W_CHARS)
    a.test_rr(R13, R13)
    a.jz("_wsw_done")
    a.mov_rr(RDX, R13)
    lc.call("wc_scalar_span")
    a.label("_wsw_done")
    lc.ret()

    # wc_parse_locale(rdi = value string): sets W_LOCALE (0=C, 1=UTF-8, 2=ISO-8859-1, 3=KOI8-R)
    a.label("wc_parse_locale")
    a.xor32(RAX)
    a.store64(R15, RAX, W_LOCALE)
    a.label("_wpl_lp")
    a.load8(RAX, RDI, 0)
    a.test8(RAX)
    a.jz("_wpl_ret")
    # Match UTF-8 / UTF8 / utf-8 / utf8
    a.cmp8_ri(RAX, ord("U"))
    a.je("_wpl_u")
    a.cmp8_ri(RAX, ord("u"))
    a.je("_wpl_u")
    # Match 8859-1 / 88591
    a.cmp8_ri(RAX, ord("8"))
    a.je("_wpl_iso")
    # Match KOI8 / koi8
    a.cmp8_ri(RAX, ord("K"))
    a.je("_wpl_koi")
    a.cmp8_ri(RAX, ord("k"))
    a.je("_wpl_koi")
    a.label("_wpl_adv")
    a.inc(RDI)
    a.jmp("_wpl_lp")

    a.label("_wpl_u")
    a.load8(RCX, RDI, 1)
    a.or_ri(RCX, 0x20)
    a.cmp8_ri(RCX, ord("t"))
    a.jne("_wpl_adv")
    a.load8(RCX, RDI, 2)
    a.or_ri(RCX, 0x20)
    a.cmp8_ri(RCX, ord("f"))
    a.jne("_wpl_adv")
    a.load8(RCX, RDI, 3)
    a.cmp8_ri(RCX, ord("8"))
    a.je("_wpl_set_utf8")
    a.cmp8_ri(RCX, ord("-"))
    a.jne("_wpl_adv")
    a.load8(RCX, RDI, 4)
    a.cmp8_ri(RCX, ord("8"))
    a.jne("_wpl_adv")
    a.label("_wpl_set_utf8")
    a.mov_ri32(RAX, 1)
    a.store64(R15, RAX, W_LOCALE)
    lc.ret()

    a.label("_wpl_iso")
    a.load8(RCX, RDI, 1)
    a.cmp8_ri(RCX, ord("8"))
    a.jne("_wpl_adv")
    a.load8(RCX, RDI, 2)
    a.cmp8_ri(RCX, ord("5"))
    a.jne("_wpl_adv")
    a.load8(RCX, RDI, 3)
    a.cmp8_ri(RCX, ord("9"))
    a.jne("_wpl_adv")
    a.load8(RCX, RDI, 4)
    a.cmp8_ri(RCX, ord("1"))
    a.je("_wpl_set_iso")
    a.cmp8_ri(RCX, ord("-"))
    a.jne("_wpl_adv")
    a.load8(RCX, RDI, 5)
    a.cmp8_ri(RCX, ord("1"))
    a.jne("_wpl_adv")
    a.label("_wpl_set_iso")
    a.mov_ri32(RAX, 2)
    a.store64(R15, RAX, W_LOCALE)
    lc.ret()

    a.label("_wpl_koi")
    a.load8(RCX, RDI, 1)
    a.or_ri(RCX, 0x20)
    a.cmp8_ri(RCX, ord("o"))
    a.jne("_wpl_adv")
    a.load8(RCX, RDI, 2)
    a.or_ri(RCX, 0x20)
    a.cmp8_ri(RCX, ord("i"))
    a.jne("_wpl_adv")
    a.load8(RCX, RDI, 3)
    a.cmp8_ri(RCX, ord("8"))
    a.jne("_wpl_adv")
    a.mov_ri32(RAX, 3)
    a.store64(R15, RAX, W_LOCALE)
    a.label("_wpl_ret")
    lc.ret()

    # wc_push_file(rdi = ptr): appends pointer to file list (growing to mmap if > 64)
    a.label("wc_push_file")
    a.push(RDI)
    a.load64(RAX, R15, W_NFILES)
    a.load64(RCX, R15, W_FILES_CAP)
    a.cmp_rr(RAX, RCX)
    a.jb("_wpf_store")
    # Grow from inline 64 to mmap 262,144 entries
    a.cmp_ri(RCX, MMAP_FL_CAP)
    a.jae("_wpf_drop")
    emit_mmap_anon(a, MMAP_FL_CAP * 8, RDX)
    # Copy existing inline 64 pointers
    a.load64(RSI, R15, W_FILES_PTR)
    a.xor32(R8)
    a.label("_wpf_cp")
    a.cmp_ri(R8, INLINE_FL_CAP)
    a.jae("_wpf_cp_dn")
    a.load64_idx(R9, RSI, R8, 8)
    a.store64_idx(RDX, R8, R9, 8)
    a.inc(R8)
    a.jmp("_wpf_cp")
    a.label("_wpf_cp_dn")
    a.store64(R15, RDX, W_FILES_PTR)
    a.mov_ri32(RAX, MMAP_FL_CAP)
    a.store64(R15, RAX, W_FILES_CAP)
    a.label("_wpf_store")
    a.pop(RDI)
    a.load64(RAX, R15, W_NFILES)
    a.load64(RDX, R15, W_FILES_PTR)
    a.store64_idx(RDX, RAX, RDI, 8)
    a.inc(RAX)
    a.store64(R15, RAX, W_NFILES)
    lc.ret()
    a.label("_wpf_drop")
    a.pop(RDI)
    lc.ret()

    # wc_digits_u64(rax = val) -> rax = decimal digit count (>= 1)
    a.label("wc_digits_u64")
    a.mov_ri32(RCX, 1)
    a.mov_ri32(R8, 10)
    a.label("_wdu_lp")
    a.cmp_ri(RAX, 10)
    a.jb("_wdu_dn")
    a.xor32(RDX)
    a.div(R8)
    a.inc(RCX)
    a.jmp("_wdu_lp")
    a.label("_wdu_dn")
    a.mov_rr(RAX, RCX)
    lc.ret()

    # wc_fmt_u64_numbuf(rax = val) -> rsi = start ptr, rdx = len
    a.label("wc_fmt_u64_numbuf")
    a.lea_base_disp(R8, R15, W_NUMBUF + 48)
    a.mov_rr(RSI, R8)
    a.mov_ri32(R9, 10)
    a.test_rr(RAX, RAX)
    a.jnz("_wfu_lp")
    a.dec(RSI)
    a.store8_ri(RSI, ord("0"), 0)
    a.jmp("_wfu_dn")
    a.label("_wfu_lp")
    a.xor32(RDX)
    a.div(R9)
    a.add_ri(RDX, ord("0"))
    a.dec(RSI)
    a.store8_r(RSI, RDX, 0)
    a.test_rr(RAX, RAX)
    a.jnz("_wfu_lp")
    a.label("_wfu_dn")
    a.mov_rr(RDX, R8)
    a.sub_rr(RDX, RSI)
    lc.ret()

    # wc_errno_str(rax = -errno) -> rsi = msg
    a.label("wc_errno_str")
    a.neg(RAX)
    a.cmp_ri(RAX, 2)
    a.jne("_we_13")
    a.lea_rip(RSI, "s_noent")
    lc.ret()
    a.label("_we_13")
    a.cmp_ri(RAX, 13)
    a.jne("_we_21")
    a.lea_rip(RSI, "s_eperm")
    lc.ret()
    a.label("_we_21")
    a.cmp_ri(RAX, 21)
    a.jne("_we_io")
    a.lea_rip(RSI, "s_isdir")
    lc.ret()
    a.label("_we_io")
    a.lea_rip(RSI, "s_eio")
    lc.ret()

    # ---- wc_scalar_span(rsi = ptr, rdx = count, r13 = remaining) ----
    # Advances RSI by RDX, subtracts RDX from R13.
    # Updates W_LINES, W_WORDS, W_CHARS, W_IN_WORD, W_COL, W_MAXCOL, W_UTF_STATE.
    # Preserves R11, R14, XMM0..XMM3, XMM13, XMM15!
    a.label("wc_scalar_span")
    a.push(RBX)
    a.push(R8)
    a.push(R9)
    a.push(R10)
    a.push(R12)
    a.mov_rr(RBX, RDX)       # remaining in this span
    a.sub_rr(R13, RDX)       # update caller's remaining
    a.load64(R8, R15, W_LINES)
    a.load64(R9, R15, W_WORDS)
    a.load64(R10, R15, W_IN_WORD)
    a.load64(R12, R15, W_CHARS)

    a.label("_wss_lp")
    a.test_rr(RBX, RBX)
    a.jz("_wss_done")
    a.load8(RAX, RSI, 0)
    a.inc(RSI)
    a.dec(RBX)

    # Handle pending UTF-8 state (only possible when W_LOCALE == 1)
    a.label("_wss_reproc")
    a.load64(RCX, R15, W_UTF_STATE)
    a.test_rr(RCX, RCX)
    a.jz("_wss_st0")

    # State 1: saw 0xC2
    a.cmp_ri(RCX, 1)
    a.jne("_wss_chk_st2")
    a.xor32(RDX)
    a.store64(R15, RDX, W_UTF_STATE)
    a.cmp_ri(RAX, 0xA0)
    a.je("_wss_nbsp_w1")  # U+00A0: col++, in_word=0
    # Not NBSP: flush pending 0xC2 as col++ + word char
    a.load64(RDX, R15, W_COL)
    a.inc(RDX)
    a.store64(R15, RDX, W_COL)
    a.test_rr(R10, R10)
    a.jnz("_wss_st1_cont")
    a.mov_ri32(R10, 1)
    a.inc(R9)
    a.label("_wss_st1_cont")
    a.mov_rr(RDX, RAX)
    a.and_ri(RDX, 0xC0)
    a.cmp_ri(RDX, 0x80)
    a.je("_wss_lp")       # valid continuation byte consumed
    a.jmp("_wss_st0")     # invalid -> reprocess current byte

    # State 2: saw 0xE2
    a.label("_wss_chk_st2")
    a.cmp_ri(RCX, 2)
    a.jne("_wss_chk_st3")
    a.cmp_ri(RAX, 0x80)
    a.jne("_wss_st2_81")
    a.mov_ri32(RDX, 3)
    a.store64(R15, RDX, W_UTF_STATE)
    a.jmp("_wss_lp")
    a.label("_wss_st2_81")
    a.cmp_ri(RAX, 0x81)
    a.jne("_wss_st2_flush")
    a.mov_ri32(RDX, 4)
    a.store64(R15, RDX, W_UTF_STATE)
    a.jmp("_wss_lp")
    a.label("_wss_st2_flush")
    a.xor32(RDX)
    a.store64(R15, RDX, W_UTF_STATE)
    a.load64(RDX, R15, W_COL)
    a.inc(RDX)
    a.store64(R15, RDX, W_COL)
    a.test_rr(R10, R10)
    a.jnz("_wss_st2_cont")
    a.mov_ri32(R10, 1)
    a.inc(R9)
    a.label("_wss_st2_cont")
    a.mov_rr(RDX, RAX)
    a.and_ri(RDX, 0xC0)
    a.cmp_ri(RDX, 0x80)
    a.je("_wss_lp")
    a.jmp("_wss_st0")

    # State 3: saw 0xE2 0x80
    a.label("_wss_chk_st3")
    a.cmp_ri(RCX, 3)
    a.jne("_wss_st4")
    a.xor32(RDX)
    a.store64(R15, RDX, W_UTF_STATE)
    a.cmp_ri(RAX, 0x87)   # U+2007 FIGURE SPACE
    a.je("_wss_nbsp_w1")
    a.cmp_ri(RAX, 0xAF)   # U+202F NARROW NO-BREAK SPACE
    a.je("_wss_nbsp_w1")
    a.load64(RDX, R15, W_COL)
    a.inc(RDX)
    a.store64(R15, RDX, W_COL)
    a.test_rr(R10, R10)
    a.jnz("_wss_st3_cont")
    a.mov_ri32(R10, 1)
    a.inc(R9)
    a.label("_wss_st3_cont")
    a.mov_rr(RDX, RAX)
    a.and_ri(RDX, 0xC0)
    a.cmp_ri(RDX, 0x80)
    a.je("_wss_lp")
    a.jmp("_wss_st0")

    # State 4: saw 0xE2 0x81
    a.label("_wss_st4")
    a.xor32(RDX)
    a.store64(R15, RDX, W_UTF_STATE)
    a.cmp_ri(RAX, 0xA0)   # U+2060 WORD JOINER (width 0, word sep)
    a.jne("_wss_st4_flush")
    a.xor32(R10)          # in_word = 0, col unchanged
    a.jmp("_wss_lp")
    a.label("_wss_st4_flush")
    a.load64(RDX, R15, W_COL)
    a.inc(RDX)
    a.store64(R15, RDX, W_COL)
    a.test_rr(R10, R10)
    a.jnz("_wss_st4_cont")
    a.mov_ri32(R10, 1)
    a.inc(R9)
    a.label("_wss_st4_cont")
    a.mov_rr(RDX, RAX)
    a.and_ri(RDX, 0xC0)
    a.cmp_ri(RDX, 0x80)
    a.je("_wss_lp")
    a.jmp("_wss_st0")

    # NBSP of display width 1: col++, in_word = 0
    a.label("_wss_nbsp_w1")
    a.load64(RDX, R15, W_COL)
    a.inc(RDX)
    a.store64(R15, RDX, W_COL)
    a.xor32(R10)
    a.jmp("_wss_lp")

    # ---- State 0: normal byte in RAX ----
    a.label("_wss_st0")
    a.cmp_ri(RAX, 0x80)
    a.jae("_wss_high")

    # ASCII byte (< 0x80): always 1 char
    a.inc(R12)
    a.cmp_ri(RAX, 10)     # '\n'
    a.je("_wss_nl")
    a.cmp_ri(RAX, 32)     # ' '
    a.je("_wss_sp")
    a.cmp_ri(RAX, 9)      # '\t'
    a.je("_wss_tab")
    a.cmp_ri(RAX, 13)     # '\r'
    a.je("_wss_cr")
    a.cmp_ri(RAX, 12)     # '\f'
    a.je("_wss_cr")
    a.cmp_ri(RAX, 11)     # '\v'
    a.je("_wss_vt")
    # Word character! Printable if 0x21..0x7E
    a.cmp_ri(RAX, 32)
    a.jb("_wss_word_nocol")
    a.cmp_ri(RAX, 127)
    a.je("_wss_word_nocol")
    a.load64(RDX, R15, W_COL)
    a.inc(RDX)
    a.store64(R15, RDX, W_COL)
    a.label("_wss_word_nocol")
    a.test_rr(R10, R10)
    a.jnz("_wss_lp")
    a.mov_ri32(R10, 1)
    a.inc(R9)
    a.jmp("_wss_lp")

    a.label("_wss_nl")
    a.inc(R8)
    a.load64(RDX, R15, W_COL)
    a.load64(RCX, R15, W_MAXCOL)
    a.cmp_rr(RDX, RCX)
    a.jbe("_wss_nl_ok")
    a.store64(R15, RDX, W_MAXCOL)
    a.label("_wss_nl_ok")
    a.xor32(RDX)
    a.store64(R15, RDX, W_COL)
    a.xor32(R10)
    a.jmp("_wss_lp")

    a.label("_wss_sp")
    a.load64(RDX, R15, W_COL)
    a.inc(RDX)
    a.store64(R15, RDX, W_COL)
    a.xor32(R10)
    a.jmp("_wss_lp")

    a.label("_wss_tab")
    a.load64(RDX, R15, W_COL)
    a.add_ri(RDX, 8)
    a.and_ri(RDX, -8)
    a.store64(R15, RDX, W_COL)
    a.xor32(R10)
    a.jmp("_wss_lp")

    a.label("_wss_cr")
    a.load64(RDX, R15, W_COL)
    a.load64(RCX, R15, W_MAXCOL)
    a.cmp_rr(RDX, RCX)
    a.jbe("_wss_cr_ok")
    a.store64(R15, RDX, W_MAXCOL)
    a.label("_wss_cr_ok")
    a.xor32(RDX)
    a.store64(R15, RDX, W_COL)
    a.xor32(R10)
    a.jmp("_wss_lp")

    a.label("_wss_vt")
    a.xor32(R10)
    a.jmp("_wss_lp")

    # High byte (>= 0x80)
    a.label("_wss_high")
    a.load64(RCX, R15, W_LOCALE)
    a.cmp_ri(RCX, 1)
    a.je("_wss_utf8")
    # Non-UTF8 high byte: always 1 char
    a.inc(R12)
    a.test_rr(RCX, RCX)
    a.jz("_wss_word_nocol")  # C locale: bytes >= 0x80 are non-printable (width 0), word char
    a.cmp_ri(RCX, 2)  # ISO-8859-1: 0xA0 is NBSP
    a.jne("_wss_chk_koi")
    a.cmp_ri(RAX, 0xA0)
    a.je("_wss_nbsp_w1")
    a.jmp("_wss_hi_word")
    a.label("_wss_chk_koi")
    a.cmp_ri(RCX, 3)  # KOI8-R: 0x9A is NBSP
    a.jne("_wss_hi_word")
    a.cmp_ri(RAX, 0x9A)
    a.je("_wss_nbsp_w1")
    a.label("_wss_hi_word")
    a.load64(RDX, R15, W_COL)
    a.inc(RDX)
    a.store64(R15, RDX, W_COL)
    a.test_rr(R10, R10)
    a.jnz("_wss_lp")
    a.mov_ri32(R10, 1)
    a.inc(R9)
    a.jmp("_wss_lp")

    # UTF-8 high byte
    a.label("_wss_utf8")
    a.mov_rr(RDX, RAX)
    a.and_ri(RDX, 0xC0)
    a.cmp_ri(RDX, 0x80)
    a.je("_wss_word_nocol")  # continuation byte: no chars++, no col++, word char
    a.inc(R12)               # lead byte -> chars++
    a.cmp_ri(RAX, 0xC2)
    a.jne("_wss_u_e2")
    a.mov_ri32(RDX, 1)
    a.store64(R15, RDX, W_UTF_STATE)
    a.jmp("_wss_lp")
    a.label("_wss_u_e2")
    a.cmp_ri(RAX, 0xE2)
    a.jne("_wss_hi_word")
    a.mov_ri32(RDX, 2)
    a.store64(R15, RDX, W_UTF_STATE)
    a.jmp("_wss_lp")

    a.label("_wss_done")
    a.store64(R15, R8, W_LINES)
    a.store64(R15, R9, W_WORDS)
    a.store64(R15, R10, W_IN_WORD)
    a.store64(R15, R12, W_CHARS)
    a.pop(R12)
    a.pop(R10)
    a.pop(R9)
    a.pop(R8)
    a.pop(RBX)
    lc.ret()

    # ---- wc_print_line: format entire output line into W_LINEBUF and write atomically ----
    a.label("wc_print_line")
    a.push(R12)
    a.push(R13)
    a.push(R14)
    a.lea_base_disp(R12, R15, W_LINEBUF)  # output cursor
    a.mov_ri32(RAX, 1)
    a.store64(R15, RAX, W_FIRST_COL)
    a.load64(R14, R15, W_FLAGS)

    for bit, off, tag in [
        (FL_LINES, W_LINES, "l"),
        (FL_WORDS, W_WORDS, "w"),
        (FL_CHARS, W_CHARS, "m"),
        (FL_BYTES, W_BYTES, "c"),
        (FL_MAXL,  W_MAXL,  "L"),
    ]:
        a.test_ri(R14, bit)
        a.jz(f"_wpl_sk_{tag}")
        a.load64(RAX, R15, off)
        lc.call("wc_append_col")
        a.label(f"_wpl_sk_{tag}")

    # Optional filename (with newline quoting per wc-files0.sh!)
    a.load64(R13, R15, W_NAME)
    a.test_rr(R13, R13)
    a.jz("_wpl_nl")
    a.store8_ri(R12, ord(" "), 0)
    a.inc(R12)

    # Scan filename for '\n'
    a.mov_rr(RAX, R13)
    a.xor32(RCX)  # need_quote
    a.label("_wpl_nscan")
    a.load8(RDX, RAX, 0)
    a.test8(RDX)
    a.jz("_wpl_ncopy")
    a.cmp8_ri(RDX, 10)
    a.jne("_wpl_ns_nx")
    a.mov_ri32(RCX, 1)
    a.jmp("_wpl_ncopy")
    a.label("_wpl_ns_nx")
    a.inc(RAX)
    a.jmp("_wpl_nscan")

    a.label("_wpl_ncopy")
    a.test_rr(RCX, RCX)
    a.jz("_wpl_nc_lp")
    a.store8_ri(R12, ord("'"), 0)
    a.inc(R12)
    a.label("_wpl_nc_lp")
    a.load8(RDX, R13, 0)
    a.test8(RDX)
    a.jz("_wpl_nc_dn")
    a.cmp8_ri(RDX, 10)
    a.je("_wpl_nc_nl")
    a.store8_r(R12, RDX, 0)
    a.inc(R12)
    a.inc(R13)
    a.jmp("_wpl_nc_lp")
    a.label("_wpl_nc_nl")
    # Emit '$'\n''
    for i, ch in enumerate("'$'\\n''"):
        a.store8_ri(R12, ord(ch), i)
    a.add_ri(R12, 7)
    a.inc(R13)
    a.jmp("_wpl_nc_lp")
    a.label("_wpl_nc_dn")
    a.test_rr(RCX, RCX)
    a.jz("_wpl_nl")
    a.store8_ri(R12, ord("'"), 0)
    a.inc(R12)

    a.label("_wpl_nl")
    a.store8_ri(R12, 10, 0)
    a.inc(R12)
    a.lea_base_disp(RSI, R15, W_LINEBUF)
    a.mov_rr(RDX, R12)
    a.sub_rr(RDX, RSI)
    a.mov_ri32(RDI, 1)
    lc.call("write_all")
    a.pop(R14)
    a.pop(R13)
    a.pop(R12)
    lc.ret()

    # wc_append_col(rax = value, r12 = linebuf cursor) -> advances r12
    a.label("wc_append_col")
    a.push(RAX)
    a.load64(RCX, R15, W_FIRST_COL)
    a.test_rr(RCX, RCX)
    a.jnz("_wac_nofs")
    a.store8_ri(R12, ord(" "), 0)
    a.inc(R12)
    a.label("_wac_nofs")
    a.xor32(RCX)
    a.store64(R15, RCX, W_FIRST_COL)
    a.pop(RAX)
    lc.call("wc_fmt_u64_numbuf")  # RSI = digits, RDX = len
    a.load64(RCX, R15, W_WIDTH)
    a.cmp_rr(RCX, RDX)
    a.jbe("_wac_copy")
    a.sub_rr(RCX, RDX)
    a.label("_wac_pad")
    a.store8_ri(R12, ord(" "), 0)
    a.inc(R12)
    a.dec(RCX)
    a.jnz("_wac_pad")
    a.label("_wac_copy")
    a.test_rr(RDX, RDX)
    a.jz("_wac_dn")
    a.load8(RAX, RSI, 0)
    a.store8_r(R12, RAX, 0)
    a.inc(RSI)
    a.inc(R12)
    a.dec(RDX)
    a.jmp("_wac_copy")
    a.label("_wac_dn")
    lc.ret()

    emit_common_helpers(a, lc)
    lc.emit_dispatch()

    syscalls = [
        "read", "write", "close", "fstat", "lseek",
        "mmap", "munmap", "openat", "newfstatat", "exit_group",
    ]
    intent = (
        "# Intent: wc\n\n"
        "## Purpose\n\n"
        "Standalone Linux x86-64 `wc` in ZeroLang (`zerolang-coreutils`). The program is a static PIE "
        "ELF64 image authored as one instruction-framed hex file, `src/x86_64/wc.hex`. It is packed with "
        "`zero pack` and checked with `zero catalog validate` and "
        "`zero verify-elf --layout standalone --require-guard-gaps`.\n\n"
        "## Behavior and priorities\n\n"
        "1. Count lines, words, characters, bytes, and maximum line length for file operands, `-`, and "
        "standard input. Default output is lines, words, and bytes. Supported options: `-c`, `-m`, `-l`, "
        "`-w`, `-L`, `--bytes`, `--chars`, `--lines`, `--words`, `--max-line-length`, `--files0-from`, "
        "`--total`, `--help`, `--version`.\n"
        "2. Match GNU coreutils 9.4 `wc` on all official tests under `tests/wc`: column widths, "
        "`total` lines with unsigned 64-bit saturation and overflow diagnostics, files0 lists, filename "
        "quoting, UTF-8/ISO-8859-1/KOI8-R NBSP word separators, atomic per-line output, and the `-c` "
        "fast path over regular and `/proc`/`/sys` files.\n"
        "3. Static PIE layout: read-only `PT_LOAD` for headers, strings, and SIMD lookup tables, 4 KiB "
        "guard gap, executable code at file offset 4096 / vaddr 8192, non-executable `PT_GNU_STACK`.\n"
        "4. Line counting uses a 64 B/iter SSE2 `pcmpeqb`+`psubb`+`psadbw` loop; word+line counting uses "
        "a 32 B/iter SSE2 whitespace-bitmask + `popcnt8` LUT loop (with ASCII fast-path active in UTF-8 "
        "locales) over a lazily `mmap`'d 256 KiB read buffer.\n"
    )
    return finish_image("wc", s, a, syscalls, intent, UTILS)


def main() -> None:
    targets = sys.argv[1:] or ["cat", "wc"]
    if "cat" in targets:
        n = emit_cat()
        print(f"generated cat: code={n} B")
    if "wc" in targets:
        n = emit_wc()
        print(f"generated wc:  code={n} B")


if __name__ == "__main__":
    main()
