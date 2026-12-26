"""Software calls for ZeroLang images that cannot use ret beside syscalls.

verify-elf accepts ret only in a pure leaf. These helpers keep a return-id
stack in the program frame and resume callers with a balanced binary-search
dispatch tree and compact per-callee call/return trampolines.
"""
from __future__ import annotations

from hexasm import RAX, RCX, RDX, R15

F_VSP = 0x56800
F_VS0 = 0x56808
F_VS1 = 0x56810
F_VS2 = 0x56818
F_VID = 0x56820
F_VSTACK = 0x56840
# setcc flag bytes: cf (+0), zf (+1), sf (+2), packed_b (+3).
# pushfq/lahf/sahf are outside the zerolang-module-v1 allowlist, so returns
# rebuild CF/ZF/SF from packed_b = ((2 - 2*SF - ZF) << 1) | CF via shr+dec.
F_VFL = 0x27028
VSTACK_LIMIT = 96


class SoftCalls:
    def __init__(self, asm):
        self.asm = asm
        self.sites: list[tuple[int, str]] = []
        self.n = 0
        self._callee_set: set[str] = set()
        self._ret_body_emitted = False

    def call(self, target: str, comment: str = "") -> None:
        a = self.asm
        self.n += 1
        rid = self.n
        ret = f"vret_{rid}"
        self.sites.append((rid, ret))
        a.push(RAX)
        a.mov_ri32(RAX, rid)
        if target not in self._callee_set:
            self._callee_set.add(target)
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
            a.jmp(target, comment or f"vcall {target}")
        else:
            a.jmp(f"_vc_{target}", comment or f"vcall {target}")
        a.label(ret)

    def _save_flags_and_pop(self) -> None:
        a = self.asm
        # setcc does not clobber flags. Keep cf/zf/sf at +0/+1/+2 for any
        # custom dispatchers (e.g. numfmt/sort) and pack ((2-2*sf-zf)<<1)|cf at +3.
        a.raw("41 0f 92 87 28 70 02 00", "setc [r15+flags]")
        a.raw("41 0f 94 87 29 70 02 00", "setz [r15+flags+1]")
        a.raw("41 0f 98 87 2a 70 02 00", "sets [r15+flags+2]")
        a.push(RAX)
        a.push(RCX)
        a.push(RDX)
        # Compute packed = 4 - 4*sf - 2*zf + cf into [r15+F_VFL+3]
        a.mov_ri32(RAX, 4)
        a.load8(RCX, R15, F_VFL + 2)  # sf
        a.shl32_ri(RCX, 2)
        a.sub32_rr(RAX, RCX)
        a.load8(RCX, R15, F_VFL + 1)  # zf
        a.shl32_ri(RCX, 1)
        a.sub32_rr(RAX, RCX)
        a.load8(RCX, R15, F_VFL)      # cf
        a.add32_rr(RAX, RCX)
        a.store8_r(R15, RAX, F_VFL + 3)
        # Pop return-id from software stack into F_VID
        a.load64(RCX, R15, F_VSP)
        a.dec(RCX)
        a.store64(R15, RCX, F_VSP)
        a.lea_base_disp(RDX, R15, F_VSTACK)
        a.load64_idx(RAX, RDX, RCX, 8)
        a.store64(R15, RAX, F_VID)
        a.pop(RDX)
        a.pop(RCX)
        a.pop(RAX)
        a.jmp("vdispatch", "vret->vdispatch")

    def ret(self, comment: str = "vret") -> None:
        a = self.asm
        if not self._ret_body_emitted:
            self._ret_body_emitted = True
            a.label("_vret_body")
            self._save_flags_and_pop()
            return
        a.jmp("_vret_body", comment)

    def emit_dispatch(self) -> None:
        a = self.asm
        a.label("vdispatch")
        a.push(RAX)
        a.push(RCX)
        a.load64(RCX, R15, F_VID)

        def emit_tree(lo: int, hi: int) -> None:
            if lo == hi:
                _rid, ret = self.sites[lo]
                a.pop(RCX)
                a.load8(RAX, R15, F_VFL + 3)
                a.shr32_ri(RAX, 1, "shr eax, 1 -> restore CF")
                a.raw("ff c8", "dec eax -> restore ZF/SF preserving CF")
                a.pop(RAX)
                a.jmp(ret)
                return
            mid = (lo + hi) // 2
            mid_rid = self.sites[mid][0]
            left_lbl = f"_vd_le_{lo}_{hi}"
            a.cmp_ri(RCX, mid_rid)
            a.jle(left_lbl)
            emit_tree(mid + 1, hi)
            a.label(left_lbl)
            emit_tree(lo, mid)

        if self.sites:
            emit_tree(0, len(self.sites) - 1)
        hang = "vd_bad"
        a.label(hang)
        a.jmp(hang)


def install(asm) -> SoftCalls:
    soft = SoftCalls(asm)
    asm.call = soft.call
    asm.ret = soft.ret
    return soft
