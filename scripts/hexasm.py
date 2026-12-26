#!/usr/bin/env python3
"""Assemble ZeroLang standalone static PIE images from labeled instruction helpers.

The committed utility sources remain the generated .hex files. This module is the
encoder used to produce those files for the tiny coreutils batch.
"""
from __future__ import annotations

import struct
from pathlib import Path

# Register numbers
RAX, RCX, RDX, RBX, RSP, RBP, RSI, RDI = range(8)
R8, R9, R10, R11, R12, R13, R14, R15 = range(8, 16)
XMM0, XMM1, XMM2, XMM3, XMM4, XMM5, XMM6, XMM7 = range(8)
XMM8, XMM9, XMM10, XMM11, XMM12, XMM13, XMM14, XMM15 = range(8, 16)

# Syscall numbers (x86-64 Linux)
SYS_READ = 0
SYS_WRITE = 1
SYS_OPEN = 2
SYS_CLOSE = 3
SYS_STAT = 4
SYS_FSTAT = 5
SYS_LSTAT = 6
SYS_POLL = 7
SYS_LSEEK = 8
SYS_MMAP = 9
SYS_MUNMAP = 11
SYS_RT_SIGACTION = 13
SYS_RT_SIGPROCMASK = 14
SYS_IOCTL = 16
SYS_PREAD64 = 17
SYS_READV = 19
SYS_WRITEV = 20
SYS_MADVISE = 28
SYS_NANOSLEEP = 35
SYS_GETPID = 39
SYS_SENDFILE = 40
SYS_EXIT = 60
SYS_KILL = 62
SYS_UNAME = 63
SYS_FCNTL = 72
SYS_FSYNC = 74
SYS_FDATASYNC = 75
SYS_FTRUNCATE = 77
SYS_GETCWD = 79
SYS_CHDIR = 80
SYS_GETUID = 102
SYS_GETGID = 104
SYS_GETEUID = 107
SYS_GETEGID = 108
SYS_SYNC = 162
SYS_FACCESSAT = 269
SYS_SCHED_GETAFFINITY = 204
SYS_GETDENTS64 = 217
SYS_EXIT_GROUP = 231
SYS_OPENAT = 257
SYS_NEWFSTATAT = 262
SYS_UNLINKAT = 263
SYS_LINKAT = 265
SYS_SYNCFS = 306
SYS_GETRANDOM = 318
SYS_COPY_FILE_RANGE = 326

AT_FDCWD = -100
O_RDONLY = 0
O_WRONLY = 1
O_RDWR = 2
O_CREAT = 0x40
O_TRUNC = 0x200
O_APPEND = 0x400
O_NONBLOCK = 0x800
O_DIRECTORY = 0x10000
F_GETFL = 3
F_SETFL = 4

CODE_FILE = 0x1000
CODE_VA = 0x2000
STRINGS_VA = 0xE8


def _rex(w, r, x, b):
    v = 0x40 | (w << 3) | (r << 2) | (x << 1) | b
    return bytes([v]) if v != 0x40 or w else b""


def _modrm(mod, reg, rm):
    return bytes([((mod & 3) << 6) | ((reg & 7) << 3) | (rm & 7)])


class Asm:
    def __init__(self):
        self.code = bytearray()
        self.labels: dict[str, int] = {}
        self.fixups: list[tuple] = []
        self.chunks: list[tuple[int, int, str]] = []  # off, length, comment
        self.str_labels: dict[str, int] = {}
        self.syscall_at: set[int] = set()

    def label(self, name: str) -> None:
        if name in self.labels:
            raise ValueError(f"duplicate label {name}")
        self.labels[name] = len(self.code)

    def _emit(self, b: bytes, comment: str = "") -> None:
        off = len(self.code)
        self.code.extend(b)
        self.chunks.append((off, len(b), comment))

    def raw(self, hexstr: str, comment: str = "") -> None:
        self._emit(bytes.fromhex(hexstr.replace(" ", "")), comment)

    # --- data movement ---
    def mov_rr(self, dst, src, comment=""):
        # MOV r64, r/m64 (8B): reg=dst, rm=src
        rex = 0x48 | ((dst >> 3) << 2) | (src >> 3)
        self._emit(bytes([rex, 0x8B]) + _modrm(3, dst, src), comment or f"mov r{dst}, r{src}")

    def mov_ri(self, dst, imm, comment=""):
        if -0x80000000 <= imm <= 0x7FFFFFFF:
            rex = 0x48 | (dst >> 3)
            self._emit(bytes([rex, 0xC7]) + _modrm(3, 0, dst) + struct.pack("<i", imm),
                       comment or f"mov r{dst}, {imm}")
        else:
            rex = 0x48 | (dst >> 3)
            self._emit(bytes([rex, 0xB8 + (dst & 7)]) + struct.pack("<Q", imm & 0xFFFFFFFFFFFFFFFF),
                       comment or f"mov r{dst}, {imm}")

    def mov_ri32(self, dst, imm, comment=""):
        # 32-bit mov zero-extends
        prefix = b"\x41" if dst >= 8 else b""
        self._emit(prefix + bytes([0xB8 + (dst & 7)]) + struct.pack("<I", imm & 0xFFFFFFFF),
                   comment or f"mov e{dst}, {imm}")

    def xor_rr(self, dst, src, comment=""):
        # XOR r/m64, r64 (31): rm=dst, reg=src
        rex = 0x48 | ((src >> 3) << 2) | (dst >> 3)
        self._emit(bytes([rex, 0x31]) + _modrm(3, src, dst), comment or f"xor r{dst}, r{src}")

    def xor32(self, dst, comment=""):
        prefix = b"\x45" if dst >= 8 else b""
        self._emit(prefix + bytes([0x31, 0xC0 | ((dst & 7) << 3) | (dst & 7)]),
                   comment or f"xor e{dst}, e{dst}")

    def lea_rip(self, dst, str_name, comment=""):
        rex = 0x48 | ((dst >> 3) << 2)
        off = len(self.code)
        self._emit(bytes([rex, 0x8D]) + _modrm(0, dst, 5) + b"\x00\x00\x00\x00",
                   comment or f"lea r{dst}, [rip+{str_name}]")
        self.fixups.append(("rip", off + 3, off + 7, str_name))

    def lea_base_disp(self, dst, base, disp, comment=""):
        rex = 0x48 | ((dst >> 3) << 2) | (base >> 3)
        # rsp and r12 need a SIB byte; without it the displacement is decoded as SIB.
        sib = b"\x24" if (base & 7) == 4 else b""
        rm = base & 7
        if disp == 0 and rm != 5:
            self._emit(bytes([rex, 0x8D]) + _modrm(0, dst, base) + sib,
                       comment or f"lea r{dst}, [r{base}]")
        elif -128 <= disp <= 127:
            self._emit(bytes([rex, 0x8D]) + _modrm(1, dst, base) + sib + struct.pack("<b", disp),
                       comment or f"lea r{dst}, [r{base}+{disp}]")
        else:
            self._emit(bytes([rex, 0x8D]) + _modrm(2, dst, base) + sib + struct.pack("<i", disp),
                       comment or f"lea r{dst}, [r{base}+{disp}]")

    def load64(self, dst, base, disp=0, comment=""):
        rex = 0x48 | ((dst >> 3) << 2) | (base >> 3)
        sib = b""
        rm = base & 7
        if rm == 4:
            sib = b"\x24"
        if disp == 0 and rm != 5:
            mod = 0
            extra = sib
        elif -128 <= disp <= 127:
            mod = 1
            extra = sib + struct.pack("<b", disp)
        else:
            mod = 2
            extra = sib + struct.pack("<i", disp)
        self._emit(bytes([rex, 0x8B]) + _modrm(mod, dst, base) + extra,
                   comment or f"mov r{dst}, [r{base}+{disp}]")

    def load32(self, dst, base, disp=0, comment=""):
        # mov dst32, [base+disp] zero-extends
        rex_r = 1 if dst >= 8 else 0
        rex_b = 1 if base >= 8 else 0
        prefix = bytes([0x40 | (rex_r << 2) | rex_b]) if (rex_r or rex_b) else b""
        sib = b"\x24" if (base & 7) == 4 else b""
        rm = base & 7
        if disp == 0 and rm != 5:
            extra = sib
            mod = 0
        elif -128 <= disp <= 127:
            extra = sib + struct.pack("<b", disp)
            mod = 1
        else:
            extra = sib + struct.pack("<i", disp)
            mod = 2
        self._emit(prefix + bytes([0x8B]) + _modrm(mod, dst, base) + extra,
                   comment or f"mov e{dst}, [r{base}+{disp}]")

    def store32(self, base, src, disp=0, comment=""):
        rex_r = 1 if src >= 8 else 0
        rex_b = 1 if base >= 8 else 0
        prefix = bytes([0x40 | (rex_r << 2) | rex_b]) if (rex_r or rex_b) else b""
        sib = b"\x24" if (base & 7) == 4 else b""
        rm = base & 7
        if disp == 0 and rm != 5:
            extra = sib
            mod = 0
        elif -128 <= disp <= 127:
            extra = sib + struct.pack("<b", disp)
            mod = 1
        else:
            extra = sib + struct.pack("<i", disp)
            mod = 2
        self._emit(prefix + bytes([0x89]) + _modrm(mod, src, base) + extra,
                   comment or f"mov [r{base}+{disp}], e{src}")

    def store64(self, base, src, disp=0, comment=""):
        rex = 0x48 | ((src >> 3) << 2) | (base >> 3)
        sib = b""
        rm = base & 7
        if rm == 4:
            sib = b"\x24"
        if disp == 0 and rm != 5:
            mod = 0
            extra = sib
        elif -128 <= disp <= 127:
            mod = 1
            extra = sib + struct.pack("<b", disp)
        else:
            mod = 2
            extra = sib + struct.pack("<i", disp)
        self._emit(bytes([rex, 0x89]) + _modrm(mod, src, base) + extra,
                   comment or f"mov [r{base}+{disp}], r{src}")

    def load8(self, dst, base, disp=0, comment=""):
        # movzx dst, byte [base+disp]
        rex = 0x48 | ((dst >> 3) << 2) | (base >> 3)
        sib = b"\x24" if (base & 7) == 4 else b""
        rm = base & 7
        if disp == 0 and rm != 5:
            extra = sib
            mod = 0
        elif -128 <= disp <= 127:
            extra = sib + struct.pack("<b", disp)
            mod = 1
        else:
            extra = sib + struct.pack("<i", disp)
            mod = 2
        self._emit(bytes([rex, 0x0F, 0xB6]) + _modrm(mod, dst, base) + extra,
                   comment or f"movzx r{dst}, byte [r{base}+{disp}]")

    def store8_ri(self, base, imm, disp=0, comment=""):
        rex = 0x40 | (base >> 3)
        prefix = bytes([rex]) if rex != 0x40 else b""
        sib = b"\x24" if (base & 7) == 4 else b""
        rm = base & 7
        if disp == 0 and rm != 5:
            extra = sib
            mod = 0
        elif -128 <= disp <= 127:
            extra = sib + struct.pack("<b", disp)
            mod = 1
        else:
            extra = sib + struct.pack("<i", disp)
            mod = 2
        self._emit(prefix + bytes([0xC6]) + _modrm(mod, 0, base) + extra + bytes([imm & 0xFF]),
                   comment or f"mov byte [r{base}+{disp}], {imm}")

    def store8_r(self, base, src, disp=0, comment=""):
        # mov [base+disp], src8  — src must be al/cl/dl/bl or r8b+
        rex_r = 1 if src >= 8 else 0
        rex_b = 1 if base >= 8 else 0
        need_rex = rex_r or rex_b or src >= 4
        prefix = bytes([0x40 | (rex_r << 2) | rex_b]) if need_rex else b""
        sib = b"\x24" if (base & 7) == 4 else b""
        rm = base & 7
        if disp == 0 and rm != 5:
            extra = sib
            mod = 0
        elif -128 <= disp <= 127:
            extra = sib + struct.pack("<b", disp)
            mod = 1
        else:
            extra = sib + struct.pack("<i", disp)
            mod = 2
        self._emit(prefix + bytes([0x88]) + _modrm(mod, src, base) + extra,
                   comment or f"mov [r{base}+{disp}], r{src}b")

    def cmp_ri(self, reg, imm, comment=""):
        rex = 0x48 | (reg >> 3)
        if -128 <= imm <= 127:
            self._emit(bytes([rex, 0x83]) + _modrm(3, 7, reg) + struct.pack("<b", imm),
                       comment or f"cmp r{reg}, {imm}")
        else:
            self._emit(bytes([rex, 0x81]) + _modrm(3, 7, reg) + struct.pack("<i", imm),
                       comment or f"cmp r{reg}, {imm}")

    def cmp_rr(self, a, b, comment=""):
        # CMP r/m64, r64 (39): rm=a, reg=b  => cmp a, b
        rex = 0x48 | ((b >> 3) << 2) | (a >> 3)
        self._emit(bytes([rex, 0x39]) + _modrm(3, b, a), comment or f"cmp r{a}, r{b}")

    def cmp8_ri(self, reg, imm, comment=""):
        # cmp reg8, imm8. For al use 3c; otherwise rex if needed
        if reg == RAX:
            self._emit(bytes([0x3C, imm & 0xFF]), comment or f"cmp al, {imm}")
            return
        rex_b = 1 if reg >= 8 else 0
        need = rex_b or reg >= 4
        prefix = bytes([0x40 | rex_b]) if need else b""
        self._emit(prefix + bytes([0x80]) + _modrm(3, 7, reg) + bytes([imm & 0xFF]),
                   comment or f"cmp r{reg}b, {imm}")

    def test_rr(self, a, b, comment=""):
        # TEST r/m64, r64 (85): rm=a, reg=b
        rex = 0x48 | ((b >> 3) << 2) | (a >> 3)
        self._emit(bytes([rex, 0x85]) + _modrm(3, b, a), comment or f"test r{a}, r{b}")

    def test_ri(self, reg, imm, comment=""):
        rex = 0x48 | (reg >> 3)
        self._emit(bytes([rex, 0xF7]) + _modrm(3, 0, reg) + struct.pack("<i", imm),
                   comment or f"test r{reg}, {imm}")

    def sar_ri(self, dst, imm, comment=""):
        rex = 0x48 | (dst >> 3)
        if imm == 1:
            self._emit(bytes([rex, 0xD1]) + _modrm(3, 7, dst), comment or f"sar r{dst}, 1")
        else:
            self._emit(bytes([rex, 0xC1]) + _modrm(3, 7, dst) + bytes([imm]),
                       comment or f"sar r{dst}, {imm}")

    def test8(self, reg, comment=""):
        if reg == RAX:
            self._emit(bytes([0x84, 0xC0]), comment or "test al, al")
            return
        rex_b = 1 if reg >= 8 else 0
        need = rex_b or reg >= 4
        prefix = bytes([0x40 | rex_b]) if need else b""
        self._emit(prefix + bytes([0x84]) + _modrm(3, reg, reg), comment or f"test r{reg}b, r{reg}b")

    def add_ri(self, dst, imm, comment=""):
        rex = 0x48 | (dst >> 3)
        if -128 <= imm <= 127:
            self._emit(bytes([rex, 0x83]) + _modrm(3, 0, dst) + struct.pack("<b", imm),
                       comment or f"add r{dst}, {imm}")
        else:
            self._emit(bytes([rex, 0x81]) + _modrm(3, 0, dst) + struct.pack("<i", imm),
                       comment or f"add r{dst}, {imm}")

    def sub_ri(self, dst, imm, comment=""):
        rex = 0x48 | (dst >> 3)
        if -128 <= imm <= 127:
            self._emit(bytes([rex, 0x83]) + _modrm(3, 5, dst) + struct.pack("<b", imm),
                       comment or f"sub r{dst}, {imm}")
        else:
            self._emit(bytes([rex, 0x81]) + _modrm(3, 5, dst) + struct.pack("<i", imm),
                       comment or f"sub r{dst}, {imm}")

    def add_rr(self, dst, src, comment=""):
        # ADD r/m64, r64 (01): rm=dst, reg=src
        rex = 0x48 | ((src >> 3) << 2) | (dst >> 3)
        self._emit(bytes([rex, 0x01]) + _modrm(3, src, dst), comment or f"add r{dst}, r{src}")

    def sub_rr(self, dst, src, comment=""):
        # SUB r/m64, r64 (29): rm=dst, reg=src
        rex = 0x48 | ((src >> 3) << 2) | (dst >> 3)
        self._emit(bytes([rex, 0x29]) + _modrm(3, src, dst), comment or f"sub r{dst}, r{src}")

    def and_rr(self, dst, src, comment=""):
        # AND r/m64, r64 (21): rm=dst, reg=src
        rex = 0x48 | ((src >> 3) << 2) | (dst >> 3)
        self._emit(bytes([rex, 0x21]) + _modrm(3, src, dst), comment or f"and r{dst}, r{src}")

    def and_ri(self, dst, imm, comment=""):
        rex = 0x48 | (dst >> 3)
        if -128 <= imm <= 127:
            self._emit(bytes([rex, 0x83]) + _modrm(3, 4, dst) + struct.pack("<b", imm),
                       comment or f"and r{dst}, {imm}")
        else:
            self._emit(bytes([rex, 0x81]) + _modrm(3, 4, dst) + struct.pack("<i", imm),
                       comment or f"and r{dst}, {imm}")

    def or_ri(self, dst, imm, comment=""):
        rex = 0x48 | (dst >> 3)
        if -128 <= imm <= 127:
            self._emit(bytes([rex, 0x83]) + _modrm(3, 1, dst) + struct.pack("<b", imm),
                       comment or f"or r{dst}, {imm}")
        else:
            self._emit(bytes([rex, 0x81]) + _modrm(3, 1, dst) + struct.pack("<i", imm),
                       comment or f"or r{dst}, {imm}")

    def or_rr(self, dst, src, comment=""):
        # OR r/m64, r64 (09): rm=dst, reg=src
        rex = 0x48 | ((src >> 3) << 2) | (dst >> 3)
        self._emit(bytes([rex, 0x09]) + _modrm(3, src, dst), comment or f"or r{dst}, r{src}")

    def shl_ri(self, dst, imm, comment=""):
        rex = 0x48 | (dst >> 3)
        if imm == 1:
            self._emit(bytes([rex, 0xD1]) + _modrm(3, 4, dst), comment or f"shl r{dst}, 1")
        else:
            self._emit(bytes([rex, 0xC1]) + _modrm(3, 4, dst) + bytes([imm]),
                       comment or f"shl r{dst}, {imm}")

    def shr_ri(self, dst, imm, comment=""):
        rex = 0x48 | (dst >> 3)
        if imm == 1:
            self._emit(bytes([rex, 0xD1]) + _modrm(3, 5, dst), comment or f"shr r{dst}, 1")
        else:
            self._emit(bytes([rex, 0xC1]) + _modrm(3, 5, dst) + bytes([imm]),
                       comment or f"shr r{dst}, {imm}")

    def shl_cl(self, dst, comment=""):
        rex = 0x48 | (dst >> 3)
        self._emit(bytes([rex, 0xD3]) + _modrm(3, 4, dst), comment or f"shl r{dst}, cl")

    def shr_cl(self, dst, comment=""):
        rex = 0x48 | (dst >> 3)
        self._emit(bytes([rex, 0xD3]) + _modrm(3, 5, dst), comment or f"shr r{dst}, cl")

    def inc(self, dst, comment=""):
        rex = 0x48 | (dst >> 3)
        self._emit(bytes([rex, 0xFF]) + _modrm(3, 0, dst), comment or f"inc r{dst}")

    def dec(self, dst, comment=""):
        rex = 0x48 | (dst >> 3)
        self._emit(bytes([rex, 0xFF]) + _modrm(3, 1, dst), comment or f"dec r{dst}")

    def neg(self, dst, comment=""):
        rex = 0x48 | (dst >> 3)
        self._emit(bytes([rex, 0xF7]) + _modrm(3, 3, dst), comment or f"neg r{dst}")

    def imul_ri(self, dst, imm, comment=""):
        rex = 0x48 | ((dst >> 3) << 2) | (dst >> 3)
        if -128 <= imm <= 127:
            self._emit(bytes([rex, 0x6B]) + _modrm(3, dst, dst) + struct.pack("<b", imm),
                       comment or f"imul r{dst}, {imm}")
        else:
            self._emit(bytes([rex, 0x69]) + _modrm(3, dst, dst) + struct.pack("<i", imm),
                       comment or f"imul r{dst}, {imm}")

    def pushfq(self, comment="pushfq"):
        self._emit(b"\x9c", comment)

    def popfq(self, comment="popfq"):
        self._emit(b"\x9d", comment)

    def push(self, reg, comment=""):
        prefix = b"\x41" if reg >= 8 else b""
        self._emit(prefix + bytes([0x50 + (reg & 7)]), comment or f"push r{reg}")

    def pop(self, reg, comment=""):
        prefix = b"\x41" if reg >= 8 else b""
        self._emit(prefix + bytes([0x58 + (reg & 7)]), comment or f"pop r{reg}")

    def syscall(self, comment="syscall"):
        self.syscall_at.add(len(self.code))
        self._emit(b"\x0f\x05", comment)

    def lea_rip_label(self, dst, label, comment=""):
        rex = 0x48 | ((dst >> 3) << 2)
        off = len(self.code)
        self._emit(bytes([rex, 0x8D]) + _modrm(0, dst, 5) + b"\x00\x00\x00\x00",
                   comment or f"lea r{dst}, [rip+{label}]")
        self.fixups.append(("rip_code", off + 3, off + 7, label))

    def movsxd(self, dst, src, comment=""):
        rex = 0x48 | ((dst >> 3) << 2) | (src >> 3)
        self._emit(bytes([rex, 0x63]) + _modrm(3, dst, src), comment or f"movsxd r{dst}, e{src}")

    def jmp_r(self, reg, comment=""):
        rex = 0x48 | (reg >> 3)
        self._emit(bytes([rex, 0xFF]) + _modrm(3, 4, reg), comment or f"jmp r{reg}")

    def jmp(self, label, comment=""):
        off = len(self.code)
        self._emit(b"\xe9\x00\x00\x00\x00", comment or f"jmp {label}")
        self.fixups.append(("rel32", off + 1, off + 5, label))

    def jcc(self, cc, label, comment=""):
        # cc is second opcode byte of 0F 8x
        off = len(self.code)
        self._emit(bytes([0x0F, cc, 0, 0, 0, 0]), comment or f"jcc {label}")
        self.fixups.append(("rel32", off + 2, off + 6, label))

    def je(self, label, comment=""):
        self.jcc(0x84, label, comment or f"je {label}")

    def jne(self, label, comment=""):
        self.jcc(0x85, label, comment or f"jne {label}")

    def jz(self, label, comment=""):
        self.je(label, comment or f"jz {label}")

    def jnz(self, label, comment=""):
        self.jne(label, comment or f"jnz {label}")

    def jb(self, label, comment=""):
        self.jcc(0x82, label, comment or f"jb {label}")

    def jae(self, label, comment=""):
        self.jcc(0x83, label, comment or f"jae {label}")

    def jbe(self, label, comment=""):
        self.jcc(0x86, label, comment or f"jbe {label}")

    def ja(self, label, comment=""):
        self.jcc(0x87, label, comment or f"ja {label}")

    def jl(self, label, comment=""):
        self.jcc(0x8C, label, comment or f"jl {label}")

    def jge(self, label, comment=""):
        self.jcc(0x8D, label, comment or f"jge {label}")

    def jle(self, label, comment=""):
        self.jcc(0x8E, label, comment or f"jle {label}")

    def jg(self, label, comment=""):
        self.jcc(0x8F, label, comment or f"jg {label}")

    def js(self, label, comment=""):
        self.jcc(0x88, label, comment or f"js {label}")

    def jns(self, label, comment=""):
        self.jcc(0x89, label, comment or f"jns {label}")

    def call(self, label, comment=""):
        off = len(self.code)
        self._emit(b"\xe8\x00\x00\x00\x00", comment or f"call {label}")
        self.fixups.append(("rel32", off + 1, off + 5, label))

    def ret(self, comment="ret"):
        self._emit(b"\xc3", comment)

    def cqo(self, comment="cqo"):
        self._emit(b"\x48\x99", comment)

    def div(self, reg, comment=""):
        rex = 0x48 | (reg >> 3)
        self._emit(bytes([rex, 0xF7]) + _modrm(3, 6, reg), comment or f"div r{reg}")

    def mul64(self, reg, comment=""):
        rex = 0x48 | (reg >> 3)
        self._emit(bytes([rex, 0xF7]) + _modrm(3, 4, reg), comment or f"mul r{reg}")

    def idiv(self, reg, comment=""):
        rex = 0x48 | (reg >> 3)
        self._emit(bytes([rex, 0xF7]) + _modrm(3, 7, reg), comment or f"idiv r{reg}")

    def imul_rr(self, dst, src, comment=""):
        rex = 0x48 | ((dst >> 3) << 2) | (src >> 3)
        self._emit(bytes([rex, 0x0F, 0xAF]) + _modrm(3, dst, src),
                   comment or f"imul r{dst}, r{src}")

    def sar_ri(self, dst, imm, comment=""):
        rex = 0x48 | (dst >> 3)
        if imm == 1:
            self._emit(bytes([rex, 0xD1]) + _modrm(3, 7, dst), comment or f"sar r{dst}, 1")
        else:
            self._emit(bytes([rex, 0xC1]) + _modrm(3, 7, dst) + bytes([imm & 63]),
                       comment or f"sar r{dst}, {imm}")

    def sar_cl(self, dst, comment=""):
        rex = 0x48 | (dst >> 3)
        self._emit(bytes([rex, 0xD3]) + _modrm(3, 7, dst), comment or f"sar r{dst}, cl")

    def cdq(self, comment="cdq"):
        self._emit(b"\x99", comment)

    def movzx8_al(self, comment="movzx eax, al"):
        self._emit(b"\x0f\xb6\xc0", comment)

    def setcc_al(self, cc, comment=""):
        # setcc al : 0F 9x C0
        self._emit(bytes([0x0F, cc, 0xC0]), comment or "setcc al")

    def nop(self):
        self._emit(b"\x90", "nop")

    # --- 32-bit and indexed helpers used by the checksum batch ---
    def _rex_rb(self, reg, rm, w=0):
        r = 1 if reg >= 8 else 0
        b = 1 if rm >= 8 else 0
        if w or r or b:
            return bytes([0x40 | (w << 3) | (r << 2) | b])
        return b""

    def mov32_rr(self, dst, src, comment=""):
        self._emit(self._rex_rb(dst, src) + bytes([0x8B]) + _modrm(3, dst, src),
                   comment or f"mov e{dst}, e{src}")

    def mov32_ri(self, dst, imm, comment=""):
        prefix = b"\x41" if dst >= 8 else b""
        self._emit(prefix + bytes([0xB8 + (dst & 7)]) + struct.pack("<I", imm & 0xFFFFFFFF),
                   comment or f"mov e{dst}, {imm}")

    def _alu32_rr(self, opcode, dst, src, comment):
        # ALU r/m32, r32 : rm=dst, reg=src
        self._emit(self._rex_rb(src, dst) + bytes([opcode]) + _modrm(3, src, dst), comment)

    def add32_rr(self, dst, src, comment=""):
        self._alu32_rr(0x01, dst, src, comment or f"add e{dst}, e{src}")

    def sub32_rr(self, dst, src, comment=""):
        self._alu32_rr(0x29, dst, src, comment or f"sub e{dst}, e{src}")

    def xor32_rr(self, dst, src, comment=""):
        self._alu32_rr(0x31, dst, src, comment or f"xor e{dst}, e{src}")

    def and32_rr(self, dst, src, comment=""):
        self._alu32_rr(0x21, dst, src, comment or f"and e{dst}, e{src}")

    def or32_rr(self, dst, src, comment=""):
        self._alu32_rr(0x09, dst, src, comment or f"or e{dst}, e{src}")

    def cmp32_rr(self, a, b, comment=""):
        self._alu32_rr(0x39, a, b, comment or f"cmp e{a}, e{b}")

    def _alu32_ri(self, ext, dst, imm, comment):
        prefix = self._rex_rb(0, dst)
        if -128 <= imm <= 127:
            self._emit(prefix + bytes([0x83]) + _modrm(3, ext, dst) + struct.pack("<b", imm), comment)
        else:
            self._emit(prefix + bytes([0x81]) + _modrm(3, ext, dst) + struct.pack("<I", imm & 0xFFFFFFFF), comment)

    def add32_ri(self, dst, imm, comment=""):
        self._alu32_ri(0, dst, imm, comment or f"add e{dst}, {imm}")

    def sub32_ri(self, dst, imm, comment=""):
        self._alu32_ri(5, dst, imm, comment or f"sub e{dst}, {imm}")

    def and32_ri(self, dst, imm, comment=""):
        self._alu32_ri(4, dst, imm, comment or f"and e{dst}, {imm}")

    def xor32_ri(self, dst, imm, comment=""):
        self._alu32_ri(6, dst, imm, comment or f"xor e{dst}, {imm}")

    def or32_ri(self, dst, imm, comment=""):
        self._alu32_ri(1, dst, imm, comment or f"or e{dst}, {imm}")

    def cmp32_ri(self, dst, imm, comment=""):
        self._alu32_ri(7, dst, imm, comment or f"cmp e{dst}, {imm}")

    def not32(self, dst, comment=""):
        self._emit(self._rex_rb(0, dst) + bytes([0xF7]) + _modrm(3, 2, dst), comment or f"not e{dst}")

    def not64(self, dst, comment=""):
        rex = 0x48 | (dst >> 3)
        self._emit(bytes([rex, 0xF7]) + _modrm(3, 2, dst), comment or f"not r{dst}")

    def and_rr(self, dst, src, comment=""):
        rex = 0x48 | ((src >> 3) << 2) | (dst >> 3)
        self._emit(bytes([rex, 0x21]) + _modrm(3, src, dst), comment or f"and r{dst}, r{src}")

    def rol32_ri(self, dst, imm, comment=""):
        self._emit(self._rex_rb(0, dst) + bytes([0xC1]) + _modrm(3, 0, dst) + bytes([imm & 31]),
                   comment or f"rol e{dst}, {imm}")

    def ror32_ri(self, dst, imm, comment=""):
        self._emit(self._rex_rb(0, dst) + bytes([0xC1]) + _modrm(3, 1, dst) + bytes([imm & 31]),
                   comment or f"ror e{dst}, {imm}")

    def shl32_ri(self, dst, imm, comment=""):
        if imm == 1:
            self._emit(self._rex_rb(0, dst) + bytes([0xD1]) + _modrm(3, 4, dst), comment or f"shl e{dst}, 1")
        else:
            self._emit(self._rex_rb(0, dst) + bytes([0xC1]) + _modrm(3, 4, dst) + bytes([imm & 31]),
                       comment or f"shl e{dst}, {imm}")

    def shr32_ri(self, dst, imm, comment=""):
        if imm == 1:
            self._emit(self._rex_rb(0, dst) + bytes([0xD1]) + _modrm(3, 5, dst), comment or f"shr e{dst}, 1")
        else:
            self._emit(self._rex_rb(0, dst) + bytes([0xC1]) + _modrm(3, 5, dst) + bytes([imm & 31]),
                       comment or f"shr e{dst}, {imm}")

    def rol64_ri(self, dst, imm, comment=""):
        rex = 0x48 | (dst >> 3)
        self._emit(bytes([rex, 0xC1]) + _modrm(3, 0, dst) + bytes([imm & 63]),
                   comment or f"rol r{dst}, {imm}")

    def ror64_ri(self, dst, imm, comment=""):
        rex = 0x48 | (dst >> 3)
        self._emit(bytes([rex, 0xC1]) + _modrm(3, 1, dst) + bytes([imm & 63]),
                   comment or f"ror r{dst}, {imm}")

    def bswap32(self, dst, comment=""):
        prefix = b"\x41" if dst >= 8 else b""
        self._emit(prefix + bytes([0x0F, 0xC8 + (dst & 7)]), comment or f"bswap e{dst}")

    def bswap64(self, dst, comment=""):
        rex = 0x48 | (dst >> 3)
        self._emit(bytes([rex, 0x0F, 0xC8 + (dst & 7)]), comment or f"bswap r{dst}")

    def _emit_mem(self, opcode_prefix: bytes, reg, base, disp=0, index=None, scale=1, w=1, comment=""):
        # opcode_prefix includes mandatory prefixes and opcode bytes, not REX.
        r = 1 if reg >= 8 else 0
        x = 1 if index is not None and index >= 8 else 0
        b = 1 if base >= 8 else 0
        rex = b""
        if w or r or x or b:
            rex = bytes([0x40 | (w << 3) | (r << 2) | (x << 1) | b])
        rm = base & 7
        use_sib = index is not None or rm == 4
        if use_sib:
            idx = 4 if index is None else (index & 7)
            sc = {1: 0, 2: 1, 4: 2, 8: 3}[scale]
            sib = bytes([(sc << 6) | (idx << 3) | rm])
        else:
            sib = b""
        if disp == 0 and (base & 7) != 5:
            mod = 0
            extra = b""
        elif -128 <= disp <= 127:
            mod = 1
            extra = struct.pack("<b", disp)
        else:
            mod = 2
            extra = struct.pack("<i", disp)
        modrm_rm = 4 if use_sib else rm
        self._emit(rex + opcode_prefix + _modrm(mod, reg, modrm_rm) + sib + extra, comment)

    def load16(self, dst, base, disp=0, comment=""):
        # movzx r64, word [base+disp]
        self._emit_mem(b"\x0F\xB7", dst, base, disp, w=1,
                       comment=comment or f"movzx r{dst}, word [r{base}+{disp}]")

    def load32(self, dst, base, disp=0, comment=""):
        # 32-bit load zero-extends into the 64-bit register.
        self._emit_mem(b"\x8B", dst, base, disp, w=0, comment=comment or f"mov e{dst}, [r{base}+{disp}]")

    def store32(self, base, src, disp=0, comment=""):
        self._emit_mem(b"\x89", src, base, disp, w=0, comment=comment or f"mov [r{base}+{disp}], e{src}")

    def load32_idx(self, dst, base, index, scale=1, disp=0, comment=""):
        self._emit_mem(b"\x8B", dst, base, disp, index, scale, w=0,
                       comment=comment or f"mov e{dst}, [r{base}+r{index}*{scale}+{disp}]")

    def store32_idx(self, base, index, src, scale=1, disp=0, comment=""):
        self._emit_mem(b"\x89", src, base, disp, index, scale, w=0,
                       comment=comment or f"mov [r{base}+r{index}*{scale}+{disp}], e{src}")

    def load8_idx(self, dst, base, index, scale=1, disp=0, comment=""):
        self._emit_mem(b"\x0F\xB6", dst, base, disp, index, scale, w=1,
                       comment=comment or f"movzx r{dst}, byte [r{base}+r{index}*{scale}+{disp}]")

    def store8_idx(self, base, index, src, scale=1, disp=0, comment=""):
        # src is a low-8 register number. Force REX when src is spl/bpl/sil/dil or r8+.
        self._emit_mem(b"\x88", src, base, disp, index, scale, w=0,
                       comment=comment or f"mov [r{base}+r{index}*{scale}+{disp}], r{src}b")

    def load64_idx(self, dst, base, index, scale=1, disp=0, comment=""):
        self._emit_mem(b"\x8B", dst, base, disp, index, scale, w=1,
                       comment=comment or f"mov r{dst}, [r{base}+r{index}*{scale}+{disp}]")

    def store64_idx(self, base, index, src, scale=1, disp=0, comment=""):
        self._emit_mem(b"\x89", src, base, disp, index, scale, w=1,
                       comment=comment or f"mov [r{base}+r{index}*{scale}+{disp}], r{src}")

    def lea_idx(self, dst, base, index, scale=1, disp=0, comment=""):
        self._emit_mem(b"\x8D", dst, base, disp, index, scale, w=1,
                       comment=comment or f"lea r{dst}, [r{base}+r{index}*{scale}+{disp}]")

    def add64_mem(self, base, src, disp=0, comment=""):
        self._emit_mem(b"\x01", src, base, disp, w=1, comment=comment or f"add [r{base}+{disp}], r{src}")

    def xor32_mem(self, base, src, disp=0, comment=""):
        self._emit_mem(b"\x31", src, base, disp, w=0, comment=comment or f"xor [r{base}+{disp}], e{src}")

    def _emit_mem_pfx(self, legacy_pfx: bytes, opcode: bytes, reg, base, disp=0, index=None, scale=1, w=0, comment=""):
        r = 1 if reg >= 8 else 0
        x = 1 if index is not None and index >= 8 else 0
        b = 1 if base >= 8 else 0
        rex = bytes([0x40 | (w << 3) | (r << 2) | (x << 1) | b]) if (w or r or x or b) else b""
        rm = base & 7
        use_sib = index is not None or rm == 4
        if use_sib:
            idx = 4 if index is None else (index & 7)
            sc = {1: 0, 2: 1, 4: 2, 8: 3}[scale]
            sib = bytes([(sc << 6) | (idx << 3) | rm])
        else:
            sib = b""
        if disp == 0 and (base & 7) != 5:
            mod = 0
            extra = b""
        elif -128 <= disp <= 127:
            mod = 1
            extra = struct.pack("<b", disp)
        else:
            mod = 2
            extra = struct.pack("<i", disp)
        modrm_rm = 4 if use_sib else rm
        self._emit(legacy_pfx + rex + opcode + _modrm(mod, reg, modrm_rm) + sib + extra, comment)

    def load16_idx(self, dst, base, index, scale=1, disp=0, comment=""):
        self._emit_mem(b"\x0F\xB7", dst, base, disp, index, scale, w=1,
                       comment=comment or f"movzx r{dst}, word [r{base}+r{index}*{scale}+{disp}]")

    def store16(self, base, src, disp=0, comment=""):
        self._emit_mem_pfx(b"\x66", b"\x89", src, base, disp, w=0,
                           comment=comment or f"mov word [r{base}+{disp}], r{src}w")

    def store16_idx(self, base, index, src, scale=1, disp=0, comment=""):
        self._emit_mem_pfx(b"\x66", b"\x89", src, base, disp, index, scale, w=0,
                           comment=comment or f"mov word [r{base}+r{index}*{scale}+{disp}], r{src}w")

    # --- bit-scan, variable rotates/shifts, and branchless helpers ---
    def bsf32(self, dst, src, comment=""):
        self._emit(self._rex_rb(dst, src, w=0) + b"\x0F\xBC" + _modrm(3, dst, src),
                   comment or f"bsf e{dst}, e{src}")

    def bsf64(self, dst, src, comment=""):
        self._emit(self._rex_rb(dst, src, w=1) + b"\x0F\xBC" + _modrm(3, dst, src),
                   comment or f"bsf r{dst}, r{src}")

    def bsr32(self, dst, src, comment=""):
        self._emit(self._rex_rb(dst, src, w=0) + b"\x0F\xBD" + _modrm(3, dst, src),
                   comment or f"bsr e{dst}, e{src}")

    def bsr64(self, dst, src, comment=""):
        self._emit(self._rex_rb(dst, src, w=1) + b"\x0F\xBD" + _modrm(3, dst, src),
                   comment or f"bsr r{dst}, r{src}")

    def rol32_cl(self, dst, comment=""):
        self._emit(self._rex_rb(0, dst, w=0) + b"\xD3" + _modrm(3, 0, dst),
                   comment or f"rol e{dst}, cl")

    def ror32_cl(self, dst, comment=""):
        self._emit(self._rex_rb(0, dst, w=0) + b"\xD3" + _modrm(3, 1, dst),
                   comment or f"ror e{dst}, cl")

    def rol64_cl(self, dst, comment=""):
        self._emit(self._rex_rb(0, dst, w=1) + b"\xD3" + _modrm(3, 0, dst),
                   comment or f"rol r{dst}, cl")

    def ror64_cl(self, dst, comment=""):
        self._emit(self._rex_rb(0, dst, w=1) + b"\xD3" + _modrm(3, 1, dst),
                   comment or f"ror r{dst}, cl")

    def shl32_cl(self, dst, comment=""):
        self._emit(self._rex_rb(0, dst, w=0) + b"\xD3" + _modrm(3, 4, dst),
                   comment or f"shl e{dst}, cl")

    def shr32_cl(self, dst, comment=""):
        self._emit(self._rex_rb(0, dst, w=0) + b"\xD3" + _modrm(3, 5, dst),
                   comment or f"shr e{dst}, cl")

    def cmovcc(self, cc, dst, src, comment=""):
        self._emit(self._rex_rb(dst, src, w=1) + bytes([0x0F, cc]) + _modrm(3, dst, src),
                   comment or f"cmovcc_{cc:02x} r{dst}, r{src}")

    def cmove(self, dst, src, comment=""):
        self.cmovcc(0x44, dst, src, comment or f"cmove r{dst}, r{src}")

    def cmovne(self, dst, src, comment=""):
        self.cmovcc(0x45, dst, src, comment or f"cmovne r{dst}, r{src}")

    def cmovb(self, dst, src, comment=""):
        self.cmovcc(0x42, dst, src, comment or f"cmovb r{dst}, r{src}")

    def cmovae(self, dst, src, comment=""):
        self.cmovcc(0x43, dst, src, comment or f"cmovae r{dst}, r{src}")

    def cmovbe(self, dst, src, comment=""):
        self.cmovcc(0x46, dst, src, comment or f"cmovbe r{dst}, r{src}")

    def cmova(self, dst, src, comment=""):
        self.cmovcc(0x47, dst, src, comment or f"cmova r{dst}, r{src}")

    def cmovl(self, dst, src, comment=""):
        self.cmovcc(0x4C, dst, src, comment or f"cmovl r{dst}, r{src}")

    def cmovge(self, dst, src, comment=""):
        self.cmovcc(0x4D, dst, src, comment or f"cmovge r{dst}, r{src}")

    def cmovle(self, dst, src, comment=""):
        self.cmovcc(0x4E, dst, src, comment or f"cmovle r{dst}, r{src}")

    def cmovg(self, dst, src, comment=""):
        self.cmovcc(0x4F, dst, src, comment or f"cmovg r{dst}, r{src}")

    def setcc(self, cc, dst, comment=""):
        rex = bytes([0x40 | (1 if dst >= 8 else 0)]) if (dst >= 4) else b""
        self._emit(rex + bytes([0x0F, cc]) + _modrm(3, 0, dst),
                   comment or f"setcc_{cc:02x} r{dst}b")

    # --- SSE2 (baseline x86-64-v1) helpers ---
    def _emit_sse_rr(self, legacy_pfx: bytes, opcode: bytes, reg, rm, w=0, imm8=None, comment=""):
        rex = self._rex_rb(reg, rm, w=w)
        tail = bytes([imm8 & 0xFF]) if imm8 is not None else b""
        self._emit(legacy_pfx + rex + opcode + _modrm(3, reg, rm) + tail, comment)

    def movdqu_load(self, xmm, base, disp=0, comment=""):
        self._emit_mem_pfx(b"\xF3", b"\x0F\x6F", xmm, base, disp, w=0,
                           comment=comment or f"movdqu xmm{xmm}, [r{base}+{disp}]")

    def movdqu_load_idx(self, xmm, base, index, scale=1, disp=0, comment=""):
        self._emit_mem_pfx(b"\xF3", b"\x0F\x6F", xmm, base, disp, index, scale, w=0,
                           comment=comment or f"movdqu xmm{xmm}, [r{base}+r{index}*{scale}+{disp}]")

    def movdqu_load_rip(self, xmm, str_name, comment=""):
        r = 1 if xmm >= 8 else 0
        rex = bytes([0x40 | (r << 2)]) if r else b""
        pfx = b"\xF3" + rex + b"\x0F\x6F" + _modrm(0, xmm, 5)
        off = len(self.code)
        self._emit(pfx + b"\x00\x00\x00\x00", comment or f"movdqu xmm{xmm}, [rip+{str_name}]")
        self.fixups.append(("rip", off + len(pfx), off + len(pfx) + 4, str_name))

    def movdqu_store(self, base, xmm, disp=0, comment=""):
        self._emit_mem_pfx(b"\xF3", b"\x0F\x7F", xmm, base, disp, w=0,
                           comment=comment or f"movdqu [r{base}+{disp}], xmm{xmm}")

    def movdqu_store_idx(self, base, index, xmm, scale=1, disp=0, comment=""):
        self._emit_mem_pfx(b"\xF3", b"\x0F\x7F", xmm, base, disp, index, scale, w=0,
                           comment=comment or f"movdqu [r{base}+r{index}*{scale}+{disp}], xmm{xmm}")

    def movdqa_rr(self, dst_xmm, src_xmm, comment=""):
        self._emit_sse_rr(b"\x66", b"\x0F\x6F", dst_xmm, src_xmm,
                          comment=comment or f"movdqa xmm{dst_xmm}, xmm{src_xmm}")

    def movd_to_xmm(self, dst_xmm, src_gpr, comment=""):
        self._emit_sse_rr(b"\x66", b"\x0F\x6E", dst_xmm, src_gpr, w=0,
                          comment=comment or f"movd xmm{dst_xmm}, e{src_gpr}")

    def movq_to_xmm(self, dst_xmm, src_gpr, comment=""):
        self._emit_sse_rr(b"\x66", b"\x0F\x6E", dst_xmm, src_gpr, w=1,
                          comment=comment or f"movq xmm{dst_xmm}, r{src_gpr}")

    def movd_from_xmm(self, dst_gpr, src_xmm, comment=""):
        self._emit_sse_rr(b"\x66", b"\x0F\x7E", src_xmm, dst_gpr, w=0,
                          comment=comment or f"movd e{dst_gpr}, xmm{src_xmm}")

    def movq_from_xmm(self, dst_gpr, src_xmm, comment=""):
        self._emit_sse_rr(b"\x66", b"\x0F\x7E", src_xmm, dst_gpr, w=1,
                          comment=comment or f"movq r{dst_gpr}, xmm{src_xmm}")

    def punpcklbw(self, dst_xmm, src_xmm, comment=""):
        self._emit_sse_rr(b"\x66", b"\x0F\x60", dst_xmm, src_xmm,
                          comment=comment or f"punpcklbw xmm{dst_xmm}, xmm{src_xmm}")

    def punpcklwd(self, dst_xmm, src_xmm, comment=""):
        self._emit_sse_rr(b"\x66", b"\x0F\x61", dst_xmm, src_xmm,
                          comment=comment or f"punpcklwd xmm{dst_xmm}, xmm{src_xmm}")

    def pshufd(self, dst_xmm, src_xmm, imm8, comment=""):
        self._emit_sse_rr(b"\x66", b"\x0F\x70", dst_xmm, src_xmm, imm8=imm8,
                          comment=comment or f"pshufd xmm{dst_xmm}, xmm{src_xmm}, {imm8}")

    def broadcast_byte_xmm(self, dst_xmm, src_gpr, comment=""):
        self.movd_to_xmm(dst_xmm, src_gpr, comment or f"broadcast r{src_gpr}b -> xmm{dst_xmm}")
        self.punpcklbw(dst_xmm, dst_xmm)
        self.punpcklwd(dst_xmm, dst_xmm)
        self.pshufd(dst_xmm, dst_xmm, 0)

    def pxor(self, dst_xmm, src_xmm, comment=""):
        self._emit_sse_rr(b"\x66", b"\x0F\xEF", dst_xmm, src_xmm,
                          comment=comment or f"pxor xmm{dst_xmm}, xmm{src_xmm}")

    def por(self, dst_xmm, src_xmm, comment=""):
        self._emit_sse_rr(b"\x66", b"\x0F\xEB", dst_xmm, src_xmm,
                          comment=comment or f"por xmm{dst_xmm}, xmm{src_xmm}")

    def pand(self, dst_xmm, src_xmm, comment=""):
        self._emit_sse_rr(b"\x66", b"\x0F\xDB", dst_xmm, src_xmm,
                          comment=comment or f"pand xmm{dst_xmm}, xmm{src_xmm}")

    def pandn(self, dst_xmm, src_xmm, comment=""):
        self._emit_sse_rr(b"\x66", b"\x0F\xDF", dst_xmm, src_xmm,
                          comment=comment or f"pandn xmm{dst_xmm}, xmm{src_xmm}")

    def pcmpeqb(self, dst_xmm, src_xmm, comment=""):
        self._emit_sse_rr(b"\x66", b"\x0F\x74", dst_xmm, src_xmm,
                          comment=comment or f"pcmpeqb xmm{dst_xmm}, xmm{src_xmm}")

    def pcmpgtb(self, dst_xmm, src_xmm, comment=""):
        self._emit_sse_rr(b"\x66", b"\x0F\x64", dst_xmm, src_xmm,
                          comment=comment or f"pcmpgtb xmm{dst_xmm}, xmm{src_xmm}")

    def paddb(self, dst_xmm, src_xmm, comment=""):
        self._emit_sse_rr(b"\x66", b"\x0F\xFC", dst_xmm, src_xmm,
                          comment=comment or f"paddb xmm{dst_xmm}, xmm{src_xmm}")

    def psubb(self, dst_xmm, src_xmm, comment=""):
        self._emit_sse_rr(b"\x66", b"\x0F\xF8", dst_xmm, src_xmm,
                          comment=comment or f"psubb xmm{dst_xmm}, xmm{src_xmm}")

    def pminub(self, dst_xmm, src_xmm, comment=""):
        self._emit_sse_rr(b"\x66", b"\x0F\xDA", dst_xmm, src_xmm,
                          comment=comment or f"pminub xmm{dst_xmm}, xmm{src_xmm}")

    def pmaxub(self, dst_xmm, src_xmm, comment=""):
        self._emit_sse_rr(b"\x66", b"\x0F\xDE", dst_xmm, src_xmm,
                          comment=comment or f"pmaxub xmm{dst_xmm}, xmm{src_xmm}")

    def pmovmskb(self, dst_gpr, src_xmm, comment=""):
        self._emit_sse_rr(b"\x66", b"\x0F\xD7", dst_gpr, src_xmm, w=0,
                          comment=comment or f"pmovmskb e{dst_gpr}, xmm{src_xmm}")

    def psadbw(self, dst_xmm, src_xmm, comment=""):
        self._emit_sse_rr(b"\x66", b"\x0F\xF6", dst_xmm, src_xmm,
                          comment=comment or f"psadbw xmm{dst_xmm}, xmm{src_xmm}")

    def paddq(self, dst_xmm, src_xmm, comment=""):
        self._emit_sse_rr(b"\x66", b"\x0F\xD4", dst_xmm, src_xmm,
                          comment=comment or f"paddq xmm{dst_xmm}, xmm{src_xmm}")

    def psrldq(self, dst_xmm, imm8, comment=""):
        self._emit_sse_rr(b"\x66", b"\x0F\x73", 3, dst_xmm, imm8=imm8,
                          comment=comment or f"psrldq xmm{dst_xmm}, {imm8}")

    def punpckhqdq(self, dst_xmm, src_xmm, comment=""):
        self._emit_sse_rr(b"\x66", b"\x0F\x6D", dst_xmm, src_xmm,
                          comment=comment or f"punpckhqdq xmm{dst_xmm}, xmm{src_xmm}")

    def ror16_1(self, dst, comment=""):
        rex = bytes([0x41]) if dst >= 8 else b""
        self._emit(b"\x66" + rex + b"\xD1" + _modrm(3, 1, dst),
                   comment or f"ror r{dst}w, 1")

    def emit_memcpy_sse2(self, dst_reg, src_reg, len_reg, tmp_gpr=RAX, xmm0=0, xmm1=1, tag="mcpy"):
        """Inline non-overlapping forward copy of `len_reg` bytes from `src_reg` to `dst_reg`.
        Advances `dst_reg` and `src_reg` by `len_reg` and leaves `len_reg = 0`.
        Clobbers `tmp_gpr`, `xmm0`, `xmm1`."""
        l64 = f"_{tag}_64"
        l16 = f"_{tag}_16"
        l8 = f"_{tag}_8"
        l1 = f"_{tag}_1"
        ldone = f"_{tag}_done"
        self.cmp_ri(len_reg, 64)
        self.jb(l16)
        self.label(l64)
        self.movdqu_load(xmm0, src_reg, 0)
        self.movdqu_load(xmm1, src_reg, 16)
        self.movdqu_store(dst_reg, xmm0, 0)
        self.movdqu_store(dst_reg, xmm1, 16)
        self.movdqu_load(xmm0, src_reg, 32)
        self.movdqu_load(xmm1, src_reg, 48)
        self.movdqu_store(dst_reg, xmm0, 32)
        self.movdqu_store(dst_reg, xmm1, 48)
        self.add_ri(src_reg, 64)
        self.add_ri(dst_reg, 64)
        self.sub_ri(len_reg, 64)
        self.cmp_ri(len_reg, 64)
        self.jae(l64)
        self.label(l16)
        self.cmp_ri(len_reg, 16)
        self.jb(l8)
        self.movdqu_load(xmm0, src_reg, 0)
        self.movdqu_store(dst_reg, xmm0, 0)
        self.add_ri(src_reg, 16)
        self.add_ri(dst_reg, 16)
        self.sub_ri(len_reg, 16)
        self.jmp(l16)
        self.label(l8)
        self.cmp_ri(len_reg, 8)
        self.jb(l1)
        self.load64(tmp_gpr, src_reg, 0)
        self.store64(dst_reg, tmp_gpr, 0)
        self.add_ri(src_reg, 8)
        self.add_ri(dst_reg, 8)
        self.sub_ri(len_reg, 8)
        self.label(l1)
        self.test_rr(len_reg, len_reg)
        self.jz(ldone)
        self.load8(tmp_gpr, src_reg, 0)
        self.store8_r(dst_reg, tmp_gpr, 0)
        self.inc(src_reg)
        self.inc(dst_reg)
        self.dec(len_reg)
        self.jmp(l1)
        self.label(ldone)

    def resolve(self):
        for kind, at, end, target in self.fixups:
            if kind == "rel32":
                if target not in self.labels:
                    raise ValueError(f"missing label {target}")
                rel = self.labels[target] - end
                self.code[at:at + 4] = struct.pack("<i", rel)
            elif kind == "rip_code":
                if target not in self.labels:
                    raise ValueError(f"missing label {target}")
                rel = self.labels[target] - end
                self.code[at:at + 4] = struct.pack("<i", rel)
            elif kind == "vtable":
                base, dest = target
                if dest not in self.labels or base not in self.labels:
                    raise ValueError(f"missing vtable label {dest}")
                rel = self.labels[dest] - self.labels[base]
                self.code[at:at + 4] = struct.pack("<i", rel)
            elif kind == "rip":
                if target not in self.str_labels:
                    raise ValueError(f"missing string {target}")
                # instruction ends at `end` file-code offset
                inst_file = CODE_FILE + end
                rip_va = CODE_VA + (inst_file - CODE_FILE)
                disp = self.str_labels[target] - rip_va
                self.code[at:at + 4] = struct.pack("<i", disp)
            else:
                raise ValueError(kind)

    def scrub_false_syscalls(self) -> None:
        """Insert nops so displacement bytes cannot look like a syscall."""
        for _ in range(4096):
            self.resolve()
            hit = None
            for i in range(len(self.code) - 1):
                if self.code[i] == 0x0F and self.code[i + 1] == 0x05 and i not in self.syscall_at:
                    hit = i
                    break
            if hit is None:
                return
            # A forward rel32 keeps the same displacement if the nop lands inside it,
            # because the target moves with the instruction end. Pad the target instead.
            insert_at = hit
            for kind, at, end, target in self.fixups:
                if kind == "rel32" and at <= hit < at + 4:
                    insert_at = self.labels[target]
                    break
                if kind == "rip" and at <= hit < at + 4:
                    insert_at = end - 7 if end >= 7 else hit
                    break
            hit = insert_at
            self.code.insert(hit, 0x90)
            self.labels = {name: off + (1 if off >= hit else 0) for name, off in self.labels.items()}
            self.fixups = [
                (kind, at + (1 if at >= hit else 0), end + (1 if end > hit else 0), target)
                for kind, at, end, target in self.fixups
            ]
            rebuilt = []
            placed = False
            for off, length, comment in self.chunks:
                if off + length <= hit:
                    rebuilt.append((off, length, comment))
                elif off >= hit:
                    if not placed:
                        rebuilt.append((hit, 1, "nop"))
                        placed = True
                    rebuilt.append((off + 1, length, comment))
                else:
                    rebuilt.append((off, hit - off, comment))
                    rebuilt.append((hit, 1, "nop"))
                    rebuilt.append((hit + 1, off + length - hit, comment))
                    placed = True
            if not placed:
                rebuilt.append((hit, 1, "nop"))
            self.chunks = rebuilt
            self.syscall_at = {off + (1 if off >= hit else 0) for off in self.syscall_at}
        raise SystemExit("could not remove false syscall byte pairs")

    def hex_text(self, header_comment: str) -> str:
        lines = [header_comment.rstrip(), ""]
        for off, length, comment in self.chunks:
            raw = bytes(self.code[off:off + length])
            hx = " ".join(f"{x:02x}" for x in raw)
            file_off = CODE_FILE + off
            pad = max(1, 33 - len(hx))
            if comment:
                lines.append(f"{file_off:04x}: {hx}{' ' * pad}; {comment}")
            else:
                lines.append(f"{file_off:04x}: {hx}")
        return "\n".join(lines) + "\n"


class Strings:
    def __init__(self):
        self.buf = bytearray()
        self.labels: dict[str, int] = {}

    def add(self, name: str, data: bytes) -> int:
        if name in self.labels:
            raise ValueError(name)
        va = STRINGS_VA + len(self.buf)
        self.labels[name] = va
        self.buf.extend(data)
        return va

    def addz(self, name: str, text: str) -> int:
        return self.add(name, text.encode() + b"\x00")


def elf_header(ro_size: int, code_size: int) -> bytes:
    hdr = bytearray(0xE8)
    hdr[0:16] = bytes.fromhex("7f454c46020101000000000000000000")
    struct.pack_into("<H", hdr, 16, 3)
    struct.pack_into("<H", hdr, 18, 62)
    struct.pack_into("<I", hdr, 20, 1)
    struct.pack_into("<Q", hdr, 24, CODE_VA)
    struct.pack_into("<Q", hdr, 32, 64)
    struct.pack_into("<H", hdr, 52, 64)
    struct.pack_into("<H", hdr, 54, 56)
    struct.pack_into("<H", hdr, 56, 3)
    # PH0 R
    o = 64
    struct.pack_into("<II", hdr, o, 1, 4)
    struct.pack_into("<Q", hdr, o + 32, ro_size)
    struct.pack_into("<Q", hdr, o + 40, ro_size)
    struct.pack_into("<Q", hdr, o + 48, 4096)
    # PH1 RX
    o = 120
    struct.pack_into("<II", hdr, o, 1, 5)
    struct.pack_into("<Q", hdr, o + 8, CODE_FILE)
    struct.pack_into("<Q", hdr, o + 16, CODE_VA)
    struct.pack_into("<Q", hdr, o + 24, CODE_VA)
    struct.pack_into("<Q", hdr, o + 32, code_size)
    struct.pack_into("<Q", hdr, o + 40, code_size)
    struct.pack_into("<Q", hdr, o + 48, 4096)
    # PH2 GNU_STACK
    o = 176
    struct.pack_into("<II", hdr, o, 0x6474E551, 6)
    struct.pack_into("<Q", hdr, o + 48, 16)
    return bytes(hdr)


def ro_hex(data: bytes, comments: list[str]) -> str:
    lines = comments + [""]
    i = 0
    # header first 0xE8 with coarse comments
    header_notes = {
        0x00: "e_ident: ELF64 LSB v1",
        0x10: "e_type=ET_DYN, e_machine=EM_X86_64, e_version=1",
        0x18: "e_entry = 0x2000",
        0x20: "e_phoff = 64",
        0x28: "e_shoff = 0",
        0x30: "ehsize=64, phentsize=56, phnum=3",
        0x40: "PT_LOAD PF_R",
        0x78: "PT_LOAD PF_R|PF_X",
        0xB0: "PT_GNU_STACK PF_R|PF_W",
    }
    while i < len(data):
        n = 16 if i + 16 <= len(data) else len(data) - i
        # keep header rows aligned to notes when possible
        if i < 0xE8:
            # emit exact slices used by wc for the header
            pass
        chunk = data[i:i + n]
        hx = " ".join(f"{x:02x}" for x in chunk)
        note = header_notes.get(i, "")
        if i >= 0xE8:
            ascii_part = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
            note = ascii_part
        if note:
            lines.append(f"{i:04x}: {hx}  ; {note}")
        else:
            lines.append(f"{i:04x}: {hx}")
        i += n
    return "\n".join(lines) + "\n"


def write_project(util_dir: Path, name: str, code_len: int, syscalls: list[str]) -> None:
    util_dir.mkdir(parents=True, exist_ok=True)
    (util_dir / "src" / "x86_64").mkdir(parents=True, exist_ok=True)
    (util_dir / "tests").mkdir(parents=True, exist_ok=True)
    project = {
        "schema": "zerolang-project-v1",
        "target": "linux-x86_64",
        "abi": "zerolang-module-v1",
        "ranges": [
            {
                "range_id": f"{name}_main",
                "file_offset": 4096,
                "capacity": code_len,
                "used_length": code_len,
                "allowed_edges": [],
            }
        ],
        "allowed_syscalls": syscalls,
    }
    import json
    (util_dir / "project.json").write_text(json.dumps(project, indent=2) + "\n")
    (util_dir / "tests" / "public.json").write_text(
        json.dumps({"schema": "zerolang-tests-v1", "cases": []}, indent=2) + "\n"
    )


def finish_image(name: str, strings: Strings, asm: Asm, syscalls: list[str],
                 intent: str, util_root: Path) -> int:
    asm.str_labels = strings.labels
    asm.resolve()
    asm.scrub_false_syscalls()
    code = bytes(asm.code)
    ro = elf_header(STRINGS_VA + len(strings.buf), len(code)) + bytes(strings.buf)
    if len(ro) > 0x1000:
        raise SystemExit(f"{name}: read-only segment {len(ro)} exceeds 4096")
    util_dir = util_root / name
    write_project(util_dir, name, len(code), syscalls)
    (util_dir / "intent.md").write_text(intent)
    header_comment = [
        f"; {name} — ZeroLang standalone Linux x86-64 static PIE ELF64",
        "; W^X, NX stack, 4 KiB guard gap. Headers and read-only strings.",
        ";",
        "; Layout:",
        ";   0x0000..0x00e7  ELF64 header + 3 program headers",
        f";   0x00e8..0x{len(ro)-1:04x}  read-only strings",
        ";   then zero gap filled by zero pack",
        f";   0x1000..        {name}_main at vaddr 0x2000",
    ]
    code_comment = f"; === {name}_main at file 0x1000 / vaddr 0x2000 ==="
    hex_path = util_dir / "src" / "x86_64" / f"{name}.hex"
    hex_path.write_text(ro_hex(ro, header_comment) + asm.hex_text(code_comment))
    stale = util_dir / "src" / "x86_64" / "code.hex"
    if stale.exists():
        stale.unlink()
    write_manifest(util_dir, name)
    return len(code)


def write_manifest(util_dir: Path, name: str) -> None:
    import hashlib
    import json

    def sha(path: Path) -> str:
        return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()

    files = {
        "intent.md": sha(util_dir / "intent.md"),
        "project.json": sha(util_dir / "project.json"),
        f"src/x86_64/{name}.hex": sha(util_dir / "src" / "x86_64" / f"{name}.hex"),
        "tests/public.json": sha(util_dir / "tests" / "public.json"),
    }
    sealed = sorted((path, digest) for path, digest in files.items() if not path.startswith("tests/"))
    tests = sorted((path, digest) for path, digest in files.items() if path.startswith("tests/"))
    bundle = "kind program\n" + "".join(f"{path} {digest}\n" for path, digest in sealed)
    test_lines = "".join(f"{path} {digest}\n" for path, digest in tests)
    manifest = {
        "schema": "zerolang-manifest-v2",
        "kind": "program",
        "id": f"utils/{name}",
        "version": "0.0.0",
        "files": files,
        "bundle_digest": "sha256:" + hashlib.sha256(bundle.encode()).hexdigest(),
        "tests_digest": "sha256:" + hashlib.sha256(test_lines.encode()).hexdigest(),
    }
    (util_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
