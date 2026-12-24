"""Software calls for ZeroLang images that cannot use ret beside syscalls.

verify-elf accepts ret only in a pure leaf. These helpers keep a return-id
stack in the program frame and resume callers with direct jumps.
"""
from __future__ import annotations

from hexasm import RAX, RCX, RDX, R15

F_VSP = 0x56800
F_VS0 = 0x56808
F_VS1 = 0x56810
F_VS2 = 0x56818
F_VID = 0x56820
F_VSTACK = 0x56840
# setcc flag bytes: cf, zf, sf, of. pushfq/lahf/sahf are outside the
# zerolang-module-v1 allowlist, so returns rebuild flags from these bytes.
F_VFL = 0x27028
VSTACK_LIMIT = 96


class SoftCalls:
    def __init__(self, asm):
        self.asm = asm
        self.sites: list[tuple[int, str]] = []
        self.n = 0

    def _save(self) -> None:
        a = self.asm
        a.push(RAX)
        a.push(RCX)
        a.push(RDX)

    def _restore(self) -> None:
        a = self.asm
        a.pop(RDX)
        a.pop(RCX)
        a.pop(RAX)

    def call(self, target: str, comment: str = "") -> None:
        a = self.asm
        self.n += 1
        rid = self.n
        ret = f"vret_{rid}"
        self.sites.append((rid, ret))
        self._save()
        a.load64(RCX, R15, F_VSP)
        a.lea_base_disp(RDX, R15, F_VSTACK)
        a.mov_ri(RAX, rid)
        a.store64_idx(RDX, RCX, RAX, 8)
        a.inc(RCX)
        a.store64(R15, RCX, F_VSP)
        self._restore()
        a.jmp(target, comment or f"vcall {target}")
        a.label(ret)

    def _save_flags(self) -> None:
        a = self.asm
        # setcc does not clobber flags. Bytes: cf, zf, sf, of.
        a.raw("41 0f 92 87 28 70 02 00", "setc [r15+flags]")
        a.raw("41 0f 94 87 29 70 02 00", "setz [r15+flags+1]")
        a.raw("41 0f 98 87 2a 70 02 00", "sets [r15+flags+2]")
        a.raw("41 0f 90 87 2b 70 02 00", "seto [r15+flags+3]")

    def _restore_flags(self, tag: str) -> None:
        """Rebuild CF/ZF/SF. OF is left clear; callers re-test signed compares."""
        a = self.asm
        a.push(RAX)
        a.load8(RAX, R15, F_VFL)
        a.test_rr(RAX, RAX)
        a.jz(f"vf_cf0_{tag}")
        a.raw("f9", "stc")
        a.jmp(f"vf_zs_{tag}")
        a.label(f"vf_cf0_{tag}")
        a.raw("f8", "clc")
        a.label(f"vf_zs_{tag}")
        a.load8(RAX, R15, F_VFL + 1)
        a.test_rr(RAX, RAX)
        a.jnz(f"vf_z_{tag}")
        a.load8(RAX, R15, F_VFL + 2)
        a.test_rr(RAX, RAX)
        a.jnz(f"vf_s_{tag}")
        a.mov_ri(RAX, 1)
        a.test_rr(RAX, RAX)
        a.jmp(f"vf_fdone_{tag}")
        a.label(f"vf_z_{tag}")
        a.xor32(RAX)
        a.test_rr(RAX, RAX)
        a.jmp(f"vf_fdone_{tag}")
        a.label(f"vf_s_{tag}")
        a.mov_ri(RAX, -1)
        a.test_rr(RAX, RAX)
        a.label(f"vf_fdone_{tag}")
        a.pop(RAX)

    def ret(self, comment: str = "vret") -> None:
        a = self.asm
        self._save_flags()
        self._save()
        a.load64(RCX, R15, F_VSP)
        a.dec(RCX)
        a.store64(R15, RCX, F_VSP)
        a.lea_base_disp(RDX, R15, F_VSTACK)
        a.load64_idx(RAX, RDX, RCX, 8)
        a.store64(R15, RAX, F_VID)
        self._restore()
        a.jmp("vdispatch", comment)

    def emit_dispatch(self) -> None:
        a = self.asm
        a.label("vdispatch")
        a.push(RAX)
        a.push(RCX)
        a.load64(RCX, R15, F_VID)
        for rid, ret in self.sites:
            a.cmp_ri(RCX, rid)
            a.jne(f"vd_{rid}")
            a.pop(RCX)
            a.pop(RAX)
            self._restore_flags(str(rid))
            a.jmp(ret)
            a.label(f"vd_{rid}")
        a.pop(RCX)
        a.pop(RAX)
        hang = "vd_bad"
        a.label(hang)
        a.jmp(hang)


def install(asm) -> SoftCalls:
    soft = SoftCalls(asm)
    asm.call = soft.call
    asm.ret = soft.ret
    return soft
