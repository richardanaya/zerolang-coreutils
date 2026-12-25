#!/usr/bin/env python3
"""Shared runtime for the expression, math, and shell-formatting ZeroLang coreutils."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import vcall
from gen_tiny import (
    F_ARGC, F_ARGV, F_ENVP, F_PROG, F_STATUS, G, intent,
)
from vcall import install
from hexasm import (
    AT_FDCWD, O_RDONLY,
    RAX, RBX, RCX, RDI, RDX, RSI, RSP, R8, R9, R10, R11, R12, R13, R14, R15,
    SYS_CLOSE, SYS_EXIT_GROUP, SYS_MMAP, SYS_OPENAT, SYS_READ, SYS_WRITE,
)

ROOT = Path(__file__).resolve().parents[1]
UTILS = ROOT / "utils"

# Frame sits under the original tiny layout, then extra slots.
F_HEAP = 0x24000
F_HEAPN = 0x24008
F_HEAPS = 0x24010
F_IO = 0x24018          # 64 KiB read bounce, actually mmap'd separately
F_TMPA = 0x24020
F_TMPB = 0x24028
F_TMPC = 0x24030
F_TMPD = 0x24038
F_TMPE = 0x24040
F_TMPF = 0x24048
F_OUTP = 0x24050
F_OUTN = 0x24058
F_ARGI = 0x24060
F_FD = 0x24068
FRAME = 0x28000
# Software-call stack lives inside this frame. vcall.py defaults sit at
# 0x56800, which is past FRAME and would corrupt the saved argv area.
EM_VSP = 0x27000
EM_VID = 0x27020
EM_VSTACK = 0x27040

MAP_PRIVATE = 0x02
MAP_ANON = 0x20
PROT_RW = 3
HEAP_SIZE = 8 * 1024 * 1024


def help_ver(name: str, usage: str) -> tuple[bytes, bytes]:
    help_txt = (
        f"Usage: {name} {usage}\n"
        f"      --help        display this help and exit\n"
        f"      --version     output version information and exit\n"
    ).encode()
    ver = f"{name} (zerolang-coreutils) 0.1.0\n".encode()
    return help_txt, ver


class EM(G):
    def __init__(self, name: str):
        super().__init__(name)
        # verify-elf accepts a real ret only in a pure leaf. These programs
        # call helpers that themselves syscall, so calls use the software
        # return-id stack from vcall.
        vcall.F_VSP = EM_VSP
        vcall.F_VID = EM_VID
        vcall.F_VSTACK = EM_VSTACK
        self.soft = install(self.a)

    def exit_(self, status: int | None = None) -> None:
        super().exit_(status)
        hang = self.u("hang")
        self.a.label(hang)
        self.a.jmp(hang)

    def startup_heap(self) -> None:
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
        a.store64(R15, RAX, EM_VSP)
        a.load64(RDI, R12, 0)
        self.progname(RDI, RAX)
        a.store64(R15, RAX, F_PROG)
        # mmap heap
        a.mov_ri32(RAX, SYS_MMAP)
        self.sys.add("mmap")
        a.xor32(RDI)
        a.mov_ri(RSI, HEAP_SIZE)
        a.mov_ri32(RDX, PROT_RW)
        a.mov_ri32(R10, MAP_PRIVATE | MAP_ANON)
        a.mov_ri(R8, -1)
        a.xor32(R9)
        a.syscall("mmap")
        mmap_ok = self.u("heap_ok")
        a.cmp_ri(RAX, 0)
        a.jge(mmap_ok)
        self.exit_(1)
        a.label(mmap_ok)
        a.store64(R15, RAX, F_HEAP)
        a.store64(R15, RAX, F_HEAPN)
        a.mov_ri(RAX, HEAP_SIZE)
        a.store64(R15, RAX, F_HEAPS)

    def emit_runtime(self) -> None:
        """Emit shared leaf routines. Call after the main path jumps to exit."""
        a = self.a

        # strlen_rsi -> rax
        a.label("rt_strlen")
        a.mov_rr(RAX, RSI)
        a.label("rt_strlen_l")
        a.load8(RCX, RAX)
        a.test_rr(RCX, RCX)
        a.jz("rt_strlen_d")
        a.inc(RAX)
        a.jmp("rt_strlen_l")
        a.label("rt_strlen_d")
        a.sub_rr(RAX, RSI)
        a.ret()

        # streq rsi,rdi -> rax 1/0
        a.label("rt_streq")
        a.label("rt_streq_l")
        a.load8(RAX, RSI)
        a.load8(RCX, RDI)
        a.cmp_rr(RAX, RCX)
        a.jne("rt_streq_n")
        a.test_rr(RAX, RAX)
        a.jz("rt_streq_y")
        a.inc(RSI)
        a.inc(RDI)
        a.jmp("rt_streq_l")
        a.label("rt_streq_y")
        a.mov_ri(RAX, 1)
        a.ret()
        a.label("rt_streq_n")
        a.xor32(RAX)
        a.ret()

        # strcmp rsi,rdi -> rax negative/0/positive (byte compare)
        a.label("rt_strcmp")
        a.label("rt_strcmp_l")
        a.load8(RAX, RSI)
        a.load8(RCX, RDI)
        a.cmp_rr(RAX, RCX)
        a.jne("rt_strcmp_d")
        a.test_rr(RAX, RAX)
        a.jz("rt_strcmp_z")
        a.inc(RSI)
        a.inc(RDI)
        a.jmp("rt_strcmp_l")
        a.label("rt_strcmp_z")
        a.xor32(RAX)
        a.ret()
        a.label("rt_strcmp_d")
        a.sub_rr(RAX, RCX)
        a.ret()

        # memcpy rdi=dst rsi=src rcx=n
        a.label("rt_memcpy")
        a.test_rr(RCX, RCX)
        a.jz("rt_memcpy_d")
        a.label("rt_memcpy_l")
        a.load8(RAX, RSI)
        a.store8_r(RDI, RAX)
        a.inc(RSI)
        a.inc(RDI)
        a.dec(RCX)
        a.jnz("rt_memcpy_l")
        a.label("rt_memcpy_d")
        a.ret()

        # bump alloc rcx bytes -> rax (aligned 8)
        a.label("rt_alloc")
        a.add_ri(RCX, 7)
        a.and_ri(RCX, -8)
        a.load64(RAX, R15, F_HEAPN)
        a.mov_rr(RDX, RAX)
        a.add_rr(RDX, RCX)
        a.load64(RSI, R15, F_HEAP)
        a.load64(RDI, R15, F_HEAPS)
        a.add_rr(RSI, RDI)
        a.cmp_rr(RDX, RSI)
        a.ja("rt_alloc_oom")
        a.store64(R15, RDX, F_HEAPN)
        a.ret()
        a.label("rt_alloc_oom")
        a.mov_ri(RAX, 1)
        a.store64(R15, RAX, F_STATUS)
        self.exit_(1)

        # strdup rsi -> rax
        a.label("rt_strdup")
        a.push(RSI)
        a.call("rt_strlen")
        a.inc(RAX)
        a.mov_rr(RCX, RAX)
        a.push(RCX)
        a.call("rt_alloc")
        a.pop(RCX)
        a.pop(RSI)
        a.mov_rr(RDI, RAX)
        a.push(RAX)
        a.call("rt_memcpy")
        a.pop(RAX)
        a.ret()

        # write rsi/rdx to fd rdi; sets F_STATUS on failure. returns rax=0 ok
        a.label("rt_write")
        a.push(RBX)
        a.push(R13)
        a.push(R14)
        a.mov_rr(R13, RSI)
        a.mov_rr(R14, RDX)
        a.mov_rr(RBX, RDI)
        a.label("rt_write_l")
        a.test_rr(R14, R14)
        a.jz("rt_write_ok")
        a.mov_ri32(RAX, SYS_WRITE)
        self.sys.add("write")
        a.mov_rr(RDI, RBX)
        a.mov_rr(RSI, R13)
        a.mov_rr(RDX, R14)
        a.syscall("write")
        a.test_rr(RAX, RAX)
        a.jle("rt_write_fail")
        a.add_rr(R13, RAX)
        a.sub_rr(R14, RAX)
        a.jmp("rt_write_l")
        a.label("rt_write_fail")
        a.mov_ri(RAX, 1)
        a.store64(R15, RAX, F_STATUS)
        a.pop(R14)
        a.pop(R13)
        a.pop(RBX)
        a.mov_ri(RAX, 1)
        a.ret()
        a.label("rt_write_ok")
        a.pop(R14)
        a.pop(R13)
        a.pop(RBX)
        a.xor32(RAX)
        a.ret()

        # write cstr rsi to fd rdi
        a.label("rt_puts_fd")
        a.push(RDI)
        a.push(RSI)
        a.call("rt_strlen")
        a.mov_rr(RDX, RAX)
        a.pop(RSI)
        a.pop(RDI)
        a.call("rt_write")
        a.ret()

        # write label string: rsi already set by caller via lea; here rsi=cstr stdout
        a.label("rt_puts")
        a.mov_ri(RDI, 1)
        a.call("rt_puts_fd")
        a.ret()

        a.label("rt_eputs")
        a.mov_ri(RDI, 2)
        a.call("rt_puts_fd")
        a.ret()

        # write progname to stderr plus ": "
        a.label("rt_err_prog")
        a.load64(RSI, R15, F_PROG)
        a.call("rt_eputs")
        a.lea_rip(RSI, "colon_spz")
        a.call("rt_eputs")
        a.ret()

        a.label("rt_try_help")
        a.lea_rip(RSI, "try_az")
        a.call("rt_eputs")
        a.load64(RSI, R15, F_PROG)
        a.call("rt_eputs")
        a.lea_rip(RSI, "try_bz")
        a.call("rt_eputs")
        a.ret()

        # parse signed decimal at rsi -> rax, rdx=1 ok / 0 fail. rsi advanced? not required
        a.label("rt_parse_i64")
        a.xor32(R8)  # sign 0 pos
        a.load8(RCX, RSI)
        a.cmp_ri(RCX, 0x2B)  # +
        a.jne("rt_pi_m")
        a.inc(RSI)
        a.jmp("rt_pi_d")
        a.label("rt_pi_m")
        a.cmp_ri(RCX, 0x2D)
        a.jne("rt_pi_d")
        a.mov_ri(R8, 1)
        a.inc(RSI)
        a.label("rt_pi_d")
        a.load8(RCX, RSI)
        a.cmp_ri(RCX, 0x30)
        a.jb("rt_pi_bad")
        a.cmp_ri(RCX, 0x39)
        a.ja("rt_pi_bad")
        a.xor32(RAX)
        a.label("rt_pi_l")
        a.load8(RCX, RSI)
        a.cmp_ri(RCX, 0x30)
        a.jb("rt_pi_end")
        a.cmp_ri(RCX, 0x39)
        a.ja("rt_pi_end")
        a.imul_ri(RAX, 10)
        a.sub_ri(RCX, 0x30)
        a.add_rr(RAX, RCX)
        a.inc(RSI)
        a.jmp("rt_pi_l")
        a.label("rt_pi_end")
        a.load8(RCX, RSI)
        a.test_rr(RCX, RCX)
        a.jnz("rt_pi_bad")
        a.test_rr(R8, R8)
        a.jz("rt_pi_ok")
        a.neg(RAX)
        a.label("rt_pi_ok")
        a.mov_ri(RDX, 1)
        a.ret()
        a.label("rt_pi_bad")
        a.xor32(RAX)
        a.xor32(RDX)
        a.ret()

        # print signed rax to stdout
        a.label("rt_print_i64")
        a.lea_base_disp(RDI, R15, 0x100)  # small scratch in unused frame low
        a.add_ri(RDI, 64)
        a.mov_rr(R8, RDI)
        a.xor32(R9)  # neg flag
        a.test_rr(RAX, RAX)
        a.jns("rt_p64_pos")
        a.mov_ri(R9, 1)
        a.neg(RAX)
        a.label("rt_p64_pos")
        a.mov_ri(RCX, 10)
        a.label("rt_p64_l")
        a.xor32(RDX)
        a.div(RCX)
        a.add_ri(RDX, 0x30)
        a.dec(RDI)
        a.store8_r(RDI, RDX)
        a.test_rr(RAX, RAX)
        a.jnz("rt_p64_l")
        a.test_rr(R9, R9)
        a.jz("rt_p64_w")
        a.dec(RDI)
        a.store8_ri(RDI, 0x2D)
        a.label("rt_p64_w")
        a.mov_rr(RSI, RDI)
        a.mov_rr(RDX, R8)
        a.sub_rr(RDX, RDI)
        a.mov_ri(RDI, 1)
        a.call("rt_write")
        a.ret()

        # print unsigned rax
        a.label("rt_print_u64")
        a.lea_base_disp(RDI, R15, 0x100)
        a.add_ri(RDI, 64)
        a.mov_rr(R8, RDI)
        a.mov_ri(RCX, 10)
        a.label("rt_pu_l")
        a.xor32(RDX)
        a.div(RCX)
        a.add_ri(RDX, 0x30)
        a.dec(RDI)
        a.store8_r(RDI, RDX)
        a.test_rr(RAX, RAX)
        a.jnz("rt_pu_l")
        a.mov_rr(RSI, RDI)
        a.mov_rr(RDX, R8)
        a.sub_rr(RDX, RDI)
        a.mov_ri(RDI, 1)
        a.call("rt_write")
        a.ret()

        # open path rsi -> rax fd
        a.label("rt_open")
        a.mov_ri32(RAX, SYS_OPENAT)
        self.sys.add("openat")
        a.mov_ri(RDI, AT_FDCWD)
        a.mov_ri32(RDX, O_RDONLY)
        a.xor32(R10)
        a.syscall("openat")
        a.ret()

        a.label("rt_close")
        a.mov_ri32(RAX, SYS_CLOSE)
        self.sys.add("close")
        a.syscall("close")
        a.ret()

        # read fd rdi buf rsi len rdx -> rax
        a.label("rt_read")
        a.mov_ri32(RAX, SYS_READ)
        self.sys.add("read")
        a.syscall("read")
        a.ret()

        # getenv: rsi = name cstr -> rax = value or 0
        a.label("rt_getenv")
        a.load64(R8, R15, F_ENVP)
        a.label("rt_ge_e")
        a.load64(R9, R8)
        a.test_rr(R9, R9)
        a.jz("rt_ge_no")
        a.mov_rr(R10, RSI)
        a.mov_rr(R11, R9)
        a.label("rt_ge_c")
        a.load8(RAX, R10)
        a.load8(RCX, R11)
        a.test_rr(RAX, RAX)
        a.jz("rt_ge_end")
        a.cmp_rr(RAX, RCX)
        a.jne("rt_ge_next")
        a.inc(R10)
        a.inc(R11)
        a.jmp("rt_ge_c")
        a.label("rt_ge_end")
        a.cmp_ri(RCX, 0x3D)
        a.jne("rt_ge_next")
        a.lea_base_disp(RAX, R11, 1)
        a.ret()
        a.label("rt_ge_next")
        a.add_ri(R8, 8)
        a.jmp("rt_ge_e")
        a.label("rt_ge_no")
        a.xor32(RAX)
        a.ret()

        # argv[rcx] -> rax. Preserves rcx, r11, and r12.
        a.label("rt_argv")
        a.mov_rr(RAX, RCX)
        a.shl_ri(RAX, 3)
        a.push(RCX)
        a.load64(RCX, R15, F_ARGV)
        a.add_rr(RAX, RCX)
        a.pop(RCX)
        a.load64(RAX, RAX)
        a.ret()

        # is_help_or_version: if argc==2 and sole --help/--version, handle and exit
        # For utilities other than test. rsi unused.
        a.label("rt_help_version_sole")
        a.load64(RAX, R15, F_ARGC)
        a.cmp_ri(RAX, 2)
        a.jne("rt_hv_done")
        a.mov_ri(RCX, 1)
        a.call("rt_argv")
        a.mov_rr(RDI, RAX)
        a.lea_rip(RSI, "opt_help")
        a.push(RDI)
        a.call("rt_streq")
        a.pop(RDI)
        a.test_rr(RAX, RAX)
        a.jnz("rt_do_help")
        a.lea_rip(RSI, "opt_ver")
        a.call("rt_streq")
        a.test_rr(RAX, RAX)
        a.jnz("rt_do_ver")
        a.jmp("rt_hv_done")
        a.label("rt_do_help")
        a.lea_rip(RSI, "help")
        a.mov_ri(RDX, self.help_len)
        a.mov_ri(RDI, 1)
        a.call("rt_write")
        a.load64(RAX, R15, F_STATUS)
        a.test_rr(RAX, RAX)
        a.jnz("rt_hv_fail")
        self.exit_(0)
        a.label("rt_do_ver")
        a.lea_rip(RSI, "ver")
        a.mov_ri(RDX, self.ver_len)
        a.mov_ri(RDI, 1)
        a.call("rt_write")
        a.load64(RAX, R15, F_STATUS)
        a.test_rr(RAX, RAX)
        a.jnz("rt_hv_fail")
        self.exit_(0)
        a.label("rt_hv_fail")
        self.exit_(1)
        a.label("rt_hv_done")
        a.ret()

    def add_common_strings(self, help_txt: bytes, ver_txt: bytes) -> None:
        self.common(help_txt, ver_txt)
        self.addz("colon_spz", ": ")
        self.addz("try_az", "Try '")
        self.addz("try_bz", " --help' for more information.\n")
        self.addz("nlz", "\n")

    def finish_em(self, summary: str, display_name: str | None = None) -> None:
        self.soft.emit_dispatch()
        name = display_name or self.name
        self.finish(intent(name, summary, sorted(self.sys)))
