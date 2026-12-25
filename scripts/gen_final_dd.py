#!/usr/bin/env python3
"""Generate ZeroLang dd."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gen_em_common import (
    EM, EM_VSP, F_ARGC, F_ARGV, F_ENVP, F_PROG, F_STATUS, FRAME,
    MAP_ANON, MAP_PRIVATE, PROT_RW, help_ver,
)
from hexasm import (
    AT_FDCWD, F_GETFL, F_SETFL, O_APPEND, O_CREAT, O_DIRECTORY, O_NONBLOCK,
    O_RDONLY, O_RDWR, O_TRUNC, O_WRONLY,
    RAX, RBX, RCX, RDI, RDX, RSI, RSP, R8, R9, R10, R11, R12, R13, R14, R15,
    SYS_CLOSE, SYS_FCNTL, SYS_FDATASYNC, SYS_FSTAT, SYS_FSYNC, SYS_LSEEK,
    SYS_MMAP, SYS_OPENAT, SYS_READ, SYS_RT_SIGPROCMASK, SYS_WRITE,
)

SYS_FTRUNCATE = 77
SYS_CLOCK_GETTIME = 228
CLOCK_MONOTONIC = 1

O_EXCL = 0x80
O_NOCTTY = 0x100
O_DSYNC = 0x1000
O_NOFOLLOW = 0x20000
O_NOATIME = 0x40000
O_SYNC = 0x101000

SEEK_CUR = 1
SEEK_END = 2

ST_MODE = 24
ST_SIZE = 48
S_IFMT = 0xF000
S_IFDIR = 0x4000
S_IFREG = 0x8000

# Status levels
STATUS_DEFAULT = 0
STATUS_NOXFER = 1
STATUS_NONE = 2
STATUS_PROGRESS = 3

# Frame layout for dd (within FRAME = 0x28000; EM_VSP sits at 0x27000)
# Scratch buffers in low frame:
#   0x0100..0x017F: number print buffer
#   0x0180..0x01DF: human_readable / xfer print buffer
#   0x01E0..0x01FF: 2-byte swab pair / timespec / sigmask scratch
#   0x0200..0x02FF: flag token buffer
#   0x0300..0x03FF: 256-byte translation table (D_TRANS)
#   0x0400..0x04FF: struct stat buffer (D_STAT, 144 bytes)
D_SWAB_TMP = 0x01E0
D_TS = 0x01E8
D_TOK = 0x0200
D_TRANS = 0x0300
D_STAT = 0x0400

D_IF_PATH = 0x24100
D_OF_PATH = 0x24108
D_IF_NAME = 0x24110
D_OF_NAME = 0x24118
D_IBS = 0x24120
D_OBS = 0x24128
D_BS = 0x24130
D_CBS = 0x24138
D_SKIP = 0x24140
D_SEEK = 0x24148
D_COUNT = 0x24150
D_HAS_COUNT = 0x24158
D_CONV = 0x24160
D_IFLAG = 0x24168
D_OFLAG = 0x24170
D_STATUS = 0x24178
D_IFD = 0x24180
D_OFD = 0x24188
D_IBUF = 0x24190
D_OBUF = 0x24198
D_OBUF_N = 0x241A0
D_RFULL = 0x241A8
D_RPART = 0x241B0
D_WFULL = 0x241B8
D_WPART = 0x241C0
D_BYTES = 0x241C8
D_TRUNC = 0x241D0
D_SKIP_B = 0x241D8
D_SEEK_B = 0x241E0
D_COUNT_B = 0x241E8
D_HAD_B = 0x241F0
D_CUR_VAL = 0x241F8
D_SAW_DDASH = 0x24200
D_SKIP_REC = 0x24208
D_SKIP_REM = 0x24210
D_SEEK_REC = 0x24218
D_SEEK_REM = 0x24220
D_MAX_REC = 0x24228
D_MAX_REM = 0x24230
D_NEED_TRANS = 0x24238
D_NL_CHAR = 0x24240
D_SP_CHAR = 0x24248
D_IN_SEEKABLE = 0x24250
D_IN_OFF0 = 0x24258
D_SAVED_BYTE = 0x24260
D_COL = 0x24268
D_PEND_SP = 0x24270
D_LAST_SPARSE = 0x24278
D_START_NS = 0x24280
D_NEXT_NS = 0x24288
D_PROG_PRINTED = 0x24290
D_PN_ZERO = 0x24298
D_PN_OVF = 0x242A0
D_PN_0X = 0x242A8
D_FEED_ERR = 0x242B0

# conv bitmask
CONV_ASCII = 1 << 0
CONV_EBCDIC = 1 << 1
CONV_IBM = 1 << 2
CONV_BLOCK = 1 << 3
CONV_UNBLOCK = 1 << 4
CONV_LCASE = 1 << 5
CONV_UCASE = 1 << 6
CONV_SWAB = 1 << 7
CONV_NOERROR = 1 << 8
CONV_NOTRUNC = 1 << 9
CONV_SYNC = 1 << 10
CONV_TWOBUFS = 1 << 11
CONV_NOCREAT = 1 << 12
CONV_EXCL = 1 << 13
CONV_FDATASYNC = 1 << 14
CONV_FSYNC = 1 << 15
CONV_SPARSE = 1 << 16

# shared flag bitmask (for D_IFLAG and D_OFLAG)
FLAG_APPEND = 1 << 0
FLAG_DIRECT = 1 << 1
FLAG_DIRECTORY = 1 << 2
FLAG_DSYNC = 1 << 3
FLAG_SYNC = 1 << 4
FLAG_FULLBLOCK = 1 << 5
FLAG_NONBLOCK = 1 << 6
FLAG_NOATIME = 1 << 7
FLAG_NOCACHE = 1 << 8
FLAG_NOCTTY = 1 << 9
FLAG_NOFOLLOW = 1 << 10
FLAG_COUNT_BYTES = 1 << 11
FLAG_SKIP_BYTES = 1 << 12
FLAG_SEEK_BYTES = 1 << 13

# Standard POSIX 1003.1-2013 translation tables (from GNU coreutils src/dd.c)
ASCII_TO_EBCDIC = bytes([
    0o000, 0o001, 0o002, 0o003, 0o067, 0o055, 0o056, 0o057,
    0o026, 0o005, 0o045, 0o013, 0o014, 0o015, 0o016, 0o017,
    0o020, 0o021, 0o022, 0o023, 0o074, 0o075, 0o062, 0o046,
    0o030, 0o031, 0o077, 0o047, 0o034, 0o035, 0o036, 0o037,
    0o100, 0o132, 0o177, 0o173, 0o133, 0o154, 0o120, 0o175,
    0o115, 0o135, 0o134, 0o116, 0o153, 0o140, 0o113, 0o141,
    0o360, 0o361, 0o362, 0o363, 0o364, 0o365, 0o366, 0o367,
    0o370, 0o371, 0o172, 0o136, 0o114, 0o176, 0o156, 0o157,
    0o174, 0o301, 0o302, 0o303, 0o304, 0o305, 0o306, 0o307,
    0o310, 0o311, 0o321, 0o322, 0o323, 0o324, 0o325, 0o326,
    0o327, 0o330, 0o331, 0o342, 0o343, 0o344, 0o345, 0o346,
    0o347, 0o350, 0o351, 0o255, 0o340, 0o275, 0o232, 0o155,
    0o171, 0o201, 0o202, 0o203, 0o204, 0o205, 0o206, 0o207,
    0o210, 0o211, 0o221, 0o222, 0o223, 0o224, 0o225, 0o226,
    0o227, 0o230, 0o231, 0o242, 0o243, 0o244, 0o245, 0o246,
    0o247, 0o250, 0o251, 0o300, 0o117, 0o320, 0o137, 0o007,
    0o040, 0o041, 0o042, 0o043, 0o044, 0o025, 0o006, 0o027,
    0o050, 0o051, 0o052, 0o053, 0o054, 0o011, 0o012, 0o033,
    0o060, 0o061, 0o032, 0o063, 0o064, 0o065, 0o066, 0o010,
    0o070, 0o071, 0o072, 0o073, 0o004, 0o024, 0o076, 0o341,
    0o101, 0o102, 0o103, 0o104, 0o105, 0o106, 0o107, 0o110,
    0o111, 0o121, 0o122, 0o123, 0o124, 0o125, 0o126, 0o127,
    0o130, 0o131, 0o142, 0o143, 0o144, 0o145, 0o146, 0o147,
    0o150, 0o151, 0o160, 0o161, 0o162, 0o163, 0o164, 0o165,
    0o166, 0o167, 0o170, 0o200, 0o212, 0o213, 0o214, 0o215,
    0o216, 0o217, 0o220, 0o152, 0o233, 0o234, 0o235, 0o236,
    0o237, 0o240, 0o252, 0o253, 0o254, 0o112, 0o256, 0o257,
    0o260, 0o261, 0o262, 0o263, 0o264, 0o265, 0o266, 0o267,
    0o270, 0o271, 0o272, 0o273, 0o274, 0o241, 0o276, 0o277,
    0o312, 0o313, 0o314, 0o315, 0o316, 0o317, 0o332, 0o333,
    0o334, 0o335, 0o336, 0o337, 0o352, 0o353, 0o354, 0o355,
    0o356, 0o357, 0o372, 0o373, 0o374, 0o375, 0o376, 0o377,
])

ASCII_TO_IBM = bytes([
    0o000, 0o001, 0o002, 0o003, 0o067, 0o055, 0o056, 0o057,
    0o026, 0o005, 0o045, 0o013, 0o014, 0o015, 0o016, 0o017,
    0o020, 0o021, 0o022, 0o023, 0o074, 0o075, 0o062, 0o046,
    0o030, 0o031, 0o077, 0o047, 0o034, 0o035, 0o036, 0o037,
    0o100, 0o132, 0o177, 0o173, 0o133, 0o154, 0o120, 0o175,
    0o115, 0o135, 0o134, 0o116, 0o153, 0o140, 0o113, 0o141,
    0o360, 0o361, 0o362, 0o363, 0o364, 0o365, 0o366, 0o367,
    0o370, 0o371, 0o172, 0o136, 0o114, 0o176, 0o156, 0o157,
    0o174, 0o301, 0o302, 0o303, 0o304, 0o305, 0o306, 0o307,
    0o310, 0o311, 0o321, 0o322, 0o323, 0o324, 0o325, 0o326,
    0o327, 0o330, 0o331, 0o342, 0o343, 0o344, 0o345, 0o346,
    0o347, 0o350, 0o351, 0o255, 0o340, 0o275, 0o137, 0o155,
    0o171, 0o201, 0o202, 0o203, 0o204, 0o205, 0o206, 0o207,
    0o210, 0o211, 0o221, 0o222, 0o223, 0o224, 0o225, 0o226,
    0o227, 0o230, 0o231, 0o242, 0o243, 0o244, 0o245, 0o246,
    0o247, 0o250, 0o251, 0o300, 0o117, 0o320, 0o241, 0o007,
    0o040, 0o041, 0o042, 0o043, 0o044, 0o025, 0o006, 0o027,
    0o050, 0o051, 0o052, 0o053, 0o054, 0o011, 0o012, 0o033,
    0o060, 0o061, 0o032, 0o063, 0o064, 0o065, 0o066, 0o010,
    0o070, 0o071, 0o072, 0o073, 0o004, 0o024, 0o076, 0o341,
    0o101, 0o102, 0o103, 0o104, 0o105, 0o106, 0o107, 0o110,
    0o111, 0o121, 0o122, 0o123, 0o124, 0o125, 0o126, 0o127,
    0o130, 0o131, 0o142, 0o143, 0o144, 0o145, 0o146, 0o147,
    0o150, 0o151, 0o160, 0o161, 0o162, 0o163, 0o164, 0o165,
    0o166, 0o167, 0o170, 0o200, 0o212, 0o213, 0o214, 0o215,
    0o216, 0o217, 0o220, 0o232, 0o233, 0o234, 0o235, 0o236,
    0o237, 0o240, 0o252, 0o253, 0o254, 0o255, 0o256, 0o257,
    0o260, 0o261, 0o262, 0o263, 0o264, 0o265, 0o266, 0o267,
    0o270, 0o271, 0o272, 0o273, 0o274, 0o275, 0o276, 0o277,
    0o312, 0o313, 0o314, 0o315, 0o316, 0o317, 0o332, 0o333,
    0o334, 0o335, 0o336, 0o337, 0o352, 0o353, 0o354, 0o355,
    0o356, 0o357, 0o372, 0o373, 0o374, 0o375, 0o376, 0o377,
])

EBCDIC_TO_ASCII = bytes([
    0o000, 0o001, 0o002, 0o003, 0o234, 0o011, 0o206, 0o177,
    0o227, 0o215, 0o216, 0o013, 0o014, 0o015, 0o016, 0o017,
    0o020, 0o021, 0o022, 0o023, 0o235, 0o205, 0o010, 0o207,
    0o030, 0o031, 0o222, 0o217, 0o034, 0o035, 0o036, 0o037,
    0o200, 0o201, 0o202, 0o203, 0o204, 0o012, 0o027, 0o033,
    0o210, 0o211, 0o212, 0o213, 0o214, 0o005, 0o006, 0o007,
    0o220, 0o221, 0o026, 0o223, 0o224, 0o225, 0o226, 0o004,
    0o230, 0o231, 0o232, 0o233, 0o024, 0o025, 0o236, 0o032,
    0o040, 0o240, 0o241, 0o242, 0o243, 0o244, 0o245, 0o246,
    0o247, 0o250, 0o325, 0o056, 0o074, 0o050, 0o053, 0o174,
    0o046, 0o251, 0o252, 0o253, 0o254, 0o255, 0o256, 0o257,
    0o260, 0o261, 0o041, 0o044, 0o052, 0o051, 0o073, 0o176,
    0o055, 0o057, 0o262, 0o263, 0o264, 0o265, 0o266, 0o267,
    0o270, 0o271, 0o313, 0o054, 0o045, 0o137, 0o076, 0o077,
    0o272, 0o273, 0o274, 0o275, 0o276, 0o277, 0o300, 0o301,
    0o302, 0o140, 0o072, 0o043, 0o100, 0o047, 0o075, 0o042,
    0o303, 0o141, 0o142, 0o143, 0o144, 0o145, 0o146, 0o147,
    0o150, 0o151, 0o304, 0o305, 0o306, 0o307, 0o310, 0o311,
    0o312, 0o152, 0o153, 0o154, 0o155, 0o156, 0o157, 0o160,
    0o161, 0o162, 0o136, 0o314, 0o315, 0o316, 0o317, 0o320,
    0o321, 0o345, 0o163, 0o164, 0o165, 0o166, 0o167, 0o170,
    0o171, 0o172, 0o322, 0o323, 0o324, 0o133, 0o326, 0o327,
    0o330, 0o331, 0o332, 0o333, 0o334, 0o335, 0o336, 0o337,
    0o340, 0o341, 0o342, 0o343, 0o344, 0o135, 0o346, 0o347,
    0o173, 0o101, 0o102, 0o103, 0o104, 0o105, 0o106, 0o107,
    0o110, 0o111, 0o350, 0o351, 0o352, 0o353, 0o354, 0o355,
    0o175, 0o112, 0o113, 0o114, 0o115, 0o116, 0o117, 0o120,
    0o121, 0o122, 0o356, 0o357, 0o360, 0o361, 0o362, 0o363,
    0o134, 0o237, 0o123, 0o124, 0o125, 0o126, 0o127, 0o130,
    0o131, 0o132, 0o364, 0o365, 0o366, 0o367, 0o370, 0o371,
    0o060, 0o061, 0o062, 0o063, 0o064, 0o065, 0o066, 0o067,
    0o070, 0o071, 0o372, 0o373, 0o374, 0o375, 0o376, 0o377,
])

assert len(ASCII_TO_EBCDIC) == 256
assert len(ASCII_TO_IBM) == 256
assert len(EBCDIC_TO_ASCII) == 256


def dd_startup(g: EM) -> None:
    """Initialize stack frame WITHOUT eager heap mmap so ulimit -v tests pass."""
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
    a.store64(R15, RAX, EM_VSP)
    a.load64(RDI, R12, 0)
    g.progname(RDI, RAX)
    a.store64(R15, RAX, F_PROG)


def emit_dd() -> None:
    g = EM("dd")
    help_txt, ver = help_ver("dd", "[OPERAND]...")
    g.add_common_strings(help_txt, ver)

    # Translation tables in rodata
    g.add("tbl_a2e", ASCII_TO_EBCDIC)
    g.add("tbl_a2i", ASCII_TO_IBM)
    g.add("tbl_e2a", EBCDIC_TO_ASCII)
    g.add("unit_letters", b"?KMGTPE")

    g.addz("opt_ddash", "--")
    g.addz("env_posix", "POSIXLY_CORRECT")
    g.addz("s_stdin", "standard input")
    g.addz("s_stdout", "standard output")

    # Operand prefixes
    g.addz("k_if", "if=")
    g.addz("k_of", "of=")
    g.addz("k_ibs", "ibs=")
    g.addz("k_obs", "obs=")
    g.addz("k_bs", "bs=")
    g.addz("k_cbs", "cbs=")
    g.addz("k_skip", "skip=")
    g.addz("k_iseek", "iseek=")
    g.addz("k_seek", "seek=")
    g.addz("k_oseek", "oseek=")
    g.addz("k_count", "count=")
    g.addz("k_conv", "conv=")
    g.addz("k_iflag", "iflag=")
    g.addz("k_oflag", "oflag=")
    g.addz("k_status", "status=")

    # conv names
    g.addz("c_ascii", "ascii")
    g.addz("c_ebcdic", "ebcdic")
    g.addz("c_ibm", "ibm")
    g.addz("c_block", "block")
    g.addz("c_unblock", "unblock")
    g.addz("c_lcase", "lcase")
    g.addz("c_ucase", "ucase")
    g.addz("c_sparse", "sparse")
    g.addz("c_swab", "swab")
    g.addz("c_noerror", "noerror")
    g.addz("c_nocreat", "nocreat")
    g.addz("c_excl", "excl")
    g.addz("c_notrunc", "notrunc")
    g.addz("c_sync", "sync")
    g.addz("c_fdatasync", "fdatasync")
    g.addz("c_fsync", "fsync")

    # flag names (Linux-supported GNU dd flags)
    g.addz("f_append", "append")
    g.addz("f_direct", "direct")
    g.addz("f_directory", "directory")
    g.addz("f_dsync", "dsync")
    g.addz("f_sync", "sync")
    g.addz("f_fullblock", "fullblock")
    g.addz("f_nonblock", "nonblock")
    g.addz("f_noatime", "noatime")
    g.addz("f_nocache", "nocache")
    g.addz("f_noctty", "noctty")
    g.addz("f_nofollow", "nofollow")
    g.addz("f_count_bytes", "count_bytes")
    g.addz("f_skip_bytes", "skip_bytes")
    g.addz("f_seek_bytes", "seek_bytes")

    # status values
    g.addz("s_none", "none")
    g.addz("s_noxfer", "noxfer")
    g.addz("s_progress", "progress")

    # diagnostics & stats strings
    g.addz("err_unrec", "unrecognized operand '")
    g.addz("err_invnum", "invalid number: '")
    g.addz("err_invconv", "invalid conversion: '")
    g.addz("err_inviflag", "invalid input flag: '")
    g.addz("err_invoflag", "invalid output flag: '")
    g.addz("err_invstat", "invalid status level: '")
    g.addz("err_open", "failed to open '")
    g.addz("err_flags", "setting flags for '")
    g.addz("err_read", "error reading '")
    g.addz("err_write", "error writing '")
    g.addz("err_oom", "memory exhausted\n")
    g.addz("err_aei", "cannot combine any two of {ascii,ebcdic,ibm}\n")
    g.addz("err_bu", "cannot combine block and unblock\n")
    g.addz("err_lu", "cannot combine lcase and ucase\n")
    g.addz("err_en", "cannot combine excl and nocreat\n")
    g.addz("err_dn", "cannot combine direct and nocache\n")
    g.addz("err_nocache", "failed to discard cache for: '")
    g.addz("err_ftrunc", "failed to truncate output file\n")
    g.addz("err_fsync", "fsync failed\n")
    g.addz("warn_0x", "warning: '0x' is a zero multiplier; use '00x' if that is intended\n")
    g.addz("sq_only", "'")
    g.addz("sq_nl", "'\n")
    g.addz("cannot_skip_off", "': cannot skip to specified offset\n")
    g.addz("cannot_skip_einval", "': cannot skip: Invalid argument\n")
    g.addz("cannot_seek_einval", "': cannot seek: Invalid argument\n")
    g.addz("plus", "+")
    g.addz("cr_only", "\r")
    g.addz("rec_in", " records in\n")
    g.addz("rec_out", " records out\n")
    g.addz("trunc_1", " truncated record\n")
    g.addz("trunc_n", " truncated records\n")
    g.addz("st_byte_c", " byte copied, ")
    g.addz("st_bytes_c", " bytes copied, ")
    g.addz("st_bytes_p", " bytes (")
    g.addz("st_comma_sp", ", ")
    g.addz("st_p_cop", ") copied, ")
    g.addz("st_s_comma", " s, ")
    g.addz("st_slash_s", "/s")
    g.addz("st_inf_bps", "Infinity B/s")

    dd_startup(g)
    a = g.a

    # Block SIGUSR1 (signal 10) unless POSIXLY_CORRECT is set, so SIGUSR1
    # never terminates dd.
    a.lea_rip(RSI, "env_posix")
    a.call("rt_getenv")
    a.test_rr(RAX, RAX)
    a.jnz("dd_no_sigusr1")
    a.lea_base_disp(RDI, R15, D_SWAB_TMP)
    a.mov_ri(RAX, 1 << 9)  # bit for signal 10 (SIGUSR1)
    a.store64(RDI, RAX, 0)
    a.mov_ri32(RAX, SYS_RT_SIGPROCMASK)
    g.sys.add("rt_sigprocmask")
    a.xor32(RDI)  # SIG_BLOCK
    a.lea_base_disp(RSI, R15, D_SWAB_TMP)
    a.xor32(RDX)
    a.mov_ri32(R10, 8)
    a.syscall("rt_sigprocmask")
    a.label("dd_no_sigusr1")

    # Initialize defaults
    a.xor32(RAX)
    for slot in (
        D_IF_PATH, D_OF_PATH, D_BS, D_CBS, D_SKIP, D_SEEK, D_COUNT,
        D_HAS_COUNT, D_CONV, D_IFLAG, D_OFLAG, D_STATUS, D_IFD,
        D_IBUF, D_OBUF, D_OBUF_N, D_RFULL, D_RPART, D_WFULL, D_WPART,
        D_BYTES, D_TRUNC, D_SKIP_B, D_SEEK_B, D_COUNT_B, D_SAW_DDASH,
        D_SKIP_REC, D_SKIP_REM, D_SEEK_REC, D_SEEK_REM, D_MAX_REC, D_MAX_REM,
        D_NEED_TRANS, D_IN_SEEKABLE, D_IN_OFF0, D_COL, D_PEND_SP,
        D_LAST_SPARSE, D_START_NS, D_NEXT_NS, D_PROG_PRINTED, D_FEED_ERR,
    ):
        a.store64(R15, RAX, slot)

    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, D_OFD)
    a.mov_ri(RAX, 512)
    a.store64(R15, RAX, D_IBS)
    a.store64(R15, RAX, D_OBS)
    a.mov_ri(RAX, -1)
    a.store64(R15, RAX, D_SAVED_BYTE)
    a.lea_rip(RAX, "s_stdin")
    a.store64(R15, RAX, D_IF_NAME)
    a.lea_rip(RAX, "s_stdout")
    a.store64(R15, RAX, D_OF_NAME)

    # Parse argv[1..argc-1]
    a.mov_ri(R12, 1)
    a.label("dd_arg_loop")
    a.load64(RAX, R15, F_ARGC)
    a.cmp_rr(R12, RAX)
    a.jge("dd_args_done")
    a.mov_rr(RCX, R12)
    a.call("rt_argv")
    a.mov_rr(R13, RAX)  # current arg

    # Before '--', recognize '--', '--help', '--version'
    a.load64(RAX, R15, D_SAW_DDASH)
    a.test_rr(RAX, RAX)
    a.jnz("dd_chk_operands")

    a.mov_rr(RSI, R13)
    a.lea_rip(RDI, "opt_ddash")
    a.call("rt_streq")
    a.test_rr(RAX, RAX)
    a.jz("dd_chk_help")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, D_SAW_DDASH)
    a.jmp("dd_arg_next")

    a.label("dd_chk_help")
    a.mov_rr(RSI, R13)
    a.lea_rip(RDI, "opt_help")
    a.call("rt_streq")
    a.test_rr(RAX, RAX)
    a.jz("dd_chk_ver")
    a.lea_rip(RSI, "help")
    a.mov_ri(RDX, g.help_len)
    a.mov_ri(RDI, 1)
    a.call("rt_write")
    a.load64(RAX, R15, F_STATUS)
    a.test_rr(RAX, RAX)
    a.jnz("dd_exit1")
    g.exit_(0)

    a.label("dd_chk_ver")
    a.mov_rr(RSI, R13)
    a.lea_rip(RDI, "opt_ver")
    a.call("rt_streq")
    a.test_rr(RAX, RAX)
    a.jz("dd_chk_operands")
    a.lea_rip(RSI, "ver")
    a.mov_ri(RDX, g.ver_len)
    a.mov_ri(RDI, 1)
    a.call("rt_write")
    a.load64(RAX, R15, F_STATUS)
    a.test_rr(RAX, RAX)
    a.jnz("dd_exit1")
    g.exit_(0)

    a.label("dd_chk_operands")
    def check_pref(key_lbl: str, handler_lbl: str):
        a.mov_rr(RSI, R13)
        a.lea_rip(RDI, key_lbl)
        a.call("dd_startswith")
        a.test_rr(RAX, RAX)
        a.jnz(handler_lbl)

    check_pref("k_if", "dd_p_if")
    check_pref("k_of", "dd_p_of")
    check_pref("k_ibs", "dd_p_ibs")
    check_pref("k_obs", "dd_p_obs")
    check_pref("k_bs", "dd_p_bs")
    check_pref("k_cbs", "dd_p_cbs")
    check_pref("k_skip", "dd_p_skip")
    check_pref("k_iseek", "dd_p_skip")
    check_pref("k_seek", "dd_p_seek")
    check_pref("k_oseek", "dd_p_seek")
    check_pref("k_count", "dd_p_count")
    check_pref("k_conv", "dd_p_conv")
    check_pref("k_iflag", "dd_p_iflag")
    check_pref("k_oflag", "dd_p_oflag")
    check_pref("k_status", "dd_p_status")

    # Unrecognized operand
    a.call("rt_err_prog")
    a.lea_rip(RSI, "err_unrec")
    a.call("rt_eputs")
    a.mov_rr(RSI, R13)
    a.call("rt_eputs")
    a.lea_rip(RSI, "sq_nl")
    a.call("rt_eputs")
    g.exit_(1)

    a.label("dd_p_if")
    a.store64(R15, RAX, D_IF_PATH)
    a.jmp("dd_arg_next")

    a.label("dd_p_of")
    a.store64(R15, RAX, D_OF_PATH)
    a.jmp("dd_arg_next")

    a.label("dd_p_ibs")
    a.store64(R15, RAX, D_CUR_VAL)
    a.mov_rr(RSI, RAX)
    a.call("dd_parse_num")
    a.test_rr(RDX, RDX)
    a.jz("dd_bad_num")
    a.test_rr(RAX, RAX)
    a.jz("dd_bad_num")
    a.store64(R15, RAX, D_IBS)
    a.jmp("dd_arg_next")

    a.label("dd_p_obs")
    a.store64(R15, RAX, D_CUR_VAL)
    a.mov_rr(RSI, RAX)
    a.call("dd_parse_num")
    a.test_rr(RDX, RDX)
    a.jz("dd_bad_num")
    a.test_rr(RAX, RAX)
    a.jz("dd_bad_num")
    a.store64(R15, RAX, D_OBS)
    a.jmp("dd_arg_next")

    a.label("dd_p_bs")
    a.store64(R15, RAX, D_CUR_VAL)
    a.mov_rr(RSI, RAX)
    a.call("dd_parse_num")
    a.test_rr(RDX, RDX)
    a.jz("dd_bad_num")
    a.test_rr(RAX, RAX)
    a.jz("dd_bad_num")
    a.store64(R15, RAX, D_BS)
    a.jmp("dd_arg_next")

    a.label("dd_p_cbs")
    a.store64(R15, RAX, D_CUR_VAL)
    a.mov_rr(RSI, RAX)
    a.call("dd_parse_num")
    a.test_rr(RDX, RDX)
    a.jz("dd_bad_num")
    a.test_rr(RAX, RAX)
    a.jz("dd_bad_num")
    a.store64(R15, RAX, D_CBS)
    a.jmp("dd_arg_next")

    a.label("dd_p_skip")
    a.store64(R15, RAX, D_CUR_VAL)
    a.mov_rr(RSI, RAX)
    a.call("dd_parse_num")
    a.test_rr(RDX, RDX)
    a.jz("dd_bad_num")
    a.store64(R15, RAX, D_SKIP)
    a.load64(RCX, R15, D_HAD_B)
    a.store64(R15, RCX, D_SKIP_B)
    a.jmp("dd_arg_next")

    a.label("dd_p_seek")
    a.store64(R15, RAX, D_CUR_VAL)
    a.mov_rr(RSI, RAX)
    a.call("dd_parse_num")
    a.test_rr(RDX, RDX)
    a.jz("dd_bad_num")
    a.store64(R15, RAX, D_SEEK)
    a.load64(RCX, R15, D_HAD_B)
    a.store64(R15, RCX, D_SEEK_B)
    a.jmp("dd_arg_next")

    a.label("dd_p_count")
    a.store64(R15, RAX, D_CUR_VAL)
    a.mov_rr(RSI, RAX)
    a.call("dd_parse_num")
    a.test_rr(RDX, RDX)
    a.jz("dd_bad_num")
    a.store64(R15, RAX, D_COUNT)
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, D_HAS_COUNT)
    a.load64(RCX, R15, D_HAD_B)
    a.store64(R15, RCX, D_COUNT_B)
    a.jmp("dd_arg_next")

    a.label("dd_p_conv")
    a.mov_rr(RSI, RAX)
    a.call("dd_parse_conv")
    a.jmp("dd_arg_next")

    a.label("dd_p_iflag")
    a.mov_rr(RSI, RAX)
    a.call("dd_parse_iflag")
    a.jmp("dd_arg_next")

    a.label("dd_p_oflag")
    a.mov_rr(RSI, RAX)
    a.call("dd_parse_oflag")
    a.jmp("dd_arg_next")

    a.label("dd_p_status")
    a.mov_rr(RSI, RAX)
    a.call("dd_parse_status")
    a.jmp("dd_arg_next")

    a.label("dd_bad_num")
    a.call("rt_err_prog")
    a.lea_rip(RSI, "err_invnum")
    a.call("rt_eputs")
    a.load64(RSI, R15, D_CUR_VAL)
    a.call("rt_eputs")
    a.lea_rip(RSI, "sq_nl")
    a.call("rt_eputs")
    g.exit_(1)

    a.label("dd_arg_next")
    a.inc(R12)
    a.jmp("dd_arg_loop")

    # --- Post-parse validation & derived parameters ---
    a.label("dd_args_done")
    # bs= overrides ibs= and obs=; if bs= not given, enable CONV_TWOBUFS
    a.load64(RAX, R15, D_BS)
    a.test_rr(RAX, RAX)
    a.jz("dd_no_bs")
    a.store64(R15, RAX, D_IBS)
    a.store64(R15, RAX, D_OBS)
    a.jmp("dd_chk_cbs")
    a.label("dd_no_bs")
    a.load64(RAX, R15, D_CONV)
    a.or_ri(RAX, CONV_TWOBUFS)
    a.store64(R15, RAX, D_CONV)

    a.label("dd_chk_cbs")
    # If cbs == 0, clear CONV_BLOCK | CONV_UNBLOCK (e.g. conv=ascii without cbs=)
    a.load64(RAX, R15, D_CBS)
    a.test_rr(RAX, RAX)
    a.jnz("dd_chk_mutex")
    a.load64(RAX, R15, D_CONV)
    a.and_ri(RAX, ~(CONV_BLOCK | CONV_UNBLOCK))
    a.store64(R15, RAX, D_CONV)

    a.label("dd_chk_mutex")
    # Mutual exclusion checks: (x & (x - 1)) != 0
    def check_mutex(slot: int, mask: int, msg_lbl: str, ok_lbl: str):
        a.load64(RAX, R15, slot)
        a.and_ri(RAX, mask)
        a.mov_rr(RCX, RAX)
        a.dec(RCX)
        a.test_rr(RAX, RCX)
        a.jz(ok_lbl)
        a.call("rt_err_prog")
        a.lea_rip(RSI, msg_lbl)
        a.call("rt_eputs")
        g.exit_(1)
        a.label(ok_lbl)

    check_mutex(D_CONV, CONV_ASCII | CONV_EBCDIC | CONV_IBM, "err_aei", "dd_mx1")
    check_mutex(D_CONV, CONV_BLOCK | CONV_UNBLOCK, "err_bu", "dd_mx2")
    check_mutex(D_CONV, CONV_LCASE | CONV_UCASE, "err_lu", "dd_mx3")
    check_mutex(D_CONV, CONV_EXCL | CONV_NOCREAT, "err_en", "dd_mx4")
    check_mutex(D_IFLAG, FLAG_DIRECT | FLAG_NOCACHE, "err_dn", "dd_mx5")
    check_mutex(D_OFLAG, FLAG_DIRECT | FLAG_NOCACHE, "err_dn", "dd_mx6")

    # Compute skip_records / skip_rem
    a.load64(RAX, R15, D_SKIP)
    a.test_rr(RAX, RAX)
    a.jz("dd_calc_seek")
    a.load64(RCX, R15, D_SKIP_B)
    a.load64(R8, R15, D_IFLAG)
    a.test_ri(R8, FLAG_SKIP_BYTES)
    a.jnz("dd_skip_div")
    a.test_rr(RCX, RCX)
    a.jnz("dd_skip_div")
    a.store64(R15, RAX, D_SKIP_REC)
    a.jmp("dd_calc_seek")
    a.label("dd_skip_div")
    a.xor32(RDX)
    a.load64(RCX, R15, D_IBS)
    a.div(RCX)
    a.store64(R15, RAX, D_SKIP_REC)
    a.store64(R15, RDX, D_SKIP_REM)

    # Compute seek_records / seek_rem
    a.label("dd_calc_seek")
    a.load64(RAX, R15, D_SEEK)
    a.test_rr(RAX, RAX)
    a.jz("dd_calc_count")
    a.load64(RCX, R15, D_SEEK_B)
    a.load64(R8, R15, D_OFLAG)
    a.test_ri(R8, FLAG_SEEK_BYTES)
    a.jnz("dd_seek_div")
    a.test_rr(RCX, RCX)
    a.jnz("dd_seek_div")
    a.store64(R15, RAX, D_SEEK_REC)
    a.jmp("dd_calc_count")
    a.label("dd_seek_div")
    a.xor32(RDX)
    a.load64(RCX, R15, D_OBS)
    a.div(RCX)
    a.store64(R15, RAX, D_SEEK_REC)
    a.store64(R15, RDX, D_SEEK_REM)

    # Compute max_records / max_rem
    a.label("dd_calc_count")
    a.load64(RAX, R15, D_HAS_COUNT)
    a.test_rr(RAX, RAX)
    a.jz("dd_init_trans")
    a.load64(RAX, R15, D_COUNT)
    a.load64(RCX, R15, D_COUNT_B)
    a.load64(R8, R15, D_IFLAG)
    a.test_ri(R8, FLAG_COUNT_BYTES)
    a.jnz("dd_cnt_div")
    a.test_rr(RCX, RCX)
    a.jnz("dd_cnt_div")
    a.store64(R15, RAX, D_MAX_REC)
    a.jmp("dd_init_trans")
    a.label("dd_cnt_div")
    a.xor32(RDX)
    a.load64(RCX, R15, D_IBS)
    a.div(RCX)
    a.store64(R15, RAX, D_MAX_REC)
    a.store64(R15, RDX, D_MAX_REM)

    # Build 256-byte translation table and newline/space chars
    a.label("dd_init_trans")
    a.call("dd_setup_translations")

    # --- Open / configure input fd ---
    a.load64(RSI, R15, D_IF_PATH)
    a.test_rr(RSI, RSI)
    a.jz("dd_if_stdin")
    a.store64(R15, RSI, D_IF_NAME)
    a.mov_ri(RDX, O_RDONLY)
    a.load64(RCX, R15, D_IFLAG)
    for bit, oflag in (
        (FLAG_APPEND, O_APPEND),
        (FLAG_DIRECTORY, O_DIRECTORY),
        (FLAG_DSYNC, O_DSYNC),
        (FLAG_SYNC, O_SYNC),
        (FLAG_NONBLOCK, O_NONBLOCK),
        (FLAG_NOATIME, O_NOATIME),
        (FLAG_NOCTTY, O_NOCTTY),
        (FLAG_NOFOLLOW, O_NOFOLLOW),
    ):
        lbl = g.u("ifo")
        a.test_ri(RCX, bit)
        a.jz(lbl)
        a.or_ri(RDX, oflag)
        a.label(lbl)
    a.mov_rr(R12, RDX)
    a.label("dd_if_open_retry")
    a.mov_ri32(RAX, SYS_OPENAT)
    g.sys.add("openat")
    a.mov_ri(RDI, AT_FDCWD)
    a.load64(RSI, R15, D_IF_PATH)
    a.mov_rr(RDX, R12)
    a.xor32(R10)
    a.syscall("openat")
    a.cmp_ri(RAX, -4)  # -EINTR
    a.je("dd_if_open_retry")
    a.test_rr(RAX, RAX)
    a.jns("dd_if_opened")
    a.call("rt_err_prog")
    a.lea_rip(RSI, "err_open")
    a.call("rt_eputs")
    a.load64(RSI, R15, D_IF_NAME)
    a.call("rt_eputs")
    a.lea_rip(RSI, "sq_nl")
    a.call("rt_eputs")
    g.exit_(1)
    a.label("dd_if_opened")
    a.store64(R15, RAX, D_IFD)
    a.jmp("dd_if_probe_seek")

    a.label("dd_if_stdin")
    a.load64(RCX, R15, D_IFLAG)
    a.test_ri(RCX, FLAG_DIRECTORY)
    a.jz("dd_if_stdin_fl")
    a.xor32(RDI)
    a.call("dd_check_isdir")
    a.test_rr(RAX, RAX)
    a.jnz("dd_if_stdin_fl")
    a.load64(RSI, R15, D_IF_NAME)
    a.jmp("dd_err_setflags")
    a.label("dd_if_stdin_fl")
    a.load64(RCX, R15, D_IFLAG)
    a.test_ri(RCX, FLAG_NONBLOCK)
    a.jz("dd_if_probe_seek")
    a.mov_ri32(RAX, SYS_FCNTL)
    g.sys.add("fcntl")
    a.xor32(RDI)
    a.mov_ri32(RSI, F_GETFL)
    a.xor32(RDX)
    a.syscall("fcntl")
    a.test_rr(RAX, RAX)
    a.js("dd_if_fl_err")
    a.mov_rr(RDX, RAX)
    a.or_ri(RDX, O_NONBLOCK)
    a.mov_ri32(RAX, SYS_FCNTL)
    a.xor32(RDI)
    a.mov_ri32(RSI, F_SETFL)
    a.syscall("fcntl")
    a.test_rr(RAX, RAX)
    a.jns("dd_if_probe_seek")
    a.label("dd_if_fl_err")
    a.load64(RSI, R15, D_IF_NAME)
    a.jmp("dd_err_setflags")

    a.label("dd_if_probe_seek")
    a.mov_ri32(RAX, SYS_LSEEK)
    g.sys.add("lseek")
    a.load64(RDI, R15, D_IFD)
    a.xor32(RSI)
    a.mov_ri(RDX, SEEK_CUR)
    a.syscall("lseek")
    a.test_rr(RAX, RAX)
    a.js("dd_open_of")
    a.store64(R15, RAX, D_IN_OFF0)
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, D_IN_SEEKABLE)

    # --- Open / configure output fd ---
    a.label("dd_open_of")
    a.load64(RSI, R15, D_OF_PATH)
    a.test_rr(RSI, RSI)
    a.jz("dd_of_stdout")
    a.store64(R15, RSI, D_OF_NAME)
    a.xor32(RDX)
    a.load64(RCX, R15, D_CONV)
    a.test_ri(RCX, CONV_NOCREAT)
    a.jnz("dd_of_nc")
    a.or_ri(RDX, O_CREAT)
    a.label("dd_of_nc")
    a.test_ri(RCX, CONV_EXCL)
    a.jz("dd_of_ex")
    a.or_ri(RDX, O_EXCL)
    a.label("dd_of_ex")
    # O_TRUNC unless CONV_NOTRUNC or seek != 0 (NOTE: oflag=append does NOT suppress O_TRUNC!)
    a.test_ri(RCX, CONV_NOTRUNC)
    a.jnz("dd_of_nt")
    a.load64(R8, R15, D_SEEK_REC)
    a.load64(R9, R15, D_SEEK_REM)
    a.or_rr(R8, R9)
    a.jnz("dd_of_nt")
    a.or_ri(RDX, O_TRUNC)
    a.label("dd_of_nt")
    a.load64(R8, R15, D_OFLAG)
    for bit, oflag in (
        (FLAG_APPEND, O_APPEND),
        (FLAG_DIRECTORY, O_DIRECTORY),
        (FLAG_DSYNC, O_DSYNC),
        (FLAG_SYNC, O_SYNC),
        (FLAG_NONBLOCK, O_NONBLOCK),
        (FLAG_NOATIME, O_NOATIME),
        (FLAG_NOCTTY, O_NOCTTY),
        (FLAG_NOFOLLOW, O_NOFOLLOW),
    ):
        lbl = g.u("ofo")
        a.test_ri(R8, bit)
        a.jz(lbl)
        a.or_ri(RDX, oflag)
        a.label(lbl)
    a.mov_rr(R12, RDX)  # base flags without O_RDWR/O_WRONLY

    # If seek != 0, try opening with O_RDWR first (for non-seekable FIFO/file read-skip),
    # then fall back to O_WRONLY.
    a.load64(R8, R15, D_SEEK_REC)
    a.load64(R9, R15, D_SEEK_REM)
    a.or_rr(R8, R9)
    a.jz("dd_of_open_wronly")
    a.label("dd_of_open_rdwr")
    a.mov_ri32(RAX, SYS_OPENAT)
    a.mov_ri(RDI, AT_FDCWD)
    a.load64(RSI, R15, D_OF_PATH)
    a.mov_rr(RDX, R12)
    a.or_ri(RDX, O_RDWR)
    a.mov_ri(R10, 0o666)
    a.syscall("openat")
    a.cmp_ri(RAX, -4)
    a.je("dd_of_open_rdwr")
    a.test_rr(RAX, RAX)
    a.jns("dd_of_opened")

    a.label("dd_of_open_wronly")
    a.mov_ri32(RAX, SYS_OPENAT)
    a.mov_ri(RDI, AT_FDCWD)
    a.load64(RSI, R15, D_OF_PATH)
    a.mov_rr(RDX, R12)
    a.or_ri(RDX, O_WRONLY)
    a.mov_ri(R10, 0o666)
    a.syscall("openat")
    a.cmp_ri(RAX, -4)
    a.je("dd_of_open_wronly")
    a.test_rr(RAX, RAX)
    a.jns("dd_of_opened")
    a.call("rt_err_prog")
    a.lea_rip(RSI, "err_open")
    a.call("rt_eputs")
    a.load64(RSI, R15, D_OF_NAME)
    a.call("rt_eputs")
    a.lea_rip(RSI, "sq_nl")
    a.call("rt_eputs")
    g.exit_(1)

    a.label("dd_of_opened")
    a.store64(R15, RAX, D_OFD)
    # If seek != 0 and not CONV_NOTRUNC, ftruncate(ofd, seek_bytes) on regular files
    a.load64(RCX, R15, D_CONV)
    a.test_ri(RCX, CONV_NOTRUNC)
    a.jnz("dd_after_open")
    a.load64(R8, R15, D_SEEK_REC)
    a.load64(R9, R15, D_SEEK_REM)
    a.mov_rr(RAX, R8)
    a.or_rr(RAX, R9)
    a.jz("dd_after_open")
    a.mov_rr(RAX, R8)
    a.load64(RCX, R15, D_OBS)
    a.mul64(RCX)
    a.test_rr(RDX, RDX)
    a.jnz("dd_err_ftrunc_die")
    a.add_rr(RAX, R9)
    a.test_rr(RAX, RAX)
    a.js("dd_err_ftrunc_die")
    a.mov_rr(R12, RAX)
    a.label("dd_of_ft_retry")
    a.mov_ri32(RAX, SYS_FTRUNCATE)
    g.sys.add("ftruncate")
    a.load64(RDI, R15, D_OFD)
    a.mov_rr(RSI, R12)
    a.syscall("ftruncate")
    a.cmp_ri(RAX, -4)
    a.je("dd_of_ft_retry")
    a.test_rr(RAX, RAX)
    a.jns("dd_after_open")
    # Only fail if fstat says regular file or directory
    a.mov_ri32(RAX, SYS_FSTAT)
    g.sys.add("fstat")
    a.load64(RDI, R15, D_OFD)
    a.lea_base_disp(RSI, R15, D_STAT)
    a.syscall("fstat")
    a.test_rr(RAX, RAX)
    a.js("dd_err_ftrunc_die")
    a.load32(RAX, R15, D_STAT + ST_MODE)
    a.and32_ri(RAX, S_IFMT)
    a.cmp32_ri(RAX, S_IFREG)
    a.je("dd_err_ftrunc_die")
    a.cmp32_ri(RAX, S_IFDIR)
    a.je("dd_err_ftrunc_die")
    a.jmp("dd_after_open")

    a.label("dd_err_ftrunc_die")
    a.call("rt_err_prog")
    a.lea_rip(RSI, "err_ftrunc")
    a.call("rt_eputs")
    g.exit_(1)

    a.label("dd_of_stdout")
    a.load64(RCX, R15, D_OFLAG)
    a.test_ri(RCX, FLAG_DIRECTORY)
    a.jz("dd_of_stdout_fl")
    a.mov_ri(RDI, 1)
    a.call("dd_check_isdir")
    a.test_rr(RAX, RAX)
    a.jnz("dd_of_stdout_fl")
    a.load64(RSI, R15, D_OF_NAME)
    a.jmp("dd_err_setflags")
    a.label("dd_of_stdout_fl")
    a.load64(RCX, R15, D_OFLAG)
    a.xor32(R12)
    a.test_ri(RCX, FLAG_APPEND)
    a.jz("dd_of_st_nb")
    a.or_ri(R12, O_APPEND)
    a.label("dd_of_st_nb")
    a.test_ri(RCX, FLAG_NONBLOCK)
    a.jz("dd_of_st_apply")
    a.or_ri(R12, O_NONBLOCK)
    a.label("dd_of_st_apply")
    a.test_rr(R12, R12)
    a.jz("dd_after_open")
    a.mov_ri32(RAX, SYS_FCNTL)
    a.mov_ri32(RDI, 1)
    a.mov_ri32(RSI, F_GETFL)
    a.xor32(RDX)
    a.syscall("fcntl")
    a.test_rr(RAX, RAX)
    a.js("dd_of_fl_err")
    a.mov_rr(RDX, RAX)
    a.or_rr(RDX, R12)
    a.mov_ri32(RAX, SYS_FCNTL)
    a.mov_ri32(RDI, 1)
    a.mov_ri32(RSI, F_SETFL)
    a.syscall("fcntl")
    a.test_rr(RAX, RAX)
    a.jns("dd_after_open")
    a.label("dd_of_fl_err")
    a.load64(RSI, R15, D_OF_NAME)
    a.label("dd_err_setflags")
    a.push(RSI)
    a.call("rt_err_prog")
    a.lea_rip(RSI, "err_flags")
    a.call("rt_eputs")
    a.pop(RSI)
    a.call("rt_eputs")
    a.lea_rip(RSI, "sq_nl")
    a.call("rt_eputs")
    g.exit_(1)

    # --- Record start timestamp ---
    a.label("dd_after_open")
    a.call("dd_now_ns")
    a.store64(R15, RAX, D_START_NS)
    a.add_ri(RAX, 1_000_000_000)
    a.store64(R15, RAX, D_NEXT_NS)

    # --- Skip input if requested ---
    a.load64(R8, R15, D_SKIP_REC)
    a.load64(R9, R15, D_SKIP_REM)
    a.mov_rr(RAX, R8)
    a.or_rr(RAX, R9)
    a.jz("dd_do_seek")

    # Compute us_bytes = skip_rec * ibs + skip_rem; R14 = overflow flag (0 or 1), R12 = us_bytes
    a.xor32(R14)
    a.mov_rr(RAX, R8)
    a.load64(RCX, R15, D_IBS)
    a.mul64(RCX)
    a.test_rr(RDX, RDX)
    a.jnz("dd_skip_ovf")
    a.add_rr(RAX, R9)
    a.test_rr(RAX, RAX)
    a.js("dd_skip_ovf")
    a.mov_rr(R12, RAX)
    a.jmp("dd_skip_try_lseek")
    a.label("dd_skip_ovf")
    a.mov_ri(R14, 1)
    a.xor32(R12)

    a.label("dd_skip_try_lseek")
    a.test_rr(R14, R14)
    a.jnz("dd_skip_lseek_failed")
    a.mov_ri32(RAX, SYS_LSEEK)
    a.load64(RDI, R15, D_IFD)
    a.mov_rr(RSI, R12)
    a.mov_ri(RDX, SEEK_CUR)
    a.syscall("lseek")
    a.test_rr(RAX, RAX)
    a.js("dd_skip_lseek_failed")
    # lseek succeeded: check fstat for regular file skip-past-EOF warning
    a.mov_ri32(RAX, SYS_FSTAT)
    a.load64(RDI, R15, D_IFD)
    a.lea_base_disp(RSI, R15, D_STAT)
    a.syscall("fstat")
    a.test_rr(RAX, RAX)
    a.js("dd_do_seek")
    a.load32(RAX, R15, D_STAT + ST_MODE)
    a.and32_ri(RAX, S_IFMT)
    a.cmp32_ri(RAX, S_IFREG)
    a.jne("dd_do_seek")
    a.load64(RAX, R15, D_STAT + ST_SIZE)
    a.load64(RCX, R15, D_IN_OFF0)
    a.cmp_rr(RAX, RCX)
    a.jl("dd_skip_warn_eof")
    a.sub_rr(RAX, RCX)  # st_size - in_off0
    a.cmp_rr(R12, RAX)
    a.jle("dd_do_seek")
    a.label("dd_skip_warn_eof")
    a.call("dd_warn_skip_eof")
    a.jmp("dd_do_seek")

    a.label("dd_skip_lseek_failed")
    # Check if file IS seekable via lseek(ifd, 0, SEEK_END)
    a.mov_ri32(RAX, SYS_LSEEK)
    a.load64(RDI, R15, D_IFD)
    a.xor32(RSI)
    a.mov_ri(RDX, SEEK_END)
    a.syscall("lseek")
    a.test_rr(RAX, RAX)
    a.js("dd_skip_by_read")
    # Seekable file where offset exceeded filesystem / off_t limit -> fatal
    a.call("rt_err_prog")
    a.lea_rip(RSI, "sq_only")
    a.call("rt_eputs")
    a.load64(RSI, R15, D_IF_NAME)
    a.call("rt_eputs")
    a.lea_rip(RSI, "cannot_skip_einval")
    a.call("rt_eputs")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_STATUS)
    a.jmp("dd_finish")

    a.label("dd_skip_by_read")
    a.call("dd_alloc_ibuf")
    # R12 = us_bytes, R14 = ovf, R13 = total bytes read during skip
    a.xor32(R13)
    a.label("dd_skip_rd_loop")
    a.load64(RAX, R15, D_SKIP_REC)
    a.test_rr(RAX, RAX)
    a.jz("dd_skip_rd_rem")
    a.load64(RSI, R15, D_IBUF)
    a.load64(RDX, R15, D_IBS)
    a.load64(RDI, R15, D_IFD)
    a.call("dd_iread")
    a.test_rr(RAX, RAX)
    a.js("dd_skip_rd_err")
    a.jz("dd_skip_rd_check")
    a.add_rr(R13, RAX)
    a.load64(RCX, R15, D_SKIP_REC)
    a.dec(RCX)
    a.store64(R15, RCX, D_SKIP_REC)
    a.jmp("dd_skip_rd_loop")

    a.label("dd_skip_rd_rem")
    a.load64(RDX, R15, D_SKIP_REM)
    a.test_rr(RDX, RDX)
    a.jz("dd_skip_rd_check")
    a.load64(RSI, R15, D_IBUF)
    a.load64(RDI, R15, D_IFD)
    a.call("dd_iread")
    a.test_rr(RAX, RAX)
    a.js("dd_skip_rd_err")
    a.jz("dd_skip_rd_check")
    a.add_rr(R13, RAX)
    a.xor32(RCX)
    a.store64(R15, RCX, D_SKIP_REM)

    a.label("dd_skip_rd_check")
    a.load64(RAX, R15, D_SKIP_REC)
    a.load64(RCX, R15, D_SKIP_REM)
    a.or_rr(RAX, RCX)
    a.or_rr(RAX, R14)
    a.jnz("dd_skip_warn_eof2")
    a.cmp_rr(R13, R12)
    a.je("dd_do_seek")
    a.label("dd_skip_warn_eof2")
    a.call("dd_warn_skip_eof")
    a.jmp("dd_do_seek")

    a.label("dd_skip_rd_err")
    a.call("dd_diag_read_err")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_STATUS)
    a.jmp("dd_finish")

    # --- Seek output if requested ---
    a.label("dd_do_seek")
    a.load64(R8, R15, D_SEEK_REC)
    a.load64(R9, R15, D_SEEK_REM)
    a.mov_rr(RAX, R8)
    a.or_rr(RAX, R9)
    a.jz("dd_check_count_zero")

    a.xor32(R14)
    a.mov_rr(RAX, R8)
    a.load64(RCX, R15, D_OBS)
    a.mul64(RCX)
    a.test_rr(RDX, RDX)
    a.jnz("dd_seek_ovf")
    a.add_rr(RAX, R9)
    a.test_rr(RAX, RAX)
    a.js("dd_seek_ovf")
    a.mov_rr(R12, RAX)
    a.jmp("dd_seek_try_lseek")
    a.label("dd_seek_ovf")
    a.mov_ri(R14, 1)

    a.label("dd_seek_try_lseek")
    a.test_rr(R14, R14)
    a.jnz("dd_seek_lseek_failed")
    a.mov_ri32(RAX, SYS_LSEEK)
    a.load64(RDI, R15, D_OFD)
    a.mov_rr(RSI, R12)
    a.mov_ri(RDX, SEEK_CUR)
    a.syscall("lseek")
    a.test_rr(RAX, RAX)
    a.jns("dd_check_count_zero")

    a.label("dd_seek_lseek_failed")
    a.mov_ri32(RAX, SYS_LSEEK)
    a.load64(RDI, R15, D_OFD)
    a.xor32(RSI)
    a.mov_ri(RDX, SEEK_END)
    a.syscall("lseek")
    a.test_rr(RAX, RAX)
    a.js("dd_seek_by_io")
    a.label("dd_seek_err_die")
    a.call("rt_err_prog")
    a.lea_rip(RSI, "sq_only")
    a.call("rt_eputs")
    a.load64(RSI, R15, D_OF_NAME)
    a.call("rt_eputs")
    a.lea_rip(RSI, "cannot_seek_einval")
    a.call("rt_eputs")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_STATUS)
    a.jmp("dd_finish")

    a.label("dd_seek_by_io")
    # Non-seekable output (e.g. FIFO opened O_RDWR): allocate ONLY obuf, try read,
    # and if EOF is hit write NUL bytes for any remaining seek blocks/bytes.
    a.call("dd_alloc_obuf")
    a.label("dd_seek_rd_loop")
    a.load64(RAX, R15, D_SEEK_REC)
    a.test_rr(RAX, RAX)
    a.jz("dd_seek_rd_rem")
    a.load64(RSI, R15, D_OBUF)
    a.load64(RDX, R15, D_OBS)
    a.load64(RDI, R15, D_OFD)
    a.call("dd_iread")
    a.test_rr(RAX, RAX)
    a.js("dd_seek_err_die")
    a.jz("dd_seek_wr_zero")
    a.load64(RCX, R15, D_SEEK_REC)
    a.dec(RCX)
    a.store64(R15, RCX, D_SEEK_REC)
    a.jmp("dd_seek_rd_loop")

    a.label("dd_seek_rd_rem")
    a.load64(RDX, R15, D_SEEK_REM)
    a.test_rr(RDX, RDX)
    a.jz("dd_check_count_zero")
    a.load64(RSI, R15, D_OBUF)
    a.load64(RDI, R15, D_OFD)
    a.call("dd_iread")
    a.test_rr(RAX, RAX)
    a.js("dd_seek_err_die")
    a.jz("dd_seek_wr_zero")
    a.xor32(RCX)
    a.store64(R15, RCX, D_SEEK_REM)
    a.jmp("dd_check_count_zero")

    a.label("dd_seek_wr_zero")
    # Zero obuf up to obs (mmap'd pages are already zero, but read may have dirtied obuf)
    a.load64(RDI, R15, D_OBUF)
    a.load64(RCX, R15, D_OBS)
    a.xor32(RAX)
    a.label("dd_seek_z_lp")
    a.test_rr(RCX, RCX)
    a.jz("dd_seek_wz_loop")
    a.store8_r(RDI, RAX)
    a.inc(RDI)
    a.dec(RCX)
    a.jmp("dd_seek_z_lp")

    a.label("dd_seek_wz_loop")
    a.load64(RAX, R15, D_SEEK_REC)
    a.test_rr(RAX, RAX)
    a.jz("dd_seek_wz_rem")
    a.load64(RSI, R15, D_OBUF)
    a.load64(RDX, R15, D_OBS)
    a.call("dd_iwrite")
    a.load64(RCX, R15, D_OBS)
    a.cmp_rr(RAX, RCX)
    a.jne("dd_write_err_finish")
    a.load64(RCX, R15, D_SEEK_REC)
    a.dec(RCX)
    a.store64(R15, RCX, D_SEEK_REC)
    a.jmp("dd_seek_wz_loop")

    a.label("dd_seek_wz_rem")
    a.load64(RDX, R15, D_SEEK_REM)
    a.test_rr(RDX, RDX)
    a.jz("dd_check_count_zero")
    a.push(RDX)
    a.load64(RSI, R15, D_OBUF)
    a.call("dd_iwrite")
    a.pop(RDX)
    a.cmp_rr(RAX, RDX)
    a.jne("dd_write_err_finish")
    a.xor32(RCX)
    a.store64(R15, RCX, D_SEEK_REM)

    # --- Check count == 0 BEFORE allocating ibuf/obuf ---
    a.label("dd_check_count_zero")
    a.load64(RAX, R15, D_HAS_COUNT)
    a.test_rr(RAX, RAX)
    a.jz("dd_copy_init")
    a.load64(R8, R15, D_MAX_REC)
    a.load64(R9, R15, D_MAX_REM)
    a.or_rr(R8, R9)
    a.jnz("dd_copy_init")
    # count == 0: check nocache on non-seekable fd (GNU dd nocache.sh)
    a.load64(RCX, R15, D_IFLAG)
    a.test_ri(RCX, FLAG_NOCACHE)
    a.jz("dd_c0_ochk")
    a.load64(RAX, R15, D_IN_SEEKABLE)
    a.test_rr(RAX, RAX)
    a.jnz("dd_c0_ochk")
    a.call("rt_err_prog")
    a.lea_rip(RSI, "err_nocache")
    a.call("rt_eputs")
    a.load64(RSI, R15, D_IF_NAME)
    a.call("rt_eputs")
    a.lea_rip(RSI, "sq_nl")
    a.call("rt_eputs")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_STATUS)
    a.label("dd_c0_ochk")
    a.load64(RCX, R15, D_OFLAG)
    a.test_ri(RCX, FLAG_NOCACHE)
    a.jz("dd_finish")
    a.mov_ri32(RAX, SYS_LSEEK)
    a.load64(RDI, R15, D_OFD)
    a.xor32(RSI)
    a.mov_ri(RDX, SEEK_CUR)
    a.syscall("lseek")
    a.test_rr(RAX, RAX)
    a.jns("dd_finish")
    a.call("rt_err_prog")
    a.lea_rip(RSI, "err_nocache")
    a.call("rt_eputs")
    a.load64(RSI, R15, D_OF_NAME)
    a.call("rt_eputs")
    a.lea_rip(RSI, "sq_nl")
    a.call("rt_eputs")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_STATUS)
    a.jmp("dd_finish")

    # --- Main copy loop ---
    a.label("dd_copy_init")
    a.call("dd_alloc_ibuf")
    a.call("dd_alloc_obuf")

    a.label("dd_copy_loop")
    # Periodic status=progress check
    a.load64(RAX, R15, D_STATUS)
    a.cmp_ri(RAX, STATUS_PROGRESS)
    a.jne("dd_chk_limit")
    a.call("dd_now_ns")
    a.load64(RCX, R15, D_NEXT_NS)
    a.cmp_rr(RAX, RCX)
    a.jl("dd_chk_limit")
    a.push(RAX)
    a.lea_rip(RSI, "cr_only")
    a.call("rt_eputs")
    a.mov_ri(RDI, 1)  # is_progress = 1
    a.call("dd_print_xfer_stats")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, D_PROG_PRINTED)
    a.pop(RAX)
    a.load64(RCX, R15, D_NEXT_NS)
    a.label("dd_adv_next_ns")
    a.add_ri(RCX, 1_000_000_000)
    a.cmp_rr(RCX, RAX)
    a.jle("dd_adv_next_ns")
    a.store64(R15, RCX, D_NEXT_NS)

    a.label("dd_chk_limit")
    a.load64(R13, R15, D_IBS)  # default read size = ibs
    a.load64(RAX, R15, D_HAS_COUNT)
    a.test_rr(RAX, RAX)
    a.jz("dd_do_read")
    a.load64(R8, R15, D_RFULL)
    a.load64(R9, R15, D_RPART)
    a.add_rr(R8, R9)  # total blocks read so far
    a.load64(RCX, R15, D_MAX_REC)
    a.mov_rr(RDX, RCX)
    a.load64(RAX, R15, D_MAX_REM)
    a.test_rr(RAX, RAX)
    a.jz("dd_lim_cmp")
    a.inc(RDX)
    a.label("dd_lim_cmp")
    a.cmp_rr(R8, RDX)
    a.jae("dd_eof_flush")
    a.cmp_rr(R8, RCX)
    a.jb("dd_do_read")
    a.mov_rr(R13, RAX)  # final partial count_bytes read = D_MAX_REM

    a.label("dd_do_read")
    a.load64(RDI, R15, D_IFD)
    a.load64(RSI, R15, D_IBUF)
    a.mov_rr(RDX, R13)
    a.call("dd_iread")
    a.mov_rr(R14, RAX)
    a.test_rr(R14, R14)
    a.jz("dd_eof_flush")
    a.jns("dd_rd_ok")

    # Read error
    a.load64(RCX, R15, D_CONV)
    a.test_ri(RCX, CONV_NOERROR)
    a.jz("dd_rd_err_fatal")
    a.load64(RAX, R15, D_STATUS)
    a.cmp_ri(RAX, STATUS_NONE)
    a.je("dd_rd_err_noerr")
    a.call("dd_diag_read_err")
    a.label("dd_rd_err_noerr")
    a.call("dd_print_stats_now")
    a.load64(RCX, R15, D_CONV)
    a.test_ri(RCX, CONV_SYNC)
    a.jz("dd_copy_loop")
    a.xor32(R14)  # pad full block of NULs/spaces
    a.jmp("dd_rd_ok")

    a.label("dd_rd_err_fatal")
    a.call("dd_diag_read_err")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_STATUS)
    a.jmp("dd_eof_flush")

    a.label("dd_rd_ok")
    # Update r_full / r_part and apply conv=sync padding
    a.load64(R8, R15, D_IBS)
    a.cmp_rr(R14, R8)
    a.jb("dd_rd_part")
    a.load64(RAX, R15, D_RFULL)
    a.inc(RAX)
    a.store64(R15, RAX, D_RFULL)
    a.jmp("dd_after_sync")

    a.label("dd_rd_part")
    a.load64(RAX, R15, D_RPART)
    a.inc(RAX)
    a.store64(R15, RAX, D_RPART)
    a.load64(RCX, R15, D_CONV)
    a.test_ri(RCX, CONV_SYNC)
    a.jz("dd_after_sync")
    # Pad ibuf[R14..R8-1] with ' ' if (CONV_BLOCK|CONV_UNBLOCK) else 0x00
    a.xor32(RAX)
    a.test_ri(RCX, CONV_BLOCK | CONV_UNBLOCK)
    a.jz("dd_sync_fill")
    a.mov_ri(RAX, 0x20)
    a.label("dd_sync_fill")
    a.load64(RDI, R15, D_IBUF)
    a.add_rr(RDI, R14)
    a.mov_rr(RCX, R8)
    a.sub_rr(RCX, R14)
    a.label("dd_sync_lp")
    a.store8_r(RDI, RAX)
    a.inc(RDI)
    a.dec(RCX)
    a.jnz("dd_sync_lp")
    a.mov_rr(R14, R8)

    a.label("dd_after_sync")
    # Single-buffer direct write when ibuf == obuf (!CONV_TWOBUFS)
    a.load64(RAX, R15, D_IBUF)
    a.load64(RCX, R15, D_OBUF)
    a.cmp_rr(RAX, RCX)
    a.jne("dd_twobufs_path")

    a.mov_rr(RSI, RAX)
    a.mov_rr(RDX, R14)
    a.call("dd_iwrite")
    a.load64(RCX, R15, D_BYTES)
    a.add_rr(RCX, RAX)
    a.store64(R15, RCX, D_BYTES)
    a.cmp_rr(RAX, R14)
    a.jne("dd_direct_wr_err")
    a.load64(RCX, R15, D_IBS)
    a.cmp_rr(R14, RCX)
    a.jb("dd_direct_wpart")
    a.load64(RAX, R15, D_WFULL)
    a.inc(RAX)
    a.store64(R15, RAX, D_WFULL)
    a.jmp("dd_copy_loop")
    a.label("dd_direct_wpart")
    a.load64(RAX, R15, D_WPART)
    a.inc(RAX)
    a.store64(R15, RAX, D_WPART)
    a.jmp("dd_copy_loop")

    a.label("dd_direct_wr_err")
    a.test_rr(RAX, RAX)
    a.jz("dd_write_err_finish")
    a.load64(RCX, R15, D_WPART)
    a.inc(RCX)
    a.store64(R15, RCX, D_WPART)
    a.jmp("dd_write_err_finish")

    # --- Two-buffers conversion path ---
    a.label("dd_twobufs_path")
    a.load64(RAX, R15, D_NEED_TRANS)
    a.test_rr(RAX, RAX)
    a.jz("dd_chk_swab")
    a.load64(RDI, R15, D_IBUF)
    a.lea_base_disp(R8, R15, D_TRANS)
    a.mov_rr(RCX, R14)
    a.label("dd_tr_lp")
    a.load8(RAX, RDI)
    a.load8_idx(RDX, R8, RAX, 1)
    a.store8_r(RDI, RDX)
    a.inc(RDI)
    a.dec(RCX)
    a.jnz("dd_tr_lp")

    a.label("dd_chk_swab")
    a.load64(RCX, R15, D_CONV)
    a.test_ri(RCX, CONV_SWAB)
    a.jnz("dd_do_swab")
    a.load64(RSI, R15, D_IBUF)
    a.mov_rr(RDX, R14)
    a.call("dd_feed_bytes")
    a.load64(RAX, R15, D_FEED_ERR)
    a.test_rr(RAX, RAX)
    a.jnz("dd_finish")
    a.jmp("dd_copy_loop")

    a.label("dd_do_swab")
    a.load64(R12, R15, D_IBUF)  # ptr
    a.mov_rr(R13, R14)          # len (>= 1)
    a.load64(RAX, R15, D_SAVED_BYTE)
    a.test_rr(RAX, RAX)
    a.js("dd_swab_pairs")
    # Emit [p[0], saved_byte]
    a.load8(RCX, R12, 0)
    a.store8_r(R15, RCX, D_SWAB_TMP)
    a.store8_r(R15, RAX, D_SWAB_TMP + 1)
    a.mov_ri(RAX, -1)
    a.store64(R15, RAX, D_SAVED_BYTE)
    a.inc(R12)
    a.dec(R13)
    a.lea_base_disp(RSI, R15, D_SWAB_TMP)
    a.mov_ri(RDX, 2)
    a.call("dd_feed_bytes")
    a.load64(RAX, R15, D_FEED_ERR)
    a.test_rr(RAX, RAX)
    a.jnz("dd_finish")

    a.label("dd_swab_pairs")
    a.test_ri(R13, 1)
    a.jz("dd_swab_even")
    a.dec(R13)
    a.load8_idx(RAX, R12, R13, 1)
    a.store64(R15, RAX, D_SAVED_BYTE)
    a.label("dd_swab_even")
    a.test_rr(R13, R13)
    a.jz("dd_copy_loop")
    a.mov_rr(RDI, R12)
    a.mov_rr(RCX, R13)
    a.label("dd_swab_inpl")
    a.load8(RAX, RDI, 0)
    a.load8(RDX, RDI, 1)
    a.store8_r(RDI, RDX, 0)
    a.store8_r(RDI, RAX, 1)
    a.add_ri(RDI, 2)
    a.sub_ri(RCX, 2)
    a.jnz("dd_swab_inpl")
    a.mov_rr(RSI, R12)
    a.mov_rr(RDX, R13)
    a.call("dd_feed_bytes")
    a.load64(RAX, R15, D_FEED_ERR)
    a.test_rr(RAX, RAX)
    a.jnz("dd_finish")
    a.jmp("dd_copy_loop")

    # --- EOF flush for two-buffer mode & sparse trailing hole ---
    a.label("dd_eof_flush")
    a.load64(RCX, R15, D_CONV)
    a.test_ri(RCX, CONV_TWOBUFS)
    a.jz("dd_sparse_final")

    # Flush saved swab byte if any
    a.load64(RAX, R15, D_SAVED_BYTE)
    a.test_rr(RAX, RAX)
    a.js("dd_eof_block")
    a.store8_r(R15, RAX, D_SWAB_TMP)
    a.mov_ri(RAX, -1)
    a.store64(R15, RAX, D_SAVED_BYTE)
    a.lea_base_disp(RSI, R15, D_SWAB_TMP)
    a.mov_ri(RDX, 1)
    a.call("dd_feed_bytes")
    a.load64(RAX, R15, D_FEED_ERR)
    a.test_rr(RAX, RAX)
    a.jnz("dd_finish")

    a.label("dd_eof_block")
    a.load64(RCX, R15, D_CONV)
    a.test_ri(RCX, CONV_BLOCK)
    a.jz("dd_eof_unblock")
    a.load64(R12, R15, D_COL)
    a.test_rr(R12, R12)
    a.jz("dd_eof_unblock")
    a.label("dd_eof_blk_pad")
    a.load64(R13, R15, D_CBS)
    a.cmp_rr(R12, R13)
    a.jae("dd_eof_unblock")
    a.inc(R12)
    a.store64(R15, R12, D_COL)
    a.load64(RDI, R15, D_SP_CHAR)
    a.call("dd_output_char")
    a.load64(RAX, R15, D_FEED_ERR)
    a.test_rr(RAX, RAX)
    a.jnz("dd_finish")
    a.jmp("dd_eof_blk_pad")

    a.label("dd_eof_unblock")
    a.load64(RCX, R15, D_CONV)
    a.test_ri(RCX, CONV_UNBLOCK)
    a.jz("dd_eof_obuf")
    a.load64(RAX, R15, D_COL)
    a.test_rr(RAX, RAX)
    a.jz("dd_eof_obuf")
    a.load64(RDI, R15, D_NL_CHAR)
    a.call("dd_output_char")
    a.load64(RAX, R15, D_FEED_ERR)
    a.test_rr(RAX, RAX)
    a.jnz("dd_finish")

    a.label("dd_eof_obuf")
    a.load64(R14, R15, D_OBUF_N)
    a.test_rr(R14, R14)
    a.jz("dd_sparse_final")
    a.xor32(RAX)
    a.store64(R15, RAX, D_OBUF_N)
    a.load64(RSI, R15, D_OBUF)
    a.mov_rr(RDX, R14)
    a.call("dd_iwrite")
    a.load64(RCX, R15, D_BYTES)
    a.add_rr(RCX, RAX)
    a.store64(R15, RCX, D_BYTES)
    a.test_rr(RAX, RAX)
    a.jz("dd_eof_ob_chk")
    a.load64(RCX, R15, D_WPART)
    a.inc(RCX)
    a.store64(R15, RCX, D_WPART)
    a.label("dd_eof_ob_chk")
    a.cmp_rr(RAX, R14)
    a.jne("dd_write_err_finish")

    # If last output operation was a sparse seek on a regular file, extend size via ftruncate
    a.label("dd_sparse_final")
    a.load64(RAX, R15, D_LAST_SPARSE)
    a.test_rr(RAX, RAX)
    a.jz("dd_finish")
    a.mov_ri32(RAX, SYS_FSTAT)
    a.load64(RDI, R15, D_OFD)
    a.lea_base_disp(RSI, R15, D_STAT)
    a.syscall("fstat")
    a.test_rr(RAX, RAX)
    a.js("dd_sp_ft_err")
    a.load32(RAX, R15, D_STAT + ST_MODE)
    a.and32_ri(RAX, S_IFMT)
    a.cmp32_ri(RAX, S_IFREG)
    a.jne("dd_finish")
    a.mov_ri32(RAX, SYS_LSEEK)
    a.load64(RDI, R15, D_OFD)
    a.xor32(RSI)
    a.mov_ri(RDX, SEEK_CUR)
    a.syscall("lseek")
    a.test_rr(RAX, RAX)
    a.js("dd_finish")
    a.load64(RCX, R15, D_STAT + ST_SIZE)
    a.cmp_rr(RCX, RAX)
    a.jge("dd_finish")
    a.mov_rr(R12, RAX)
    a.label("dd_sp_ft_retry")
    a.mov_ri32(RAX, SYS_FTRUNCATE)
    a.load64(RDI, R15, D_OFD)
    a.mov_rr(RSI, R12)
    a.syscall("ftruncate")
    a.cmp_ri(RAX, -4)
    a.je("dd_sp_ft_retry")
    a.test_rr(RAX, RAX)
    a.jns("dd_finish")
    a.label("dd_sp_ft_err")
    a.call("rt_err_prog")
    a.lea_rip(RSI, "err_ftrunc")
    a.call("rt_eputs")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_STATUS)
    a.jmp("dd_finish")

    a.label("dd_write_err_finish")
    a.call("dd_diag_write_err")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_STATUS)

    # --- Sync, close, print stats, exit ---
    a.label("dd_finish")
    a.load64(R12, R15, D_CONV)
    a.test_ri(R12, CONV_FDATASYNC)
    a.jz("dd_chk_fsync")
    a.label("dd_fds_retry")
    a.mov_ri32(RAX, SYS_FDATASYNC)
    g.sys.add("fdatasync")
    a.load64(RDI, R15, D_OFD)
    a.syscall("fdatasync")
    a.cmp_ri(RAX, -4)
    a.je("dd_fds_retry")
    a.test_rr(RAX, RAX)
    a.jns("dd_chk_fsync")
    a.cmp_ri(RAX, -38)  # -ENOSYS
    a.je("dd_force_fsync")
    a.cmp_ri(RAX, -22)  # -EINVAL
    a.je("dd_force_fsync")
    a.call("rt_err_prog")
    a.lea_rip(RSI, "err_fsync")
    a.call("rt_eputs")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_STATUS)
    a.label("dd_force_fsync")
    a.or_ri(R12, CONV_FSYNC)

    a.label("dd_chk_fsync")
    a.test_ri(R12, CONV_FSYNC)
    a.jz("dd_close_fds")
    a.label("dd_fs_retry")
    a.mov_ri32(RAX, SYS_FSYNC)
    g.sys.add("fsync")
    a.load64(RDI, R15, D_OFD)
    a.syscall("fsync")
    a.cmp_ri(RAX, -4)
    a.je("dd_fs_retry")
    a.test_rr(RAX, RAX)
    a.jns("dd_close_fds")
    a.call("rt_err_prog")
    a.lea_rip(RSI, "err_fsync")
    a.call("rt_eputs")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_STATUS)

    a.label("dd_close_fds")
    a.mov_ri32(RAX, SYS_CLOSE)
    g.sys.add("close")
    a.load64(RDI, R15, D_IFD)
    a.syscall("close")

    a.mov_ri32(RAX, SYS_CLOSE)
    a.load64(RDI, R15, D_OFD)
    a.syscall("close")
    a.test_rr(RAX, RAX)
    a.jns("dd_final_stats")
    a.cmp_ri(RAX, -9)  # ignore EBADF if stdout was closed by caller
    a.je("dd_final_stats")
    a.call("dd_diag_write_err")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_STATUS)

    a.label("dd_final_stats")
    a.call("dd_print_stats_now")

    a.load64(RAX, R15, F_STATUS)
    a.test_rr(RAX, RAX)
    a.jnz("dd_exit1")
    g.exit_(0)
    a.label("dd_exit1")
    g.exit_(1)

    emit_dd_subs(g)
    g.emit_runtime()
    g.finish_em(
        "Copy a file, converting and formatting according to the operands. "
        "Supports if, of, ibs, obs, bs, cbs, skip/iseek, seek/oseek, count, "
        "conv (ascii, ebcdic, ibm, block, unblock, lcase, ucase, sparse, swab, "
        "sync, noerror, nocreat, excl, notrunc, fdatasync, fsync), iflag, oflag, and status."
    )


def emit_dd_subs(g: EM) -> None:
    a = g.a

    # dd_startswith: rsi=str, rdi=prefix -> rax = ptr after prefix if match, else 0
    a.label("dd_startswith")
    a.label("dd_sw_lp")
    a.load8(RCX, RDI)
    a.test_rr(RCX, RCX)
    a.jz("dd_sw_ok")
    a.load8(RAX, RSI)
    a.cmp_rr(RAX, RCX)
    a.jne("dd_sw_no")
    a.inc(RSI)
    a.inc(RDI)
    a.jmp("dd_sw_lp")
    a.label("dd_sw_ok")
    a.mov_rr(RAX, RSI)
    a.ret()
    a.label("dd_sw_no")
    a.xor32(RAX)
    a.ret()

    # dd_now_ns: returns CLOCK_MONOTONIC nanoseconds in RAX
    a.label("dd_now_ns")
    a.mov_ri32(RAX, SYS_CLOCK_GETTIME)
    g.sys.add("clock_gettime")
    a.mov_ri32(RDI, CLOCK_MONOTONIC)
    a.lea_base_disp(RSI, R15, D_TS)
    a.syscall("clock_gettime")
    a.load64(RAX, R15, D_TS)
    a.imul_ri(RAX, 1_000_000_000)
    a.load64(RCX, R15, D_TS + 8)
    a.add_rr(RAX, RCX)
    a.ret()

    # dd_check_isdir: rdi=fd -> rax=1 if directory, 0 otherwise
    a.label("dd_check_isdir")
    a.mov_ri32(RAX, SYS_FSTAT)
    g.sys.add("fstat")
    a.lea_base_disp(RSI, R15, D_STAT)
    a.syscall("fstat")
    a.test_rr(RAX, RAX)
    a.js("dd_cid_no")
    a.load32(RAX, R15, D_STAT + ST_MODE)
    a.and32_ri(RAX, S_IFMT)
    a.cmp32_ri(RAX, S_IFDIR)
    a.jne("dd_cid_no")
    a.mov_ri(RAX, 1)
    a.ret()
    a.label("dd_cid_no")
    a.xor32(RAX)
    a.ret()

    # dd_alloc_ibuf: lazily mmap ibuf (ibs + 16 bytes)
    a.label("dd_alloc_ibuf")
    a.load64(RAX, R15, D_IBUF)
    a.test_rr(RAX, RAX)
    a.jnz("dd_aib_ret")
    a.mov_ri32(RAX, SYS_MMAP)
    g.sys.add("mmap")
    a.xor32(RDI)
    a.load64(RSI, R15, D_IBS)
    a.add_ri(RSI, 16)
    a.mov_ri32(RDX, PROT_RW)
    a.mov_ri32(R10, MAP_PRIVATE | MAP_ANON)
    a.mov_ri(R8, -1)
    a.xor32(R9)
    a.syscall("mmap")
    a.test_rr(RAX, RAX)
    a.js("dd_alloc_fail")
    a.store64(R15, RAX, D_IBUF)
    a.label("dd_aib_ret")
    a.ret()

    # dd_alloc_obuf: lazily mmap obuf (if CONV_TWOBUFS: obs + 16 bytes; else share ibuf)
    a.label("dd_alloc_obuf")
    a.load64(RAX, R15, D_OBUF)
    a.test_rr(RAX, RAX)
    a.jnz("dd_aob_ret")
    a.load64(RCX, R15, D_CONV)
    a.test_ri(RCX, CONV_TWOBUFS)
    a.jnz("dd_aob_new")
    a.call("dd_alloc_ibuf")
    a.load64(RAX, R15, D_IBUF)
    a.store64(R15, RAX, D_OBUF)
    a.ret()
    a.label("dd_aob_new")
    a.mov_ri32(RAX, SYS_MMAP)
    g.sys.add("mmap")
    a.xor32(RDI)
    a.load64(RSI, R15, D_OBS)
    a.add_ri(RSI, 16)
    a.mov_ri32(RDX, PROT_RW)
    a.mov_ri32(R10, MAP_PRIVATE | MAP_ANON)
    a.mov_ri(R8, -1)
    a.xor32(R9)
    a.syscall("mmap")
    a.test_rr(RAX, RAX)
    a.js("dd_alloc_fail")
    a.store64(R15, RAX, D_OBUF)
    a.label("dd_aob_ret")
    a.ret()

    a.label("dd_alloc_fail")
    a.call("rt_err_prog")
    a.lea_rip(RSI, "err_oom")
    a.call("rt_eputs")
    g.exit_(1)

    # dd_setup_translations: build D_TRANS[256], set D_NEED_TRANS, D_NL_CHAR, D_SP_CHAR
    a.label("dd_setup_translations")
    a.lea_base_disp(RDI, R15, D_TRANS)
    a.xor32(RCX)
    a.label("dd_st_id")
    a.store8_idx(RDI, RCX, RCX, 1)
    a.inc(RCX)
    a.cmp_ri(RCX, 256)
    a.jb("dd_st_id")

    a.mov_ri(RAX, 0x0A)
    a.store64(R15, RAX, D_NL_CHAR)
    a.mov_ri(RAX, 0x20)
    a.store64(R15, RAX, D_SP_CHAR)

    a.load64(R9, R15, D_CONV)
    a.test_ri(R9, CONV_ASCII)
    a.jz("dd_st_case")
    a.lea_rip(RSI, "tbl_e2a")
    a.call("dd_apply_tbl")

    a.label("dd_st_case")
    a.load64(R9, R15, D_CONV)
    a.test_ri(R9, CONV_UCASE)
    a.jz("dd_st_lcase")
    a.lea_base_disp(RDI, R15, D_TRANS)
    a.xor32(RCX)
    a.label("dd_st_uc_lp")
    a.load8_idx(RAX, RDI, RCX, 1)
    a.cmp_ri(RAX, 0x61)
    a.jb("dd_st_uc_n")
    a.cmp_ri(RAX, 0x7A)
    a.ja("dd_st_uc_n")
    a.sub_ri(RAX, 32)
    a.store8_idx(RDI, RCX, RAX, 1)
    a.label("dd_st_uc_n")
    a.inc(RCX)
    a.cmp_ri(RCX, 256)
    a.jb("dd_st_uc_lp")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, D_NEED_TRANS)
    a.jmp("dd_st_ebcdic")

    a.label("dd_st_lcase")
    a.test_ri(R9, CONV_LCASE)
    a.jz("dd_st_ebcdic")
    a.lea_base_disp(RDI, R15, D_TRANS)
    a.xor32(RCX)
    a.label("dd_st_lc_lp")
    a.load8_idx(RAX, RDI, RCX, 1)
    a.cmp_ri(RAX, 0x41)
    a.jb("dd_st_lc_n")
    a.cmp_ri(RAX, 0x5A)
    a.ja("dd_st_lc_n")
    a.add_ri(RAX, 32)
    a.store8_idx(RDI, RCX, RAX, 1)
    a.label("dd_st_lc_n")
    a.inc(RCX)
    a.cmp_ri(RCX, 256)
    a.jb("dd_st_lc_lp")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, D_NEED_TRANS)

    a.label("dd_st_ebcdic")
    a.load64(R9, R15, D_CONV)
    a.test_ri(R9, CONV_EBCDIC)
    a.jz("dd_st_ibm")
    a.lea_rip(RSI, "tbl_a2e")
    a.call("dd_apply_tbl")
    a.mov_ri(RAX, ASCII_TO_EBCDIC[0x0A])
    a.store64(R15, RAX, D_NL_CHAR)
    a.mov_ri(RAX, ASCII_TO_EBCDIC[0x20])
    a.store64(R15, RAX, D_SP_CHAR)
    a.ret()

    a.label("dd_st_ibm")
    a.test_ri(R9, CONV_IBM)
    a.jz("dd_st_done")
    a.lea_rip(RSI, "tbl_a2i")
    a.call("dd_apply_tbl")
    a.mov_ri(RAX, ASCII_TO_IBM[0x0A])
    a.store64(R15, RAX, D_NL_CHAR)
    a.mov_ri(RAX, ASCII_TO_IBM[0x20])
    a.store64(R15, RAX, D_SP_CHAR)
    a.label("dd_st_done")
    a.ret()

    # dd_apply_tbl: rsi = 256-byte mapping table; composes into D_TRANS
    a.label("dd_apply_tbl")
    a.lea_base_disp(RDI, R15, D_TRANS)
    a.xor32(RCX)
    a.label("dd_at_lp")
    a.load8_idx(RAX, RDI, RCX, 1)
    a.load8_idx(RDX, RSI, RAX, 1)
    a.store8_idx(RDI, RCX, RDX, 1)
    a.inc(RCX)
    a.cmp_ri(RCX, 256)
    a.jb("dd_at_lp")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, D_NEED_TRANS)
    a.ret()

    # dd_iread: rdi=fd, rsi=buf, rdx=size -> rax=bytes read (>=0) or -errno (<0)
    # Retries on -EINTR; accumulates full size when D_IFLAG & FLAG_FULLBLOCK (if fd == D_IFD).
    a.label("dd_iread")
    a.push(RBX)
    a.push(R12)
    a.push(R13)
    a.push(R14)
    a.mov_rr(RBX, RDI)
    a.mov_rr(R12, RSI)
    a.mov_rr(R13, RDX)
    a.xor32(R14)  # total read
    a.label("dd_ir_lp")
    a.mov_ri32(RAX, SYS_READ)
    g.sys.add("read")
    a.mov_rr(RDI, RBX)
    a.mov_rr(RSI, R12)
    a.add_rr(RSI, R14)
    a.mov_rr(RDX, R13)
    a.sub_rr(RDX, R14)
    a.syscall("read")
    a.cmp_ri(RAX, -4)  # -EINTR
    a.je("dd_ir_lp")
    a.test_rr(RAX, RAX)
    a.js("dd_ir_err")
    a.jz("dd_ir_done")
    a.add_rr(R14, RAX)
    a.cmp_rr(R14, R13)
    a.jae("dd_ir_done")
    a.load64(RCX, R15, D_IFD)
    a.cmp_rr(RBX, RCX)
    a.jne("dd_ir_done")
    a.load64(RCX, R15, D_IFLAG)
    a.test_ri(RCX, FLAG_FULLBLOCK)
    a.jnz("dd_ir_lp")
    a.jmp("dd_ir_done")
    a.label("dd_ir_err")
    a.test_rr(R14, R14)
    a.jnz("dd_ir_done")
    a.pop(R14)
    a.pop(R13)
    a.pop(R12)
    a.pop(RBX)
    a.ret()
    a.label("dd_ir_done")
    a.mov_rr(RAX, R14)
    a.pop(R14)
    a.pop(R13)
    a.pop(R12)
    a.pop(RBX)
    a.ret()

    # dd_is_nul: rsi=buf, rdx=len -> rax=1 if all zero, 0 otherwise
    a.label("dd_is_nul")
    a.mov_rr(R8, RSI)
    a.mov_rr(RCX, RDX)
    a.label("dd_in_q")
    a.cmp_ri(RCX, 8)
    a.jb("dd_in_b")
    a.load64(RAX, R8)
    a.test_rr(RAX, RAX)
    a.jnz("dd_in_no")
    a.add_ri(R8, 8)
    a.sub_ri(RCX, 8)
    a.jmp("dd_in_q")
    a.label("dd_in_b")
    a.test_rr(RCX, RCX)
    a.jz("dd_in_yes")
    a.load8(RAX, R8)
    a.test_rr(RAX, RAX)
    a.jnz("dd_in_no")
    a.inc(R8)
    a.dec(RCX)
    a.jmp("dd_in_b")
    a.label("dd_in_yes")
    a.mov_ri(RAX, 1)
    a.ret()
    a.label("dd_in_no")
    a.xor32(RAX)
    a.ret()

    # dd_iwrite: rsi=buf, rdx=size -> rax=total_written (== size on success)
    # Handles CONV_SPARSE (seeking over all-NUL blocks, falling back to write if lseek fails).
    a.label("dd_iwrite")
    a.push(RBX)
    a.push(R12)
    a.push(R13)
    a.mov_rr(R12, RSI)
    a.mov_rr(R13, RDX)
    a.xor32(RBX)  # total_written
    a.test_rr(R13, R13)
    a.jz("dd_iw_done")

    a.xor32(RAX)
    a.store64(R15, RAX, D_LAST_SPARSE)
    a.load64(RCX, R15, D_CONV)
    a.test_ri(RCX, CONV_SPARSE)
    a.jz("dd_iw_loop")
    a.mov_rr(RSI, R12)
    a.mov_rr(RDX, R13)
    a.call("dd_is_nul")
    a.test_rr(RAX, RAX)
    a.jz("dd_iw_loop")
    a.mov_ri32(RAX, SYS_LSEEK)
    a.load64(RDI, R15, D_OFD)
    a.mov_rr(RSI, R13)
    a.mov_ri(RDX, SEEK_CUR)
    a.syscall("lseek")
    a.test_rr(RAX, RAX)
    a.js("dd_iw_disable_sparse")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, D_LAST_SPARSE)
    a.mov_rr(RBX, R13)
    a.jmp("dd_iw_done")

    a.label("dd_iw_disable_sparse")
    a.load64(RCX, R15, D_CONV)
    a.and_ri(RCX, ~CONV_SPARSE)
    a.store64(R15, RCX, D_CONV)

    a.label("dd_iw_loop")
    a.cmp_rr(RBX, R13)
    a.jae("dd_iw_done")
    a.mov_ri32(RAX, SYS_WRITE)
    g.sys.add("write")
    a.load64(RDI, R15, D_OFD)
    a.mov_rr(RSI, R12)
    a.add_rr(RSI, RBX)
    a.mov_rr(RDX, R13)
    a.sub_rr(RDX, RBX)
    a.syscall("write")
    a.cmp_ri(RAX, -4)  # -EINTR
    a.je("dd_iw_loop")
    a.test_rr(RAX, RAX)
    a.jle("dd_iw_done")
    a.add_rr(RBX, RAX)
    a.jmp("dd_iw_loop")

    a.label("dd_iw_done")
    a.mov_rr(RAX, RBX)
    a.pop(R13)
    a.pop(R12)
    a.pop(RBX)
    a.ret()

    # dd_flush_obuf: write full D_OBS bytes from D_OBUF, reset D_OBUF_N=0.
    # Sets D_FEED_ERR=1 and F_STATUS=1 on error.
    a.label("dd_flush_obuf")
    a.load64(RSI, R15, D_OBUF)
    a.load64(RDX, R15, D_OBS)
    a.call("dd_iwrite")
    a.load64(RCX, R15, D_BYTES)
    a.add_rr(RCX, RAX)
    a.store64(R15, RCX, D_BYTES)
    a.xor32(RCX)
    a.store64(R15, RCX, D_OBUF_N)
    a.load64(RDX, R15, D_OBS)
    a.cmp_rr(RAX, RDX)
    a.jne("dd_fo_err")
    a.load64(RAX, R15, D_WFULL)
    a.inc(RAX)
    a.store64(R15, RAX, D_WFULL)
    a.ret()
    a.label("dd_fo_err")
    a.test_rr(RAX, RAX)
    a.jz("dd_fo_e2")
    a.load64(RCX, R15, D_WPART)
    a.inc(RCX)
    a.store64(R15, RCX, D_WPART)
    a.label("dd_fo_e2")
    a.call("dd_diag_write_err")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_STATUS)
    a.store64(R15, RAX, D_FEED_ERR)
    a.ret()

    # dd_output_char: rdi = byte to append to D_OBUF, flushing if D_OBUF_N == D_OBS
    a.label("dd_output_char")
    a.load64(R8, R15, D_OBUF)
    a.load64(R9, R15, D_OBUF_N)
    a.store8_idx(R8, R9, RDI, 1)
    a.inc(R9)
    a.store64(R15, R9, D_OBUF_N)
    a.load64(RCX, R15, D_OBS)
    a.cmp_rr(R9, RCX)
    a.jb("dd_oc_ret")
    a.call("dd_flush_obuf")
    a.label("dd_oc_ret")
    a.ret()

    # dd_feed_bytes: rsi=buf, rdx=len -> dispatches to block, unblock, or copy_simple
    a.label("dd_feed_bytes")
    a.test_rr(RDX, RDX)
    a.jz("dd_fb_ret")
    a.load64(RCX, R15, D_CONV)
    a.test_ri(RCX, CONV_BLOCK)
    a.jnz("dd_copy_block")
    a.test_ri(RCX, CONV_UNBLOCK)
    a.jnz("dd_copy_unblock")

    # copy_simple
    a.push(R12)
    a.push(R13)
    a.mov_rr(R12, RSI)
    a.mov_rr(R13, RDX)
    a.label("dd_cs_lp")
    a.test_rr(R13, R13)
    a.jz("dd_cs_done")
    a.load64(R8, R15, D_OBS)
    a.load64(R9, R15, D_OBUF_N)
    a.mov_rr(RCX, R8)
    a.sub_rr(RCX, R9)
    a.cmp_rr(R13, RCX)
    a.jae("dd_cs_take")
    a.mov_rr(RCX, R13)
    a.label("dd_cs_take")
    a.push(RCX)
    a.load64(RDI, R15, D_OBUF)
    a.add_rr(RDI, R9)
    a.mov_rr(RSI, R12)
    a.call("rt_memcpy")
    a.pop(RCX)
    a.add_rr(R12, RCX)
    a.sub_rr(R13, RCX)
    a.load64(R9, R15, D_OBUF_N)
    a.add_rr(R9, RCX)
    a.store64(R15, R9, D_OBUF_N)
    a.load64(R8, R15, D_OBS)
    a.cmp_rr(R9, R8)
    a.jb("dd_cs_lp")
    a.call("dd_flush_obuf")
    a.load64(RAX, R15, D_FEED_ERR)
    a.test_rr(RAX, RAX)
    a.jz("dd_cs_lp")
    a.label("dd_cs_done")
    a.pop(R13)
    a.pop(R12)
    a.label("dd_fb_ret")
    a.ret()

    # copy_with_block (src/dd.c lines 1938-1961)
    a.label("dd_copy_block")
    a.push(RBX)
    a.push(R12)
    a.push(R13)
    a.mov_rr(R12, RSI)
    a.mov_rr(R13, RDX)
    a.label("dd_cb_lp")
    a.test_rr(R13, R13)
    a.jz("dd_cb_done")
    a.load8(RBX, R12)
    a.load64(RAX, R15, D_NL_CHAR)
    a.cmp_rr(RBX, RAX)
    a.jne("dd_cb_not_nl")
    a.label("dd_cb_pad")
    a.load64(RAX, R15, D_COL)
    a.load64(RCX, R15, D_CBS)
    a.cmp_rr(RAX, RCX)
    a.jae("dd_cb_nl_rst")
    a.inc(RAX)
    a.store64(R15, RAX, D_COL)
    a.load64(RDI, R15, D_SP_CHAR)
    a.call("dd_output_char")
    a.load64(RAX, R15, D_FEED_ERR)
    a.test_rr(RAX, RAX)
    a.jnz("dd_cb_done")
    a.jmp("dd_cb_pad")
    a.label("dd_cb_nl_rst")
    a.xor32(RAX)
    a.store64(R15, RAX, D_COL)
    a.jmp("dd_cb_next")

    a.label("dd_cb_not_nl")
    a.load64(RAX, R15, D_COL)
    a.load64(RCX, R15, D_CBS)
    a.cmp_rr(RAX, RCX)
    a.jb("dd_cb_emit")
    a.ja("dd_cb_inc_col")
    # col == cbs -> increment r_truncate once
    a.load64(RDX, R15, D_TRUNC)
    a.inc(RDX)
    a.store64(R15, RDX, D_TRUNC)
    a.jmp("dd_cb_inc_col")
    a.label("dd_cb_emit")
    a.mov_rr(RDI, RBX)
    a.call("dd_output_char")
    a.load64(RAX, R15, D_FEED_ERR)
    a.test_rr(RAX, RAX)
    a.jnz("dd_cb_done")
    a.label("dd_cb_inc_col")
    a.load64(RAX, R15, D_COL)
    a.inc(RAX)
    a.store64(R15, RAX, D_COL)

    a.label("dd_cb_next")
    a.inc(R12)
    a.dec(R13)
    a.jmp("dd_cb_lp")
    a.label("dd_cb_done")
    a.pop(R13)
    a.pop(R12)
    a.pop(RBX)
    a.ret()

    # copy_with_unblock (src/dd.c lines 1966-1994)
    a.label("dd_copy_unblock")
    a.push(RBX)
    a.push(R12)
    a.push(R13)
    a.mov_rr(R12, RSI)
    a.mov_rr(R13, RDX)
    a.label("dd_cu_lp")
    a.test_rr(R13, R13)
    a.jz("dd_cu_done")
    a.load8(RBX, R12)
    a.load64(RAX, R15, D_COL)
    a.load64(RCX, R15, D_CBS)
    a.cmp_rr(RAX, RCX)
    a.jb("dd_cu_in_rec")
    # col >= cbs: reset col & pending_spaces, emit newline, re-process same char
    a.xor32(RAX)
    a.store64(R15, RAX, D_COL)
    a.store64(R15, RAX, D_PEND_SP)
    a.load64(RDI, R15, D_NL_CHAR)
    a.call("dd_output_char")
    a.load64(RAX, R15, D_FEED_ERR)
    a.test_rr(RAX, RAX)
    a.jnz("dd_cu_done")
    a.jmp("dd_cu_lp")

    a.label("dd_cu_in_rec")
    a.inc(RAX)
    a.store64(R15, RAX, D_COL)
    a.load64(RCX, R15, D_SP_CHAR)
    a.cmp_rr(RBX, RCX)
    a.jne("dd_cu_flush_sp")
    a.load64(RAX, R15, D_PEND_SP)
    a.inc(RAX)
    a.store64(R15, RAX, D_PEND_SP)
    a.jmp("dd_cu_next")

    a.label("dd_cu_flush_sp")
    a.load64(RAX, R15, D_PEND_SP)
    a.test_rr(RAX, RAX)
    a.jz("dd_cu_emit_c")
    a.dec(RAX)
    a.store64(R15, RAX, D_PEND_SP)
    a.load64(RDI, R15, D_SP_CHAR)
    a.call("dd_output_char")
    a.load64(RAX, R15, D_FEED_ERR)
    a.test_rr(RAX, RAX)
    a.jnz("dd_cu_done")
    a.jmp("dd_cu_flush_sp")

    a.label("dd_cu_emit_c")
    a.mov_rr(RDI, RBX)
    a.call("dd_output_char")
    a.load64(RAX, R15, D_FEED_ERR)
    a.test_rr(RAX, RAX)
    a.jnz("dd_cu_done")

    a.label("dd_cu_next")
    a.inc(R12)
    a.dec(R13)
    a.jmp("dd_cu_lp")
    a.label("dd_cu_done")
    a.pop(R13)
    a.pop(R12)
    a.pop(RBX)
    a.ret()

    # Diagnostics helpers (clear progress line first if active)
    a.label("dd_nl_if_prog")
    a.load64(RAX, R15, D_PROG_PRINTED)
    a.test_rr(RAX, RAX)
    a.jz("dd_nip_ret")
    a.xor32(RAX)
    a.store64(R15, RAX, D_PROG_PRINTED)
    a.lea_rip(RSI, "nlz")
    a.call("rt_eputs")
    a.label("dd_nip_ret")
    a.ret()

    a.label("dd_warn_skip_eof")
    a.load64(RAX, R15, D_STATUS)
    a.cmp_ri(RAX, STATUS_NONE)
    a.je("dd_wse_ret")
    a.call("dd_nl_if_prog")
    a.call("rt_err_prog")
    a.lea_rip(RSI, "sq_only")
    a.call("rt_eputs")
    a.load64(RSI, R15, D_IF_NAME)
    a.call("rt_eputs")
    a.lea_rip(RSI, "cannot_skip_off")
    a.call("rt_eputs")
    a.label("dd_wse_ret")
    a.ret()

    a.label("dd_diag_read_err")
    a.call("dd_nl_if_prog")
    a.call("rt_err_prog")
    a.lea_rip(RSI, "err_read")
    a.call("rt_eputs")
    a.load64(RSI, R15, D_IF_NAME)
    a.call("rt_eputs")
    a.lea_rip(RSI, "sq_nl")
    a.call("rt_eputs")
    a.ret()

    a.label("dd_diag_write_err")
    a.call("dd_nl_if_prog")
    a.call("rt_err_prog")
    a.lea_rip(RSI, "err_write")
    a.call("rt_eputs")
    a.load64(RSI, R15, D_OF_NAME)
    a.call("rt_eputs")
    a.lea_rip(RSI, "sq_nl")
    a.call("rt_eputs")
    a.ret()

    # dd_eprint_u64: print unsigned RAX to stderr
    a.label("dd_eprint_u64")
    a.lea_base_disp(RDI, R15, 0x100)
    a.add_ri(RDI, 64)
    a.mov_rr(R8, RDI)
    a.mov_ri(RCX, 10)
    a.label("dd_ep_l")
    a.xor32(RDX)
    a.div(RCX)
    a.add_ri(RDX, 0x30)
    a.dec(RDI)
    a.store8_r(RDI, RDX)
    a.test_rr(RAX, RAX)
    a.jnz("dd_ep_l")
    a.mov_rr(RSI, RDI)
    a.mov_rr(RDX, R8)
    a.sub_rr(RDX, RDI)
    a.mov_ri(RDI, 2)
    a.call("rt_write")
    a.ret()

    # dd_eprint_human: RAX = value, RSI = base (1000 or 1024)
    # Exact gnulib human_readable integer rounding (round-to-nearest-even, space before unit, 'B')
    a.label("dd_eprint_human")
    a.push(RBX)
    a.push(R12)
    a.push(R13)
    a.push(R14)
    a.mov_rr(RBX, RSI)   # base (1000 or 1024)
    a.mov_rr(R12, RAX)   # amt
    a.xor32(R13)         # tenths
    a.xor32(R14)         # rounding (0..3)
    a.xor32(R8)          # exponent (0..6)

    a.label("dd_hu_scale")
    a.cmp_rr(R12, RBX)
    a.jb("dd_hu_scaled")
    a.cmp_ri(R8, 6)
    a.jae("dd_hu_scaled")
    a.mov_rr(RAX, R12)
    a.xor32(RDX)
    a.div(RBX)
    a.mov_rr(R12, RAX)   # amt /= base
    a.mov_rr(RAX, RDX)   # rem
    a.imul_ri(RAX, 10)
    a.add_rr(RAX, R13)   # r10 = rem * 10 + tenths
    a.xor32(RDX)
    a.div(RBX)
    a.mov_rr(R13, RAX)   # tenths = r10 / base
    a.mov_rr(RAX, RDX)   # r10 % base
    a.shl_ri(RAX, 1)
    a.mov_rr(RCX, R14)
    a.shr_ri(RCX, 1)
    a.add_rr(RAX, RCX)   # r2 = (r10 % base) * 2 + (rounding >> 1)
    a.cmp_rr(RAX, RBX)
    a.jae("dd_hu_r2_ge")
    a.add_rr(RAX, R14)
    a.test_rr(RAX, RAX)
    a.jz("dd_hu_r0")
    a.mov_ri(R14, 1)
    a.jmp("dd_hu_sc_next")
    a.label("dd_hu_r0")
    a.xor32(R14)
    a.jmp("dd_hu_sc_next")
    a.label("dd_hu_r2_ge")
    a.add_rr(RAX, R14)
    a.cmp_rr(RBX, RAX)
    a.jb("dd_hu_r3")
    a.mov_ri(R14, 2)
    a.jmp("dd_hu_sc_next")
    a.label("dd_hu_r3")
    a.mov_ri(R14, 3)
    a.label("dd_hu_sc_next")
    a.inc(R8)
    a.jmp("dd_hu_scale")

    a.label("dd_hu_scaled")
    a.xor32(R9)  # has_dec = 0
    a.test_rr(R8, R8)
    a.jz("dd_hu_int_rnd")
    a.cmp_ri(R12, 10)
    a.jae("dd_hu_int_rnd")
    # amt < 10 and exp > 0: round tenths to nearest even
    a.mov_rr(RAX, R13)
    a.and_ri(RAX, 1)
    a.add_rr(RAX, R14)
    a.cmp_ri(RAX, 2)
    a.jbe("dd_hu_chk_lt10")
    a.inc(R13)
    a.xor32(R14)
    a.cmp_ri(R13, 10)
    a.jne("dd_hu_chk_lt10")
    a.inc(R12)
    a.xor32(R13)
    a.label("dd_hu_chk_lt10")
    a.cmp_ri(R12, 10)
    a.jae("dd_hu_int_rnd")
    a.mov_ri(R9, 1)
    a.jmp("dd_hu_format")

    a.label("dd_hu_int_rnd")
    # Check 5 < tenths + ((rounding + (amt & 1)) > 0)
    a.mov_rr(RAX, R12)
    a.and_ri(RAX, 1)
    a.add_rr(RAX, R14)
    a.mov_rr(RCX, R13)
    a.test_rr(RAX, RAX)
    a.jz("dd_hu_ir_cmp")
    a.inc(RCX)
    a.label("dd_hu_ir_cmp")
    a.cmp_ri(RCX, 5)
    a.jbe("dd_hu_format")
    a.inc(R12)
    a.cmp_rr(R12, RBX)
    a.jne("dd_hu_format")
    a.cmp_ri(R8, 6)
    a.jae("dd_hu_format")
    a.inc(R8)
    a.mov_ri(R12, 1)
    a.xor32(R13)
    a.mov_ri(R9, 1)

    a.label("dd_hu_format")
    # Format "<amt>[.<tenths>] [<unit>[i]]B" into [R15+0x180..0x1DF]
    a.push(R8)
    a.push(R9)
    a.mov_rr(RAX, R12)
    a.call("dd_eprint_u64")
    a.pop(R9)
    a.pop(R8)
    a.lea_base_disp(RDI, R15, 0x180)
    a.test_rr(R9, R9)
    a.jz("dd_hu_sp")
    a.store8_ri(RDI, ord('.'))
    a.inc(RDI)
    a.add_ri(R13, 0x30)
    a.store8_r(RDI, R13)
    a.inc(RDI)
    a.label("dd_hu_sp")
    a.store8_ri(RDI, ord(' '))
    a.inc(RDI)
    a.test_rr(R8, R8)
    a.jz("dd_hu_B")
    a.cmp_ri(RBX, 1000)
    a.jne("dd_hu_upper")
    a.cmp_ri(R8, 1)
    a.jne("dd_hu_upper")
    a.store8_ri(RDI, ord('k'))
    a.inc(RDI)
    a.jmp("dd_hu_B")
    a.label("dd_hu_upper")
    a.lea_rip(RSI, "unit_letters")
    a.load8_idx(RAX, RSI, R8, 1)
    a.store8_r(RDI, RAX)
    a.inc(RDI)
    a.cmp_ri(RBX, 1024)
    a.jne("dd_hu_B")
    a.store8_ri(RDI, ord('i'))
    a.inc(RDI)
    a.label("dd_hu_B")
    a.store8_ri(RDI, ord('B'))
    a.inc(RDI)
    a.lea_base_disp(RSI, R15, 0x180)
    a.mov_rr(RDX, RDI)
    a.sub_rr(RDX, RSI)
    a.mov_ri(RDI, 2)
    a.call("rt_write")
    a.pop(R14)
    a.pop(R13)
    a.pop(R12)
    a.pop(RBX)
    a.ret()

    # dd_print_xfer_stats: RDI = 1 if periodic progress, 0 if final summary (no trailing \n)
    a.label("dd_print_xfer_stats")
    a.push(RBX)
    a.push(R12)
    a.push(R13)
    a.mov_rr(RBX, RDI)  # is_progress
    a.call("dd_now_ns")
    a.load64(RCX, R15, D_START_NS)
    a.sub_rr(RAX, RCX)
    a.test_rr(RAX, RAX)
    a.jns("dd_pxs_dt_ok")
    a.xor32(RAX)
    a.label("dd_pxs_dt_ok")
    a.mov_rr(R12, RAX)  # delta_ns

    a.load64(R13, R15, D_BYTES)
    a.mov_rr(RAX, R13)
    a.call("dd_eprint_u64")

    a.cmp_ri(R13, 1000)
    a.jae("dd_pxs_ge1000")
    a.cmp_ri(R13, 1)
    a.je("dd_pxs_1b")
    a.lea_rip(RSI, "st_bytes_c")
    a.call("rt_eputs")
    a.jmp("dd_pxs_time")
    a.label("dd_pxs_1b")
    a.lea_rip(RSI, "st_byte_c")
    a.call("rt_eputs")
    a.jmp("dd_pxs_time")

    a.label("dd_pxs_ge1000")
    a.lea_rip(RSI, "st_bytes_p")
    a.call("rt_eputs")
    a.mov_rr(RAX, R13)
    a.mov_ri(RSI, 1000)
    a.call("dd_eprint_human")
    a.cmp_ri(R13, 1024)
    a.jb("dd_pxs_close_p")
    a.lea_rip(RSI, "st_comma_sp")
    a.call("rt_eputs")
    a.mov_rr(RAX, R13)
    a.mov_ri(RSI, 1024)
    a.call("dd_eprint_human")
    a.label("dd_pxs_close_p")
    a.lea_rip(RSI, "st_p_cop")
    a.call("rt_eputs")

    a.label("dd_pxs_time")
    a.test_rr(RBX, RBX)
    a.jz("dd_pxs_time_frac")
    # Progress mode: integer seconds
    a.mov_rr(RAX, R12)
    a.add_ri(RAX, 500_000_000)
    a.xor32(RDX)
    a.mov_ri(RCX, 1_000_000_000)
    a.div(RCX)
    a.call("dd_eprint_u64")
    a.jmp("dd_pxs_rate")

    a.label("dd_pxs_time_frac")
    # Final mode: sec.usec (6 digits)
    a.mov_rr(RAX, R12)
    a.test_rr(RAX, RAX)
    a.jnz("dd_pxs_tf_nz")
    a.mov_ri(RAX, 1000)  # 0.000001 s minimum
    a.label("dd_pxs_tf_nz")
    a.xor32(RDX)
    a.mov_ri(RCX, 1_000_000_000)
    a.div(RCX)
    a.push(RDX)  # nsec remainder
    a.call("dd_eprint_u64")
    a.pop(RAX)
    a.xor32(RDX)
    a.mov_ri(RCX, 1000)
    a.div(RCX)  # usec 0..999999
    a.lea_base_disp(RDI, R15, 0x180)
    a.store8_ri(RDI, ord('.'))
    a.add_ri(RDI, 7)
    a.mov_ri(R8, 6)
    a.mov_ri(RCX, 10)
    a.label("dd_pxs_us_lp")
    a.xor32(RDX)
    a.div(RCX)
    a.add_ri(RDX, 0x30)
    a.dec(RDI)
    a.store8_r(RDI, RDX)
    a.dec(R8)
    a.jnz("dd_pxs_us_lp")
    a.lea_base_disp(RSI, R15, 0x180)
    a.mov_ri(RDX, 7)
    a.mov_ri(RDI, 2)
    a.call("rt_write")

    a.label("dd_pxs_rate")
    a.lea_rip(RSI, "st_s_comma")
    a.call("rt_eputs")
    a.test_rr(R12, R12)
    a.jz("dd_pxs_inf")
    a.mov_rr(RAX, R13)
    a.mov_ri(RCX, 1_000_000_000)
    a.mul64(RCX)
    a.cmp_rr(RDX, R12)
    a.jae("dd_pxs_inf")
    a.div(R12)
    a.mov_ri(RSI, 1000)
    a.call("dd_eprint_human")
    a.lea_rip(RSI, "st_slash_s")
    a.call("rt_eputs")
    a.jmp("dd_pxs_done")
    a.label("dd_pxs_inf")
    a.lea_rip(RSI, "st_inf_bps")
    a.call("rt_eputs")

    a.label("dd_pxs_done")
    a.pop(R13)
    a.pop(R12)
    a.pop(RBX)
    a.ret()

    # dd_print_stats_now: print full records in/out (+ truncated + xfer) to stderr
    a.label("dd_print_stats_now")
    a.load64(RAX, R15, D_STATUS)
    a.cmp_ri(RAX, STATUS_NONE)
    a.je("dd_psn_ret")
    a.call("dd_nl_if_prog")

    a.load64(RAX, R15, D_RFULL)
    a.call("dd_eprint_u64")
    a.lea_rip(RSI, "plus")
    a.call("rt_eputs")
    a.load64(RAX, R15, D_RPART)
    a.call("dd_eprint_u64")
    a.lea_rip(RSI, "rec_in")
    a.call("rt_eputs")

    a.load64(RAX, R15, D_WFULL)
    a.call("dd_eprint_u64")
    a.lea_rip(RSI, "plus")
    a.call("rt_eputs")
    a.load64(RAX, R15, D_WPART)
    a.call("dd_eprint_u64")
    a.lea_rip(RSI, "rec_out")
    a.call("rt_eputs")

    a.load64(RAX, R15, D_TRUNC)
    a.test_rr(RAX, RAX)
    a.jz("dd_psn_xfer")
    a.push(RAX)
    a.call("dd_eprint_u64")
    a.pop(RAX)
    a.cmp_ri(RAX, 1)
    a.je("dd_psn_tr1")
    a.lea_rip(RSI, "trunc_n")
    a.call("rt_eputs")
    a.jmp("dd_psn_xfer")
    a.label("dd_psn_tr1")
    a.lea_rip(RSI, "trunc_1")
    a.call("rt_eputs")

    a.label("dd_psn_xfer")
    a.load64(RAX, R15, D_STATUS)
    a.cmp_ri(RAX, STATUS_NOXFER)
    a.je("dd_psn_ret")
    a.xor32(RDI)
    a.call("dd_print_xfer_stats")
    a.lea_rip(RSI, "nlz")
    a.call("rt_eputs")
    a.label("dd_psn_ret")
    a.ret()

    # dd_parse_num: rsi=str -> rax=value (0..INTMAX_MAX), rdx=1 ok / 0 fail; sets D_HAD_B
    # Handles x-separated products, INTMAX_MAX overflow (with 0 * overflow == 0), and '0x' warning.
    a.label("dd_parse_num")
    a.push(RBX)
    a.push(R12)
    a.push(R13)
    a.push(R14)
    a.xor32(RAX)
    a.store64(R15, RAX, D_HAD_B)
    a.store64(R15, RAX, D_PN_ZERO)
    a.store64(R15, RAX, D_PN_OVF)
    a.store64(R15, RAX, D_PN_0X)
    a.mov_rr(R12, RSI)
    a.mov_ri(R13, 1)  # product accumulator

    a.label("dd_pn_part")
    a.load8(RCX, R12)
    a.cmp_ri(RCX, 0x30)
    a.jb("dd_pn_bad")
    a.cmp_ri(RCX, 0x39)
    a.ja("dd_pn_bad")
    # Check literal "0x" prefix on this factor
    a.cmp_ri(RCX, 0x30)
    a.jne("dd_pn_digits_init")
    a.load8(RAX, R12, 1)
    a.cmp_ri(RAX, ord('x'))
    a.jne("dd_pn_digits_init")
    a.load64(RAX, R15, D_PN_0X)
    a.inc(RAX)
    a.store64(R15, RAX, D_PN_0X)

    a.label("dd_pn_digits_init")
    a.xor32(R14)  # factor value
    a.xor32(RBX)  # factor overflow flag
    a.label("dd_pn_dig")
    a.load8(RCX, R12)
    a.cmp_ri(RCX, 0x30)
    a.jb("dd_pn_suf")
    a.cmp_ri(RCX, 0x39)
    a.ja("dd_pn_suf")
    a.sub_ri(RCX, 0x30)
    a.test_rr(RBX, RBX)
    a.jnz("dd_pn_dig_adv")
    a.mov_rr(RAX, R14)
    a.mov_ri(R8, 10)
    a.mul64(R8)
    a.test_rr(RDX, RDX)
    a.jnz("dd_pn_dig_ovf")
    a.add_rr(RAX, RCX)
    a.test_rr(RAX, RAX)
    a.js("dd_pn_dig_ovf")
    a.mov_rr(R14, RAX)
    a.jmp("dd_pn_dig_adv")
    a.label("dd_pn_dig_ovf")
    a.mov_ri(RBX, 1)
    a.label("dd_pn_dig_adv")
    a.inc(R12)
    a.jmp("dd_pn_dig")

    a.label("dd_pn_suf")
    a.load8(RCX, R12)
    a.test_rr(RCX, RCX)
    a.jz("dd_pn_apply_fac")
    a.cmp_ri(RCX, ord('x'))
    a.je("dd_pn_apply_fac")
    a.cmp_ri(RCX, ord('c'))
    a.je("dd_pn_s1")
    a.cmp_ri(RCX, ord('w'))
    a.je("dd_pn_s2")
    a.cmp_ri(RCX, ord('b'))
    a.je("dd_pn_s512")
    a.cmp_ri(RCX, ord('B'))
    a.je("dd_pn_sB")
    a.cmp_ri(RCX, ord('K'))
    a.je("dd_pn_sK")
    a.cmp_ri(RCX, ord('k'))
    a.je("dd_pn_sK")
    a.cmp_ri(RCX, ord('M'))
    a.je("dd_pn_sM")
    a.cmp_ri(RCX, ord('G'))
    a.je("dd_pn_sG")
    a.cmp_ri(RCX, ord('T'))
    a.je("dd_pn_sT")
    a.cmp_ri(RCX, ord('P'))
    a.je("dd_pn_sP")
    a.cmp_ri(RCX, ord('E'))
    a.je("dd_pn_sE")
    a.cmp_ri(RCX, ord('Z'))
    a.je("dd_pn_sBig")
    a.cmp_ri(RCX, ord('Y'))
    a.je("dd_pn_sBig")
    a.cmp_ri(RCX, ord('R'))
    a.je("dd_pn_sBig")
    a.cmp_ri(RCX, ord('Q'))
    a.je("dd_pn_sBig")
    a.jmp("dd_pn_bad")

    a.label("dd_pn_s1")
    a.inc(R12)
    a.jmp("dd_pn_after_suf")

    a.label("dd_pn_s2")
    a.inc(R12)
    a.mov_ri(R8, 2)
    a.jmp("dd_pn_mul_suf")

    a.label("dd_pn_s512")
    a.inc(R12)
    a.mov_ri(R8, 512)
    a.jmp("dd_pn_mul_suf")

    a.label("dd_pn_sB")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, D_HAD_B)
    a.inc(R12)
    a.jmp("dd_pn_after_suf")

    def emit_si_suf(lbl: str, bin_m: int, dec_m: int):
        a.label(lbl)
        a.inc(R12)
        a.load8(RCX, R12)
        a.cmp_ri(RCX, ord('B'))
        a.je(lbl + "_dec")
        a.cmp_ri(RCX, ord('i'))
        a.jne(lbl + "_bin")
        a.inc(R12)
        a.load8(RCX, R12)
        a.cmp_ri(RCX, ord('B'))
        a.jne("dd_pn_bad")
        a.inc(R12)
        a.label(lbl + "_bin")
        a.mov_ri(R8, bin_m)
        a.jmp("dd_pn_mul_suf")
        a.label(lbl + "_dec")
        a.inc(R12)
        a.mov_ri(R8, dec_m)
        a.jmp("dd_pn_mul_suf")

    emit_si_suf("dd_pn_sK", 1024, 1000)
    emit_si_suf("dd_pn_sM", 1024**2, 1000**2)
    emit_si_suf("dd_pn_sG", 1024**3, 1000**3)
    emit_si_suf("dd_pn_sT", 1024**4, 1000**4)
    emit_si_suf("dd_pn_sP", 1024**5, 1000**5)
    emit_si_suf("dd_pn_sE", 1024**6, 1000**6)

    a.label("dd_pn_sBig")
    a.inc(R12)
    a.load8(RCX, R12)
    a.cmp_ri(RCX, ord('B'))
    a.je("dd_pn_sBig_b")
    a.cmp_ri(RCX, ord('i'))
    a.jne("dd_pn_sBig_chk")
    a.inc(R12)
    a.load8(RCX, R12)
    a.cmp_ri(RCX, ord('B'))
    a.jne("dd_pn_bad")
    a.label("dd_pn_sBig_b")
    a.inc(R12)
    a.label("dd_pn_sBig_chk")
    # 1000^7 / 1024^7 overflows INTMAX_MAX unless factor is 0
    a.test_rr(RBX, RBX)
    a.jnz("dd_pn_after_suf")
    a.test_rr(R14, R14)
    a.jz("dd_pn_after_suf")
    a.mov_ri(RBX, 1)
    a.jmp("dd_pn_after_suf")

    a.label("dd_pn_mul_suf")
    a.test_rr(RBX, RBX)
    a.jnz("dd_pn_after_suf")
    a.test_rr(R14, R14)
    a.jz("dd_pn_after_suf")
    a.mov_rr(RAX, R14)
    a.mul64(R8)
    a.test_rr(RDX, RDX)
    a.jnz("dd_pn_ms_ovf")
    a.test_rr(RAX, RAX)
    a.js("dd_pn_ms_ovf")
    a.mov_rr(R14, RAX)
    a.jmp("dd_pn_after_suf")
    a.label("dd_pn_ms_ovf")
    a.mov_ri(RBX, 1)

    a.label("dd_pn_after_suf")
    a.load8(RCX, R12)
    a.test_rr(RCX, RCX)
    a.jz("dd_pn_apply_fac")
    a.cmp_ri(RCX, ord('x'))
    a.jne("dd_pn_bad")

    a.label("dd_pn_apply_fac")
    a.test_rr(RBX, RBX)
    a.jnz("dd_pn_fac_ovf")
    a.test_rr(R14, R14)
    a.jnz("dd_pn_fac_nz")
    # Exact zero factor!
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, D_PN_ZERO)
    a.xor32(R13)
    a.jmp("dd_pn_next_chk")

    a.label("dd_pn_fac_ovf")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, D_PN_OVF)
    a.jmp("dd_pn_next_chk")

    a.label("dd_pn_fac_nz")
    a.load64(RAX, R15, D_PN_ZERO)
    a.test_rr(RAX, RAX)
    a.jnz("dd_pn_next_chk")
    a.load64(RAX, R15, D_PN_OVF)
    a.test_rr(RAX, RAX)
    a.jnz("dd_pn_next_chk")
    a.mov_rr(RAX, R13)
    a.mul64(R14)
    a.test_rr(RDX, RDX)
    a.jnz("dd_pn_prod_ovf")
    a.test_rr(RAX, RAX)
    a.js("dd_pn_prod_ovf")
    a.mov_rr(R13, RAX)
    a.jmp("dd_pn_next_chk")
    a.label("dd_pn_prod_ovf")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, D_PN_OVF)

    a.label("dd_pn_next_chk")
    a.load8(RCX, R12)
    a.test_rr(RCX, RCX)
    a.jz("dd_pn_finish")
    a.inc(R12)  # skip 'x'
    a.jmp("dd_pn_part")

    a.label("dd_pn_finish")
    a.load64(RAX, R15, D_PN_ZERO)
    a.test_rr(RAX, RAX)
    a.jz("dd_pn_chk_ovf")
    # Result is 0 (0 * anything == 0, even if another factor overflowed!).
    # Emit warning if any factor started with "0x".
    a.load64(R12, R15, D_PN_0X)
    a.test_rr(R12, R12)
    a.jz("dd_pn_ret_zero")
    a.call("rt_err_prog")
    a.lea_rip(RSI, "warn_0x")
    a.call("rt_eputs")
    a.label("dd_pn_ret_zero")
    a.xor32(RAX)
    a.mov_ri(RDX, 1)
    a.pop(R14)
    a.pop(R13)
    a.pop(R12)
    a.pop(RBX)
    a.ret()

    a.label("dd_pn_chk_ovf")
    a.load64(RAX, R15, D_PN_OVF)
    a.test_rr(RAX, RAX)
    a.jnz("dd_pn_bad")
    a.mov_rr(RAX, R13)
    a.mov_ri(RDX, 1)
    a.pop(R14)
    a.pop(R13)
    a.pop(R12)
    a.pop(RBX)
    a.ret()

    a.label("dd_pn_bad")
    a.xor32(RAX)
    a.xor32(RDX)
    a.pop(R14)
    a.pop(R13)
    a.pop(R12)
    a.pop(RBX)
    a.ret()

    # Comma-separated symbol list parser
    def emit_flag_parser(
        fn_name: str,
        slot: int,
        err_lbl: str,
        table: list[tuple[str, int]],
        exclusive: bool = False,
    ):
        a.label(fn_name)
        a.push(R12)
        a.push(R13)
        a.mov_rr(R12, RSI)
        a.label(fn_name + "_lp")
        a.lea_base_disp(RDI, R15, D_TOK)
        a.label(fn_name + "_tok")
        a.load8(RAX, R12)
        a.test_rr(RAX, RAX)
        a.jz(fn_name + "_tok_e")
        a.cmp_ri(RAX, ord(','))
        a.je(fn_name + "_tok_e")
        a.store8_r(RDI, RAX)
        a.inc(RDI)
        a.inc(R12)
        a.jmp(fn_name + "_tok")
        a.label(fn_name + "_tok_e")
        a.xor32(RCX)
        a.store8_r(RDI, RCX)
        for idx, (str_lbl, val) in enumerate(table):
            a.lea_base_disp(RSI, R15, D_TOK)
            a.lea_rip(RDI, str_lbl)
            a.call("rt_streq")
            a.test_rr(RAX, RAX)
            a.jz(f"{fn_name}_n{idx}")
            if exclusive:
                a.mov_ri(RAX, val)
                a.store64(R15, RAX, slot)
            elif val != 0:
                a.load64(RAX, R15, slot)
                a.or_ri(RAX, val)
                a.store64(R15, RAX, slot)
            a.jmp(fn_name + "_matched")
            a.label(f"{fn_name}_n{idx}")
        a.call("rt_err_prog")
        a.lea_rip(RSI, err_lbl)
        a.call("rt_eputs")
        a.lea_base_disp(RSI, R15, D_TOK)
        a.call("rt_eputs")
        a.lea_rip(RSI, "sq_nl")
        a.call("rt_eputs")
        g.exit_(1)

        a.label(fn_name + "_matched")
        a.load8(RAX, R12)
        a.cmp_ri(RAX, ord(','))
        a.jne(fn_name + "_done")
        a.inc(R12)
        a.jmp(fn_name + "_lp")
        a.label(fn_name + "_done")
        a.pop(R13)
        a.pop(R12)
        a.ret()

    emit_flag_parser("dd_parse_conv", D_CONV, "err_invconv", [
        ("c_ascii", CONV_ASCII | CONV_UNBLOCK | CONV_TWOBUFS),
        ("c_ebcdic", CONV_EBCDIC | CONV_BLOCK | CONV_TWOBUFS),
        ("c_ibm", CONV_IBM | CONV_BLOCK | CONV_TWOBUFS),
        ("c_block", CONV_BLOCK | CONV_TWOBUFS),
        ("c_unblock", CONV_UNBLOCK | CONV_TWOBUFS),
        ("c_lcase", CONV_LCASE | CONV_TWOBUFS),
        ("c_ucase", CONV_UCASE | CONV_TWOBUFS),
        ("c_sparse", CONV_SPARSE),
        ("c_swab", CONV_SWAB | CONV_TWOBUFS),
        ("c_noerror", CONV_NOERROR),
        ("c_nocreat", CONV_NOCREAT),
        ("c_excl", CONV_EXCL),
        ("c_notrunc", CONV_NOTRUNC),
        ("c_sync", CONV_SYNC),
        ("c_fdatasync", CONV_FDATASYNC),
        ("c_fsync", CONV_FSYNC),
    ])

    common_flags = [
        ("f_append", FLAG_APPEND),
        ("f_direct", FLAG_DIRECT),
        ("f_directory", FLAG_DIRECTORY),
        ("f_dsync", FLAG_DSYNC),
        ("f_sync", FLAG_SYNC),
        ("f_nonblock", FLAG_NONBLOCK),
        ("f_noatime", FLAG_NOATIME),
        ("f_nocache", FLAG_NOCACHE),
        ("f_noctty", FLAG_NOCTTY),
        ("f_nofollow", FLAG_NOFOLLOW),
        ("f_count_bytes", FLAG_COUNT_BYTES),
        ("f_skip_bytes", FLAG_SKIP_BYTES),
        ("f_seek_bytes", FLAG_SEEK_BYTES),
    ]

    emit_flag_parser(
        "dd_parse_iflag", D_IFLAG, "err_inviflag",
        [("f_fullblock", FLAG_FULLBLOCK)] + common_flags,
    )

    emit_flag_parser(
        "dd_parse_oflag", D_OFLAG, "err_invoflag",
        common_flags,
    )

    emit_flag_parser(
        "dd_parse_status", D_STATUS, "err_invstat",
        [
            ("s_none", STATUS_NONE),
            ("s_noxfer", STATUS_NOXFER),
            ("s_progress", STATUS_PROGRESS),
        ],
        exclusive=True,
    )


if __name__ == "__main__":
    emit_dd()
    print("generated dd")
