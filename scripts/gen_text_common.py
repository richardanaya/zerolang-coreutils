#!/usr/bin/env python3
"""Shared helpers for the text-formatting ZeroLang coreutils generators."""
from __future__ import annotations

from gen_tiny import F_STATUS, G
from hexasm import (
    AT_FDCWD, O_RDONLY,
    RAX, RCX, RDI, RDX, RSI, R8, R9, R10, R13, R14, R15,
    SYS_CLOSE, SYS_FSTAT, SYS_GETRANDOM, SYS_LSEEK, SYS_MMAP, SYS_MUNMAP,
    SYS_NANOSLEEP, SYS_OPENAT, SYS_READ, SYS_RT_SIGACTION, SYS_WRITE,
)

# Larger frame than the tiny batch. r15 points at the base.
F_IO = 0x1000          # 64 KiB read buffer
F_LINE = 0x11000       # 64 KiB line / work
F_LINE2 = 0x21000      # 64 KiB second line
F_WORK = 0x31000       # 192 KiB work area
F_STATB = 0x61000
F_FD = 0x61090
F_FD2 = 0x61098
F_N = 0x610A0
F_COL = 0x610A8
F_IDX = 0x610B0
F_LEN = 0x610B8
F_LEN2 = 0x610C0
F_PTR = 0x610C8
F_PTR2 = 0x610D0
F_COUNT = 0x610D8
F_OPT = 0x610E0
F_OPT2 = 0x610E8
F_OPT3 = 0x610F0
F_OPT4 = 0x610F8
F_RET = 0x61100
F_TABN = 0x61108
F_TABS = 0x61110       # up to 64 tab stops
F_DELIM = 0x61308      # paste delimiters
F_DELIMN = 0x61408
F_SAVE = 0x61410
F_RPOS = 0x61418
F_RLEN = 0x61420
F_RCHAR = 0x61428
F_ARGI = 0x61430
F_OUTBUF = 0x62000     # dedicated 64 KiB buffered stdout buffer
OUTBUF_CAP = 65536
F_OUTLEN = 0x72000
FRAME = 0x73000

MAP_PRIVATE = 0x02
MAP_ANON = 0x20
PROT_RW = 3


def help_ver(name: str, usage: str) -> tuple[bytes, bytes]:
    help_txt = (
        f"Usage: {name} {usage}\n"
        f"      --help        display this help and exit\n"
        f"      --version     output version information and exit\n"
    ).encode()
    ver = f"{name} (zerolang-coreutils) 0.1.0\n".encode()
    return help_txt, ver


def write_all_fd(g: G, fd_reg) -> None:
    """Write rdx bytes from rsi to fd in fd_reg. Sets F_STATUS=1 on failure."""
    a = g.a
    loop, done, fail = g.u("wf"), g.u("wfd"), g.u("wff")
    a.mov_rr(R13, RSI)
    a.mov_rr(R14, RDX)
    a.label(loop)
    a.test_rr(R14, R14)
    a.jz(done)
    a.mov_ri32(RAX, SYS_WRITE)
    g.sys.add("write")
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


def write_byte_imm(g: G, imm: int, fd: int = 1) -> None:
    a = g.a
    a.lea_base_disp(RSI, R15, 0)
    a.store8_ri(RSI, imm)
    a.mov_ri(RDX, 1)
    g.write_all_rsi_rdx(fd)


def write_spaces(g: G, count_reg) -> None:
    """Write count_reg spaces to stdout. Clobbers rax,rsi,rdx,r13,r14."""
    a = g.a
    loop, done = g.u("sp"), g.u("spd")
    a.mov_rr(R13, count_reg)
    a.label(loop)
    a.test_rr(R13, R13)
    a.jz(done)
    write_byte_imm(g, 0x20, 1)
    a.dec(R13)
    a.jmp(loop)
    a.label(done)


def open_path(g: G, path_reg, flags: int, mode: int = 0) -> None:
    """openat path_reg with flags. Result in rax."""
    a = g.a
    # Copy the path before RDI is replaced with AT_FDCWD.
    if path_reg != RSI:
        a.mov_rr(RSI, path_reg)
    a.mov_ri32(RAX, SYS_OPENAT)
    g.sys.add("openat")
    a.mov_ri(RDI, AT_FDCWD)
    a.mov_ri32(RDX, flags)
    a.mov_ri32(R10, mode)
    a.syscall("openat")


def close_fd(g: G, fd_reg) -> None:
    a = g.a
    a.mov_ri32(RAX, SYS_CLOSE)
    g.sys.add("close")
    a.mov_rr(RDI, fd_reg)
    a.syscall("close")


def read_fd(g: G, fd_reg, buf_reg, size_reg) -> None:
    a = g.a
    a.mov_ri32(RAX, SYS_READ)
    g.sys.add("read")
    a.mov_rr(RDI, fd_reg)
    a.mov_rr(RSI, buf_reg)
    a.mov_rr(RDX, size_reg)
    a.syscall("read")


def fstat_fd(g: G, fd_reg, buf_off: int = F_STATB) -> None:
    a = g.a
    a.mov_ri32(RAX, SYS_FSTAT)
    g.sys.add("fstat")
    a.mov_rr(RDI, fd_reg)
    a.lea_base_disp(RSI, R15, buf_off)
    a.syscall("fstat")


def lseek_fd(g: G, fd_reg, off_reg, whence: int) -> None:
    a = g.a
    a.mov_ri32(RAX, SYS_LSEEK)
    g.sys.add("lseek")
    a.mov_rr(RDI, fd_reg)
    a.mov_rr(RSI, off_reg)
    a.mov_ri32(RDX, whence)
    a.syscall("lseek")


def mmap_anon(g: G, size_reg) -> None:
    """mmap anonymous RW. Result in rax."""
    a = g.a
    a.mov_rr(RSI, size_reg)
    a.mov_ri32(RAX, SYS_MMAP)
    g.sys.add("mmap")
    a.xor32(RDI)
    a.mov_ri32(RDX, PROT_RW)
    a.mov_ri32(R10, MAP_PRIVATE | MAP_ANON)
    a.mov_ri(R8, -1)
    a.xor32(R9)
    a.syscall("mmap")


def mmap_ensure(g: G, ptr_slot: int, cap_slot: int, need_reg) -> None:
    """Grow the anonymous mapping at ptr_slot until cap_slot is at least need_reg."""
    a = g.a
    done, grow = g.u("me"), g.u("meg")
    a.load64(RCX, R15, cap_slot)
    a.cmp_rr(need_reg, RCX)
    a.jbe(done)
    a.mov_rr(R8, RCX)  # old capacity
    a.label(grow)
    a.add_rr(RCX, RCX)
    a.cmp_rr(need_reg, RCX)
    a.ja(grow)
    a.store64(R15, RCX, cap_slot)
    a.push(R8)
    a.mov_rr(RAX, RCX)
    mmap_anon(g, RAX)
    a.pop(RCX)  # old capacity in RCX
    a.store64(R15, RAX, F_SAVE)
    a.load64(RSI, R15, ptr_slot)
    a.mov_rr(RDI, RAX)
    a.push(RSI)
    a.push(RCX)
    a.emit_memcpy_sse2(RDI, RSI, RCX, tmp_gpr=RAX, tag=g.u("mec"))
    a.pop(RSI)  # old size
    a.pop(RDI)  # old ptr
    munmap_mem(g, RDI, RSI)
    a.load64(RAX, R15, F_SAVE)
    a.store64(R15, RAX, ptr_slot)
    a.label(done)


def outbuf_reset(g: G) -> None:
    a = g.a
    a.xor32(RAX)
    a.store64(R15, RAX, F_OUTLEN)


def outbuf_flush(g: G, fd: int = 1, epipe_exit: bool = False) -> None:
    """Flush F_OUTBUF[0..F_OUTLEN] to `fd`, resetting F_OUTLEN=0.
    Preserves RBX, R12, R13, R14, R15."""
    a = g.a
    done, loop, fail = g.u("obf_d"), g.u("obf_l"), g.u("obf_e")
    a.load64(R9, R15, F_OUTLEN)
    a.test_rr(R9, R9)
    a.jz(done)
    a.lea_base_disp(R8, R15, F_OUTBUF)
    a.label(loop)
    a.mov_ri32(RAX, SYS_WRITE)
    g.sys.add("write")
    a.mov_ri32(RDI, fd)
    a.mov_rr(RSI, R8)
    a.mov_rr(RDX, R9)
    a.syscall("write")
    a.test_rr(RAX, RAX)
    a.jle(fail)
    a.add_rr(R8, RAX)
    a.sub_rr(R9, RAX)
    a.jnz(loop)
    a.xor32(RAX)
    a.store64(R15, RAX, F_OUTLEN)
    a.jmp(done)
    a.label(fail)
    a.xor32(RAX)
    a.store64(R15, RAX, F_OUTLEN)
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_STATUS)
    if epipe_exit:
        g.exit_(1)
    a.label(done)


def outbuf_putc_reg(g: G, byte_reg, fd: int = 1) -> None:
    """Append low byte of `byte_reg` to F_OUTBUF, flushing if full."""
    a = g.a
    no_flush = g.u("obp_nf")
    if byte_reg != RAX:
        a.mov_rr(RAX, byte_reg)
    a.load64(RCX, R15, F_OUTLEN)
    a.cmp_ri(RCX, OUTBUF_CAP)
    a.jb(no_flush)
    a.push(RAX)
    outbuf_flush(g, fd=fd)
    a.pop(RAX)
    a.xor32(RCX)
    a.label(no_flush)
    a.lea_base_disp(RDX, R15, F_OUTBUF)
    a.store8_idx(RDX, RCX, RAX, 1)
    a.inc(RCX)
    a.store64(R15, RCX, F_OUTLEN)


def outbuf_putc_imm(g: G, imm: int, fd: int = 1) -> None:
    a = g.a
    no_flush = g.u("obi_nf")
    a.load64(RCX, R15, F_OUTLEN)
    a.cmp_ri(RCX, OUTBUF_CAP)
    a.jb(no_flush)
    outbuf_flush(g, fd=fd)
    a.xor32(RCX)
    a.label(no_flush)
    a.lea_base_disp(RDX, R15, F_OUTBUF)
    a.add_rr(RDX, RCX)
    a.store8_ri(RDX, imm)
    a.inc(RCX)
    a.store64(R15, RCX, F_OUTLEN)


def outbuf_write(g: G, src_reg, len_reg, fd: int = 1, epipe_exit: bool = False) -> None:
    """Buffered write of `len_reg` bytes at `src_reg` into F_OUTBUF (or direct if >= 32 KiB).
    Preserves RBX, R12, R13, R14, R15."""
    a = g.a
    done, direct, fits, dloop, dfail = (
        g.u("obw_d"), g.u("obw_dir"), g.u("obw_f"), g.u("obw_dl"), g.u("obw_df")
    )
    if src_reg != RSI:
        a.mov_rr(RSI, src_reg)
    if len_reg != RDX and len_reg != RSI:
        a.mov_rr(RDX, len_reg)
    elif len_reg == RSI:
        # handled if caller never passes same reg for src and len
        pass
    a.test_rr(RDX, RDX)
    a.jz(done)
    a.cmp_ri(RDX, 32768)
    a.jae(direct)
    a.load64(RCX, R15, F_OUTLEN)
    a.lea_idx(RAX, RCX, RDX, 1)
    a.cmp_ri(RAX, OUTBUF_CAP)
    a.jbe(fits)
    a.push(RSI)
    a.push(RDX)
    outbuf_flush(g, fd=fd, epipe_exit=epipe_exit)
    a.pop(RDX)
    a.pop(RSI)
    a.xor32(RCX)
    a.label(fits)
    a.lea_base_disp(RDI, R15, F_OUTBUF)
    a.add_rr(RDI, RCX)
    a.add_rr(RCX, RDX)
    a.store64(R15, RCX, F_OUTLEN)
    a.emit_memcpy_sse2(RDI, RSI, RDX, tmp_gpr=RAX, tag=g.u("obwc"))
    a.jmp(done)
    a.label(direct)
    a.push(RSI)
    a.push(RDX)
    outbuf_flush(g, fd=fd, epipe_exit=epipe_exit)
    a.pop(R9)
    a.pop(R8)
    a.label(dloop)
    a.mov_ri32(RAX, SYS_WRITE)
    g.sys.add("write")
    a.mov_ri32(RDI, fd)
    a.mov_rr(RSI, R8)
    a.mov_rr(RDX, R9)
    a.syscall("write")
    a.test_rr(RAX, RAX)
    a.jle(dfail)
    a.add_rr(R8, RAX)
    a.sub_rr(R9, RAX)
    a.jnz(dloop)
    a.jmp(done)
    a.label(dfail)
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_STATUS)
    if epipe_exit:
        g.exit_(1)
    a.label(done)


def outbuf_spaces(g: G, count_reg, fd: int = 1) -> None:
    """Emit `count_reg` ASCII spaces (0x20) into F_OUTBUF using 16-byte SSE2 stores."""
    if "sp16_const" not in g.s.labels:
        g.add("sp16_const", b" " * 16)
    a = g.a
    done, chunk, fits, l16, l1 = (
        g.u("obs_d"), g.u("obs_c"), g.u("obs_f"), g.u("obs_16"), g.u("obs_1")
    )
    if count_reg != R10:
        a.mov_rr(R10, count_reg)
    a.test_rr(R10, R10)
    a.jz(done)
    a.movdqu_load_rip(0, "sp16_const")
    a.label(chunk)
    a.load64(RCX, R15, F_OUTLEN)
    a.mov_ri(RDX, OUTBUF_CAP)
    a.sub_rr(RDX, RCX)  # free space
    a.ja(fits)
    a.push(R10)
    outbuf_flush(g, fd=fd)
    a.pop(R10)
    a.movdqu_load_rip(0, "sp16_const")
    a.xor32(RCX)
    a.mov_ri(RDX, OUTBUF_CAP)
    a.label(fits)
    # n = min(R10, RDX)
    a.mov_rr(RAX, R10)
    a.cmp_rr(RAX, RDX)
    a.cmova(RAX, RDX)
    a.sub_rr(R10, RAX)
    a.lea_base_disp(RDI, R15, F_OUTBUF)
    a.add_rr(RDI, RCX)
    a.add_rr(RCX, RAX)
    a.store64(R15, RCX, F_OUTLEN)
    a.label(l16)
    a.cmp_ri(RAX, 16)
    a.jb(l1)
    a.movdqu_store(RDI, 0, 0)
    a.add_ri(RDI, 16)
    a.sub_ri(RAX, 16)
    a.jmp(l16)
    a.label(l1)
    a.test_rr(RAX, RAX)
    a.jz(chunk_chk := g.u("obs_cc"))
    a.store8_ri(RDI, 0x20)
    a.inc(RDI)
    a.dec(RAX)
    a.jmp(l1)
    a.label(chunk_chk)
    a.test_rr(R10, R10)
    a.jnz(chunk)
    a.label(done)


def munmap_mem(g: G, ptr_reg, size_reg) -> None:
    a = g.a
    a.mov_ri32(RAX, SYS_MUNMAP)
    g.sys.add("munmap")
    a.mov_rr(RDI, ptr_reg)
    a.mov_rr(RSI, size_reg)
    a.syscall("munmap")


def getrandom_buf(g: G, buf_reg, len_reg) -> None:
    a = g.a
    a.mov_ri32(RAX, SYS_GETRANDOM)
    g.sys.add("getrandom")
    a.mov_rr(RDI, buf_reg)
    a.mov_rr(RSI, len_reg)
    a.xor32(RDX)
    a.syscall("getrandom")


def nanosleep_ms_imm(g: G, ms: int) -> None:
    a = g.a
    a.lea_base_disp(RDI, R15, 0)
    a.mov_ri(RAX, ms // 1000)
    a.store64(RDI, RAX, 0)
    a.mov_ri(RAX, (ms % 1000) * 1000000)
    a.store64(RDI, RAX, 8)
    a.mov_ri32(RAX, SYS_NANOSLEEP)
    g.sys.add("nanosleep")
    a.lea_base_disp(RDI, R15, 0)
    a.xor32(RSI)
    a.syscall("nanosleep")


def block_sigpipe(g: G) -> None:
    """Block SIGPIPE so a closed pipe returns EPIPE instead of killing the process."""
    a = g.a
    a.lea_base_disp(RDI, R15, 64)
    a.mov_ri(RAX, 1 << 12)  # sigmask bit for signal 13
    a.store64(RDI, RAX, 0)
    a.mov_ri32(RAX, 14)
    g.sys.add("rt_sigprocmask")
    a.xor32(RDI)  # SIG_BLOCK
    a.lea_base_disp(RSI, R15, 64)
    a.xor32(RDX)
    a.mov_ri32(R10, 8)
    a.syscall("rt_sigprocmask")


def ignore_sigpipe(g: G) -> None:
    """rt_sigaction(SIGPIPE, {SIG_IGN}, NULL, 8)."""
    a = g.a
    a.lea_base_disp(RDI, R15, 64)
    a.mov_ri(RAX, 1)  # SIG_IGN
    a.store64(RDI, RAX, 0)
    a.xor32(RAX)
    a.store64(RDI, RAX, 8)
    a.store64(RDI, RAX, 16)
    a.store64(RDI, RAX, 24)
    a.mov_ri32(RAX, SYS_RT_SIGACTION)
    g.sys.add("rt_sigaction")
    a.mov_ri32(RDI, 13)  # SIGPIPE
    a.lea_base_disp(RSI, R15, 64)
    a.xor32(RDX)
    a.mov_ri32(R10, 8)
    a.syscall("rt_sigaction")


def is_dash(g: G, ptr, yes: str, no: str) -> None:
    a = g.a
    a.load8(RAX, ptr)
    a.cmp_ri(RAX, ord("-"))
    a.jne(no)
    a.load8(RAX, ptr, 1)
    a.test_rr(RAX, RAX)
    a.jz(yes)
    a.jmp(no)


def cstr_len_to(g: G, ptr, dst) -> None:
    a = g.a
    loop, done = g.u("cl"), g.u("cld")
    a.mov_rr(dst, ptr)
    a.label(loop)
    a.load8(RAX, dst)
    a.test_rr(RAX, RAX)
    a.jz(done)
    a.inc(dst)
    a.jmp(loop)
    a.label(done)
    a.sub_rr(dst, ptr)


def reader_reset(g: G) -> None:
    a = g.a
    a.xor32(RAX)
    a.store64(R15, RAX, F_RPOS)
    a.store64(R15, RAX, F_RLEN)


def reader_getc(g: G, eof_label: str) -> None:
    """Read one byte from F_FD into rax. Jump eof_label on EOF. Negative read sets status."""
    a = g.a
    have, take, refill, fail, done = g.u("rg"), g.u("rgt"), g.u("rr"), g.u("rf"), g.u("rgd")
    a.label(have)
    a.load64(RAX, R15, F_RPOS)
    a.load64(RCX, R15, F_RLEN)
    a.cmp_rr(RAX, RCX)
    a.jb(take)
    a.label(refill)
    a.load64(RDI, R15, F_FD)
    a.lea_base_disp(RSI, R15, F_IO)
    a.mov_ri(RDX, 65536)
    a.mov_ri32(RAX, 0)  # SYS_READ
    g.sys.add("read")
    a.syscall("read")
    a.test_rr(RAX, RAX)
    a.jz(eof_label)
    a.js(fail)
    a.store64(R15, RAX, F_RLEN)
    a.xor32(RAX)
    a.store64(R15, RAX, F_RPOS)
    a.jmp(have)
    a.label(take)
    a.load64(RSI, R15, F_RPOS)
    a.lea_base_disp(R8, R15, F_IO)
    a.add_rr(RSI, R8)
    a.load8(RAX, RSI)
    a.load64(RCX, R15, F_RPOS)
    a.inc(RCX)
    a.store64(R15, RCX, F_RPOS)
    a.jmp(done)
    a.label(fail)
    a.mov_ri(RCX, 1)
    a.store64(R15, RCX, 0x23140)  # F_STATUS
    a.jmp(eof_label)
    a.label(done)


def err_open(g: G, path_reg) -> None:
    """Print prog: cannot open 'PATH' for reading and set status 1."""
    if "cant_open" not in g.s.labels:
        g.add("cant_open", b"cannot open '")
        g.add("for_read", b"' for reading\n")
    g.write_prog_err()
    g.write_label("cant_open", 13, 2)
    g.write_cstr(path_reg, 2)
    g.write_label("for_read", 15, 2)
    a = g.a
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_STATUS)


# silence unused import warnings for re-export convenience
_ = (O_RDONLY, RCX)
