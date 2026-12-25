#!/usr/bin/env python3
"""Emit who and pinky ZeroLang coreutils."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gen_tiny import (
    F_ARGC, F_BIG, F_FLAGS, F_PATH, F_SCRATCH, F_STAT, F_STATUS,
    F_TMP, F_TMP2, F_TMP3, G, intent,
)
from gen_tiny_rest import close_fd, open_rd, werr
from gen_tiny_sys import scan_std_help
from gen_sys_identity import (
    CLOCK_REALTIME, F_COUNT, F_FD, F_LEN, F_NOW, F_PTR, F_PTR2, F_USERS,
    ST_MODE, SYS_CLOCK_GETTIME, SYS_READLINK, UTMP_MAX,
    common_extra, extra_operand_exit, open_rsi, print_u64_nonl, read_big,
    stat_rsi,
)
from hexasm import (
    AT_FDCWD, O_RDONLY,
    RAX, RBX, RCX, RDI, RDX, RSI, R8, R9, R10, R11, R12, R13, R14, R15,
    SYS_NEWFSTATAT, SYS_OPENAT, SYS_READ, SYS_WRITE,
)

# Extra frame slots inside [0x23168 .. 0x24000)
F_ENT = 0x23200       # current utmp entry pointer
F_END = 0x23208       # end of utmp buffer
F_FILE = 0x23210      # utmp file path pointer
F_NOPS = 0x23218      # number of non-option operands
F_OP0 = 0x23220       # first operand index
F_TTYBUF = 0x23280    # 128-byte buffer for stdin tty name
F_DEVBUF = 0x23300    # 128-byte buffer for /dev/<line>
F_TIMEBUF = 0x23380   # 32-byte buffer for formatted time
F_PASSWD_LEN = 0x233A0
F_PW_GECOS = 0x233A8
F_PW_DIR = 0x233B0
F_PW_SHELL = 0x233B8
F_PW_FOUND = 0x233C0
F_YEAR = 0x233C8
F_MON = 0x233D0
F_DAY = 0x233D8
F_HOUR = 0x233E0
F_MIN = 0x233E8
F_MESG = 0x233F0
F_OP_LIST = 0x23400   # up to 64 operand pointers (512 bytes)
F_PASSWD = F_BIG + 0x10000  # 32 KiB for /etc/passwd in pinky (F_BIG is 0x3000..0x23000)
PASSWD_MAX_P = 32 * 1024
UTMP_MAX_P = 48 * 1024

ST_ATIME = 72


def write_char(g: G, ch: int) -> None:
    a = g.a
    a.lea_base_disp(RSI, R15, F_SCRATCH)
    a.store8_ri(RSI, ch)
    a.mov_ri(RDX, 1)
    g.write_all_rsi_rdx(1)


def write_spaces_reg(g: G, count_reg) -> None:
    """Write count_reg spaces to stdout. Clobbers RAX, RCX, RDX, RSI, RDI."""
    a = g.a
    a.mov_rr(RCX, count_reg)
    loop, done = g.u("wsp"), g.u("wspd")
    a.label(loop)
    a.cmp_ri(RCX, 0)
    a.jle(done)
    a.push(RCX)
    a.lea_base_disp(RSI, R15, F_SCRATCH)
    a.store8_ri(RSI, ord(" "))
    a.mov_ri(RDX, 1)
    g.write_all_rsi_rdx(1)
    a.pop(RCX)
    a.dec(RCX)
    a.jmp(loop)
    a.label(done)


def write_padded_cstr(g: G, ptr_reg, max_len: int, width: int) -> None:
    """Write NUL-terminated string at ptr_reg (up to max_len) padded with spaces to width."""
    a = g.a
    a.mov_rr(RSI, ptr_reg)
    a.mov_rr(R14, ptr_reg)
    a.xor32(RDX)
    loop, done = g.u("wpl"), g.u("wpd")
    a.label(loop)
    a.cmp_ri(RDX, max_len)
    a.jae(done)
    a.load8(RAX, R14)
    a.test_rr(RAX, RAX)
    a.jz(done)
    a.inc(R14)
    a.inc(RDX)
    a.jmp(loop)
    a.label(done)
    a.push(RDX)
    g.write_all_rsi_rdx(1)
    a.pop(RDX)
    a.mov_ri(RAX, width)
    a.sub_rr(RAX, RDX)
    write_spaces_reg(g, RAX)


def format_utc_time(g: G, sec_reg) -> None:
    """Format unix timestamp in sec_reg into F_TIMEBUF as 'YYYY-MM-DD HH:MM' (16 bytes).
    Uses Howard Hinnant's civil_from_days algorithm (pure integer math).
    """
    a = g.a
    # RAX = unix_sec (unsigned/positive)
    a.mov_rr(RAX, sec_reg)
    # days = sec / 86400, rem = sec % 86400
    a.xor32(RDX)
    a.mov_ri(RCX, 86400)
    a.div(RCX)
    # RAX = days, RDX = sec_of_day
    a.push(RAX)  # save days
    a.mov_rr(RAX, RDX)
    a.xor32(RDX)
    a.mov_ri(RCX, 3600)
    a.div(RCX)
    a.store64(R15, RAX, F_HOUR)
    a.mov_rr(RAX, RDX)
    a.xor32(RDX)
    a.mov_ri(RCX, 60)
    a.div(RCX)
    a.store64(R15, RAX, F_MIN)

    # Pop days into RAX; z = days + 719468
    a.pop(RAX)
    a.add_ri(RAX, 719468)
    # era = z / 146097, doe = z % 146097
    a.xor32(RDX)
    a.mov_ri(RCX, 146097)
    a.div(RCX)
    # RAX = era, RDX = doe
    a.mov_rr(R8, RAX)   # era
    a.mov_rr(R9, RDX)   # doe

    # yoe = (doe - doe/1460 + doe/36524 - doe/146096) / 365
    a.mov_rr(R10, R9)
    a.mov_rr(RAX, R9)
    a.xor32(RDX)
    a.mov_ri(RCX, 1460)
    a.div(RCX)
    a.sub_rr(R10, RAX)

    a.mov_rr(RAX, R9)
    a.xor32(RDX)
    a.mov_ri(RCX, 36524)
    a.div(RCX)
    a.add_rr(R10, RAX)

    a.mov_rr(RAX, R9)
    a.xor32(RDX)
    a.mov_ri(RCX, 146096)
    a.div(RCX)
    a.sub_rr(R10, RAX)

    a.mov_rr(RAX, R10)
    a.xor32(RDX)
    a.mov_ri(RCX, 365)
    a.div(RCX)
    a.mov_rr(R10, RAX)  # yoe

    # y = yoe + era * 400
    a.mov_rr(RAX, R8)
    a.imul_ri(RAX, 400)
    a.add_rr(RAX, R10)
    a.mov_rr(R11, RAX)  # y

    # doy = doe - (365*yoe + yoe/4 - yoe/100)
    a.mov_rr(RAX, R10)
    a.imul_ri(RAX, 365)
    a.mov_rr(RBX, RAX)
    a.mov_rr(RAX, R10)
    a.shr_ri(RAX, 2)
    a.add_rr(RBX, RAX)
    a.mov_rr(RAX, R10)
    a.xor32(RDX)
    a.mov_ri(RCX, 100)
    a.div(RCX)
    a.sub_rr(RBX, RAX)
    a.mov_rr(R12, R9)
    a.sub_rr(R12, RBX)  # doy

    # mp = (5*doy + 2) / 153
    a.mov_rr(RAX, R12)
    a.imul_ri(RAX, 5)
    a.add_ri(RAX, 2)
    a.xor32(RDX)
    a.mov_ri(RCX, 153)
    a.div(RCX)
    a.mov_rr(R13, RAX)  # mp

    # d = doy - (153*mp + 2)/5 + 1
    a.mov_rr(RAX, R13)
    a.imul_ri(RAX, 153)
    a.add_ri(RAX, 2)
    a.xor32(RDX)
    a.mov_ri(RCX, 5)
    a.div(RCX)
    a.mov_rr(RBX, R12)
    a.sub_rr(RBX, RAX)
    a.inc(RBX)
    a.store64(R15, RBX, F_DAY)

    # m = mp + (mp < 10 ? 3 : -9)
    a.cmp_ri(R13, 10)
    m_ge = g.u("mge")
    m_dn = g.u("mdn")
    a.jae(m_ge)
    a.add_ri(R13, 3)
    a.jmp(m_dn)
    a.label(m_ge)
    a.sub_ri(R13, 9)
    a.label(m_dn)
    a.store64(R15, R13, F_MON)

    # y += (m <= 2)
    a.cmp_ri(R13, 2)
    y_dn = g.u("ydn")
    a.ja(y_dn)
    a.inc(R11)
    a.label(y_dn)
    a.store64(R15, R11, F_YEAR)

    # Write 'YYYY-MM-DD HH:MM' into F_TIMEBUF
    a.lea_base_disp(RDI, R15, F_TIMEBUF)
    # Year (4 digits)
    a.load64(RAX, R15, F_YEAR)
    a.xor32(RDX)
    a.mov_ri(RCX, 1000)
    a.div(RCX)
    a.add_ri(RAX, ord("0"))
    a.store8_r(RDI, RAX)
    a.mov_rr(RAX, RDX)
    a.xor32(RDX)
    a.mov_ri(RCX, 100)
    a.div(RCX)
    a.add_ri(RAX, ord("0"))
    a.store8_r(RDI, RAX, 1)
    a.mov_rr(RAX, RDX)
    a.xor32(RDX)
    a.mov_ri(RCX, 10)
    a.div(RCX)
    a.add_ri(RAX, ord("0"))
    a.store8_r(RDI, RAX, 2)
    a.add_ri(RDX, ord("0"))
    a.store8_r(RDI, RDX, 3)
    a.store8_ri(RDI, ord("-"), 4)

    def _put2(slot: int, off: int) -> None:
        a.load64(RAX, R15, slot)
        a.xor32(RDX)
        a.mov_ri(RCX, 10)
        a.div(RCX)
        a.add_ri(RAX, ord("0"))
        a.store8_r(RDI, RAX, off)
        a.add_ri(RDX, ord("0"))
        a.store8_r(RDI, RDX, off + 1)

    _put2(F_MON, 5)
    a.store8_ri(RDI, ord("-"), 7)
    _put2(F_DAY, 8)
    a.store8_ri(RDI, ord(" "), 10)
    _put2(F_HOUR, 11)
    a.store8_ri(RDI, ord(":"), 13)
    _put2(F_MIN, 14)


def emit_who() -> None:
    g = G("who")
    help_txt = (
        b"Usage: who [OPTION]... [ FILE | ARG1 ARG2 ]\n"
        b"Print information about users who are currently logged in.\n\n"
        b"  -a, --all         same as -b -d --login -p -r -t -T -u\n"
        b"  -b, --boot        time of last system boot\n"
        b"  -d, --dead        print dead processes\n"
        b"  -H, --heading     print line of column headings\n"
        b"  -l, --login       print system login processes\n"
        b"      --lookup      attempt to canonicalize hostnames via DNS\n"
        b"  -m                only hostname and user associated with standard input\n"
        b"  -p, --process     print active processes spawned by init\n"
        b"  -q, --count       all login names and number of users logged on\n"
        b"  -r, --runlevel    print current runlevel\n"
        b"  -s, --short       print only name, line, and time (default)\n"
        b"  -t, --time        print last system clock change\n"
        b"  -T, -w, --mesg    add user's message status as +, - or ?\n"
        b"  -u, --users       list users logged in, including idle time\n"
        b"      --message     same as -T\n"
        b"      --writable    same as -T\n"
        b"      --help        display this help and exit\n"
        b"      --version     output version information and exit\n"
    )
    g.common(help_txt, b"who (zerolang-coreutils) 0.1.0\n")
    common_extra(g)
    g.addz("utmp", "/var/run/utmp")
    g.addz("fd0", "/proc/self/fd/0")
    g.addz("devpre", "/dev/")
    g.addz("sysboot", "system boot")
    g.addz("clkchg", "clock change")
    g.addz("login_s", "LOGIN")
    g.addz("runlvl", "run-level ")
    g.addz("hdr_s", "NAME     LINE         TIME             COMMENT\n")
    g.addz("hdr_t", "NAME       LINE         TIME             COMMENT\n")
    g.addz("hdr_u", "NAME     LINE         TIME             IDLE          PID COMMENT\n")
    g.addz("hdr_tu", "NAME       LINE         TIME             IDLE          PID COMMENT\n")
    g.addz("qcnt", "# users=")
    g.addz("idle_dot", "  .   ")
    g.addz("idle_old", " old  ")
    g.addz("idle_q", "  ?   ")
    g.addz("l_all", "--all")
    g.addz("l_boot", "--boot")
    g.addz("l_dead", "--dead")
    g.addz("l_head", "--heading")
    g.addz("l_login", "--login")
    g.addz("l_lookup", "--lookup")
    g.addz("l_proc", "--process")
    g.addz("l_count", "--count")
    g.addz("l_run", "--runlevel")
    g.addz("l_short", "--short")
    g.addz("l_time", "--time")
    g.addz("l_mesg", "--mesg")
    g.addz("l_msg", "--message")
    g.addz("l_writ", "--writable")
    g.addz("l_users", "--users")

    # Flag bits
    FL_B = 1
    FL_D = 2
    FL_H = 4
    FL_L = 8
    FL_M = 16
    FL_P = 32
    FL_Q = 64
    FL_R = 128
    FL_T = 256
    FL_MESG = 512
    FL_U = 1024
    FL_S = 2048
    FL_FILT = 4096

    g.startup()
    scan_std_help(g)
    a = g.a

    # Zero state
    a.xor32(RAX)
    a.store64(R15, RAX, F_FLAGS)
    a.store64(R15, RAX, F_NOPS)
    a.store64(R15, RAX, F_USERS)

    # Parse options
    a.mov_ri(R13, 1)
    a.label("wh_opt")
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("wh_opt_done")
    g.argv_i(R13, RDI)
    g.eq_opt(RDI, "dashdash", "wh_dd", "wh_chk_dash")
    a.label("wh_chk_dash")
    a.load8(RAX, RDI)
    a.cmp_ri(RAX, ord("-"))
    a.jne("wh_operand")
    a.load8(RAX, RDI, 1)
    a.test_rr(RAX, RAX)
    a.jz("wh_operand")
    a.cmp_ri(RAX, ord("-"))
    a.je("wh_long")

    # Short options cluster
    a.lea_base_disp(R14, RDI, 1)
    a.label("wh_sh")
    a.load8(RAX, R14)
    a.test_rr(RAX, RAX)
    a.jz("wh_next_arg")

    short_map = [
        ("a", FL_B | FL_D | FL_L | FL_P | FL_R | FL_T | FL_MESG | FL_U | FL_FILT),
        ("b", FL_B | FL_FILT),
        ("d", FL_D | FL_FILT),
        ("H", FL_H),
        ("l", FL_L | FL_FILT),
        ("m", FL_M),
        ("p", FL_P | FL_FILT),
        ("q", FL_Q),
        ("r", FL_R | FL_FILT),
        ("s", FL_S),
        ("t", FL_T | FL_FILT),
        ("T", FL_MESG),
        ("w", FL_MESG),
        ("u", FL_U | FL_FILT),
    ]
    for ch, bits in short_map:
        nxt = g.u("shn")
        a.cmp_ri(RAX, ord(ch))
        a.jne(nxt)
        a.load64(RCX, R15, F_FLAGS)
        a.or_ri(RCX, bits)
        a.store64(R15, RCX, F_FLAGS)
        a.inc(R14)
        a.jmp("wh_sh")
        a.label(nxt)
    # Unknown short option -> exit 1
    g.write_prog_err()
    werr(g, "extra")
    a.mov_rr(RSI, RDI)
    g.write_cstr(RSI, 2)
    werr(g, "qnl")
    g.try_help()
    g.exit_(1)

    # Long options
    a.label("wh_long")
    long_map = [
        ("l_all", FL_B | FL_D | FL_L | FL_P | FL_R | FL_T | FL_MESG | FL_U | FL_FILT),
        ("l_boot", FL_B | FL_FILT),
        ("l_dead", FL_D | FL_FILT),
        ("l_head", FL_H),
        ("l_login", FL_L | FL_FILT),
        ("l_lookup", 0),
        ("l_proc", FL_P | FL_FILT),
        ("l_count", FL_Q),
        ("l_run", FL_R | FL_FILT),
        ("l_short", FL_S),
        ("l_time", FL_T | FL_FILT),
        ("l_mesg", FL_MESG),
        ("l_msg", FL_MESG),
        ("l_writ", FL_MESG),
        ("l_users", FL_U | FL_FILT),
    ]
    for lbl, bits in long_map:
        hit = g.u("lh")
        nxt = g.u("ln")
        g.eq_opt(RDI, lbl, hit, nxt)
        a.label(hit)
        if bits:
            a.load64(RCX, R15, F_FLAGS)
            a.or_ri(RCX, bits)
            a.store64(R15, RCX, F_FLAGS)
        a.jmp("wh_next_arg")
        a.label(nxt)
    extra_operand_exit(g)

    a.label("wh_dd")
    a.inc(R13)
    a.label("wh_dd_loop")
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("wh_opt_done")
    a.label("wh_operand")
    a.load64(RCX, R15, F_NOPS)
    a.cmp_ri(RCX, 2)
    a.jb("wh_op_ok")
    extra_operand_exit(g)
    a.label("wh_op_ok")
    a.test_rr(RCX, RCX)
    a.jnz("wh_op_second")
    a.store64(R15, R13, F_OP0)
    a.label("wh_op_second")
    a.inc(RCX)
    a.store64(R15, RCX, F_NOPS)
    a.label("wh_next_arg")
    a.inc(R13)
    a.jmp("wh_opt")

    a.label("wh_opt_done")
    # Decide utmp file and -m
    a.load64(RCX, R15, F_NOPS)
    a.cmp_ri(RCX, 1)
    a.je("wh_use_file")
    a.cmp_ri(RCX, 2)
    a.jne("wh_use_def")
    # 2 operands -> -m implied, default utmp
    a.load64(RAX, R15, F_FLAGS)
    a.or_ri(RAX, FL_M)
    a.store64(R15, RAX, F_FLAGS)
    a.label("wh_use_def")
    a.lea_rip(RSI, "utmp")
    a.store64(R15, RSI, F_FILE)
    a.jmp("wh_tty_check")
    a.label("wh_use_file")
    a.load64(R13, R15, F_OP0)
    g.argv_i(R13, RSI)
    a.store64(R15, RSI, F_FILE)

    # If -m, resolve /proc/self/fd/0 -> strip /dev/
    a.label("wh_tty_check")
    a.lea_base_disp(RDI, R15, F_TTYBUF)
    a.store8_ri(RDI, 0)
    a.load64(RAX, R15, F_FLAGS)
    a.test_ri(RAX, FL_M)
    a.jz("wh_get_now")
    a.mov_ri32(RAX, SYS_READLINK)
    g.sys.add("readlink")
    a.lea_rip(RDI, "fd0")
    a.lea_base_disp(RSI, R15, F_TTYBUF)
    a.mov_ri(RDX, 120)
    a.syscall("readlink fd0")
    a.test_rr(RAX, RAX)
    a.jle("wh_get_now")
    a.lea_base_disp(RDI, R15, F_TTYBUF)
    a.add_rr(RDI, RAX)
    a.store8_ri(RDI, 0)

    # Get current time for idle calculation
    a.label("wh_get_now")
    a.mov_ri32(RAX, SYS_CLOCK_GETTIME)
    g.sys.add("clock_gettime")
    a.mov_ri32(RDI, CLOCK_REALTIME)
    a.lea_base_disp(RSI, R15, F_SCRATCH)
    a.syscall("clock_gettime")
    a.load64(RAX, R15, F_SCRATCH)
    a.store64(R15, RAX, F_NOW)

    # Open utmp file
    a.load64(RSI, R15, F_FILE)
    open_rsi(g)
    a.test_rr(RAX, RAX)
    a.jns("wh_opened")
    # Missing utmp: if -q, print "\n# users=0\n", else if -H print header, then exit 0
    a.xor32(RAX)
    a.store64(R15, RAX, F_COUNT)
    a.jmp("wh_process")

    a.label("wh_opened")
    a.store64(R15, RAX, F_FD)
    read_big(g, UTMP_MAX)

    a.label("wh_process")
    a.lea_base_disp(R8, R15, F_BIG)
    a.load64(R9, R15, F_COUNT)
    a.add_rr(R9, R8)
    a.store64(R15, R8, F_ENT)
    a.store64(R15, R9, F_END)

    # Check -q (count mode)
    a.load64(RAX, R15, F_FLAGS)
    a.test_ri(RAX, FL_Q)
    a.jz("wh_normal")

    # -q mode: print space-separated USER_PROCESS names, then "\n# users=N\n"
    a.label("wh_q_loop")
    a.load64(R8, R15, F_ENT)
    a.load64(R9, R15, F_END)
    a.mov_rr(RAX, R8)
    a.add_ri(RAX, 384)
    a.cmp_rr(RAX, R9)
    a.ja("wh_q_done")
    a.load8(RAX, R8)
    a.cmp_ri(RAX, 7)
    a.jne("wh_q_next")
    a.load8(RAX, R8, 44)
    a.test_rr(RAX, RAX)
    a.jz("wh_q_next")
    a.load64(RCX, R15, F_USERS)
    a.test_rr(RCX, RCX)
    a.jz("wh_q_nosp")
    write_char(g, ord(" "))
    a.label("wh_q_nosp")
    a.load64(R8, R15, F_ENT)
    a.lea_base_disp(RSI, R8, 44)
    a.mov_rr(R14, RSI)
    a.xor32(RDX)
    a.label("wh_q_ln")
    a.cmp_ri(RDX, 32)
    a.jae("wh_q_wr")
    a.load8(RAX, R14)
    a.test_rr(RAX, RAX)
    a.jz("wh_q_wr")
    a.inc(R14)
    a.inc(RDX)
    a.jmp("wh_q_ln")
    a.label("wh_q_wr")
    g.write_all_rsi_rdx(1)
    a.load64(RCX, R15, F_USERS)
    a.inc(RCX)
    a.store64(R15, RCX, F_USERS)
    a.label("wh_q_next")
    a.load64(R8, R15, F_ENT)
    a.add_ri(R8, 384)
    a.store64(R15, R8, F_ENT)
    a.jmp("wh_q_loop")

    a.label("wh_q_done")
    write_char(g, 0x0A)
    g.write_label("qcnt", 8, 1)
    a.load64(RAX, R15, F_USERS)
    print_u64_nonl(g, RAX)
    write_char(g, 0x0A)
    g.exit_(0)

    # Normal mode
    a.label("wh_normal")
    # Print heading if -H
    a.load64(RAX, R15, F_FLAGS)
    a.test_ri(RAX, FL_H)
    a.jz("wh_loop")
    a.test_ri(RAX, FL_U | FL_D | FL_L | FL_P)
    a.jnz("wh_hdr_u")
    a.test_ri(RAX, FL_MESG)
    a.jnz("wh_hdr_t")
    g.write_label("hdr_s", 47, 1)
    a.jmp("wh_loop")
    a.label("wh_hdr_t")
    g.write_label("hdr_t", 49, 1)
    a.jmp("wh_loop")
    a.label("wh_hdr_u")
    a.test_ri(RAX, FL_MESG)
    a.jnz("wh_hdr_tu")
    g.write_label("hdr_u", 65, 1)
    a.jmp("wh_loop")
    a.label("wh_hdr_tu")
    g.write_label("hdr_tu", 67, 1)

    # Iterate utmp entries
    a.label("wh_loop")
    a.load64(R8, R15, F_ENT)
    a.load64(R9, R15, F_END)
    a.mov_rr(RAX, R8)
    a.add_ri(RAX, 384)
    a.cmp_rr(RAX, R9)
    a.ja("wh_done")

    a.load8(R10, R8)  # ut_type (low byte)
    a.load64(R11, R15, F_FLAGS)

    # Check if USER_PROCESS (7)
    a.cmp_ri(R10, 7)
    a.jne("wh_not_user")
    # Show USER_PROCESS if (FL_U set) or (FL_FILT not set)
    a.test_ri(R11, FL_U)
    a.jnz("wh_do_user")
    a.test_ri(R11, FL_FILT)
    a.jnz("wh_next")
    a.label("wh_do_user")
    a.load8(RAX, R8, 44)
    a.test_rr(RAX, RAX)
    a.jz("wh_next")

    # If -m, check ut_line matches F_TTYBUF (after /dev/)
    a.test_ri(R11, FL_M)
    a.jz("wh_user_go")
    a.lea_base_disp(RDI, R15, F_TTYBUF)
    # Check if starts with "/dev/"
    a.load8(RAX, RDI)
    a.cmp_ri(RAX, ord("/"))
    a.jne("wh_next")
    a.load8(RAX, RDI, 1)
    a.cmp_ri(RAX, ord("d"))
    a.jne("wh_next")
    a.load8(RAX, RDI, 2)
    a.cmp_ri(RAX, ord("e"))
    a.jne("wh_next")
    a.load8(RAX, RDI, 3)
    a.cmp_ri(RAX, ord("v"))
    a.jne("wh_next")
    a.load8(RAX, RDI, 4)
    a.cmp_ri(RAX, ord("/"))
    a.jne("wh_next")
    a.add_ri(RDI, 5)
    a.lea_base_disp(RSI, R8, 8)
    g.streq_rsi_rdi("wh_user_go", "wh_next")

    a.label("wh_user_go")
    # Build /dev/<line> and stat it if -T or -u
    a.mov_ri(RAX, ord("?"))
    a.store64(R15, RAX, F_MESG)
    a.load64(R11, R15, F_FLAGS)
    a.test_ri(R11, FL_MESG | FL_U)
    a.jz("wh_user_print")
    a.lea_base_disp(RDI, R15, F_DEVBUF)
    a.store8_ri(RDI, ord("/"), 0)
    a.store8_ri(RDI, ord("d"), 1)
    a.store8_ri(RDI, ord("e"), 2)
    a.store8_ri(RDI, ord("v"), 3)
    a.store8_ri(RDI, ord("/"), 4)
    a.add_ri(RDI, 5)
    a.load64(R8, R15, F_ENT)
    a.lea_base_disp(RSI, R8, 8)
    a.xor32(RCX)
    a.label("wh_cpdev")
    a.cmp_ri(RCX, 32)
    a.jae("wh_cpdev_d")
    a.load8(RAX, RSI)
    a.store8_r(RDI, RAX)
    a.test_rr(RAX, RAX)
    a.jz("wh_cpdev_d")
    a.inc(RSI)
    a.inc(RDI)
    a.inc(RCX)
    a.jmp("wh_cpdev")
    a.label("wh_cpdev_d")
    a.store8_ri(RDI, 0)
    a.lea_base_disp(RSI, R15, F_DEVBUF)
    stat_rsi(g, F_STAT)
    a.test_rr(RAX, RAX)
    a.js("wh_user_print")
    a.load32(RAX, R15, F_STAT + ST_MODE)
    a.and_ri(RAX, 0o20)
    a.jz("wh_mesg_minus")
    a.mov_ri(RAX, ord("+"))
    a.store64(R15, RAX, F_MESG)
    a.jmp("wh_user_print")
    a.label("wh_mesg_minus")
    a.mov_ri(RAX, ord("-"))
    a.store64(R15, RAX, F_MESG)

    a.label("wh_user_print")
    a.load64(R8, R15, F_ENT)
    a.lea_base_disp(RAX, R8, 44)
    write_padded_cstr(g, RAX, 32, 8)
    write_char(g, ord(" "))
    a.load64(R11, R15, F_FLAGS)
    a.test_ri(R11, FL_MESG)
    a.jz("wh_u_nomesg")
    a.load64(RAX, R15, F_MESG)
    a.lea_base_disp(RSI, R15, F_SCRATCH)
    a.store8_r(RSI, RAX)
    a.store8_ri(RSI, ord(" "), 1)
    a.mov_ri(RDX, 2)
    g.write_all_rsi_rdx(1)
    a.label("wh_u_nomesg")
    a.load64(R8, R15, F_ENT)
    a.lea_base_disp(RAX, R8, 8)
    write_padded_cstr(g, RAX, 32, 12)
    write_char(g, ord(" "))
    a.load64(R8, R15, F_ENT)
    a.load32(RAX, R8, 340)
    format_utc_time(g, RAX)
    a.lea_base_disp(RSI, R15, F_TIMEBUF)
    a.mov_ri(RDX, 16)
    g.write_all_rsi_rdx(1)

    # If -u, print idle and pid
    a.load64(R11, R15, F_FLAGS)
    a.test_ri(R11, FL_U)
    a.jz("wh_u_host")
    write_char(g, ord(" "))
    g.write_label("idle_dot", 6, 1)
    write_char(g, ord(" "))
    a.load64(R8, R15, F_ENT)
    a.load32(RAX, R8, 4)
    print_u64_nonl(g, RAX)

    # Host in parens if non-empty
    a.label("wh_u_host")
    a.load64(R8, R15, F_ENT)
    a.load8(RAX, R8, 76)
    a.test_rr(RAX, RAX)
    a.jz("wh_u_nl")
    write_char(g, ord(" "))
    write_char(g, ord("("))
    a.load64(R8, R15, F_ENT)
    a.lea_base_disp(RSI, R8, 76)
    a.mov_rr(R14, RSI)
    a.xor32(RDX)
    a.label("wh_hln")
    a.cmp_ri(RDX, 256)
    a.jae("wh_hwr")
    a.load8(RAX, R14)
    a.test_rr(RAX, RAX)
    a.jz("wh_hwr")
    a.inc(R14)
    a.inc(RDX)
    a.jmp("wh_hln")
    a.label("wh_hwr")
    g.write_all_rsi_rdx(1)
    write_char(g, ord(")"))
    a.label("wh_u_nl")
    write_char(g, 0x0A)
    a.jmp("wh_next")

    # Non-USER_PROCESS entries
    a.label("wh_not_user")
    # If -m is set, skip non-user entries
    a.test_ri(R11, FL_M)
    a.jnz("wh_next")

    # BOOT_TIME (2)
    a.cmp_ri(R10, 2)
    a.jne("wh_chk_time")
    a.test_ri(R11, FL_B)
    a.jz("wh_next")
    a.mov_ri(RAX, 9)
    a.test_ri(R11, FL_MESG)
    a.jz("wh_b_sp")
    a.add_ri(RAX, 2)
    a.label("wh_b_sp")
    write_spaces_reg(g, RAX)
    g.write_label("sysboot", 11, 1)
    write_char(g, ord(" "))
    write_char(g, ord(" "))
    a.load64(R8, R15, F_ENT)
    a.load32(RAX, R8, 340)
    format_utc_time(g, RAX)
    a.lea_base_disp(RSI, R15, F_TIMEBUF)
    a.mov_ri(RDX, 16)
    g.write_all_rsi_rdx(1)
    write_char(g, 0x0A)
    a.jmp("wh_next")

    # NEW_TIME (3)
    a.label("wh_chk_time")
    a.cmp_ri(R10, 3)
    a.jne("wh_chk_run")
    a.test_ri(R11, FL_T)
    a.jz("wh_next")
    a.mov_ri(RAX, 9)
    a.test_ri(R11, FL_MESG)
    a.jz("wh_t_sp")
    a.add_ri(RAX, 2)
    a.label("wh_t_sp")
    write_spaces_reg(g, RAX)
    g.write_label("clkchg", 12, 1)
    write_char(g, ord(" "))
    a.load64(R8, R15, F_ENT)
    a.load32(RAX, R8, 340)
    format_utc_time(g, RAX)
    a.lea_base_disp(RSI, R15, F_TIMEBUF)
    a.mov_ri(RDX, 16)
    g.write_all_rsi_rdx(1)
    write_char(g, 0x0A)
    a.jmp("wh_next")

    # RUN_LVL (1)
    a.label("wh_chk_run")
    a.cmp_ri(R10, 1)
    a.jne("wh_chk_login")
    a.test_ri(R11, FL_R)
    a.jz("wh_next")
    a.mov_ri(RAX, 9)
    a.test_ri(R11, FL_MESG)
    a.jz("wh_r_sp")
    a.add_ri(RAX, 2)
    a.label("wh_r_sp")
    write_spaces_reg(g, RAX)
    g.write_label("runlvl", 10, 1)
    a.load64(R8, R15, F_ENT)
    a.load32(RAX, R8, 4)
    a.and_ri(RAX, 0xFF)
    a.lea_base_disp(RSI, R15, F_SCRATCH)
    a.store8_r(RSI, RAX)
    a.mov_ri(RDX, 1)
    g.write_all_rsi_rdx(1)
    write_char(g, ord(" "))
    write_char(g, ord(" "))
    a.load64(R8, R15, F_ENT)
    a.load32(RAX, R8, 340)
    format_utc_time(g, RAX)
    a.lea_base_disp(RSI, R15, F_TIMEBUF)
    a.mov_ri(RDX, 16)
    g.write_all_rsi_rdx(1)
    write_char(g, 0x0A)
    a.jmp("wh_next")

    # LOGIN_PROCESS (6)
    a.label("wh_chk_login")
    a.cmp_ri(R10, 6)
    a.jne("wh_chk_dead")
    a.test_ri(R11, FL_L)
    a.jz("wh_next")
    a.lea_rip(RAX, "login_s")
    write_padded_cstr(g, RAX, 8, 8)
    write_char(g, ord(" "))
    a.load64(R11, R15, F_FLAGS)
    a.test_ri(R11, FL_MESG)
    a.jz("wh_l_nm")
    write_char(g, ord(" "))
    write_char(g, ord(" "))
    a.label("wh_l_nm")
    a.load64(R8, R15, F_ENT)
    a.lea_base_disp(RAX, R8, 8)
    write_padded_cstr(g, RAX, 32, 12)
    write_char(g, ord(" "))
    a.load64(R8, R15, F_ENT)
    a.load32(RAX, R8, 340)
    format_utc_time(g, RAX)
    a.lea_base_disp(RSI, R15, F_TIMEBUF)
    a.mov_ri(RDX, 16)
    g.write_all_rsi_rdx(1)
    write_char(g, 0x0A)
    a.jmp("wh_next")

    # DEAD_PROCESS (8) / INIT_PROCESS (5)
    a.label("wh_chk_dead")
    a.cmp_ri(R10, 8)
    a.je("wh_is_dead")
    a.cmp_ri(R10, 5)
    a.jne("wh_next")
    a.test_ri(R11, FL_P)
    a.jz("wh_next")
    a.jmp("wh_print_proc")
    a.label("wh_is_dead")
    a.test_ri(R11, FL_D)
    a.jz("wh_next")
    a.label("wh_print_proc")
    a.mov_ri(RAX, 9)
    a.test_ri(R11, FL_MESG)
    a.jz("wh_p_sp")
    a.add_ri(RAX, 2)
    a.label("wh_p_sp")
    write_spaces_reg(g, RAX)
    a.load64(R8, R15, F_ENT)
    a.lea_base_disp(RAX, R8, 8)
    write_padded_cstr(g, RAX, 32, 12)
    write_char(g, ord(" "))
    a.load64(R8, R15, F_ENT)
    a.load32(RAX, R8, 340)
    format_utc_time(g, RAX)
    a.lea_base_disp(RSI, R15, F_TIMEBUF)
    a.mov_ri(RDX, 16)
    g.write_all_rsi_rdx(1)
    write_char(g, 0x0A)

    a.label("wh_next")
    a.load64(R8, R15, F_ENT)
    a.add_ri(R8, 384)
    a.store64(R15, R8, F_ENT)
    a.jmp("wh_loop")

    a.label("wh_done")
    g.exit_(0)

    g.finish(intent(
        "who",
        "Print information about users currently logged in from utmp, supporting -a, -b, -d, -H, -l, -m, -p, -q, -r, -s, -t, -T, -u, and optional FILE or ARG1 ARG2.",
        sorted(g.sys),
    ))


def emit_pinky() -> None:
    g = G("pinky")
    help_txt = (
        b"Usage: pinky [OPTION]... [USER]...\n\n"
        b"  -l     produce long format output for the specified USERs\n"
        b"  -b     omit the user's home directory and shell in long format\n"
        b"  -h     omit the user's project file in long format\n"
        b"  -p     omit the user's plan file in long format\n"
        b"  -s     do short format output, this is the default\n"
        b"  -f     omit the line of column headings in short format\n"
        b"  -w     omit the user's full name in short format\n"
        b"  -i     omit the user's full name and remote host in short format\n"
        b"  -q     omit the user's full name, remote host and idle time in short format\n"
        b"      --lookup      attempt to canonicalize hostnames via DNS\n"
        b"      --help        display this help and exit\n"
        b"      --version     output version information and exit\n"
    )
    g.common(help_txt, b"pinky (zerolang-coreutils) 0.1.0\n")
    common_extra(g)
    g.addz("utmp", "/var/run/utmp")
    g.addz("passwd", "/etc/passwd")
    g.addz("l_lookup", "--lookup")
    g.addz("no_user", "no username specified; at least one must be specified when using -l\n")
    g.addz("hdr_def", "Login    Name                 TTY      Idle   When             Where\n")
    g.addz("hdr_w", "Login     TTY      Idle   When             Where\n")
    g.addz("hdr_i", "Login     TTY      Idle   When            \n")
    g.addz("hdr_q", "Login     TTY      When            \n")
    g.addz("lbl_login", "Login name: ")
    g.addz("lbl_real", "In real life:  ")
    g.addz("lbl_dir", "Directory: ")
    g.addz("lbl_shell", "Shell:  ")
    g.addz("qqq", "???")
    g.addz("idle_blank", "      ")

    FL_L = 1
    FL_B = 2
    FL_H = 4
    FL_P = 8
    FL_S = 16
    FL_F = 32
    FL_W = 64
    FL_I = 128
    FL_Q = 256

    g.startup()
    scan_std_help(g)
    a = g.a

    a.xor32(RAX)
    a.store64(R15, RAX, F_FLAGS)
    a.store64(R15, RAX, F_NOPS)
    a.store64(R15, RAX, F_PASSWD_LEN)

    # Parse options
    a.mov_ri(R13, 1)
    a.label("pk_opt")
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("pk_opt_done")
    g.argv_i(R13, RDI)
    g.eq_opt(RDI, "dashdash", "pk_dd", "pk_chk_dash")
    a.label("pk_chk_dash")
    a.load8(RAX, RDI)
    a.cmp_ri(RAX, ord("-"))
    a.jne("pk_operand")
    a.load8(RAX, RDI, 1)
    a.test_rr(RAX, RAX)
    a.jz("pk_operand")
    a.cmp_ri(RAX, ord("-"))
    a.je("pk_long")

    a.lea_base_disp(R14, RDI, 1)
    a.label("pk_sh")
    a.load8(RAX, R14)
    a.test_rr(RAX, RAX)
    a.jz("pk_next_arg")
    for ch, bits in [
        ("l", FL_L), ("b", FL_B), ("h", FL_H), ("p", FL_P),
        ("s", FL_S), ("f", FL_F), ("w", FL_W), ("i", FL_I), ("q", FL_Q),
    ]:
        nxt = g.u("pshn")
        a.cmp_ri(RAX, ord(ch))
        a.jne(nxt)
        a.load64(RCX, R15, F_FLAGS)
        a.or_ri(RCX, bits)
        a.store64(R15, RCX, F_FLAGS)
        a.inc(R14)
        a.jmp("pk_sh")
        a.label(nxt)
    extra_operand_exit(g)

    a.label("pk_long")
    g.eq_opt(RDI, "l_lookup", "pk_next_arg", "pk_bad_long")
    a.label("pk_bad_long")
    extra_operand_exit(g)

    a.label("pk_dd")
    a.inc(R13)
    a.label("pk_dd_loop")
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("pk_opt_done")
    a.label("pk_operand")
    a.load64(RCX, R15, F_NOPS)
    a.cmp_ri(RCX, 64)
    a.jae("pk_next_arg")
    g.argv_i(R13, RAX)
    a.lea_base_disp(R8, R15, F_OP_LIST)
    a.mov_rr(RDX, RCX)
    a.shl_ri(RDX, 3)
    a.add_rr(R8, RDX)
    a.store64(R8, RAX)
    a.inc(RCX)
    a.store64(R15, RCX, F_NOPS)
    a.label("pk_next_arg")
    a.inc(R13)
    a.jmp("pk_opt")

    a.label("pk_opt_done")
    # Load /etc/passwd into F_PASSWD
    open_rd(g, "passwd")
    a.test_rr(RAX, RAX)
    a.js("pk_pw_done")
    a.store64(R15, RAX, F_FD)
    a.lea_base_disp(R14, R15, F_PASSWD)
    a.xor32(RBX)
    a.label("pk_pw_rd")
    a.mov_ri(RCX, PASSWD_MAX_P - 1)
    a.sub_rr(RCX, RBX)
    a.jle("pk_pw_cl")
    a.mov_ri(RDX, 4096)
    a.cmp_rr(RCX, RDX)
    a.jae("pk_pw_go")
    a.mov_rr(RDX, RCX)
    a.label("pk_pw_go")
    a.mov_ri32(RAX, SYS_READ)
    g.sys.add("read")
    a.load64(RDI, R15, F_FD)
    a.mov_rr(RSI, R14)
    a.add_rr(RSI, RBX)
    a.syscall("read passwd")
    a.test_rr(RAX, RAX)
    a.jle("pk_pw_cl")
    a.add_rr(RBX, RAX)
    a.jmp("pk_pw_rd")
    a.label("pk_pw_cl")
    a.load64(RDI, R15, F_FD)
    close_fd(g, RDI)
    a.mov_rr(R8, R14)
    a.add_rr(R8, RBX)
    a.store8_ri(R8, 0)
    a.store64(R15, RBX, F_PASSWD_LEN)
    a.label("pk_pw_done")

    # Helper macro: look up username at F_PTR in F_PASSWD -> sets F_PW_FOUND, F_PW_GECOS, F_PW_DIR, F_PW_SHELL
    def lookup_passwd(tag: str) -> None:
        a.xor32(RAX)
        a.store64(R15, RAX, F_PW_FOUND)
        a.lea_base_disp(R8, R15, F_PASSWD)
        a.load64(R9, R15, F_PASSWD_LEN)
        a.add_rr(R9, R8)
        a.label(f"lp_{tag}")
        a.cmp_rr(R8, R9)
        a.jae(f"lp_end_{tag}")
        a.mov_rr(R14, R8)
        a.load64(R11, R15, F_PTR)
        a.label(f"lpc_{tag}")
        a.load8(RAX, R14)
        a.load8(RCX, R11)
        a.cmp_ri(RAX, ord(":"))
        a.je(f"lpcol_{tag}")
        a.cmp_rr(RAX, RCX)
        a.jne(f"lpnext_{tag}")
        a.test_rr(RCX, RCX)
        a.jz(f"lpnext_{tag}")
        a.inc(R14)
        a.inc(R11)
        a.jmp(f"lpc_{tag}")
        a.label(f"lpcol_{tag}")
        a.load8(RCX, R11)
        a.test_rr(RCX, RCX)
        a.jnz(f"lpnext_{tag}")
        # Match! Skip fields: pass(1), uid(2), gid(3) -> gecos(4), dir(5), shell(6)
        a.mov_ri(RAX, 1)
        a.store64(R15, RAX, F_PW_FOUND)
        a.inc(R14)  # past ':' after name
        for fld in range(3):
            sk = f"lpsk{fld}_{tag}"
            a.label(sk)
            a.cmp_rr(R14, R9)
            a.jae(f"lp_end_{tag}")
            a.load8(RAX, R14)
            a.inc(R14)
            a.cmp_ri(RAX, ord(":"))
            a.jne(sk)
        a.store64(R15, R14, F_PW_GECOS)
        # skip gecos to dir
        a.label(f"lpskg_{tag}")
        a.cmp_rr(R14, R9)
        a.jae(f"lp_end_{tag}")
        a.load8(RAX, R14)
        a.inc(R14)
        a.cmp_ri(RAX, ord(":"))
        a.jne(f"lpskg_{tag}")
        a.store64(R15, R14, F_PW_DIR)
        # skip dir to shell
        a.label(f"lpskd_{tag}")
        a.cmp_rr(R14, R9)
        a.jae(f"lp_end_{tag}")
        a.load8(RAX, R14)
        a.inc(R14)
        a.cmp_ri(RAX, ord(":"))
        a.jne(f"lpskd_{tag}")
        a.store64(R15, R14, F_PW_SHELL)
        a.jmp(f"lp_end_{tag}")
        a.label(f"lpnext_{tag}")
        a.cmp_rr(R8, R9)
        a.jae(f"lp_end_{tag}")
        a.load8(RAX, R8)
        a.inc(R8)
        a.cmp_ri(RAX, 0x0A)
        a.jne(f"lpnext_{tag}")
        a.jmp(f"lp_{tag}")
        a.label(f"lp_end_{tag}")

    def write_field_until(ptr_slot: int, stop1: int, stop2: int, width: int) -> None:
        a.load64(RSI, R15, ptr_slot)
        a.mov_rr(R14, RSI)
        a.xor32(RDX)
        lp, dn = g.u("wfu"), g.u("wfud")
        a.label(lp)
        a.load8(RAX, R14)
        a.test_rr(RAX, RAX)
        a.jz(dn)
        a.cmp_ri(RAX, 0x0A)
        a.je(dn)
        a.cmp_ri(RAX, stop1)
        a.je(dn)
        if stop2:
            a.cmp_ri(RAX, stop2)
            a.je(dn)
        a.inc(R14)
        a.inc(RDX)
        a.jmp(lp)
        a.label(dn)
        a.push(RDX)
        g.write_all_rsi_rdx(1)
        a.pop(RDX)
        if width > 0:
            a.mov_ri(RAX, width)
            a.sub_rr(RAX, RDX)
            write_spaces_reg(g, RAX)

    # Dispatch long vs short format
    a.load64(RAX, R15, F_FLAGS)
    a.test_ri(RAX, FL_L)
    a.jz("pk_short")

    # Long format (-l)
    a.load64(RCX, R15, F_NOPS)
    a.test_rr(RCX, RCX)
    a.jnz("pk_l_go")
    g.write_prog_err()
    g.write_label("no_user", 68, 2)
    g.try_help()
    g.exit_(1)

    a.label("pk_l_go")
    a.xor32(RAX)
    a.store64(R15, RAX, F_TMP)
    a.label("pk_l_loop")
    a.load64(R13, R15, F_TMP)
    a.load64(RAX, R15, F_NOPS)
    a.cmp_rr(R13, RAX)
    a.jae("pk_done")
    a.lea_base_disp(R8, R15, F_OP_LIST)
    a.mov_rr(RAX, R13)
    a.shl_ri(RAX, 3)
    a.add_rr(R8, RAX)
    a.load64(RAX, R8)
    a.store64(R15, RAX, F_PTR)
    lookup_passwd("long")

    # "Login name: %-28sIn real life:  "
    g.write_label("lbl_login", 12, 1)
    a.load64(RAX, R15, F_PTR)
    write_padded_cstr(g, RAX, 64, 28)
    g.write_label("lbl_real", 15, 1)
    a.load64(RAX, R15, F_PW_FOUND)
    a.test_rr(RAX, RAX)
    a.jnz("pk_l_found")
    g.write_label("qqq", 3, 1)
    write_char(g, 0x0A)
    a.jmp("pk_l_next")

    a.label("pk_l_found")
    write_field_until(F_PW_GECOS, ord(":"), ord(","), 0)
    write_char(g, 0x0A)
    a.load64(RAX, R15, F_FLAGS)
    a.test_ri(RAX, FL_B)
    a.jnz("pk_l_nl")
    g.write_label("lbl_dir", 11, 1)
    write_field_until(F_PW_DIR, ord(":"), 0, 29)
    g.write_label("lbl_shell", 8, 1)
    write_field_until(F_PW_SHELL, ord(":"), 0, 0)
    write_char(g, 0x0A)
    a.label("pk_l_nl")
    write_char(g, 0x0A)

    a.label("pk_l_next")
    a.load64(R13, R15, F_TMP)
    a.inc(R13)
    a.store64(R15, R13, F_TMP)
    a.jmp("pk_l_loop")

    # Short format (-s, default)
    a.label("pk_short")
    # Print heading unless -f
    a.load64(RAX, R15, F_FLAGS)
    a.test_ri(RAX, FL_F)
    a.jnz("pk_s_open")
    a.test_ri(RAX, FL_Q)
    a.jnz("pk_hq")
    a.test_ri(RAX, FL_I)
    a.jnz("pk_hi")
    a.test_ri(RAX, FL_W)
    a.jnz("pk_hw")
    g.write_label("hdr_def", 69, 1)
    a.jmp("pk_s_open")
    a.label("pk_hw")
    g.write_label("hdr_w", 49, 1)
    a.jmp("pk_s_open")
    a.label("pk_hi")
    g.write_label("hdr_i", 43, 1)
    a.jmp("pk_s_open")
    a.label("pk_hq")
    g.write_label("hdr_q", 36, 1)

    a.label("pk_s_open")
    a.lea_rip(RSI, "utmp")
    open_rsi(g)
    a.test_rr(RAX, RAX)
    a.js("pk_done")
    a.store64(R15, RAX, F_FD)
    read_big(g, UTMP_MAX_P)

    a.lea_base_disp(R8, R15, F_BIG)
    a.load64(R9, R15, F_COUNT)
    a.add_rr(R9, R8)
    a.store64(R15, R8, F_ENT)
    a.store64(R15, R9, F_END)

    a.label("pk_s_loop")
    a.load64(R8, R15, F_ENT)
    a.load64(R9, R15, F_END)
    a.mov_rr(RAX, R8)
    a.add_ri(RAX, 384)
    a.cmp_rr(RAX, R9)
    a.ja("pk_done")
    a.load8(RAX, R8)
    a.cmp_ri(RAX, 7)
    a.jne("pk_s_next")
    a.load8(RAX, R8, 44)
    a.test_rr(RAX, RAX)
    a.jz("pk_s_next")

    # If operands specified, check if ut_user matches any operand
    a.load64(RCX, R15, F_NOPS)
    a.test_rr(RCX, RCX)
    a.jz("pk_s_match")
    a.xor32(RAX)
    a.store64(R15, RAX, F_TMP)
    a.label("pk_s_flt")
    a.load64(R13, R15, F_TMP)
    a.load64(RAX, R15, F_NOPS)
    a.cmp_rr(R13, RAX)
    a.jae("pk_s_next")
    a.lea_base_disp(R10, R15, F_OP_LIST)
    a.mov_rr(RAX, R13)
    a.shl_ri(RAX, 3)
    a.add_rr(R10, RAX)
    a.load64(RDI, R10)
    a.load64(R8, R15, F_ENT)
    a.lea_base_disp(RSI, R8, 44)
    g.streq_rsi_rdi("pk_s_match", "pk_s_fltn")
    a.label("pk_s_fltn")
    a.load64(R13, R15, F_TMP)
    a.inc(R13)
    a.store64(R15, R13, F_TMP)
    a.jmp("pk_s_flt")

    a.label("pk_s_match")
    # Print Login (width 8 + space)
    a.load64(R8, R15, F_ENT)
    a.lea_base_disp(RAX, R8, 44)
    a.store64(R15, RAX, F_PTR)
    write_padded_cstr(g, RAX, 32, 8)
    write_char(g, ord(" "))

    # Print Name unless -w/-i/-q
    a.load64(R11, R15, F_FLAGS)
    a.test_ri(R11, FL_W | FL_I | FL_Q)
    a.jnz("pk_s_tty")
    lookup_passwd("short")
    a.load64(RAX, R15, F_PW_FOUND)
    a.test_rr(RAX, RAX)
    a.jnz("pk_s_gn")
    a.lea_rip(RAX, "qqq")
    write_padded_cstr(g, RAX, 3, 20)
    a.jmp("pk_s_gsp")
    a.label("pk_s_gn")
    write_field_until(F_PW_GECOS, ord(":"), ord(","), 20)
    a.label("pk_s_gsp")
    write_char(g, ord(" "))

    # Print TTY (width 8 + space)
    a.label("pk_s_tty")
    a.load64(R8, R15, F_ENT)
    a.lea_base_disp(RAX, R8, 8)
    write_padded_cstr(g, RAX, 32, 8)
    write_char(g, ord(" "))

    # Print Idle unless -q
    a.load64(R11, R15, F_FLAGS)
    a.test_ri(R11, FL_Q)
    a.jnz("pk_s_when")
    g.write_label("idle_blank", 6, 1)
    write_char(g, ord(" "))

    # Print When (YYYY-MM-DD HH:MM)
    a.label("pk_s_when")
    a.load64(R8, R15, F_ENT)
    a.load32(RAX, R8, 340)
    format_utc_time(g, RAX)
    a.lea_base_disp(RSI, R15, F_TIMEBUF)
    a.mov_ri(RDX, 16)
    g.write_all_rsi_rdx(1)

    # Print Where unless -i/-q
    a.load64(R11, R15, F_FLAGS)
    a.test_ri(R11, FL_I | FL_Q)
    a.jnz("pk_s_nl")
    a.load64(R8, R15, F_ENT)
    a.load8(RAX, R8, 76)
    a.test_rr(RAX, RAX)
    a.jz("pk_s_nl")
    write_char(g, ord(" "))
    a.load64(R8, R15, F_ENT)
    a.lea_base_disp(RSI, R8, 76)
    a.mov_rr(R14, RSI)
    a.xor32(RDX)
    a.label("pk_hln")
    a.cmp_ri(RDX, 256)
    a.jae("pk_hwr")
    a.load8(RAX, R14)
    a.test_rr(RAX, RAX)
    a.jz("pk_hwr")
    a.inc(R14)
    a.inc(RDX)
    a.jmp("pk_hln")
    a.label("pk_hwr")
    g.write_all_rsi_rdx(1)

    a.label("pk_s_nl")
    write_char(g, 0x0A)

    a.label("pk_s_next")
    a.load64(R8, R15, F_ENT)
    a.add_ri(R8, 384)
    a.store64(R15, R8, F_ENT)
    a.jmp("pk_s_loop")

    a.label("pk_done")
    g.exit_(0)

    g.finish(intent(
        "pinky",
        "Lightweight finger utility printing short or long user information from utmp and /etc/passwd, supporting -l, -b, -h, -p, -s, -f, -w, -i, and -q.",
        sorted(g.sys),
    ))


def main() -> None:
    emit_who()
    emit_pinky()


if __name__ == "__main__":
    main()
