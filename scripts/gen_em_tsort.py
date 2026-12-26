#!/usr/bin/env python3
"""Generate ZeroLang tsort with open-addressed hash interning and buffered I/O."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gen_em_common import EM, F_ARGC, F_FD, F_HEAP, F_STATUS, help_ver
from hexasm import (
    RAX, RBX, RCX, RDI, RDX, RSI, R8, R9, R10, R11, R12, R13, R14, R15,
    SYS_READ, SYS_WRITE,
)

# Node fields (64 bytes per node, 1 cache line)
N_STR = 0
N_LEN = 8
N_HASH = 16
N_COUNT = 24
N_PRINTED = 32
N_QLINK = 40
N_TOP = 48
N_SIZE = 64

# Successor edge fields (16 bytes)
S_SUC = 0
S_NEXT = 8
S_SIZE = 16

# Heap layout inside 8 MiB MAP_ANON region at F_HEAP (demand-paged & zero-initialized):
HT_SLOTS = 65536
HT_MASK = HT_SLOTS - 1
OFF_HT = 0x000000          # 512 KiB: 65536 Node* pointers
OFF_OUT = 0x080000         # 64 KiB: stdout output buffer
OUT_CAP = 65536
OFF_IN = 0x090000          # 2 MiB: input buffer
IN_CAP = 0x200000
OFF_NODES = 0x290000       # 2.5 MiB: up to 40,960 nodes * 64 B
OFF_EDGES = 0x510000       # 2.5 MiB: up to 163,840 edges * 16 B
OFF_SORT = 0x790000        # 448 KiB: up to 57,344 Node* pointers for sorting

# Frame slots (safely below EM_VSP = 0x27000)
TS_FNAME = 0x24070
TS_INLEN = 0x24078
TS_NNODES = 0x24080
TS_NREM = 0x24088
TS_NODECUR = 0x24090
TS_EDGECUR = 0x24098
TS_OUTLEN = 0x240A0
TS_HEAD = 0x240A8
TS_TAIL = 0x240B0
TS_LOOP = 0x240B8
TS_SORTN = 0x240C0
TS_PREV = 0x240C8
TS_CUR = 0x240D0
TS_INEND = 0x240D8


def emit_tsort() -> None:
    g = EM("tsort")
    help_txt, ver = help_ver("tsort", "[OPTION] [FILE]")
    g.add_common_strings(help_txt, ver)
    g.addz("dash", "-")
    g.addz("err_extra", "extra operand ")
    g.addz("err_odd", ": input contains an odd number of tokens\n")
    g.addz("err_loop", ": input contains a loop:\n")
    g.addz("err_open", ": open failed\n")
    g.addz("sq", "'")
    g.startup_heap()
    a = g.a
    a.call("rt_help_version_sole")

    # Parse args: tsort [FILE]
    a.load64(RAX, R15, F_ARGC)
    a.cmp_ri(RAX, 1)
    a.je("ts_stdin")
    a.cmp_ri(RAX, 2)
    a.je("ts_file")
    # Extra operand is argv[2]
    a.call("rt_err_prog")
    a.lea_rip(RSI, "err_extra")
    a.call("rt_eputs")
    a.lea_rip(RSI, "sq")
    a.call("rt_eputs")
    a.mov_ri(RCX, 2)
    a.call("rt_argv")
    a.mov_rr(RSI, RAX)
    a.call("rt_eputs")
    a.lea_rip(RSI, "sq")
    a.call("rt_eputs")
    a.lea_rip(RSI, "nlz")
    a.call("rt_eputs")
    a.call("rt_try_help")
    g.exit_(1)

    a.label("ts_file")
    a.mov_ri(RCX, 1)
    a.call("rt_argv")
    a.mov_rr(RSI, RAX)
    a.store64(R15, RSI, TS_FNAME)
    a.lea_rip(RDI, "dash")
    a.call("rt_streq")
    a.test_rr(RAX, RAX)
    a.jnz("ts_stdin")
    a.load64(RSI, R15, TS_FNAME)
    a.call("rt_open")
    a.cmp_ri(RAX, 0)
    a.jl("ts_openfail")
    a.store64(R15, RAX, F_FD)
    a.jmp("ts_read")

    a.label("ts_openfail")
    a.call("rt_err_prog")
    a.load64(RSI, R15, TS_FNAME)
    a.call("rt_eputs")
    a.lea_rip(RSI, "err_open")
    a.call("rt_eputs")
    g.exit_(1)

    a.label("ts_stdin")
    a.xor32(RAX)
    a.store64(R15, RAX, F_FD)
    a.lea_rip(RAX, "dash")
    a.store64(R15, RAX, TS_FNAME)

    # Read entire input into F_HEAP + OFF_IN using inline read() syscalls (zero vcalls).
    a.label("ts_read")
    g.sys.add("read")
    a.load64(R12, R15, F_HEAP)
    a.lea_base_disp(R14, R12, OFF_IN)     # input buffer base
    a.xor32(R13)                          # total bytes read
    a.load64(RBX, R15, F_FD)
    a.label("ts_rdmore")
    a.mov_ri32(RAX, SYS_READ)
    a.mov_rr(RDI, RBX)
    a.lea_idx(RSI, R14, R13, 1)
    a.mov_ri32(RDX, 65536)
    a.syscall("read")
    a.test_rr(RAX, RAX)
    a.jle("ts_rddone")
    a.add_rr(R13, RAX)
    a.cmp_ri(R13, IN_CAP - 65536)
    a.jb("ts_rdmore")
    a.label("ts_rddone")
    a.lea_idx(RAX, R14, R13, 1)
    a.store8_ri(RAX, 0)
    a.store64(R15, R13, TS_INLEN)
    a.store64(R15, RAX, TS_INEND)

    # Initialize pool cursors and counters.
    a.lea_base_disp(RAX, R12, OFF_NODES)
    a.store64(R15, RAX, TS_NODECUR)
    a.lea_base_disp(RAX, R12, OFF_EDGES)
    a.store64(R15, RAX, TS_EDGECUR)
    a.xor32(RAX)
    a.store64(R15, RAX, TS_NNODES)
    a.store64(R15, RAX, TS_OUTLEN)
    a.store64(R15, RAX, TS_PREV)

    # Single-pass inline tokenizer + FNV-1a hash + open-addressed hash table interning + edge recording.
    # Register map during tokenization:
    #   R14 = cursor in input buffer
    #   R13 = heap base (also hash table base since OFF_HT == 0)
    #   R12 = prev_node (0 if expecting first token of a pair)
    #   R8  = node_cur (next free Node*)
    a.mov_rr(R13, R12)                    # R13 = heap base = hash table base
    a.lea_base_disp(R14, R13, OFF_IN)     # R14 = cursor
    a.xor32(R12)                          # R12 = prev_node = 0
    a.lea_base_disp(R8, R13, OFF_NODES)   # R8  = node_cur

    a.label("ts_tok")
    # Skip ASCII whitespace: ' ' (0x20) or 0x09..0x0D (\t \n \v \f \r)
    a.label("ts_skip")
    a.load8(RAX, R14)
    a.test_rr(RAX, RAX)
    a.jz("ts_tokdone")
    a.cmp_ri(RAX, 0x20)
    a.je("ts_skip1")
    a.mov_rr(RCX, RAX)
    a.sub_ri(RCX, 9)
    a.cmp_ri(RCX, 4)
    a.ja("ts_tokstart")
    a.label("ts_skip1")
    a.inc(R14)
    a.jmp("ts_skip")

    a.label("ts_tokstart")
    a.mov_rr(R10, R14)                    # R10 = token start
    a.mov_ri32(R9, 0x811C9DC5)            # R9  = FNV-1a hash seed
    a.label("ts_scan")
    a.xor_rr(R9, RAX)
    a.imul_ri(R9, 0x01000193)
    a.inc(R14)
    a.load8(RAX, R14)
    a.test_rr(RAX, RAX)
    a.jz("ts_tok_eof")
    a.cmp_ri(RAX, 0x20)
    a.je("ts_tok_ws")
    a.mov_rr(RCX, RAX)
    a.sub_ri(RCX, 9)
    a.cmp_ri(RCX, 4)
    a.ja("ts_scan")
    a.label("ts_tok_ws")
    # NUL-terminate token in place and advance cursor past delimiter.
    a.mov_rr(R11, R14)
    a.sub_rr(R11, R10)                    # R11 = token len
    a.store8_ri(R14, 0)
    a.inc(R14)
    a.jmp("ts_intern")
    a.label("ts_tok_eof")
    a.mov_rr(R11, R14)
    a.sub_rr(R11, R10)                    # R11 = token len (already NUL-terminated at EOF)

    # Open-addressed hash table lookup/insert: R10=str, R11=len, R9=hash
    a.label("ts_intern")
    a.mov_rr(RDX, R9)
    a.shr_ri(RDX, 16)
    a.xor_rr(RDX, R9)
    a.and_ri(RDX, HT_MASK)                # RDX = slot index
    a.label("ts_probe")
    a.load64_idx(RBX, R13, RDX, 8)        # RBX = ht[slot]
    a.test_rr(RBX, RBX)
    a.jz("ts_ht_miss")
    # Fast reject on length and hash
    a.load64(RAX, RBX, N_LEN)
    a.cmp_rr(RAX, R11)
    a.jne("ts_ht_next")
    a.load64(RAX, RBX, N_HASH)
    a.cmp_rr(RAX, R9)
    a.jne("ts_ht_next")
    # Inline byte/qword equality compare of [RBX+N_STR] vs R10 for R11 bytes
    a.load64(RSI, RBX, N_STR)
    a.mov_rr(RDI, R10)
    a.mov_rr(RCX, R11)
    a.cmp_ri(RCX, 8)
    a.jb("ts_eq1")
    a.label("ts_eq8")
    a.load64(RAX, RSI)
    a.load64(RBP := 5, RDI)
    a.cmp_rr(RAX, RBP)
    a.jne("ts_ht_next")
    a.add_ri(RSI, 8)
    a.add_ri(RDI, 8)
    a.sub_ri(RCX, 8)
    a.cmp_ri(RCX, 8)
    a.jae("ts_eq8")
    a.label("ts_eq1")
    a.test_rr(RCX, RCX)
    a.jz("ts_ht_hit")
    a.load8(RAX, RSI)
    a.load8(RBP, RDI)
    a.cmp_rr(RAX, RBP)
    a.jne("ts_ht_next")
    a.inc(RSI)
    a.inc(RDI)
    a.dec(RCX)
    a.jmp("ts_eq1")

    a.label("ts_ht_next")
    a.inc(RDX)
    a.and_ri(RDX, HT_MASK)
    a.jmp("ts_probe")

    a.label("ts_ht_miss")
    # Allocate new Node from R8 (zero-initialized by MAP_ANON)
    a.mov_rr(RBX, R8)
    a.add_ri(R8, N_SIZE)
    a.store64(RBX, R10, N_STR)
    a.store64(RBX, R11, N_LEN)
    a.store64(RBX, R9, N_HASH)
    a.store64_idx(R13, RDX, RBX, 8)       # ht[slot] = RBX
    a.load64(RAX, R15, TS_NNODES)
    a.inc(RAX)
    a.store64(R15, RAX, TS_NNODES)

    a.label("ts_ht_hit")
    # Pair handling: R12 = prev_node, RBX = curr_node
    a.test_rr(R12, R12)
    a.jz("ts_first_tok")
    # Record directed edge R12 -> RBX unless self-edge (R12 == RBX)
    a.cmp_rr(R12, RBX)
    a.je("ts_pair_done")
    a.load64(RAX, RBX, N_COUNT)
    a.inc(RAX)
    a.store64(RBX, RAX, N_COUNT)
    a.load64(RCX, R15, TS_EDGECUR)
    a.lea_base_disp(RDX, RCX, S_SIZE)
    a.store64(R15, RDX, TS_EDGECUR)
    a.store64(RCX, RBX, S_SUC)
    a.load64(RAX, R12, N_TOP)
    a.store64(RCX, RAX, S_NEXT)
    a.store64(R12, RCX, N_TOP)
    a.label("ts_pair_done")
    a.xor32(R12)
    a.jmp("ts_tok")

    a.label("ts_first_tok")
    a.mov_rr(R12, RBX)
    a.jmp("ts_tok")

    # End of tokenization
    a.label("ts_tokdone")
    a.store64(R15, R8, TS_NODECUR)
    a.test_rr(R12, R12)
    a.jz("ts_sort")
    # Odd number of tokens
    a.call("rt_err_prog")
    a.load64(RSI, R15, TS_FNAME)
    a.call("rt_eputs")
    a.lea_rip(RSI, "err_odd")
    a.call("rt_eputs")
    g.exit_(1)

    # ---- Topological sort ----
    a.label("ts_sort")
    a.load64(RAX, R15, TS_NNODES)
    a.store64(R15, RAX, TS_NREM)

    a.label("ts_loop")
    a.load64(RAX, R15, TS_NREM)
    a.test_rr(RAX, RAX)
    a.jz("ts_done")

    # Scan contiguous nodes array [OFF_NODES .. TS_NODECUR) for count==0 && printed==0.
    # Collect pointers into F_HEAP + OFF_SORT.
    a.load64(R8, R15, F_HEAP)
    a.lea_base_disp(R9, R8, OFF_NODES)
    a.load64(R10, R15, TS_NODECUR)
    a.lea_base_disp(R12, R8, OFF_SORT)
    a.xor32(R13)                          # R13 = n_zeros
    a.label("ts_zscan")
    a.cmp_rr(R9, R10)
    a.jae("ts_zscan_done")
    a.load64(RAX, R9, N_COUNT)
    a.test_rr(RAX, RAX)
    a.jnz("ts_zscan_next")
    a.load64(RAX, R9, N_PRINTED)
    a.test_rr(RAX, RAX)
    a.jnz("ts_zscan_next")
    a.store64_idx(R12, R13, R9, 8)
    a.inc(R13)
    a.label("ts_zscan_next")
    a.add_ri(R9, N_SIZE)
    a.jmp("ts_zscan")

    a.label("ts_zscan_done")
    a.test_rr(R13, R13)
    a.jz("ts_afterq")
    # Sort zero-indegree nodes lexicographically only if > 1 (exact GNU tie-breaking).
    a.cmp_ri(R13, 1)
    a.jbe("ts_qlink_zeros")
    emit_inline_heapsort(a, "hs1")

    # Link sorted zeros[0 .. R13-1] into FIFO queue TS_HEAD .. TS_TAIL.
    a.label("ts_qlink_zeros")
    a.load64(RAX, R12, 0)
    a.store64(R15, RAX, TS_HEAD)
    a.xor32(RCX)
    a.label("ts_ql_loop")
    a.lea_base_disp(RDX, RCX, 1)
    a.load64_idx(R9, R12, RCX, 8)
    a.cmp_rr(RDX, R13)
    a.jae("ts_ql_last")
    a.load64_idx(R10, R12, RDX, 8)
    a.store64(R9, R10, N_QLINK)
    a.mov_rr(RCX, RDX)
    a.jmp("ts_ql_loop")
    a.label("ts_ql_last")
    a.xor32(RAX)
    a.store64(R9, RAX, N_QLINK)
    a.store64(R15, R9, TS_TAIL)

    # Kahn pop loop with buffered stdout (zero vcalls, register-resident!).
    # R12 = head, R11 = tail, R8 = out_buf, R9 = out_len, R10 = n_rem
    a.load64(R12, R15, TS_HEAD)
    a.load64(R11, R15, TS_TAIL)
    a.load64(RAX, R15, F_HEAP)
    a.lea_base_disp(R8, RAX, OFF_OUT)
    a.load64(R9, R15, TS_OUTLEN)
    a.load64(R10, R15, TS_NREM)

    a.label("ts_outloop")
    a.test_rr(R12, R12)
    a.jz("ts_out_save")
    # Append R12->str (R12->len bytes) + '\n' to stdout buffer at R8+R9.
    a.load64(RCX, R12, N_LEN)
    a.lea_idx(RAX, R9, RCX, 1, 1)         # R9 + len + 1
    a.cmp_ri(RAX, OUT_CAP)
    a.jbe("ts_out_fit")
    # Flush buffer via inline write()
    a.test_rr(R9, R9)
    a.jz("ts_out_bigcheck")
    emit_inline_flush_r8_r9(a, g, "fl1")
    a.label("ts_out_bigcheck")
    a.load64(RCX, R12, N_LEN)
    a.cmp_ri(RCX, OUT_CAP - 1)
    a.jbe("ts_out_fit")
    # Extremely long single token (> 64 KiB): write directly + '\n'
    a.store64(R15, R10, TS_NREM)
    a.store64(R15, R11, TS_TAIL)
    a.store64(R15, R12, TS_HEAD)
    a.load64(RSI, R12, N_STR)
    a.mov_rr(RDX, RCX)
    a.mov_ri(RDI, 1)
    a.call("rt_write")
    a.lea_rip(RSI, "nlz")
    a.call("rt_puts")
    a.load64(R12, R15, TS_HEAD)
    a.load64(R11, R15, TS_TAIL)
    a.load64(R10, R15, TS_NREM)
    a.load64(RAX, R15, F_HEAP)
    a.lea_base_disp(R8, RAX, OFF_OUT)
    a.xor32(R9)
    a.jmp("ts_out_copied")

    a.label("ts_out_fit")
    a.load64(RSI, R12, N_STR)
    a.lea_idx(RDI, R8, R9, 1)
    a.add_rr(R9, RCX)
    a.cmp_ri(RCX, 8)
    a.jb("ts_cp1")
    a.label("ts_cp8")
    a.load64(RAX, RSI)
    a.store64(RDI, RAX)
    a.add_ri(RSI, 8)
    a.add_ri(RDI, 8)
    a.sub_ri(RCX, 8)
    a.cmp_ri(RCX, 8)
    a.jae("ts_cp8")
    a.label("ts_cp1")
    a.test_rr(RCX, RCX)
    a.jz("ts_cpnl")
    a.load8(RAX, RSI)
    a.store8_r(RDI, RAX)
    a.inc(RSI)
    a.inc(RDI)
    a.dec(RCX)
    a.jmp("ts_cp1")
    a.label("ts_cpnl")
    a.store8_ri(RDI, 0x0A)
    a.inc(R9)

    a.label("ts_out_copied")
    a.mov_ri(RAX, 1)
    a.store64(R12, RAX, N_PRINTED)
    a.dec(R10)
    # Walk outgoing edges of R12
    a.load64(R13, R12, N_TOP)
    a.label("ts_erase")
    a.test_rr(R13, R13)
    a.jz("ts_eremove")
    a.load64(R14, R13, S_SUC)
    a.load64(RAX, R14, N_COUNT)
    a.dec(RAX)
    a.store64(R14, RAX, N_COUNT)
    a.test_rr(RAX, RAX)
    a.jnz("ts_enext")
    # Append R14 to queue tail R11
    a.xor32(RAX)
    a.store64(R14, RAX, N_QLINK)
    a.store64(R11, R14, N_QLINK)
    a.mov_rr(R11, R14)
    a.label("ts_enext")
    a.load64(R13, R13, S_NEXT)
    a.jmp("ts_erase")

    a.label("ts_eremove")
    a.load64(R12, R12, N_QLINK)
    a.jmp("ts_outloop")

    a.label("ts_out_save")
    a.store64(R15, R9, TS_OUTLEN)
    a.store64(R15, R10, TS_NREM)

    # Queue is empty; if remaining > 0, diagnose and break a cycle.
    a.label("ts_afterq")
    a.load64(RAX, R15, TS_NREM)
    a.test_rr(RAX, RAX)
    a.jz("ts_done")

    # Flush buffered stdout before writing cycle diagnostic to stderr.
    a.load64(R9, R15, TS_OUTLEN)
    a.test_rr(R9, R9)
    a.jz("ts_cyc_msg")
    a.load64(RAX, R15, F_HEAP)
    a.lea_base_disp(R8, RAX, OFF_OUT)
    emit_inline_flush_r8_r9(a, g, "fl2")
    a.store64(R15, R9, TS_OUTLEN)

    a.label("ts_cyc_msg")
    a.call("rt_err_prog")
    a.load64(RSI, R15, TS_FNAME)
    a.call("rt_eputs")
    a.lea_rip(RSI, "err_loop")
    a.call("rt_eputs")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_STATUS)

    # Collect all unprinted nodes into OFF_SORT and sort lexicographically for GNU-exact cycle reporting.
    a.load64(R8, R15, F_HEAP)
    a.lea_base_disp(R9, R8, OFF_NODES)
    a.load64(R10, R15, TS_NODECUR)
    a.lea_base_disp(R12, R8, OFF_SORT)
    a.xor32(R13)
    a.label("ts_cscan")
    a.cmp_rr(R9, R10)
    a.jae("ts_cscan_done")
    a.load64(RAX, R9, N_PRINTED)
    a.test_rr(RAX, RAX)
    a.jnz("ts_cscan_next")
    a.store64_idx(R12, R13, R9, 8)
    a.inc(R13)
    a.label("ts_cscan_next")
    a.add_ri(R9, N_SIZE)
    a.jmp("ts_cscan")

    a.label("ts_cscan_done")
    a.store64(R15, R13, TS_SORTN)
    a.cmp_ri(R13, 1)
    a.jbe("ts_det_start")
    emit_inline_heapsort(a, "hs2")

    a.label("ts_det_start")
    a.xor32(RAX)
    a.store64(R15, RAX, TS_LOOP)
    a.label("ts_det_pass")
    a.xor32(R14)                          # index into OFF_SORT
    a.label("ts_det_walk")
    a.load64(R13, R15, TS_SORTN)
    a.cmp_rr(R14, R13)
    a.jae("ts_det_pass_end")
    a.load64(R8, R15, F_HEAP)
    a.lea_base_disp(R12, R8, OFF_SORT)
    a.load64_idx(RDI, R12, R14, 8)
    a.push(R14)
    a.call("ts_det_act")
    a.pop(R14)
    a.test_rr(RAX, RAX)
    a.jnz("ts_loop")
    a.inc(R14)
    a.jmp("ts_det_walk")
    a.label("ts_det_pass_end")
    a.load64(RAX, R15, TS_LOOP)
    a.test_rr(RAX, RAX)
    a.jnz("ts_det_pass")
    a.jmp("ts_loop")

    # Done: flush remaining stdout buffer and exit.
    a.label("ts_done")
    a.load64(R9, R15, TS_OUTLEN)
    a.test_rr(R9, R9)
    a.jz("ts_exit_check")
    a.load64(RAX, R15, F_HEAP)
    a.lea_base_disp(R8, RAX, OFF_OUT)
    emit_inline_flush_r8_r9(a, g, "fl3")
    a.label("ts_exit_check")
    a.load64(RAX, R15, F_STATUS)
    a.test_rr(RAX, RAX)
    a.jnz("ts_fail")
    g.exit_(0)
    a.label("ts_fail")
    g.exit_(1)

    emit_tsort_subs(g)
    g.emit_runtime()
    g.finish_em(
        "Topologically sort the pairs read from FILE or standard input using an open-addressed "
        "hash table and buffered output. A cycle is diagnosed and broken until every item is written. "
        "An odd token count is an error."
    )


def emit_inline_flush_r8_r9(a, g: EM, tag: str) -> None:
    """Flush R9 bytes from R8 to stdout using inline write(); leaves R9=0. Preserves R8, R10, R11, R12."""
    g.sys.add("write")
    a.mov_rr(RSI, R8)
    a.mov_rr(RDX, R9)
    a.mov_ri32(RDI, 1)
    a.label(f"{tag}_l")
    a.mov_ri32(RAX, SYS_WRITE)
    a.syscall("write")
    a.test_rr(RAX, RAX)
    a.jle(f"{tag}_fail")
    a.add_rr(RSI, RAX)
    a.sub_rr(RDX, RAX)
    a.jnz(f"{tag}_l")
    a.xor32(R9)
    a.jmp(f"{tag}_ok")
    a.label(f"{tag}_fail")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_STATUS)
    a.xor32(R9)
    a.label(f"{tag}_ok")


def emit_inline_heapsort(a, tag: str) -> None:
    """In-place ascending lexicographical heapsort of Node* array at R12 of length R13 (>= 2).
    Preserves R12 and R13. Clobbers RAX, RBX, RCX, RDX, RSI, RDI, R8, R9, R10, R11, R14, RBP."""
    RBP = 5
    # Phase 0: build max-heap (R8 = R13 >> 1 down to 1, sifting index R8-1 with limit R11=R13)
    a.mov_rr(R8, R13)
    a.shr_ri(R8, 1)
    a.mov_rr(R11, R13)
    a.xor32(R10)                          # phase 0

    a.label(f"{tag}_p0")
    a.test_rr(R8, R8)
    a.jz(f"{tag}_p1_init")
    a.dec(R8)
    a.mov_rr(R14, R8)
    a.jmp(f"{tag}_sift")

    a.label(f"{tag}_p1_init")
    a.mov_ri(R10, 1)                      # phase 1
    a.mov_rr(R11, R13)
    a.dec(R11)
    a.label(f"{tag}_p1")
    a.test_rr(R11, R11)
    a.jz(f"{tag}_done")
    # Swap R12[0] and R12[R11]
    a.load64(RAX, R12, 0)
    a.load64_idx(RCX, R12, R11, 8)
    a.store64(R12, RCX, 0)
    a.store64_idx(R12, R11, RAX, 8)
    a.xor32(R14)                          # root = 0

    # sift_down(root=R14, limit=R11)
    a.label(f"{tag}_sift")
    a.mov_rr(RBX, R14)
    a.shl_ri(RBX, 1)
    a.inc(RBX)                            # child = 2*root + 1
    a.cmp_rr(RBX, R11)
    a.jae(f"{tag}_sift_done")
    # Check if right child (RBX+1) exists and is greater than left child (RBX)
    a.lea_base_disp(RDX, RBX, 1)
    a.cmp_rr(RDX, R11)
    a.jae(f"{tag}_cmp_root")
    a.load64_idx(RSI, R12, RBX, 8)
    a.load64(RSI, RSI, N_STR)
    a.load64_idx(RDI, R12, RDX, 8)
    a.load64(RDI, RDI, N_STR)
    a.label(f"{tag}_c1")
    a.load8(RAX, RSI)
    a.load8(RCX, RDI)
    a.cmp_rr(RAX, RCX)
    a.jne(f"{tag}_c1d")
    a.test_rr(RAX, RAX)
    a.jz(f"{tag}_cmp_root")
    a.inc(RSI)
    a.inc(RDI)
    a.jmp(f"{tag}_c1")
    a.label(f"{tag}_c1d")
    a.jae(f"{tag}_cmp_root")
    a.mov_rr(RBX, RDX)                    # right child is larger

    # Compare base[root] vs base[child]
    a.label(f"{tag}_cmp_root")
    a.load64_idx(RSI, R12, R14, 8)
    a.load64(RSI, RSI, N_STR)
    a.load64_idx(RDI, R12, RBX, 8)
    a.load64(RDI, RDI, N_STR)
    a.label(f"{tag}_c2")
    a.load8(RAX, RSI)
    a.load8(RCX, RDI)
    a.cmp_rr(RAX, RCX)
    a.jne(f"{tag}_c2d")
    a.test_rr(RAX, RAX)
    a.jz(f"{tag}_sift_done")
    a.inc(RSI)
    a.inc(RDI)
    a.jmp(f"{tag}_c2")
    a.label(f"{tag}_c2d")
    a.jae(f"{tag}_sift_done")
    # Swap base[root] and base[child]
    a.load64_idx(RAX, R12, R14, 8)
    a.load64_idx(RBP, R12, RBX, 8)
    a.store64_idx(R12, R14, RBP, 8)
    a.store64_idx(R12, RBX, RAX, 8)
    a.mov_rr(R14, RBX)
    a.jmp(f"{tag}_sift")

    a.label(f"{tag}_sift_done")
    a.test_rr(R10, R10)
    a.jz(f"{tag}_p0")
    a.dec(R11)
    a.jmp(f"{tag}_p1")
    a.label(f"{tag}_done")


def emit_tsort_subs(g: EM) -> None:
    a = g.a

    # GNU detect_loop on node RDI -> RAX=1 if loop found and broken, else 0.
    a.label("ts_det_act")
    a.load64(RAX, RDI, N_COUNT)
    a.test_rr(RAX, RAX)
    a.jz("ts_da_no")
    a.load64(R8, R15, TS_LOOP)
    a.test_rr(R8, R8)
    a.jnz("ts_da_have")
    a.store64(R15, RDI, TS_LOOP)
    a.xor32(RAX)
    a.ret()

    a.label("ts_da_have")
    a.lea_base_disp(R9, RDI, N_TOP)       # p = &k->top
    a.label("ts_da_scan")
    a.load64(R10, R9)
    a.test_rr(R10, R10)
    a.jz("ts_da_no")
    a.load64(RAX, R10, S_SUC)
    a.load64(R8, R15, TS_LOOP)
    a.cmp_rr(RAX, R8)
    a.jne("ts_da_next")
    a.load64(RAX, RDI, N_QLINK)
    a.test_rr(RAX, RAX)
    a.jz("ts_da_link")

    # Found loop: retrace and print each node in the cycle, then break edge RDI -> loop.
    a.label("ts_da_print")
    a.load64(R8, R15, TS_LOOP)
    a.test_rr(R8, R8)
    a.jz("ts_da_clear")
    a.push(RDI)
    a.push(R9)
    a.push(R10)
    a.call("rt_err_prog")
    a.load64(R8, R15, TS_LOOP)
    a.load64(RSI, R8, N_STR)
    a.call("rt_eputs")
    a.lea_rip(RSI, "nlz")
    a.call("rt_eputs")
    a.pop(R10)
    a.pop(R9)
    a.pop(RDI)
    a.load64(R8, R15, TS_LOOP)
    a.cmp_rr(R8, RDI)
    a.je("ts_da_break")
    a.load64(RAX, R8, N_QLINK)
    a.xor32(RCX)
    a.store64(R8, RCX, N_QLINK)
    a.store64(R15, RAX, TS_LOOP)
    a.jmp("ts_da_print")

    a.label("ts_da_break")
    a.load64(RAX, R10, S_SUC)
    a.load64(RCX, RAX, N_COUNT)
    a.dec(RCX)
    a.store64(RAX, RCX, N_COUNT)
    a.load64(RAX, R10, S_NEXT)
    a.store64(R9, RAX)

    a.label("ts_da_clear")
    a.load64(R8, R15, TS_LOOP)
    a.test_rr(R8, R8)
    a.jz("ts_da_yes")
    a.load64(RAX, R8, N_QLINK)
    a.xor32(RCX)
    a.store64(R8, RCX, N_QLINK)
    a.store64(R15, RAX, TS_LOOP)
    a.jmp("ts_da_clear")

    a.label("ts_da_yes")
    a.mov_ri(RAX, 1)
    a.ret()

    a.label("ts_da_link")
    a.load64(R8, R15, TS_LOOP)
    a.store64(RDI, R8, N_QLINK)
    a.store64(R15, RDI, TS_LOOP)
    a.xor32(RAX)
    a.ret()

    a.label("ts_da_next")
    a.lea_base_disp(R9, R10, S_NEXT)
    a.jmp("ts_da_scan")

    a.label("ts_da_no")
    a.xor32(RAX)
    a.ret()


if __name__ == "__main__":
    emit_tsort()
    print("generated tsort")
