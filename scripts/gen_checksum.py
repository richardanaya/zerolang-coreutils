#!/usr/bin/env python3
"""Generate ZeroLang hex sources for the checksum and encoding coreutils batch."""
from __future__ import annotations

import hashlib
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hexasm import (
    AT_FDCWD, O_RDONLY,
    RAX, RBX, RCX, RDI, RDX, RSI, RSP, R8, R9, R10, R11, R12, R13, R14, R15,
    SYS_CLOSE, SYS_EXIT_GROUP, SYS_FSTAT, SYS_OPENAT, SYS_READ, SYS_WRITE,
    Asm, Strings, finish_image,
)

ROOT = Path(__file__).resolve().parents[1]
UTILS = ROOT / "utils"

# Frame layout
F_IO = 0x00000          # 65536
F_CHK = 0x10000         # 262144 check-file bytes
F_LINE = 0x50000        # 8192
F_NAME = 0x52000        # 4096
F_OUT = 0x53000         # 8192
F_CTX = 0x55000         # hash context
F_DIGEST = 0x55800      # 64
F_TAB32 = 0x55840       # 64 * 4 md5/sha256/sm3 K
F_TAB64 = 0x55940       # 80 * 8 sha512 K
F_B2IV = 0x55BC0        # 8 * 8
F_SIGMA = 0x55C00       # 192
F_CRC = 0x55CC0         # 1024
F_MAP = 0x560C0         # 256 decode map
F_ALPHA = 0x561C0       # 128 alphabet scratch
F_STAT = 0x56240        # 144
F_ARGC = 0x56300
F_ARGV = 0x56308
F_PROG = 0x56310
F_STATUS = 0x56318
F_FLAGS = 0x56320
F_ALGO = 0x56328
F_DLEN = 0x56330        # digest bits
F_FD = 0x56338
F_NFILES = 0x56340
F_I = 0x56348
F_TMP = 0x56350
F_TMP2 = 0x56358
F_TMP3 = 0x56360
F_LEN = 0x56368
F_BIN = 0x56370
F_CHKLEN = 0x56378
F_LINE_NO = 0x56380
F_MISFMT = 0x56388
F_MISMATCH = 0x56390
F_OPENFAIL = 0x56398
F_PROPER = 0x563A0
F_MATCHED = 0x563A8
F_BSDREV = 0x563B0
F_WRAP = 0x563B8
F_COL = 0x563C0
F_BASE = 0x563C8
F_OPTIND = 0x563D0
F_SAVED = 0x563D8       # saved rsi/rdx etc
# Extended frame above vcall stack (0x56800..0x57000); note F_VFL is 0x27028.
F_WBUF = 0x57000        # 65536 + 4096 write buffer for basenc
F_CRC_LE = 0x68000      # 16 * 1024 Slice-by-16 little-endian CRC-32 tables
F_HEX2 = 0x6C000        # 256 * 2 hex pair table
F_B64_PAIR = 0x6C200    # 4096 * 2 base64/base64url pair table
F_RPOS = 0x6E200
F_REND = 0x6E208
F_REOF = 0x6E210
F_WLEN = 0x6E218
F_DECNEED = 0x6E220
F_K256 = 0x6E300        # dedicated 64 * 4 SHA-256 K table
FRAME = 0x6F000

# flags
FL_CHECK = 1
FL_BINARY = 2
FL_TEXT = 4
FL_TAG = 8
FL_UNTAG = 16
FL_ZERO = 32
FL_QUIET = 64
FL_STATUS = 128
FL_STRICT = 256
FL_WARN = 512
FL_IGNORE = 1024
FL_RAW = 2048
FL_B64 = 4096
FL_ALGO = 8192
FL_DECODE = 16384
FL_GARBAGE = 32768
FL_SYSV = 65536

# algorithms
A_MD5, A_SHA1, A_SHA224, A_SHA256 = 0, 1, 2, 3
A_SHA384, A_SHA512, A_BLAKE2B, A_SM3 = 4, 5, 6, 7
A_CRC, A_BSD, A_SYSV = 8, 9, 10

# context offsets
C_STATE = 0
C_TOTAL = 64
C_TOTAL2 = 72
C_BUFLEN = 80
C_BUF = 88
C_OUTLEN = 216
C_T0 = 224
C_T1 = 232
C_F0 = 240
C_F1 = 248
C_CRC = 256
C_SUM = 264
C_BYTES = 272

MD5_S = [
    7, 12, 17, 22, 7, 12, 17, 22, 7, 12, 17, 22, 7, 12, 17, 22,
    5, 9, 14, 20, 5, 9, 14, 20, 5, 9, 14, 20, 5, 9, 14, 20,
    4, 11, 16, 23, 4, 11, 16, 23, 4, 11, 16, 23, 4, 11, 16, 23,
    6, 10, 15, 21, 6, 10, 15, 21, 6, 10, 15, 21, 6, 10, 15, 21,
]
MD5_K = [int(abs(math.sin(i + 1)) * 2**32) & 0xFFFFFFFF for i in range(64)]
SHA256_K = [
    0x428A2F98, 0x71374491, 0xB5C0FBCF, 0xE9B5DBA5, 0x3956C25B, 0x59F111F1, 0x923F82A4, 0xAB1C5ED5,
    0xD807AA98, 0x12835B01, 0x243185BE, 0x550C7DC3, 0x72BE5D74, 0x80DEB1FE, 0x9BDC06A7, 0xC19BF174,
    0xE49B69C1, 0xEFBE4786, 0x0FC19DC6, 0x240CA1CC, 0x2DE92C6F, 0x4A7484AA, 0x5CB0A9DC, 0x76F988DA,
    0x983E5152, 0xA831C66D, 0xB00327C8, 0xBF597FC7, 0xC6E00BF3, 0xD5A79147, 0x06CA6351, 0x14292967,
    0x27B70A85, 0x2E1B2138, 0x4D2C6DFC, 0x53380D13, 0x650A7354, 0x766A0ABB, 0x81C2C92E, 0x92722C85,
    0xA2BFE8A1, 0xA81A664B, 0xC24B8B70, 0xC76C51A3, 0xD192E819, 0xD6990624, 0xF40E3585, 0x106AA070,
    0x19A4C116, 0x1E376C08, 0x2748774C, 0x34B0BCB5, 0x391C0CB3, 0x4ED8AA4A, 0x5B9CCA4F, 0x682E6FF3,
    0x748F82EE, 0x78A5636F, 0x84C87814, 0x8CC70208, 0x90BEFFFA, 0xA4506CEB, 0xBEF9A3F7, 0xC67178F2,
]
SHA512_K = [
    0x428A2F98D728AE22, 0x7137449123EF65CD, 0xB5C0FBCFEC4D3B2F, 0xE9B5DBA58189DBBC,
    0x3956C25BF348B538, 0x59F111F1B605D019, 0x923F82A4AF194F9B, 0xAB1C5ED5DA6D8118,
    0xD807AA98A3030242, 0x12835B0145706FBE, 0x243185BE4EE4B28C, 0x550C7DC3D5FFB4E2,
    0x72BE5D74F27B896F, 0x80DEB1FE3B1696B1, 0x9BDC06A725C71235, 0xC19BF174CF692694,
    0xE49B69C19EF14AD2, 0xEFBE4786384F25E3, 0x0FC19DC68B8CD5B5, 0x240CA1CC77AC9C65,
    0x2DE92C6F592B0275, 0x4A7484AA6EA6E483, 0x5CB0A9DCBD41FBD4, 0x76F988DA831153B5,
    0x983E5152EE66DFAB, 0xA831C66D2DB43210, 0xB00327C898FB213F, 0xBF597FC7BEEF0EE4,
    0xC6E00BF33DA88FC2, 0xD5A79147930AA725, 0x06CA6351E003826F, 0x142929670A0E6E70,
    0x27B70A8546D22FFC, 0x2E1B21385C26C926, 0x4D2C6DFC5AC42AED, 0x53380D139D95B3DF,
    0x650A73548BAF63DE, 0x766A0ABB3C77B2A8, 0x81C2C92E47EDAEE6, 0x92722C851482353B,
    0xA2BFE8A14CF10364, 0xA81A664BBC423001, 0xC24B8B70D0F89791, 0xC76C51A30654BE30,
    0xD192E819D6EF5218, 0xD69906245565A910, 0xF40E35855771202A, 0x106AA07032BBD1B8,
    0x19A4C116B8D2D0C8, 0x1E376C085141AB53, 0x2748774CDF8EEB99, 0x34B0BCB5E19B48A8,
    0x391C0CB3C5C95A63, 0x4ED8AA4AE3418ACB, 0x5B9CCA4F7763E373, 0x682E6FF3D6B2B8A3,
    0x748F82EE5DEFB2FC, 0x78A5636F43172F60, 0x84C87814A1F0AB72, 0x8CC702081A6439EC,
    0x90BEFFFA23631E28, 0xA4506CEBDE82BDE9, 0xBEF9A3F7B2C67915, 0xC67178F2E372532B,
    0xCA273ECEEA26619C, 0xD186B8C721C0C207, 0xEADA7DD6CDE0EB1E, 0xF57D4F7FEE6ED178,
    0x06F067AA72176FBA, 0x0A637DC5A2C898A6, 0x113F9804BEF90DAE, 0x1B710B35131C471B,
    0x28DB77F523047D84, 0x32CAAB7B40C72493, 0x3C9EBE0A15C9BEBC, 0x431D67C49C100D4C,
    0x4CC5D4BECB3E42B6, 0x597F299CFC657E2A, 0x5FCB6FAB3AD6FAEC, 0x6C44198C4A475817,
]
SM3_T = [
    0x79CC4519, 0xF3988A32, 0xE7311465, 0xCE6228CB, 0x9CC45197, 0x3988A32F, 0x7311465E, 0xE6228CBC,
    0xCC451979, 0x988A32F3, 0x311465E7, 0x6228CBCE, 0xC451979C, 0x88A32F39, 0x11465E73, 0x228CBCE6,
    0x9D8A7A87, 0x3B14F50F, 0x7629EA1E, 0xEC53D43C, 0xD8A7A879, 0xB14F50F3, 0x629EA1E7, 0xC53D43CE,
    0x8A7A879D, 0x14F50F3B, 0x29EA1E76, 0x53D43CEC, 0xA7A879D8, 0x4F50F3B1, 0x9EA1E762, 0x3D43CEC5,
    0x7A879D8A, 0xF50F3B14, 0xEA1E7629, 0xD43CEC53, 0xA879D8A7, 0x50F3B14F, 0xA1E7629E, 0x43CEC53D,
    0x879D8A7A, 0x0F3B14F5, 0x1E7629EA, 0x3CEC53D4, 0x79D8A7A8, 0xF3B14F50, 0xE7629EA1, 0xCEC53D43,
    0x9D8A7A87, 0x3B14F50F, 0x7629EA1E, 0xEC53D43C, 0xD8A7A879, 0xB14F50F3, 0x629EA1E7, 0xC53D43CE,
    0x8A7A879D, 0x14F50F3B, 0x29EA1E76, 0x53D43CEC, 0xA7A879D8, 0x4F50F3B1, 0x9EA1E762, 0x3D43CEC5,
]
B2_IV = [
    0x6A09E667F3BCC908, 0xBB67AE8584CAA73B, 0x3C6EF372FE94F82B, 0xA54FF53A5F1D36F1,
    0x510E527FADE682D1, 0x9B05688C2B3E6C1F, 0x1F83D9ABFB41BD6B, 0x5BE0CD19137E2179,
]
B2_SIGMA = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15],
    [14, 10, 4, 8, 9, 15, 13, 6, 1, 12, 0, 2, 11, 7, 5, 3],
    [11, 8, 12, 0, 5, 2, 15, 13, 10, 14, 3, 6, 7, 1, 9, 4],
    [7, 9, 3, 1, 13, 12, 11, 14, 2, 6, 5, 10, 4, 0, 15, 8],
    [9, 0, 5, 7, 2, 4, 10, 15, 14, 1, 11, 12, 6, 8, 3, 13],
    [2, 12, 6, 10, 0, 11, 8, 3, 4, 13, 7, 5, 15, 14, 1, 9],
    [12, 5, 1, 15, 14, 13, 4, 10, 0, 7, 6, 3, 9, 2, 8, 11],
    [13, 11, 7, 14, 12, 1, 3, 9, 5, 0, 15, 4, 8, 6, 2, 10],
    [6, 15, 14, 9, 11, 3, 0, 8, 12, 2, 13, 7, 1, 4, 10, 5],
    [10, 2, 8, 4, 7, 6, 1, 5, 15, 11, 9, 14, 3, 12, 13, 0],
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15],
    [14, 10, 4, 8, 9, 15, 13, 6, 1, 12, 0, 2, 11, 7, 5, 3],
]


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

    def startup(self) -> None:
        a = self.a
        a.pop(RBX, "pop argc")
        a.mov_rr(R12, RSP, "argv")
        a.and_ri(RSP, -16)
        a.sub_ri(RSP, FRAME)
        a.mov_rr(R15, RSP, "frame")
        a.store64(R15, RBX, F_ARGC)
        a.store64(R15, R12, F_ARGV)
        a.xor32(RAX)
        for off in (
            F_STATUS, F_FLAGS, F_NFILES, F_MISFMT, F_MISMATCH, F_OPENFAIL,
            F_PROPER, F_MATCHED, F_BSDREV, F_COL,
        ):
            a.store64(R15, RAX, off)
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

    def write_all(self, fd: int = 1) -> None:
        """Write rdx bytes from rsi to fd. Sets F_STATUS=1 on failure."""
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
        self.write_all(fd)

    def write_cstr(self, ptr_reg, fd: int = 1) -> None:
        self.a.mov_rr(RSI, ptr_reg)
        self.strlen_rsi_rdx()
        self.a.mov_rr(RSI, ptr_reg)
        self.write_all(fd)

    def write_prog(self, fd: int = 2) -> None:
        self.a.load64(RSI, R15, F_PROG)
        self.write_cstr(RSI, fd)
        self.write_label("colon_sp", 2, fd)

    def try_help(self) -> None:
        self.write_label("try_a", 5, 2)
        self.a.load64(RSI, R15, F_PROG)
        self.write_cstr(RSI, 2)
        self.write_label("try_b", 31, 2)

    def streq(self, yes: str, no: str) -> None:
        """rsi and rdi C strings."""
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

    def prefix_of(self, arg, name: str, yes: str, no: str) -> None:
        """Jump yes if C string arg is a non-empty prefix of name, or equal."""
        a = self.a
        loop, ok = self.u("pf"), self.u("pfo")
        a.mov_rr(R8, arg)
        a.lea_rip(R9, name)
        a.load8(RAX, R8)
        a.test_rr(RAX, RAX)
        a.jz(no)
        a.label(loop)
        a.load8(RAX, R8)
        a.test_rr(RAX, RAX)
        a.jz(ok)
        a.load8(RCX, R9)
        a.cmp_rr(RAX, RCX)
        a.jne(no)
        a.inc(R8)
        a.inc(R9)
        a.jmp(loop)
        a.label(ok)
        a.jmp(yes)

    def argv_i(self, idx_reg, dst) -> None:
        a = self.a
        a.load64(R12, R15, F_ARGV)
        a.mov_rr(RAX, idx_reg)
        a.shl_ri(RAX, 3)
        a.add_rr(RAX, R12)
        a.load64(dst, RAX)

    def flag_set(self, bit: int) -> None:
        a = self.a
        a.load64(RAX, R15, F_FLAGS)
        a.or_ri(RAX, bit)
        a.store64(R15, RAX, F_FLAGS)

    def flag_test(self, bit: int, yes: str, no: str) -> None:
        a = self.a
        a.load64(RAX, R15, F_FLAGS)
        a.mov_ri(RCX, bit)
        a.and_rr(RAX, RCX)
        a.jnz(yes)
        a.jmp(no)

    def bswap32(self, reg, tmp=None) -> None:
        a = self.a
        if tmp is None:
            tmp = RDX if reg == RCX else RCX
        # 6-op endian swap of low 32 bits using ror/rol (bswap is disallowed in module-v1).
        a.mov32_rr(tmp, reg)
        a.and32_ri(reg, 0x00FF00FF)
        a.ror32_ri(reg, 8)
        a.and32_ri(tmp, 0xFF00FF00)
        a.rol32_ri(tmp, 8)
        a.or32_rr(reg, tmp)

    def bswap64(self, reg, tmp1=RCX, tmp2=RDX) -> None:
        a = self.a
        a.mov32_rr(tmp2, reg)
        a.shr_ri(reg, 32)
        self.bswap32(tmp2, tmp1)
        self.bswap32(reg, tmp1)
        a.shl_ri(tmp2, 32)
        a.or_rr(reg, tmp2)

    def load_be64(self, dst, base, disp: int = 0, tmp1=RCX, tmp2=RDX) -> None:
        a = self.a
        a.load32(dst, base, disp)
        a.load32(tmp2, base, disp + 4)
        self.bswap32(dst, tmp1)
        self.bswap32(tmp2, tmp1)
        a.shl_ri(dst, 32)
        a.or_rr(dst, tmp2)

    def memcpy_rsi_rdi_rcx(self) -> None:
        a = self.a
        l8, l1, done = self.u("mc8"), self.u("mc1"), self.u("mcd")
        a.label(l8)
        a.cmp_ri(RCX, 8)
        a.jb(l1)
        a.load64(RAX, RSI)
        a.store64(RDI, RAX)
        a.add_ri(RSI, 8)
        a.add_ri(RDI, 8)
        a.sub_ri(RCX, 8)
        a.jmp(l8)
        a.label(l1)
        a.test_rr(RCX, RCX)
        a.jz(done)
        a.load8(RAX, RSI)
        a.store8_r(RDI, RAX)
        a.inc(RSI)
        a.inc(RDI)
        a.dec(RCX)
        a.jmp(l1)
        a.label(done)

    def memset_rdi_al_rcx(self) -> None:
        a = self.a
        loop, done = self.u("ms"), self.u("msd")
        a.label(loop)
        a.test_rr(RCX, RCX)
        a.jz(done)
        a.store8_r(RDI, RAX)
        a.inc(RDI)
        a.dec(RCX)
        a.jmp(loop)
        a.label(done)

    def load_u32_table(self, off: int, values: list[int]) -> None:
        a = self.a
        for i, v in enumerate(values):
            a.mov32_ri(RAX, v)
            a.store32(R15, RAX, off + i * 4)

    def load_u64_table(self, off: int, values: list[int]) -> None:
        a = self.a
        for i, v in enumerate(values):
            a.mov_ri(RAX, v)
            a.store64(R15, RAX, off + i * 8)

    def finish(self, intent: str) -> None:
        finish_image(self.name, self.s, self.a, sorted(self.sys), intent, UTILS)


def common_strings(g: G, help_txt: bytes, ver: bytes) -> None:
    g.ver_len = g.add("ver", ver)
    g.help_len = g.add("help", help_txt)
    g.addz("opt_help", "--help")
    g.addz("opt_ver", "--version")
    g.add("colon_sp", b": ")
    g.add("try_a", b"Try '")
    g.add("try_b", b" --help' for more information.\n")
    g.add("nl", b"\n")
    g.add("sp", b" ")
    g.add("hexdig", b"0123456789abcdef")
    g.add("enoent", b"No such file or directory")
    g.add("eacces", b"Permission denied")
    g.add("eisdir", b"Is a directory")
    g.add("eio", b"Input/output error")
    g.addz("stdin_name", "-")
    g.add("stdin_label", b"standard input")
    g.add("ok_sfx", b": OK\n")
    g.add("fail_sfx", b": FAILED\n")
    g.add("fail_open", b": FAILED open or read\n")
    g.add("q1", b"'")
    g.add("warn_misfmt1", b"WARNING: 1 line is improperly formatted\n")
    g.add("warn_misfmt_a", b"WARNING: ")
    g.add("warn_misfmt_b", b" lines are improperly formatted\n")
    g.add("warn_mis1", b"WARNING: 1 computed checksum did NOT match\n")
    g.add("warn_mis_b", b" computed checksums did NOT match\n")
    g.add("warn_open1", b"WARNING: 1 listed file could not be read\n")
    g.add("warn_open_b", b" listed files could not be read\n")
    g.add("no_proper_a", b": no properly formatted checksum lines found\n")
    g.add("no_verified", b": no file was verified\n")
    g.add("improper_a", b": ")
    g.add("improper_b", b": improperly formatted ")
    g.add("improper_c", b" checksum line\n")
    g.add("only_check_ignore", b"the --ignore-missing option is meaningful only when verifying checksums\n")
    g.add("only_check_quiet", b"the --quiet option is meaningful only when verifying checksums\n")
    g.add("only_check_status", b"the --status option is meaningful only when verifying checksums\n")
    g.add("only_check_strict", b"the --strict option is meaningful only when verifying checksums\n")
    g.add("only_check_warn", b"the --warn option is meaningful only when verifying checksums\n")
    g.add("tag_check", b"the --tag option is meaningless when verifying checksums\n")
    g.add("bin_check", b"the --binary and --text options are meaningless when verifying checksums\n")
    g.add("zero_check", b"the --zero option is not supported when verifying checksums\n")
    g.add("tag_text", b"--tag does not support --text mode\n")
    g.add("tag_text_ck", b"--text mode is only supported with --untagged\n")

