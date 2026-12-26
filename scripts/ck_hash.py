"""Hash and checksum emitters for the ZeroLang checksum batch."""
from __future__ import annotations

from gen_checksum import (
    A_BLAKE2B, A_BSD, A_CRC, A_MD5, A_SHA1, A_SHA224, A_SHA256, A_SHA384, A_SHA512,
    A_SM3, A_SYSV, B2_IV, B2_SIGMA, C_BUF, C_BUFLEN, C_BYTES, C_CRC, C_F0, C_F1,
    C_OUTLEN, C_STATE, C_SUM, C_T0, C_T1, C_TOTAL, F_ALGO, F_B2IV, F_CRC, F_CRC_LE,
    F_CTX, F_DIGEST, F_DLEN, F_K256, F_SIGMA, F_TAB32, F_TAB64, G, MD5_K, MD5_S,
    SHA256_K, SHA512_K, SM3_T,
)
from hexasm import (
    RAX, RBX, RCX, RDI, RDX, RBP, RSI, R8, R9, R10, R11, R12, R13, R14, R15,
    XMM0, XMM1, XMM2, XMM3, XMM4, XMM5, XMM7,
)


def _add16_rr(a, dst, src) -> None:
    rex = a._rex_rb(src, dst, w=0)
    modrm = bytes([0xC0 | ((src & 7) << 3) | (dst & 7)])
    a._emit(b"\x66" + rex + b"\x01" + modrm, f"add r{dst}w, r{src}w")


def _load8_32(a, dst, base, disp: int = 0) -> None:
    a._emit_mem(b"\x0F\xB6", dst, base, disp, w=0,
                comment=f"movzx e{dst}, byte [r{base}+{disp}]")


def _add64_rm(a, dst, base, disp: int = 0) -> None:
    a._emit_mem(b"\x03", dst, base, disp, w=1,
                comment=f"add r{dst}, [r{base}+{disp}]")


def _xor64_rm(a, dst, base, disp: int = 0) -> None:
    a._emit_mem(b"\x33", dst, base, disp, w=1,
                comment=f"xor r{dst}, [r{base}+{disp}]")


def _xor64_mr(a, base, src, disp: int = 0) -> None:
    a._emit_mem(b"\x31", src, base, disp, w=1,
                comment=f"xor [r{base}+{disp}], r{src}")


def _lea32_idx_disp(a, dst, base, index, disp: int) -> None:
    if disp >= 0x80000000:
        disp -= 0x100000000
    a._emit_mem(b"\x8D", dst, base, disp, index=index, scale=1, w=0,
                comment=f"lea e{dst}, [r{base}+r{index}+{disp}]")

# Work area inside the frame. F_OUT (0x53000..0x55000) is unused while a digest is computed.
WBASE = 0x53000
VBASE = 0x53400


def ctx(g: G, dst=R11) -> None:
    g.a.lea_base_disp(dst, R15, F_CTX)


def _algos_for(which: str) -> set[int]:
    if which == "all":
        return {
            A_MD5, A_SHA1, A_SHA224, A_SHA256, A_SHA384, A_SHA512,
            A_BLAKE2B, A_SM3, A_CRC, A_BSD, A_SYSV,
        }
    if which == "sum":
        return {A_BSD, A_SYSV}
    return {
        "md5": {A_MD5},
        "sha1": {A_SHA1},
        "sha224": {A_SHA224},
        "sha256": {A_SHA256},
        "sha384": {A_SHA384},
        "sha512": {A_SHA512},
        "blake2b": {A_BLAKE2B},
        "crc": {A_CRC},
    }[which]


def emit_crc_table(g: G) -> None:
    """Build T_be[0] at F_CRC (1 KiB) and Slice-by-8 pre-swapped T_le[0..7] at F_CRC_LE (8 KiB)."""
    a = g.a
    a.xor32(R8)
    a.label("crc_tab_i")
    a.cmp32_ri(R8, 256)
    a.jge("crc_tab_t0_done")
    a.mov32_rr(RAX, R8)
    a.shl32_ri(RAX, 24)
    a.mov_ri(RCX, 8)
    a.label("crc_tab_b")
    a.test_rr(RCX, RCX)
    a.jz("crc_tab_store")
    a.mov32_rr(RDX, RAX)
    a.shl32_ri(RAX, 1)
    a.shr32_ri(RDX, 31)
    a.test_rr(RDX, RDX)
    a.jz("crc_tab_nobit")
    a.xor32_ri(RAX, 0x04C11DB7)
    a.label("crc_tab_nobit")
    a.dec(RCX)
    a.jmp("crc_tab_b")
    a.label("crc_tab_store")
    a.lea_base_disp(RDI, R15, F_CRC)
    a.store32_idx(RDI, R8, RAX, 4)
    a.inc(R8)
    a.jmp("crc_tab_i")
    a.label("crc_tab_t0_done")

    # Build T_le[0..15][i] = bswap32(T_be[k][i]) for i = 0..255, k = 0..15.
    a.lea_base_disp(RSI, R15, F_CRC)
    a.xor32(R8)
    a.label("crc_sb8_i")
    a.cmp32_ri(R8, 256)
    a.jge("crc_tab_done")
    a.load32_idx(RAX, RSI, R8, 4)  # RAX = T_be[0][i]
    a.lea_base_disp(RDI, R15, F_CRC_LE)
    a.mov32_rr(RDX, RAX)
    g.bswap32(RDX, RCX)
    a.store32_idx(RDI, R8, RDX, 4)  # T_le[0][i]
    a.mov_ri(R9, 15)
    a.label("crc_sb8_k")
    a.add_ri(RDI, 1024)
    a.mov32_rr(RCX, RAX)
    a.shr32_ri(RCX, 24)
    a.shl32_ri(RAX, 8)
    a.load32_idx(RDX, RSI, RCX, 4)
    a.xor32_rr(RAX, RDX)            # RAX = T_be[k][i]
    a.mov32_rr(RDX, RAX)
    g.bswap32(RDX, RCX)
    a.store32_idx(RDI, R8, RDX, 4)  # T_le[k][i]
    a.dec(R9)
    a.jnz("crc_sb8_k")
    a.inc(R8)
    a.jmp("crc_sb8_i")
    a.label("crc_tab_done")


def emit_load_tables(g: G, which: str) -> None:
    a = g.a
    if which == "all":
        # Dedicated slots so cksum never needs per-file table copies.
        g.load_u32_table(F_K256, SHA256_K)
        g.load_u32_table(F_TAB32, SM3_T)
    if which in ("sha384", "sha512", "all"):
        g.load_u64_table(F_TAB64, SHA512_K)
    if which in ("blake2b", "all"):
        g.load_u64_table(F_B2IV, B2_IV)
        if which == "all":
            flat = [b for row in B2_SIGMA for b in row]
            for i, v in enumerate(flat):
                a.store8_ri(R15, v, F_SIGMA + i)
    if which in ("crc", "all"):
        emit_crc_table(g)


def emit_md5_s_table(g: G) -> None:
    # MD5 shift amounts and K constants are now immediate in md5_blocks.
    pass


def emit_reload_k32(g: G, algo_is_dynamic: bool) -> None:
    # Each algorithm now uses immediate constants or dedicated table slots.
    pass


def emit_hash_init(g: G, algos: set[int]) -> None:
    """Initialize hash context for F_ALGO / F_DLEN."""
    a = g.a
    a.label("hash_init")
    ctx(g, R11)
    # Zero context using fast 8-byte stores (288 = 36 * 8 bytes).
    a.xor32(RAX)
    for off in range(0, 288, 8):
        a.store64(R11, RAX, off)

    def store_iv32(vals):
        for i, v in enumerate(vals):
            a.mov32_ri(RAX, v)
            a.store32(R11, RAX, C_STATE + i * 4)

    def store_iv64(vals):
        for i, v in enumerate(vals):
            a.mov_ri(RAX, v)
            a.store64(R11, RAX, C_STATE + i * 8)

    if len(algos) > 1:
        a.load64(RAX, R15, F_ALGO)
        for algo, lab in (
            (A_MD5, "hi_md5"), (A_SHA1, "hi_sha1"), (A_SHA224, "hi_sha224"),
            (A_SHA256, "hi_sha256"), (A_SHA384, "hi_sha384"), (A_SHA512, "hi_sha512"),
            (A_BLAKE2B, "hi_b2"), (A_SM3, "hi_sm3"), (A_CRC, "hi_crc"),
            (A_BSD, "hi_bsd"), (A_SYSV, "hi_sysv"),
        ):
            if algo in algos:
                a.cmp_ri(RAX, algo)
                a.je(lab)
        a.jmp("hi_done")

    if A_MD5 in algos:
        a.label("hi_md5")
        store_iv32([0x67452301, 0xEFCDAB89, 0x98BADCFE, 0x10325476])
        if len(algos) > 1:
            a.jmp("hi_done")
    if A_SHA1 in algos:
        a.label("hi_sha1")
        store_iv32([0x67452301, 0xEFCDAB89, 0x98BADCFE, 0x10325476, 0xC3D2E1F0])
        if len(algos) > 1:
            a.jmp("hi_done")
    if A_SHA224 in algos:
        a.label("hi_sha224")
        store_iv32([0xC1059ED8, 0x367CD507, 0x3070DD17, 0xF70E5939, 0xFFC00B31, 0x68581511, 0x64F98FA7, 0xBEFA4FA4])
        if len(algos) > 1:
            a.jmp("hi_done")
    if A_SHA256 in algos:
        a.label("hi_sha256")
        store_iv32([0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A, 0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19])
        if len(algos) > 1:
            a.jmp("hi_done")
    if A_SHA384 in algos:
        a.label("hi_sha384")
        store_iv64([
            0xCBBB9D5DC1059ED8, 0x629A292A367CD507, 0x9159015A3070DD17, 0x152FECD8F70E5939,
            0x67332667FFC00B31, 0x8EB44A8768581511, 0xDB0C2E0D64F98FA7, 0x47B5481DBEFA4FA4,
        ])
        if len(algos) > 1:
            a.jmp("hi_done")
    if A_SHA512 in algos:
        a.label("hi_sha512")
        store_iv64([
            0x6A09E667F3BCC908, 0xBB67AE8584CAA73B, 0x3C6EF372FE94F82B, 0xA54FF53A5F1D36F1,
            0x510E527FADE682D1, 0x9B05688C2B3E6C1F, 0x1F83D9ABFB41BD6B, 0x5BE0CD19137E2179,
        ])
        if len(algos) > 1:
            a.jmp("hi_done")
    if A_SM3 in algos:
        a.label("hi_sm3")
        store_iv32([0x7380166F, 0x4914B2B9, 0x172442D7, 0xDA8A0600, 0xA96F30BC, 0x163138AA, 0xE38DEE4D, 0xB0FB0E4E])
        if len(algos) > 1:
            a.jmp("hi_done")
    if A_CRC in algos:
        a.label("hi_crc")
        if len(algos) > 1:
            a.jmp("hi_done")
    if A_BSD in algos:
        a.label("hi_bsd")
        if len(algos) > 1:
            a.jmp("hi_done")
    if A_SYSV in algos:
        a.label("hi_sysv")
        if len(algos) > 1:
            a.jmp("hi_done")
    if A_BLAKE2B in algos:
        a.label("hi_b2")
        a.load64(RAX, R15, F_DLEN)
        a.test_rr(RAX, RAX)
        a.jnz("hi_b2_len")
        a.mov_ri(RAX, 512)
        a.label("hi_b2_len")
        a.shr_ri(RAX, 3)
        a.store64(R11, RAX, C_OUTLEN)
        for i, v in enumerate(B2_IV):
            a.mov_ri(RCX, v)
            a.store64(R11, RCX, C_STATE + i * 8)
        a.load64(RAX, R11, C_STATE)
        a.mov_ri(RCX, 0x01010000)
        a.xor_rr(RAX, RCX)
        a.load64(RCX, R11, C_OUTLEN)
        a.xor_rr(RAX, RCX)
        a.store64(R11, RAX, C_STATE)
    a.label("hi_done")
    a.ret()


def emit_blocks_dispatch(g: G, algos: set[int]) -> None:
    """Compress RDX (>= 1) contiguous blocks starting at RSI for current non-BLAKE2b digest."""
    a = g.a
    digest_algos = algos - {A_CRC, A_BSD, A_SYSV, A_BLAKE2B}
    if not digest_algos:
        return
    a.label("hash_blocks")
    if digest_algos == {A_MD5}:
        a.jmp("md5_blocks")
        return
    if digest_algos == {A_SHA1}:
        a.jmp("sha1_blocks")
        return
    if digest_algos <= {A_SHA224, A_SHA256}:
        a.jmp("sha256_blocks")
        return
    if digest_algos <= {A_SHA384, A_SHA512}:
        a.jmp("sha512_blocks")
        return
    a.load64(RAX, R15, F_ALGO)
    if A_MD5 in digest_algos:
        a.cmp_ri(RAX, A_MD5)
        a.je("md5_blocks")
    if A_SHA1 in digest_algos:
        a.cmp_ri(RAX, A_SHA1)
        a.je("sha1_blocks")
    if A_SHA224 in digest_algos:
        a.cmp_ri(RAX, A_SHA224)
        a.je("sha256_blocks")
    if A_SHA256 in digest_algos:
        a.cmp_ri(RAX, A_SHA256)
        a.je("sha256_blocks")
    if A_SHA384 in digest_algos:
        a.cmp_ri(RAX, A_SHA384)
        a.je("sha512_blocks")
    if A_SHA512 in digest_algos:
        a.cmp_ri(RAX, A_SHA512)
        a.je("sha512_blocks")
    if A_SM3 in digest_algos:
        a.cmp_ri(RAX, A_SM3)
        a.je("sm3_blocks")
    a.ret()


def _emit_load_block_size(g: G, algos: set[int], dst=R8) -> None:
    """Set dst = block size (64 or 128) for current F_ALGO."""
    a = g.a
    b128 = algos & {A_SHA384, A_SHA512, A_BLAKE2B}
    b64 = algos & {A_MD5, A_SHA1, A_SHA224, A_SHA256, A_SM3}
    if b128 and not b64:
        a.mov_ri(dst, 128)
        return
    if b64 and not b128:
        a.mov_ri(dst, 64)
        return
    l128, ldone = g.u("bs128"), g.u("bsd")
    a.load64(RAX, R15, F_ALGO)
    for algo in (A_SHA384, A_SHA512, A_BLAKE2B):
        if algo in b128:
            a.cmp_ri(RAX, algo)
            a.je(l128)
    a.mov_ri(dst, 64)
    a.jmp(ldone)
    a.label(l128)
    a.mov_ri(dst, 128)
    a.label(ldone)


def emit_hash_update(g: G, algos: set[int]) -> None:
    """rsi=ptr, rdx=len. Multi-block direct compression without per-block vcalls."""
    a = g.a
    a.label("hash_update")
    a.test_rr(RDX, RDX)
    a.jz("hu_empty_ret")
    a.store64(R15, RSI, 0x56700)
    a.store64(R15, RDX, 0x56708)

    if algos == {A_CRC}:
        a.jmp("hu_crc")
    elif algos == {A_BSD, A_SYSV}:
        a.load64(RAX, R15, F_ALGO)
        a.cmp_ri(RAX, A_SYSV)
        a.je("hu_sysv")
        a.jmp("hu_bsd")
    elif algos & {A_CRC, A_BSD, A_SYSV}:
        a.load64(RAX, R15, F_ALGO)
        if A_CRC in algos:
            a.cmp_ri(RAX, A_CRC)
            a.je("hu_crc")
        if A_BSD in algos:
            a.cmp_ri(RAX, A_BSD)
            a.je("hu_bsd")
        if A_SYSV in algos:
            a.cmp_ri(RAX, A_SYSV)
            a.je("hu_sysv")

    block_algos = algos - {A_CRC, A_BSD, A_SYSV}
    if block_algos:
        ctx(g, R11)
        a.load64(RAX, R11, C_TOTAL)
        a.add_rr(RAX, RDX)
        a.store64(R11, RAX, C_TOTAL)
        a.load64(RCX, R11, C_BUFLEN)
        a.test_rr(RCX, RCX)
        a.jz("hu_full")

        _emit_load_block_size(g, block_algos, R8)
        a.mov_rr(R9, R8)
        a.sub_rr(R9, RCX)  # space in C_BUF (0..block_size-1; 0 when BLAKE2b buffered full 128B)
        a.load64(RDX, R15, 0x56708)
        a.cmp_rr(RDX, R9)
        a.jb("hu_partial_copy")

        # Fill C_BUF (if R9 > 0) and compress it.
        a.test_rr(R9, R9)
        a.jz("hu_buf_ready")
        a.load64(RSI, R15, 0x56700)
        a.lea_base_disp(RDI, R11, C_BUF)
        a.add_rr(RDI, RCX)
        a.mov_rr(RCX, R9)
        g.memcpy_rsi_rdi_rcx()
        a.load64(RSI, R15, 0x56700)
        a.add_rr(RSI, R9)
        a.store64(R15, RSI, 0x56700)
        a.load64(RDX, R15, 0x56708)
        a.sub_rr(RDX, R9)
        a.store64(R15, RDX, 0x56708)
        a.label("hu_buf_ready")
        ctx(g, R11)
        a.xor32(RAX)
        a.store64(R11, RAX, C_BUFLEN)

        if A_BLAKE2B in block_algos:
            if block_algos != {A_BLAKE2B}:
                a.load64(RAX, R15, F_ALGO)
                a.cmp_ri(RAX, A_BLAKE2B)
                a.jne("hu_comp1")
            a.load64(RDX, R15, 0x56708)
            a.test_rr(RDX, RDX)
            a.jnz("hu_b2_fill_go")
            a.store64(R11, R8, C_BUFLEN)
            a.ret()
            a.label("hu_b2_fill_go")
            a.lea_base_disp(RSI, R11, C_BUF)
            a.mov_ri(RDX, 1)
            a.xor32(R8)  # is_final = 0 -> increments C_T0 by 128 inside b2_blocks
            a.call("b2_blocks")
            a.jmp("hu_full")

        if block_algos - {A_BLAKE2B}:
            a.label("hu_comp1")
            a.lea_base_disp(RSI, R11, C_BUF)
            a.mov_ri(RDX, 1)
            a.call("hash_blocks")
            a.jmp("hu_full")

        a.label("hu_partial_copy")
        a.load64(RSI, R15, 0x56700)
        ctx(g, R11)
        a.load64(RCX, R11, C_BUFLEN)
        a.lea_base_disp(RDI, R11, C_BUF)
        a.add_rr(RDI, RCX)
        a.load64(RCX, R15, 0x56708)
        g.memcpy_rsi_rdi_rcx()
        ctx(g, R11)
        a.load64(RAX, R11, C_BUFLEN)
        a.load64(RDX, R15, 0x56708)
        a.add_rr(RAX, RDX)
        a.store64(R11, RAX, C_BUFLEN)
        a.ret()

        # Direct multi-block compression from caller's buffer!
        a.label("hu_full")
        a.load64(RDX, R15, 0x56708)
        a.test_rr(RDX, RDX)
        a.jz("hu_empty_ret")

        if A_BLAKE2B in block_algos:
            if block_algos != {A_BLAKE2B}:
                a.load64(RAX, R15, F_ALGO)
                a.cmp_ri(RAX, A_BLAKE2B)
                a.jne("hu_full_md")
            # Keep 1..128 trailing bytes buffered so hash_final marks the last block.
            a.cmp_ri(RDX, 128)
            a.jbe("hu_tail")
            a.mov_rr(RCX, RDX)
            a.dec(RCX)
            a.shr_ri(RCX, 7)      # num_blocks = (len - 1) // 128 >= 1
            a.mov_rr(RAX, RCX)
            a.shl_ri(RAX, 7)      # consumed bytes
            a.load64(RSI, R15, 0x56700)
            a.mov_rr(R9, RSI)
            a.add_rr(R9, RAX)
            a.store64(R15, R9, 0x56700)
            a.sub_rr(RDX, RAX)
            a.store64(R15, RDX, 0x56708)
            a.mov_rr(RDX, RCX)
            a.xor32(R8)           # is_final = 0
            a.call("b2_blocks")
            a.jmp("hu_tail")

        if block_algos - {A_BLAKE2B}:
            a.label("hu_full_md")
            md_algos = block_algos - {A_BLAKE2B}
            b128 = md_algos & {A_SHA384, A_SHA512}
            b64 = md_algos & {A_MD5, A_SHA1, A_SHA224, A_SHA256, A_SM3}
            if b128 and not b64:
                a.mov_rr(RCX, RDX)
                a.shr_ri(RCX, 7)
                a.jz("hu_tail")
                a.mov_rr(RAX, RCX)
                a.shl_ri(RAX, 7)
            elif b64 and not b128:
                a.mov_rr(RCX, RDX)
                a.shr_ri(RCX, 6)
                a.jz("hu_tail")
                a.mov_rr(RAX, RCX)
                a.shl_ri(RAX, 6)
            else:
                a.load64(RAX, R15, F_ALGO)
                a.cmp_ri(RAX, A_SHA384)
                a.je("hu_md128")
                a.cmp_ri(RAX, A_SHA512)
                a.je("hu_md128")
                a.mov_rr(RCX, RDX)
                a.shr_ri(RCX, 6)
                a.jz("hu_tail")
                a.mov_rr(RAX, RCX)
                a.shl_ri(RAX, 6)
                a.jmp("hu_md_go")
                a.label("hu_md128")
                a.mov_rr(RCX, RDX)
                a.shr_ri(RCX, 7)
                a.jz("hu_tail")
                a.mov_rr(RAX, RCX)
                a.shl_ri(RAX, 7)
                a.label("hu_md_go")

            a.load64(RSI, R15, 0x56700)
            a.mov_rr(R9, RSI)
            a.add_rr(R9, RAX)
            a.store64(R15, R9, 0x56700)
            a.sub_rr(RDX, RAX)
            a.store64(R15, RDX, 0x56708)
            a.mov_rr(RDX, RCX)
            a.call("hash_blocks")

        a.label("hu_tail")
        a.load64(RDX, R15, 0x56708)
        a.test_rr(RDX, RDX)
        a.jz("hu_empty_ret")
        a.load64(RSI, R15, 0x56700)
        ctx(g, R11)
        a.lea_base_disp(RDI, R11, C_BUF)
        a.mov_rr(RCX, RDX)
        g.memcpy_rsi_rdi_rcx()
        ctx(g, R11)
        a.load64(RDX, R15, 0x56708)
        a.store64(R11, RDX, C_BUFLEN)

    a.label("hu_empty_ret")
    a.ret()

    # --- POSIX CRC-32 Slice-by-16 ---
    if A_CRC in algos:
        a.label("hu_crc")
        a.push(RBX)
        a.push(R12)
        a.push(R13)
        a.push(R14)
        ctx(g, R11)
        a.load32(R8, R11, C_CRC)
        a.load64(RSI, R15, 0x56700)
        a.load64(RDX, R15, 0x56708)
        a.load64(RAX, R11, C_BYTES)
        a.add_rr(RAX, RDX)
        a.store64(R11, RAX, C_BYTES)

        a.cmp_ri(RDX, 16)
        a.jb("hu_crc_tail_init")
        # Switch crc to little-endian domain once before the 16-byte loop.
        g.bswap32(R8, RCX)
        a.mov_rr(R10, RDX)
        a.and_ri(R10, -16)
        a.add_rr(R10, RSI)        # R10 = end16
        a.and_ri(RDX, 15)         # RDX = remaining 0..15 bytes
        a.mov_rr(R13, RDX)
        a.lea_base_disp(RDI, R15, F_CRC_LE)

        a.label("hu_crc16")
        # Word 0 (c = crc_le ^ [RSI+0]) -> R9 via T_le[15..12]
        a.load32(RAX, RSI, 0)
        a.xor32_rr(R8, RAX)
        a.mov32_rr(RCX, R8)
        a.and32_ri(RCX, 0xFF)
        a.load32_idx(R9, RDI, RCX, 4, 15 * 1024)
        a.mov32_rr(RCX, R8)
        a.shr32_ri(RCX, 8)
        a.and32_ri(RCX, 0xFF)
        a.load32_idx(RAX, RDI, RCX, 4, 14 * 1024)
        a.xor32_rr(R9, RAX)
        a.mov32_rr(RCX, R8)
        a.shr32_ri(RCX, 16)
        a.and32_ri(RCX, 0xFF)
        a.load32_idx(RAX, RDI, RCX, 4, 13 * 1024)
        a.xor32_rr(R9, RAX)
        a.shr32_ri(R8, 24)
        a.load32_idx(RAX, RDI, R8, 4, 12 * 1024)
        a.xor32_rr(R9, RAX)

        # Word 1 ([RSI+4], independent of crc_le!) -> R11 via T_le[11..8]
        a.load32(RBX, RSI, 4)
        a.mov32_rr(RCX, RBX)
        a.and32_ri(RCX, 0xFF)
        a.load32_idx(R11, RDI, RCX, 4, 11 * 1024)
        a.mov32_rr(RCX, RBX)
        a.shr32_ri(RCX, 8)
        a.and32_ri(RCX, 0xFF)
        a.load32_idx(RAX, RDI, RCX, 4, 10 * 1024)
        a.xor32_rr(R11, RAX)
        a.mov32_rr(RCX, RBX)
        a.shr32_ri(RCX, 16)
        a.and32_ri(RCX, 0xFF)
        a.load32_idx(RAX, RDI, RCX, 4, 9 * 1024)
        a.xor32_rr(R11, RAX)
        a.shr32_ri(RBX, 24)
        a.load32_idx(RAX, RDI, RBX, 4, 8 * 1024)
        a.xor32_rr(R11, RAX)

        # Word 2 ([RSI+8], independent of crc_le!) -> R12 via T_le[7..4]
        a.load32(RDX, RSI, 8)
        a.mov32_rr(RCX, RDX)
        a.and32_ri(RCX, 0xFF)
        a.load32_idx(R12, RDI, RCX, 4, 7 * 1024)
        a.mov32_rr(RCX, RDX)
        a.shr32_ri(RCX, 8)
        a.and32_ri(RCX, 0xFF)
        a.load32_idx(RAX, RDI, RCX, 4, 6 * 1024)
        a.xor32_rr(R12, RAX)
        a.mov32_rr(RCX, RDX)
        a.shr32_ri(RCX, 16)
        a.and32_ri(RCX, 0xFF)
        a.load32_idx(RAX, RDI, RCX, 4, 5 * 1024)
        a.xor32_rr(R12, RAX)
        a.shr32_ri(RDX, 24)
        a.load32_idx(RAX, RDI, RDX, 4, 4 * 1024)
        a.xor32_rr(R12, RAX)

        # Word 3 ([RSI+12], independent of crc_le!) -> R8 via T_le[3..0]
        a.load32(R14, RSI, 12)
        a.mov32_rr(RCX, R14)
        a.and32_ri(RCX, 0xFF)
        a.load32_idx(R8, RDI, RCX, 4, 3 * 1024)
        a.mov32_rr(RCX, R14)
        a.shr32_ri(RCX, 8)
        a.and32_ri(RCX, 0xFF)
        a.load32_idx(RAX, RDI, RCX, 4, 2 * 1024)
        a.xor32_rr(R8, RAX)
        a.mov32_rr(RCX, R14)
        a.shr32_ri(RCX, 16)
        a.and32_ri(RCX, 0xFF)
        a.load32_idx(RAX, RDI, RCX, 4, 1 * 1024)
        a.xor32_rr(R8, RAX)
        a.shr32_ri(R14, 24)
        a.load32_idx(RAX, RDI, R14, 4, 0)
        a.xor32_rr(R8, RAX)

        # Balanced tree reduction
        a.xor32_rr(R11, R12)
        a.xor32_rr(R8, R11)
        a.xor32_rr(R8, R9)
        a.add_ri(RSI, 16)
        a.cmp_rr(RSI, R10)
        a.jb("hu_crc16")

        # Switch crc back to big-endian domain once after the 16-byte loop.
        g.bswap32(R8, RCX)
        a.mov_rr(RDX, R13)

        a.label("hu_crc_tail_init")
        a.lea_base_disp(RDI, R15, F_CRC)
        a.label("hu_crc_loop")
        a.test_rr(RDX, RDX)
        a.jz("hu_crc_done")
        a.load8(RAX, RSI)
        a.mov32_rr(RCX, R8)
        a.shr32_ri(RCX, 24)
        a.xor32_rr(RCX, RAX)
        a.and32_ri(RCX, 0xFF)
        a.load32_idx(RAX, RDI, RCX, 4)
        a.shl32_ri(R8, 8)
        a.xor32_rr(R8, RAX)
        a.inc(RSI)
        a.dec(RDX)
        a.jmp("hu_crc_loop")
        a.label("hu_crc_done")
        ctx(g, R11)
        a.store32(R11, R8, C_CRC)
        a.pop(R14)
        a.pop(R13)
        a.pop(R12)
        a.pop(RBX)
        a.ret()

    # --- BSD 16-bit rotate checksum (16x unrolled with ror16_1 + add16) ---
    if A_BSD in algos:
        a.label("hu_bsd")
        ctx(g, R11)
        a.load32(R8, R11, C_SUM)
        a.load64(RSI, R15, 0x56700)
        a.load64(RDX, R15, 0x56708)
        a.load64(RAX, R11, C_BYTES)
        a.add_rr(RAX, RDX)
        a.store64(R11, RAX, C_BYTES)
        a.cmp_ri(RDX, 16)
        a.jb("hu_bsd_loop")
        a.mov_rr(R10, RDX)
        a.and_ri(R10, -16)
        a.add_rr(R10, RSI)        # R10 = end16
        a.and_ri(RDX, 15)         # RDX = remaining 0..15 bytes
        tmps = (RAX, RCX, R9)
        a.label("hu_bsd16")
        for off in range(16):
            t = tmps[off % 3]
            _load8_32(a, t, RSI, off)
            a.ror16_1(R8)
            _add16_rr(a, R8, t)
        a.add_ri(RSI, 16)
        a.cmp_rr(RSI, R10)
        a.jb("hu_bsd16")
        a.label("hu_bsd_loop")
        a.test_rr(RDX, RDX)
        a.jz("hu_bsd_done")
        _load8_32(a, RAX, RSI, 0)
        a.ror16_1(R8)
        _add16_rr(a, R8, RAX)
        a.inc(RSI)
        a.dec(RDX)
        a.jmp("hu_bsd_loop")
        a.label("hu_bsd_done")
        a.and32_ri(R8, 0xFFFF)
        a.store32(R11, R8, C_SUM)
        a.ret()

    # --- SYSV byte-sum checksum (64-byte SSE2 psadbw + paddq) ---
    if A_SYSV in algos:
        a.label("hu_sysv")
        ctx(g, R11)
        a.load64(R8, R11, C_SUM)
        a.load64(RSI, R15, 0x56700)
        a.load64(RDX, R15, 0x56708)
        a.load64(RAX, R11, C_BYTES)
        a.add_rr(RAX, RDX)
        a.store64(R11, RAX, C_BYTES)
        a.cmp_ri(RDX, 64)
        a.jb("hu_sysv_loop")
        a.pxor(XMM0, XMM0)
        a.pxor(XMM1, XMM1)
        a.pxor(XMM7, XMM7)
        a.mov_rr(R10, RDX)
        a.and_ri(R10, -64)
        a.add_rr(R10, RSI)        # R10 = end64
        a.and_ri(RDX, 63)         # RDX = remaining 0..63 bytes
        a.label("hu_sysv64")
        a.movdqu_load(XMM2, RSI, 0)
        a.movdqu_load(XMM3, RSI, 16)
        a.movdqu_load(XMM4, RSI, 32)
        a.movdqu_load(XMM5, RSI, 48)
        a.psadbw(XMM2, XMM7)
        a.psadbw(XMM3, XMM7)
        a.psadbw(XMM4, XMM7)
        a.psadbw(XMM5, XMM7)
        a.paddq(XMM0, XMM2)
        a.paddq(XMM1, XMM3)
        a.paddq(XMM0, XMM4)
        a.paddq(XMM1, XMM5)
        a.add_ri(RSI, 64)
        a.cmp_rr(RSI, R10)
        a.jb("hu_sysv64")
        a.paddq(XMM0, XMM1)
        a.movdqa_rr(XMM2, XMM0)
        a.psrldq(XMM2, 8)
        a.paddq(XMM0, XMM2)
        a.movq_from_xmm(RAX, XMM0)
        a.add_rr(R8, RAX)
        a.label("hu_sysv_loop")
        a.test_rr(RDX, RDX)
        a.jz("hu_sysv_done")
        _load8_32(a, RAX, RSI, 0)
        a.add_rr(R8, RAX)
        a.inc(RSI)
        a.dec(RDX)
        a.jmp("hu_sysv_loop")
        a.label("hu_sysv_done")
        a.store64(R11, R8, C_SUM)
        a.ret()


def emit_md5_blocks(g: G) -> None:
    """md5_blocks(RSI=ptr, RDX=num_blocks >= 1): fully unrolled 64-round little-endian MD5."""
    a = g.a
    a.label("md5_blocks")
    a.push(RBP)
    a.push(RBX)
    a.push(R12)
    a.push(R13)
    a.push(R14)

    a.mov_rr(R13, RDX)
    a.shl_ri(R13, 6)
    a.add_rr(R13, RSI)  # R13 = end_ptr
    a.lea_base_disp(R14, R15, F_CTX + C_STATE)
    # State in EAX, EBX, ECX, EDX (no REX overhead!); saved a0..d0 in R8, R9, R12, RBP.
    a.load32(RAX, R14, 0)
    a.load32(RBX, R14, 4)
    a.load32(RCX, R14, 8)
    a.load32(RDX, R14, 12)

    g_seq = []
    for i in range(64):
        if i < 16:
            g_seq.append(i)
        elif i < 32:
            g_seq.append((5 * i + 1) & 15)
        elif i < 48:
            g_seq.append((3 * i + 5) & 15)
        else:
            g_seq.append((7 * i) & 15)

    a.label("md5_blk_loop")
    a.mov32_rr(R8, RAX)
    a.mov32_rr(R9, RBX)
    a.mov32_rr(R12, RCX)
    a.mov32_rr(RBP, RDX)

    # Software-pipeline M[g] into R10 one round ahead!
    a.load32(R10, RSI, 0)

    ra, rb, rc, rd = RAX, RBX, RCX, RDX
    for i in range(64):
        next_g = g_seq[i + 1] if i + 1 < 64 else None

        if i < 16:
            # F = d ^ (b & (c ^ d))  -- c^d ready before b arrives (5 cyc/rnd)
            a.mov32_rr(R11, rc)
            a.xor32_rr(R11, rd)
            _lea32_idx_disp(a, ra, ra, R10, MD5_K[i])
            a.and32_rr(R11, rb)
            if next_g is not None:
                a.load32(R10, RSI, next_g * 4)
            a.xor32_rr(R11, rd)
            a.add32_rr(ra, R11)
        elif i < 32:
            # G = (b & d) + (c & ~d) (disjoint bits!)
            # Fold (c & ~d) into ra BEFORE b arrives -> only 4 cyc/rnd!
            a.mov32_rr(RDI, rd)
            a.mov32_rr(R11, rd)
            a.not32(RDI)
            _lea32_idx_disp(a, ra, ra, R10, MD5_K[i])
            a.and32_rr(RDI, rc)
            if next_g is not None:
                a.load32(R10, RSI, next_g * 4)
            a.add32_rr(ra, RDI)
            a.and32_rr(R11, rb)
            a.add32_rr(ra, R11)
        elif i < 48:
            # H = (c ^ d) ^ b  -- c^d ready before b arrives (4 cyc/rnd)
            a.mov32_rr(R11, rc)
            _lea32_idx_disp(a, ra, ra, R10, MD5_K[i])
            a.xor32_rr(R11, rd)
            if next_g is not None:
                a.load32(R10, RSI, next_g * 4)
            a.xor32_rr(R11, rb)
            a.add32_rr(ra, R11)
        else:
            # I = c ^ (b | ~d)  -- ~d ready before b arrives (5 cyc/rnd)
            a.mov32_rr(R11, rd)
            a.not32(R11)
            _lea32_idx_disp(a, ra, ra, R10, MD5_K[i])
            a.or32_rr(R11, rb)
            if next_g is not None:
                a.load32(R10, RSI, next_g * 4)
            a.xor32_rr(R11, rc)
            a.add32_rr(ra, R11)

        a.rol32_ri(ra, MD5_S[i])
        a.add32_rr(ra, rb)
        ra, rb, rc, rd = rd, ra, rb, rc

    a.add32_rr(RAX, R8)
    a.add32_rr(RBX, R9)
    a.add32_rr(RCX, R12)
    a.add32_rr(RDX, RBP)
    a.add_ri(RSI, 64)
    a.cmp_rr(RSI, R13)
    a.jb("md5_blk_loop")

    a.store32(R14, RAX, 0)
    a.store32(R14, RBX, 4)
    a.store32(R14, RCX, 8)
    a.store32(R14, RDX, 12)

    a.pop(R14)
    a.pop(R13)
    a.pop(R12)
    a.pop(RBX)
    a.pop(RBP)
    a.ret()


def emit_sha1_blocks(g: G, unroll: bool) -> None:
    """sha1_blocks(RSI=ptr, RDX=num_blocks >= 1)."""
    a = g.a
    a.label("sha1_blocks")
    a.push(RBP)
    a.push(RBX)
    a.push(R12)
    a.push(R13)
    a.push(R14)

    a.mov_rr(R13, RDX)
    a.shl_ri(R13, 6)
    a.add_rr(R13, RSI)  # R13 = end_ptr
    a.lea_base_disp(RDI, R15, WBASE)
    a.lea_base_disp(RAX, R15, F_CTX + C_STATE)
    a.load32(R8, RAX, 0)
    a.load32(R9, RAX, 4)
    a.load32(R10, RAX, 8)
    a.load32(R11, RAX, 12)
    a.load32(R12, RAX, 16)

    def sha1_step(ra, rb, rc, rd, re, phase: int, w_reg):
        k_const = (0x5A827999, 0x6ED9EBA1, 0x8F1BBCDC, 0xCA62C1D6)[phase]
        a.add32_rr(re, w_reg)
        a.add32_ri(re, k_const)
        if phase == 0:
            a.mov32_rr(RAX, rc)
            a.xor32_rr(RAX, rd)
            a.and32_rr(RAX, rb)
            a.xor32_rr(RAX, rd)
        elif phase in (1, 3):
            a.mov32_rr(RAX, rc)
            a.xor32_rr(RAX, rd)
            a.xor32_rr(RAX, rb)
        else:
            a.mov32_rr(RAX, rc)
            a.xor32_rr(RAX, rd)
            a.mov32_rr(RCX, rc)
            a.and32_rr(RCX, rd)
            a.and32_rr(RAX, rb)
            a.xor32_rr(RAX, RCX)
        a.rol32_ri(rb, 30)
        a.mov32_rr(RDX, ra)
        a.rol32_ri(RDX, 5)
        a.add32_rr(RAX, RDX)
        a.add32_rr(re, RAX)

    a.label("sha1_blk_loop")
    if unroll:
        # Save A0..E0 in R14, RBP, [RDI+64..72].
        a.mov32_rr(R14, R8)
        a.mov32_rr(RBP, R9)
        a.store32(RDI, R10, 64)
        a.store32(RDI, R11, 68)
        a.store32(RDI, R12, 72)

        ra, rb, rc, rd, re = R8, R9, R10, R11, R12
        for r in range(80):
            if r < 16:
                a.load32(RBX, RSI, r * 4)
                g.bswap32(RBX, RCX)
                a.store32(RDI, RBX, r * 4)
            else:
                a.load32(RBX, RDI, ((r - 3) & 15) * 4)
                a.load32(RAX, RDI, ((r - 8) & 15) * 4)
                a.xor32_rr(RBX, RAX)
                a.load32(RAX, RDI, ((r - 14) & 15) * 4)
                a.xor32_rr(RBX, RAX)
                a.load32(RAX, RDI, (r & 15) * 4)
                a.xor32_rr(RBX, RAX)
                a.rol32_ri(RBX, 1)
                if r < 77:
                    a.store32(RDI, RBX, (r & 15) * 4)
            sha1_step(ra, rb, rc, rd, re, r // 20, RBX)
            ra, rb, rc, rd, re = re, ra, rb, rc, rd

        a.add32_rr(R8, R14)
        a.add32_rr(R9, RBP)
        a.load32(RAX, RDI, 64)
        a.add32_rr(R10, RAX)
        a.load32(RAX, RDI, 68)
        a.add32_rr(R11, RAX)
        a.load32(RAX, RDI, 72)
        a.add32_rr(R12, RAX)
    else:
        # Compact 5-round x 4-iter per phase for cksum (zero register moves!).
        a.store32(R15, R8, VBASE + 0)
        a.store32(R15, R9, VBASE + 4)
        a.store32(R15, R10, VBASE + 8)
        a.store32(R15, R11, VBASE + 12)
        a.store32(R15, R12, VBASE + 16)
        for k in range(16):
            a.load32(RAX, RSI, k * 4)
            g.bswap32(RAX, RCX)
            a.store32(RDI, RAX, k * 4)
        a.mov_ri(R14, 16)
        a.label("sha1_exp")
        a.load32_idx(RBX, RDI, R14, 4, -12)
        a.load32_idx(RAX, RDI, R14, 4, -32)
        a.xor32_rr(RBX, RAX)
        a.load32_idx(RAX, RDI, R14, 4, -56)
        a.xor32_rr(RBX, RAX)
        a.load32_idx(RAX, RDI, R14, 4, -64)
        a.xor32_rr(RBX, RAX)
        a.rol32_ri(RBX, 1)
        a.store32_idx(RDI, R14, RBX, 4)
        a.inc(R14)
        a.cmp32_ri(R14, 80)
        a.jb("sha1_exp")

        a.mov_rr(RBP, RDI)
        for phase in range(4):
            plab = f"sha1_p{phase}"
            a.mov_ri(R14, 4)
            a.label(plab)
            ra, rb, rc, rd, re = R8, R9, R10, R11, R12
            for j in range(5):
                a.load32(RBX, RBP, j * 4)
                sha1_step(ra, rb, rc, rd, re, phase, RBX)
                ra, rb, rc, rd, re = re, ra, rb, rc, rd
            a.add_ri(RBP, 20)
            a.dec(R14)
            a.jnz(plab)

        for i, reg in enumerate((R8, R9, R10, R11, R12)):
            a.load32(RAX, R15, VBASE + i * 4)
            a.add32_rr(reg, RAX)

    a.add_ri(RSI, 64)
    a.cmp_rr(RSI, R13)
    a.jb("sha1_blk_loop")

    a.lea_base_disp(RAX, R15, F_CTX + C_STATE)
    a.store32(RAX, R8, 0)
    a.store32(RAX, R9, 4)
    a.store32(RAX, R10, 8)
    a.store32(RAX, R11, 12)
    a.store32(RAX, R12, 16)

    a.pop(R14)
    a.pop(R13)
    a.pop(R12)
    a.pop(RBX)
    a.pop(RBP)
    a.ret()


def emit_sha256_blocks(g: G, unroll: bool) -> None:
    """sha256_blocks(RSI=ptr, RDX=num_blocks >= 1)."""
    a = g.a
    a.label("sha256_blocks")
    a.push(RBP)
    a.push(RBX)
    a.push(R12)
    a.push(R13)
    a.push(R14)

    a.mov_rr(RAX, RDX)
    a.shl_ri(RAX, 6)
    a.add_rr(RAX, RSI)
    a.store64(R15, RAX, VBASE + 64)  # end_ptr

    sregs = (R8, R9, R10, R11, R12, R13, R14, RBP)
    a.lea_base_disp(RAX, R15, F_CTX + C_STATE)
    for i, reg in enumerate(sregs):
        a.load32(reg, RAX, i * 4)
    a.lea_base_disp(RDI, R15, WBASE)

    def sha256_round_core(ra, rb, rc, rd, re, rf, rg, rh):
        # Expects rh already += W_r + K_r. Pre-fold rh into rd off critical path!
        a.add32_rr(rd, rh)
        # Ch(e, f, g) = g ^ (e & (f ^ g)) -> RAX; Sigma1(e) -> RCX/RDX in parallel!
        a.mov32_rr(RAX, rf)
        a.xor32_rr(RAX, rg)
        a.mov32_rr(RCX, re)
        a.mov32_rr(RDX, re)
        a.mov32_rr(RBX, re)
        a.and32_rr(RAX, re)
        a.ror32_ri(RCX, 6)
        a.ror32_ri(RDX, 11)
        a.ror32_ri(RBX, 25)
        a.xor32_rr(RAX, rg)          # RAX = Ch
        a.xor32_rr(RCX, RDX)
        a.xor32_rr(RCX, RBX)         # RCX = Sigma1
        a.add32_rr(RAX, RCX)         # RAX = Ch + Sigma1
        a.add32_rr(rd, RAX)          # rd = new_e (only 4 cycles from re!)
        a.add32_rr(rh, RAX)          # rh = T1
        # Parallel T2 = Maj(a,b,c) + Sigma0(a) in RBX/RAX (rb^rc and rb&rc ready early!)
        a.mov32_rr(RBX, rb)
        a.and32_rr(RBX, rc)
        a.mov32_rr(RAX, rb)
        a.xor32_rr(RAX, rc)
        a.mov32_rr(RCX, ra)
        a.mov32_rr(RDX, ra)
        a.and32_rr(RAX, ra)
        a.ror32_ri(RCX, 2)
        a.ror32_ri(RDX, 13)
        a.xor32_rr(RBX, RAX)         # RBX = Maj
        a.mov32_rr(RAX, ra)
        a.ror32_ri(RAX, 22)
        a.xor32_rr(RCX, RDX)
        a.xor32_rr(RCX, RAX)         # RCX = Sigma0
        a.add32_rr(RBX, RCX)         # RBX = T2
        a.add32_rr(rh, RBX)          # rh = new_a = T1 + T2

    a.label("s256_blk_loop")
    if unroll:
        # Save starting state at [RDI + 64..92] (all disp8!).
        for i, reg in enumerate(sregs):
            a.store32(RDI, reg, 64 + i * 4)

        ra, rb, rc, rd, re, rf, rg, rh = sregs
        for r in range(64):
            if r < 16:
                a.load32(RBX, RSI, r * 4)
                g.bswap32(RBX, RCX)
                a.store32(RDI, RBX, r * 4)
            else:
                a.load32(RAX, RDI, ((r - 15) & 15) * 4)
                a.mov32_rr(RCX, RAX)
                a.mov32_rr(RDX, RAX)
                a.ror32_ri(RAX, 7)
                a.ror32_ri(RCX, 18)
                a.shr32_ri(RDX, 3)
                a.xor32_rr(RAX, RCX)
                a.xor32_rr(RAX, RDX)
                a.load32(RBX, RDI, (r & 15) * 4)
                a.add32_rr(RBX, RAX)
                a.load32(RAX, RDI, ((r - 2) & 15) * 4)
                a.mov32_rr(RCX, RAX)
                a.mov32_rr(RDX, RAX)
                a.ror32_ri(RAX, 17)
                a.ror32_ri(RCX, 19)
                a.shr32_ri(RDX, 10)
                a.xor32_rr(RAX, RCX)
                a.xor32_rr(RAX, RDX)
                a.add32_rr(RBX, RAX)
                a.load32(RAX, RDI, ((r - 7) & 15) * 4)
                a.add32_rr(RBX, RAX)
                if r < 62:
                    a.store32(RDI, RBX, (r & 15) * 4)
            a.add32_rr(rh, RBX)
            a.add32_ri(rh, SHA256_K[r])
            sha256_round_core(ra, rb, rc, rd, re, rf, rg, rh)
            ra, rb, rc, rd, re, rf, rg, rh = rh, ra, rb, rc, rd, re, rf, rg

        for i, reg in enumerate(sregs):
            a.load32(RAX, RDI, 64 + i * 4)
            a.add32_rr(reg, RAX)
    else:
        # Compact 8-round x 8-iter loop for cksum (zero register moves!).
        for i, reg in enumerate(sregs):
            a.store32(R15, reg, VBASE + i * 4)
        for k in range(16):
            a.load32(RAX, RSI, k * 4)
            g.bswap32(RAX, RCX)
            a.store32(RDI, RAX, k * 4)
        a.mov_ri(RBX, 16)
        a.label("s256_exp")
        a.load32_idx(RAX, RDI, RBX, 4, -60)
        a.mov32_rr(RCX, RAX)
        a.mov32_rr(RDX, RAX)
        a.ror32_ri(RAX, 7)
        a.ror32_ri(RCX, 18)
        a.shr32_ri(RDX, 3)
        a.xor32_rr(RAX, RCX)
        a.xor32_rr(RAX, RDX)
        a.load32_idx(RDX, RDI, RBX, 4, -64)
        a.add32_rr(RDX, RAX)
        a.load32_idx(RAX, RDI, RBX, 4, -8)
        a.mov32_rr(RCX, RAX)
        a.ror32_ri(RAX, 17)
        a.ror32_ri(RCX, 19)
        a.xor32_rr(RAX, RCX)
        a.load32_idx(RCX, RDI, RBX, 4, -8)
        a.shr32_ri(RCX, 10)
        a.xor32_rr(RAX, RCX)
        a.add32_rr(RDX, RAX)
        a.load32_idx(RAX, RDI, RBX, 4, -28)
        a.add32_rr(RDX, RAX)
        a.store32_idx(RDI, RBX, RDX, 4)
        a.inc(RBX)
        a.cmp32_ri(RBX, 64)
        a.jb("s256_exp")

        a.store64(R15, RSI, VBASE + 72)
        a.lea_base_disp(RSI, R15, F_K256)
        a.mov_ri(RAX, 8)
        a.store64(R15, RAX, VBASE + 80)
        a.label("s256_8x8")
        ra, rb, rc, rd, re, rf, rg, rh = sregs
        for j in range(8):
            a.load32(RBX, RDI, j * 4)
            a.load32(RAX, RSI, j * 4)
            a.add32_rr(rh, RBX)
            a.add32_rr(rh, RAX)
            sha256_round_core(ra, rb, rc, rd, re, rf, rg, rh)
            ra, rb, rc, rd, re, rf, rg, rh = rh, ra, rb, rc, rd, re, rf, rg
        a.add_ri(RDI, 32)
        a.add_ri(RSI, 32)
        a.load64(RAX, R15, VBASE + 80)
        a.dec(RAX)
        a.store64(R15, RAX, VBASE + 80)
        a.jnz("s256_8x8")

        a.load64(RSI, R15, VBASE + 72)
        a.lea_base_disp(RDI, R15, WBASE)
        for i, reg in enumerate(sregs):
            a.load32(RAX, R15, VBASE + i * 4)
            a.add32_rr(reg, RAX)

    a.add_ri(RSI, 64)
    a.load64(RAX, R15, VBASE + 64)
    a.cmp_rr(RSI, RAX)
    a.jb("s256_blk_loop")

    a.lea_base_disp(RAX, R15, F_CTX + C_STATE)
    for i, reg in enumerate(sregs):
        a.store32(RAX, reg, i * 4)

    a.pop(R14)
    a.pop(R13)
    a.pop(R12)
    a.pop(RBX)
    a.pop(RBP)
    a.ret()


def emit_sha512_blocks(g: G) -> None:
    """sha512_blocks(RSI=ptr, RDX=num_blocks >= 1): 16 unrolled init rounds + 16x4 cyclic rounds."""
    a = g.a
    a.label("sha512_blocks")
    a.push(RBP)
    a.push(RBX)
    a.push(R12)
    a.push(R13)
    a.push(R14)

    a.mov_rr(RAX, RDX)
    a.shl_ri(RAX, 7)
    a.add_rr(RAX, RSI)
    a.store64(R15, RAX, VBASE + 64)  # end_ptr

    sregs = (R8, R9, R10, R11, R12, R13, R14, RBP)
    a.lea_base_disp(RAX, R15, F_CTX + C_STATE)
    for i, reg in enumerate(sregs):
        a.load64(reg, RAX, i * 8)
    a.lea_base_disp(RDI, R15, WBASE)

    def sha512_round_core(ra, rb, rc, rd, re, rf, rg, rh):
        a.add_rr(rd, rh)
        a.mov_rr(RAX, rf)
        a.xor_rr(RAX, rg)
        a.mov_rr(RCX, re)
        a.mov_rr(RDX, re)
        a.mov_rr(RBX, re)
        a.and_rr(RAX, re)
        a.ror64_ri(RCX, 14)
        a.ror64_ri(RDX, 18)
        a.ror64_ri(RBX, 41)
        a.xor_rr(RAX, rg)            # RAX = Ch
        a.xor_rr(RCX, RDX)
        a.xor_rr(RCX, RBX)           # RCX = Sigma1
        a.add_rr(RAX, RCX)
        a.add_rr(rd, RAX)            # rd = new_e
        a.add_rr(rh, RAX)            # rh = T1
        a.mov_rr(RBX, rb)
        a.and_rr(RBX, rc)
        a.mov_rr(RAX, rb)
        a.xor_rr(RAX, rc)
        a.mov_rr(RCX, ra)
        a.mov_rr(RDX, ra)
        a.and_rr(RAX, ra)
        a.ror64_ri(RCX, 28)
        a.ror64_ri(RDX, 34)
        a.xor_rr(RBX, RAX)           # RBX = Maj
        a.mov_rr(RAX, ra)
        a.ror64_ri(RAX, 39)
        a.xor_rr(RCX, RDX)
        a.xor_rr(RCX, RAX)           # RCX = Sigma0
        a.add_rr(RBX, RCX)           # RBX = T2
        a.add_rr(rh, RBX)            # rh = new_a = T1 + T2

    a.label("s512_blk_loop")
    for i, reg in enumerate(sregs):
        a.store64(R15, reg, VBASE + i * 8)

    # Rounds 0..15: load big-endian 64-bit words into cyclic W[0..15].
    ra, rb, rc, rd, re, rf, rg, rh = sregs
    for r in range(16):
        g.load_be64(RBX, RSI, r * 8, RCX, RDX)
        a.store64(RDI, RBX, r * 8)
        a.mov_ri(RAX, SHA512_K[r])
        a.add_rr(rh, RBX)
        a.add_rr(rh, RAX)
        sha512_round_core(ra, rb, rc, rd, re, rf, rg, rh)
        ra, rb, rc, rd, re, rf, rg, rh = rh, ra, rb, rc, rd, re, rf, rg

    # Rounds 16..79: 4 iterations of 16 cyclic unrolled rounds (zero register moves!).
    a.store64(R15, RSI, VBASE + 72)
    a.lea_base_disp(RSI, R15, F_TAB64 + 16 * 8)
    a.mov_ri(RAX, 4)
    a.store64(R15, RAX, VBASE + 80)
    a.label("s512_16x4")
    ra, rb, rc, rd, re, rf, rg, rh = sregs
    for j in range(16):
        # s0 = ror(W[j-15], 1) ^ ror(W[j-15], 8) ^ (W[j-15] >> 7)
        a.load64(RAX, RDI, ((j - 15) & 15) * 8)
        a.mov_rr(RCX, RAX)
        a.mov_rr(RDX, RAX)
        a.ror64_ri(RAX, 1)
        a.ror64_ri(RCX, 8)
        a.shr_ri(RDX, 7)
        a.xor_rr(RAX, RCX)
        a.xor_rr(RAX, RDX)
        a.load64(RBX, RDI, j * 8)
        a.add_rr(RBX, RAX)
        # s1 = ror(W[j-2], 19) ^ ror(W[j-2], 61) ^ (W[j-2] >> 6)
        a.load64(RAX, RDI, ((j - 2) & 15) * 8)
        a.mov_rr(RCX, RAX)
        a.mov_rr(RDX, RAX)
        a.ror64_ri(RAX, 19)
        a.ror64_ri(RCX, 61)
        a.shr_ri(RDX, 6)
        a.xor_rr(RAX, RCX)
        a.xor_rr(RAX, RDX)
        a.add_rr(RBX, RAX)
        a.load64(RAX, RDI, ((j - 7) & 15) * 8)
        a.add_rr(RBX, RAX)
        a.store64(RDI, RBX, j * 8)
        a.load64(RAX, RSI, j * 8)
        a.add_rr(rh, RBX)
        a.add_rr(rh, RAX)
        sha512_round_core(ra, rb, rc, rd, re, rf, rg, rh)
        ra, rb, rc, rd, re, rf, rg, rh = rh, ra, rb, rc, rd, re, rf, rg

    a.add_ri(RSI, 128)
    a.load64(RAX, R15, VBASE + 80)
    a.dec(RAX)
    a.store64(R15, RAX, VBASE + 80)
    a.jnz("s512_16x4")

    a.load64(RSI, R15, VBASE + 72)
    for i, reg in enumerate(sregs):
        a.load64(RAX, R15, VBASE + i * 8)
        a.add_rr(reg, RAX)

    a.add_ri(RSI, 128)
    a.load64(RAX, R15, VBASE + 64)
    a.cmp_rr(RSI, RAX)
    a.jb("s512_blk_loop")

    a.lea_base_disp(RAX, R15, F_CTX + C_STATE)
    for i, reg in enumerate(sregs):
        a.store64(RAX, reg, i * 8)

    a.pop(R14)
    a.pop(R13)
    a.pop(R12)
    a.pop(RBX)
    a.pop(RBP)
    a.ret()


def emit_sm3_blocks(g: G) -> None:
    """sm3_blocks(RSI=ptr, RDX=num_blocks >= 1): multi-block SM3 for cksum."""
    a = g.a
    a.label("sm3_blocks")
    a.push(RBP)
    a.push(RBX)
    a.push(R12)
    a.push(R13)
    a.push(R14)

    a.mov_rr(R13, RDX)
    a.shl_ri(R13, 6)
    a.add_rr(R13, RSI)  # R13 = end_ptr

    a.label("sm3_blk_loop")
    a.lea_base_disp(RDI, R15, WBASE)
    a.xor32(R8)
    a.label("sm3_ld")
    a.cmp32_ri(R8, 16)
    a.jge("sm3_ld_done")
    a.load32_idx(RAX, RSI, R8, 4)
    g.bswap32(RAX, RCX)
    a.store32_idx(RDI, R8, RAX, 4)
    a.inc(R8)
    a.jmp("sm3_ld")
    a.label("sm3_ld_done")

    a.mov_ri(R12, 16)
    a.label("sm3_exp")
    a.cmp32_ri(R12, 68)
    a.jge("sm3_exp_done")
    a.load32_idx(RAX, RDI, R12, 4, -64)
    a.load32_idx(RDX, RDI, R12, 4, -36)
    a.xor32_rr(RAX, RDX)
    a.load32_idx(RDX, RDI, R12, 4, -12)
    a.rol32_ri(RDX, 15)
    a.xor32_rr(RAX, RDX)
    a.mov32_rr(RDX, RAX)
    a.mov32_rr(R9, RAX)
    a.rol32_ri(RDX, 15)
    a.rol32_ri(R9, 23)
    a.xor32_rr(RAX, RDX)
    a.xor32_rr(RAX, R9)
    a.load32_idx(RDX, RDI, R12, 4, -52)
    a.rol32_ri(RDX, 7)
    a.xor32_rr(RAX, RDX)
    a.load32_idx(RDX, RDI, R12, 4, -24)
    a.xor32_rr(RAX, RDX)
    a.store32_idx(RDI, R12, RAX, 4)
    a.inc(R12)
    a.jmp("sm3_exp")
    a.label("sm3_exp_done")

    ctx(g, R11)
    for i in range(8):
        a.load32(RAX, R11, C_STATE + i * 4)
        a.store32(R15, RAX, VBASE + i * 4)

    a.xor32(R12)
    a.label("sm3_rnd")
    a.cmp32_ri(R12, 64)
    a.jge("sm3_rnd_done")
    a.load32(RAX, R15, VBASE + 0)
    a.rol32_ri(RAX, 12)
    a.mov32_rr(R14, RAX)
    a.load32(RCX, R15, VBASE + 16)
    a.add32_rr(RAX, RCX)
    a.lea_base_disp(RDI, R15, F_TAB32)
    a.load32_idx(RCX, RDI, R12, 4)
    a.add32_rr(RAX, RCX)
    a.rol32_ri(RAX, 7)
    a.store32(R15, RAX, VBASE + 32)  # SS1
    a.xor32_rr(RAX, R14)
    a.store32(R15, RAX, VBASE + 36)  # SS2

    a.lea_base_disp(RDI, R15, WBASE)
    a.load32_idx(R8, RDI, R12, 4, 0)
    a.load32_idx(R9, RDI, R12, 4, 16)
    a.store32(R15, R8, VBASE + 40)
    a.store32(R15, R9, VBASE + 44)

    a.cmp32_ri(R12, 16)
    a.jae("sm3_ff2")
    a.load32(RAX, R15, VBASE + 0)
    a.load32(RCX, R15, VBASE + 4)
    a.xor32_rr(RAX, RCX)
    a.load32(RCX, R15, VBASE + 8)
    a.xor32_rr(RAX, RCX)
    a.load32(RDX, R15, VBASE + 16)
    a.load32(RCX, R15, VBASE + 20)
    a.xor32_rr(RDX, RCX)
    a.load32(RCX, R15, VBASE + 24)
    a.xor32_rr(RDX, RCX)
    a.jmp("sm3_ff_done")
    a.label("sm3_ff2")
    a.load32(RAX, R15, VBASE + 4)
    a.load32(RCX, R15, VBASE + 8)
    a.mov32_rr(RDX, RAX)
    a.xor32_rr(RAX, RCX)
    a.load32(R9, R15, VBASE + 0)
    a.and32_rr(RAX, R9)
    a.and32_rr(RDX, RCX)
    a.xor32_rr(RAX, RDX)
    a.load32(RDX, R15, VBASE + 20)
    a.load32(RCX, R15, VBASE + 24)
    a.xor32_rr(RDX, RCX)
    a.load32(R9, R15, VBASE + 16)
    a.and32_rr(RDX, R9)
    a.xor32_rr(RDX, RCX)
    a.label("sm3_ff_done")

    a.load32(RCX, R15, VBASE + 36)
    a.add32_rr(RAX, RCX)
    a.load32(RCX, R15, VBASE + 40)
    a.load32(R9, R15, VBASE + 44)
    a.xor32_rr(RCX, R9)
    a.add32_rr(RAX, RCX)
    a.load32(RCX, R15, VBASE + 12)
    a.add32_rr(RCX, RAX)
    a.store32(R15, RCX, VBASE + 12)

    a.load32(RAX, R15, VBASE + 32)
    a.add32_rr(RDX, RAX)
    a.load32(RCX, R15, VBASE + 40)
    a.add32_rr(RDX, RCX)
    a.load32(RCX, R15, VBASE + 28)
    a.add32_rr(RCX, RDX)
    a.mov32_rr(RAX, RCX)
    a.mov32_rr(R9, RCX)
    a.rol32_ri(RCX, 9)
    a.rol32_ri(R9, 17)
    a.xor32_rr(RAX, RCX)
    a.xor32_rr(RAX, R9)
    a.store32(R15, RAX, VBASE + 28)

    a.load32(RAX, R15, VBASE + 4)
    a.rol32_ri(RAX, 9)
    a.store32(R15, RAX, VBASE + 4)
    a.load32(RAX, R15, VBASE + 20)
    a.rol32_ri(RAX, 19)
    a.store32(R15, RAX, VBASE + 20)

    a.load32(R8, R15, VBASE + 0)
    a.load32(R9, R15, VBASE + 4)
    a.load32(R10, R15, VBASE + 8)
    a.load32(RAX, R15, VBASE + 12)
    a.store32(R15, RAX, VBASE + 0)
    a.store32(R15, R8, VBASE + 4)
    a.store32(R15, R9, VBASE + 8)
    a.store32(R15, R10, VBASE + 12)
    a.load32(R8, R15, VBASE + 16)
    a.load32(R9, R15, VBASE + 20)
    a.load32(R10, R15, VBASE + 24)
    a.load32(RAX, R15, VBASE + 28)
    a.store32(R15, RAX, VBASE + 16)
    a.store32(R15, R8, VBASE + 20)
    a.store32(R15, R9, VBASE + 24)
    a.store32(R15, R10, VBASE + 28)
    a.inc(R12)
    a.jmp("sm3_rnd")
    a.label("sm3_rnd_done")

    ctx(g, R11)
    for i in range(8):
        a.load32(RAX, R11, C_STATE + i * 4)
        a.load32(RCX, R15, VBASE + i * 4)
        a.xor32_rr(RAX, RCX)
        a.store32(R11, RAX, C_STATE + i * 4)

    a.add_ri(RSI, 64)
    a.cmp_rr(RSI, R13)
    a.jb("sm3_blk_loop")

    a.pop(R14)
    a.pop(R13)
    a.pop(R12)
    a.pop(RBX)
    a.pop(RBP)
    a.ret()


def emit_b2_blocks(g: G, unroll: bool) -> None:
    """b2_blocks(RSI=ptr, RDX=num_blocks >= 1, R8=is_final): register-resident BLAKE2b."""
    a = g.a
    a.label("b2_blocks")
    a.push(RBP)
    a.push(RBX)
    a.push(R12)
    a.push(R13)
    a.push(R14)

    mixes = [
        (0, 4, 8, 12, 0),
        (1, 5, 9, 13, 1),
        (2, 6, 10, 14, 2),
        (3, 7, 11, 15, 3),
        (0, 5, 10, 15, 4),
        (1, 6, 11, 12, 5),
        (2, 7, 8, 13, 6),
        (3, 4, 9, 14, 7),
    ]

    if unroll:
        # 2-way interleaved 12+2 GPR scalar BLAKE2b with zero-spill dual-live-register handoffs!
        # Every round runs 4 interleaved pairs:
        #   Col Pair 1 : G0(v12 in R15) || G1(v13 in RAX) -> 0 loads, store v12,v13 to [RSP+0,8]
        #   Col Pair 2 : G2(v14 in R15) || G3(v15 in RAX) -> load v14,v15, 0 stores (live!)
        #   Diag Pair 3: G7(v14 in R15) || G4(v15 in RAX) -> 0 loads, store v14,v15 to [RSP+16,24]
        #   Diag Pair 4: G5(v12 in R15) || G6(v13 in RAX) -> load v12,v13, 0 stores (live!)
        # Stack slots (56 bytes):
        #   [RSP+0]  = v[12], [RSP+8]  = v[13]
        #   [RSP+16] = v[14], [RSP+24] = v[15]
        #   [RSP+32] = saved R15, [RSP+40] = end_ptr, [RSP+48] = is_final
        from hexasm import RSP
        a.sub_ri(RSP, 56)
        a.mov_rr(RAX, RDX)
        a.shl_ri(RAX, 7)
        a.add_rr(RAX, RSI)
        a.store64(RSP, RAX, 40)   # end_ptr
        a.store64(RSP, R8, 48)    # is_final

        vregs = [R8, R9, R10, R11, R12, R13, R14, RBX, RBP, RDI, RCX, RDX]

        def emit_pair(gA, gB, sig, load_pair, store_pair):
            ai, bi, ci, giA = gA
            aj, bj, cj, giB = gB
            va, vb, vc, vd = vregs[ai], vregs[bi], vregs[ci], R15
            wa, wb, wc, wd = vregs[aj], vregs[bj], vregs[cj], RAX
            sA0, sA1 = sig[2 * giA], sig[2 * giA + 1]
            sB0, sB1 = sig[2 * giB], sig[2 * giB + 1]

            if load_pair is not None:
                a.load64(vd, RSP, load_pair[0])
                a.load64(wd, RSP, load_pair[1])

            _add64_rm(a, va, RSI, sA0 * 8)
            _add64_rm(a, wa, RSI, sB0 * 8)
            a.add_rr(va, vb)
            a.add_rr(wa, wb)
            a.xor_rr(vd, va)
            a.xor_rr(wd, wa)
            _add64_rm(a, va, RSI, sA1 * 8)
            _add64_rm(a, wa, RSI, sB1 * 8)
            a.ror64_ri(vd, 32)
            a.ror64_ri(wd, 32)
            a.add_rr(vc, vd)
            a.add_rr(wc, wd)
            a.xor_rr(vb, vc)
            a.xor_rr(wb, wc)
            a.ror64_ri(vb, 24)
            a.ror64_ri(wb, 24)
            a.add_rr(va, vb)
            a.add_rr(wa, wb)
            a.xor_rr(vd, va)
            a.xor_rr(wd, wa)
            a.ror64_ri(vd, 16)
            a.ror64_ri(wd, 16)
            a.add_rr(vc, vd)
            a.add_rr(wc, wd)
            a.xor_rr(vb, vc)
            a.xor_rr(wb, wc)
            a.ror64_ri(vb, 63)
            a.ror64_ri(wb, 63)

            if store_pair is not None:
                a.store64(RSP, vd, store_pair[0])
                a.store64(RSP, wd, store_pair[1])

        a.label("b2_blk_loop")
        a.load64(RAX, RSP, 48)
        a.test_rr(RAX, RAX)
        a.jnz("b2_skip_t0")
        ctx(g, R11)
        a.load64(RAX, R11, C_T0)
        a.add_ri(RAX, 128)
        a.store64(R11, RAX, C_T0)
        a.cmp_ri(RAX, 128)
        a.jae("b2_skip_t0")
        a.load64(RAX, R11, C_T1)
        a.inc(RAX)
        a.store64(R11, RAX, C_T1)
        a.label("b2_skip_t0")

        # Initialize v[14]->[RSP+16], v[15]->[RSP+24], v[12]->R15 (live!), v[13]->RAX (live!).
        ctx(g, R8)
        a.load64(RAX, R15, F_B2IV + 6 * 8)
        _xor64_rm(a, RAX, R8, C_F0)
        a.store64(RSP, RAX, 16)        # v[14]
        a.load64(RAX, R15, F_B2IV + 7 * 8)
        _xor64_rm(a, RAX, R8, C_F1)
        a.store64(RSP, RAX, 24)        # v[15]
        a.load64(R9, R15, F_B2IV + 4 * 8)
        _xor64_rm(a, R9, R8, C_T0)     # R9 = v[12]
        a.load64(RAX, R15, F_B2IV + 5 * 8)
        _xor64_rm(a, RAX, R8, C_T1)    # RAX = v[13] (live for G1!)
        a.load64(RBP, R15, F_B2IV + 0)
        a.load64(RDI, R15, F_B2IV + 8)
        a.load64(RCX, R15, F_B2IV + 16)
        a.load64(RDX, R15, F_B2IV + 24)
        a.store64(RSP, R15, 32)        # save R15
        a.mov_rr(R15, R9)              # R15 = v[12] (live for G0!)
        for i in range(7, -1, -1):
            a.load64(vregs[i], R8, C_STATE + i * 8)

        for rnd in range(12):
            sig = B2_SIGMA[rnd]
            emit_pair((0, 4, 8, 0), (1, 5, 9, 1), sig, None, (0, 8))
            emit_pair((2, 6, 10, 2), (3, 7, 11, 3), sig, (16, 24), None)
            emit_pair((3, 4, 9, 7), (0, 5, 10, 4), sig, None, (16, 24))
            emit_pair((1, 6, 11, 5), (2, 7, 8, 6), sig, (0, 8), None)

        # End of block: v[12]=R15, v[13]=RAX, v[14]=[RSP+16], v[15]=[RSP+24].
        for i in range(4):
            a.xor_rr(vregs[i], vregs[i + 8])
        a.xor_rr(R12, R15)
        a.xor_rr(R13, RAX)
        a.load64(R15, RSP, 32)
        _xor64_rm(a, R14, RSP, 16)
        _xor64_rm(a, RBX, RSP, 24)
        a.lea_base_disp(RCX, R15, F_CTX + C_STATE)
        for i in range(8):
            _xor64_mr(a, RCX, vregs[i], i * 8)

        a.add_ri(RSI, 128)
        a.load64(RAX, RSP, 40)
        a.cmp_rr(RSI, RAX)
        a.jb("b2_blk_loop")
        a.add_ri(RSP, 56)
    else:
        a.mov_rr(RAX, RDX)
        a.shl_ri(RAX, 7)
        a.add_rr(RAX, RSI)
        a.store64(R15, RAX, VBASE + 128)  # end_ptr
        a.store64(R15, R8, VBASE + 136)   # is_final

        a.label("b2_blk_loop")
        a.load64(RAX, R15, VBASE + 136)
        a.test_rr(RAX, RAX)
        a.jnz("b2_skip_t0")
        ctx(g, R11)
        a.load64(RAX, R11, C_T0)
        a.add_ri(RAX, 128)
        a.store64(R11, RAX, C_T0)
        a.cmp_ri(RAX, 128)
        a.jae("b2_skip_t0")
        a.load64(RAX, R11, C_T1)
        a.inc(RAX)
        a.store64(R11, RAX, C_T1)
        a.label("b2_skip_t0")

        # Compact 12-round loop for cksum (register-held G mix, direct little-endian [RSI]).
        ctx(g, R11)
        for i in range(8):
            a.load64(RAX, R11, C_STATE + i * 8)
            a.store64(R15, RAX, VBASE + i * 8)
        for i in range(4):
            a.load64(RAX, R15, F_B2IV + i * 8)
            a.store64(R15, RAX, VBASE + (8 + i) * 8)
        for idx, c_off in ((12, C_T0), (13, C_T1), (14, C_F0), (15, C_F1)):
            a.load64(RAX, R15, F_B2IV + (idx - 8) * 8)
            a.load64(RCX, R11, c_off)
            a.xor_rr(RAX, RCX)
            a.store64(R15, RAX, VBASE + idx * 8)

        a.xor32(R12)
        a.label("b2_round")
        a.cmp32_ri(R12, 12)
        a.jge("b2_round_done")
        a.mov32_rr(R13, R12)
        a.shl32_ri(R13, 4)
        a.lea_base_disp(RDI, R15, F_SIGMA)
        a.add_rr(RDI, R13)

        for ai, bi, ci, di, gi in mixes:
            a.load64(R8, R15, VBASE + ai * 8)
            a.load64(R9, R15, VBASE + bi * 8)
            a.load64(R10, R15, VBASE + ci * 8)
            a.load64(R11, R15, VBASE + di * 8)
            a.load8(RAX, RDI, 2 * gi)
            a.load64_idx(RCX, RSI, RAX, 8)
            a.add_rr(R8, R9)
            a.add_rr(R8, RCX)
            a.xor_rr(R11, R8)
            a.ror64_ri(R11, 32)
            a.add_rr(R10, R11)
            a.xor_rr(R9, R10)
            a.ror64_ri(R9, 24)
            a.load8(RAX, RDI, 2 * gi + 1)
            a.load64_idx(RCX, RSI, RAX, 8)
            a.add_rr(R8, R9)
            a.add_rr(R8, RCX)
            a.xor_rr(R11, R8)
            a.ror64_ri(R11, 16)
            a.add_rr(R10, R11)
            a.xor_rr(R9, R10)
            a.ror64_ri(R9, 63)
            a.store64(R15, R8, VBASE + ai * 8)
            a.store64(R15, R9, VBASE + bi * 8)
            a.store64(R15, R10, VBASE + ci * 8)
            a.store64(R15, R11, VBASE + di * 8)
        a.inc(R12)
        a.jmp("b2_round")
        a.label("b2_round_done")

        ctx(g, R11)
        for i in range(8):
            a.load64(RAX, R11, C_STATE + i * 8)
            a.load64(RCX, R15, VBASE + i * 8)
            a.xor_rr(RAX, RCX)
            a.load64(RDX, R15, VBASE + (i + 8) * 8)
            a.xor_rr(RAX, RDX)
            a.store64(R11, RAX, C_STATE + i * 8)

        a.add_ri(RSI, 128)
        a.load64(RAX, R15, VBASE + 128)
        a.cmp_rr(RSI, RAX)
        a.jb("b2_blk_loop")

    a.pop(R14)
    a.pop(R13)
    a.pop(R12)
    a.pop(RBX)
    a.pop(RBP)
    a.ret()


def emit_hash_final(g: G, algos: set[int]) -> None:
    """Write digest bytes to F_DIGEST. rax = digest byte length."""
    a = g.a
    a.label("hash_final")
    if len(algos) > 1:
        a.load64(RAX, R15, F_ALGO)
        if A_CRC in algos:
            a.cmp_ri(RAX, A_CRC)
            a.je("hf_crc")
        if A_BSD in algos:
            a.cmp_ri(RAX, A_BSD)
            a.je("hf_bsd")
        if A_SYSV in algos:
            a.cmp_ri(RAX, A_SYSV)
            a.je("hf_sysv")
        if A_BLAKE2B in algos:
            a.cmp_ri(RAX, A_BLAKE2B)
            a.je("hf_b2")
    else:
        if A_CRC in algos:
            a.jmp("hf_crc")
        elif A_BSD in algos:
            a.jmp("hf_bsd")
        elif A_SYSV in algos:
            a.jmp("hf_sysv")
        elif A_BLAKE2B in algos:
            a.jmp("hf_b2")

    md_algos = algos - {A_CRC, A_BSD, A_SYSV, A_BLAKE2B}
    if md_algos:
        ctx(g, R11)
        a.load64(R8, R11, C_BUFLEN)
        b128 = md_algos & {A_SHA384, A_SHA512}
        b64 = md_algos & {A_MD5, A_SHA1, A_SHA224, A_SHA256, A_SM3}
        if b128 and not b64:
            a.mov_ri(R9, 128)
            a.mov_ri(R10, 16)
        elif b64 and not b128:
            a.mov_ri(R9, 64)
            a.mov_ri(R10, 8)
        else:
            a.load64(RAX, R15, F_ALGO)
            a.cmp_ri(RAX, A_SHA384)
            a.je("hf_128")
            a.cmp_ri(RAX, A_SHA512)
            a.je("hf_128")
            a.mov_ri(R9, 64)
            a.mov_ri(R10, 8)
            a.jmp("hf_pad")
            a.label("hf_128")
            a.mov_ri(R9, 128)
            a.mov_ri(R10, 16)
            a.label("hf_pad")

        a.lea_base_disp(RDI, R11, C_BUF)
        a.add_rr(RDI, R8)
        a.mov_ri(RAX, 0x80)
        a.store8_r(RDI, RAX)
        a.inc(R8)

        a.mov_rr(RCX, R9)
        a.sub_rr(RCX, R10)
        a.label("hf_zero")
        a.cmp_rr(R8, RCX)
        a.je("hf_len")
        a.cmp_rr(R8, R9)
        a.jne("hf_zero_one")
        a.push(R9)
        a.push(R10)
        ctx(g, R11)
        a.lea_base_disp(RSI, R11, C_BUF)
        a.mov_ri(RDX, 1)
        a.call("hash_blocks")
        a.pop(R10)
        a.pop(R9)
        ctx(g, R11)
        a.lea_base_disp(RDI, R11, C_BUF)
        a.xor32(RAX)
        a.mov_rr(RCX, R9)
        g.memset_rdi_al_rcx()
        a.xor32(R8)
        a.mov_rr(RCX, R9)
        a.sub_rr(RCX, R10)
        a.jmp("hf_zero")
        a.label("hf_zero_one")
        a.lea_base_disp(RDI, R11, C_BUF)
        a.add_rr(RDI, R8)
        a.xor32(RAX)
        a.store8_r(RDI, RAX)
        a.inc(R8)
        a.jmp("hf_zero")

        a.label("hf_len")
        ctx(g, R11)
        a.load64(RAX, R11, C_TOTAL)
        a.mov_rr(RDX, RAX)
        a.shr_ri(RDX, 61)
        a.shl_ri(RAX, 3)

        if md_algos == {A_MD5}:
            a.lea_base_disp(RDI, R11, C_BUF + 56)
            a.store64(RDI, RAX, 0)
        elif md_algos <= {A_SHA384, A_SHA512}:
            a.lea_base_disp(RDI, R11, C_BUF + 120)
            g.bswap64(RAX, RCX, R8)
            g.bswap64(RDX, RCX, R8)
            a.store64(R11, RDX, C_BUF + 112)
            a.store64(RDI, RAX, 0)
        elif md_algos <= {A_SHA1, A_SHA224, A_SHA256, A_SM3}:
            g.bswap64(RAX, RCX, R8)
            a.store64(R11, RAX, C_BUF + 56)
        else:
            a.load64(RCX, R15, F_ALGO)
            a.cmp_ri(RCX, A_MD5)
            a.je("hf_len_le")
            a.cmp_ri(RCX, A_SHA512)
            a.je("hf_len_128")
            a.cmp_ri(RCX, A_SHA384)
            a.je("hf_len_128")
            g.bswap64(RAX, RCX, R8)
            a.store64(R11, RAX, C_BUF + 56)
            a.jmp("hf_compress_last")
            a.label("hf_len_128")
            a.push(RDX)
            g.bswap64(RAX, RCX, R8)
            a.pop(RDX)
            a.store64(R11, RAX, C_BUF + 120)
            g.bswap64(RDX, RCX, R8)
            a.store64(R11, RDX, C_BUF + 112)
            a.jmp("hf_compress_last")
            a.label("hf_len_le")
            a.store64(R11, RAX, C_BUF + 56)

        a.label("hf_compress_last")
        ctx(g, R11)
        a.lea_base_disp(RSI, R11, C_BUF)
        a.mov_ri(RDX, 1)
        a.call("hash_blocks")

        a.load64(RAX, R15, F_ALGO)
        if A_MD5 in md_algos:
            a.cmp_ri(RAX, A_MD5)
            a.jne("hf_out_sha1")
            a.mov_ri(R8, 4)
            a.mov_ri(R9, 16)
            a.jmp("hf_out32le")
            a.label("hf_out_sha1")
        if A_SHA1 in md_algos:
            a.cmp_ri(RAX, A_SHA1)
            a.jne("hf_out_224")
            a.mov_ri(R8, 5)
            a.mov_ri(R9, 20)
            a.jmp("hf_out32be")
            a.label("hf_out_224")
        if A_SHA224 in md_algos:
            a.cmp_ri(RAX, A_SHA224)
            a.jne("hf_out_256")
            a.mov_ri(R8, 7)
            a.mov_ri(R9, 28)
            a.jmp("hf_out32be")
            a.label("hf_out_256")
        if A_SHA256 in md_algos:
            a.cmp_ri(RAX, A_SHA256)
            a.jne("hf_out_sm3")
            a.mov_ri(R8, 8)
            a.mov_ri(R9, 32)
            a.jmp("hf_out32be")
            a.label("hf_out_sm3")
        if A_SM3 in md_algos:
            a.cmp_ri(RAX, A_SM3)
            a.jne("hf_out_384")
            a.mov_ri(R8, 8)
            a.mov_ri(R9, 32)
            a.jmp("hf_out32be")
            a.label("hf_out_384")
        if A_SHA384 in md_algos:
            a.cmp_ri(RAX, A_SHA384)
            a.jne("hf_out_512")
            a.mov_ri(R8, 6)
            a.mov_ri(R9, 48)
            a.jmp("hf_out64be")
            a.label("hf_out_512")
        if A_SHA512 in md_algos:
            a.mov_ri(R8, 8)
            a.mov_ri(R9, 64)
            a.jmp("hf_out64be")

        if A_MD5 in md_algos:
            a.label("hf_out32le")
            ctx(g, R11)
            a.lea_base_disp(RDI, R11, C_STATE)
            a.lea_base_disp(RSI, R15, F_DIGEST)
            a.xor32(RCX)
            a.label("hf_o32le")
            a.cmp_rr(RCX, R8)
            a.jge("hf_ret")
            a.load32_idx(RAX, RDI, RCX, 4)
            a.store32_idx(RSI, RCX, RAX, 4)
            a.inc(RCX)
            a.jmp("hf_o32le")

        if md_algos & {A_SHA1, A_SHA224, A_SHA256, A_SM3}:
            a.label("hf_out32be")
            ctx(g, R11)
            a.lea_base_disp(RDI, R11, C_STATE)
            a.lea_base_disp(RSI, R15, F_DIGEST)
            a.xor32(RCX)
            a.label("hf_o32be")
            a.cmp_rr(RCX, R8)
            a.jge("hf_ret")
            a.load32_idx(RAX, RDI, RCX, 4)
            g.bswap32(RAX, RDX)
            a.store32_idx(RSI, RCX, RAX, 4)
            a.inc(RCX)
            a.jmp("hf_o32be")

        if md_algos & {A_SHA384, A_SHA512}:
            a.label("hf_out64be")
            ctx(g, R11)
            a.lea_base_disp(RDI, R11, C_STATE)
            a.lea_base_disp(RSI, R15, F_DIGEST)
            a.xor32(R10)
            a.label("hf_o64be")
            a.cmp_rr(R10, R8)
            a.jge("hf_ret")
            a.load64_idx(RAX, RDI, R10, 8)
            g.bswap64(RAX, RCX, RDX)
            a.store64_idx(RSI, R10, RAX, 8)
            a.inc(R10)
            a.jmp("hf_o64be")

        a.label("hf_ret")
        a.mov_rr(RAX, R9)
        a.ret()

    if A_BLAKE2B in algos:
        a.label("hf_b2")
        ctx(g, R11)
        a.load64(RAX, R11, C_BUFLEN)
        a.load64(RCX, R11, C_T0)
        a.add_rr(RCX, RAX)
        a.store64(R11, RCX, C_T0)
        a.cmp_rr(RCX, RAX)
        a.jae("hf_b2_nocarry")
        a.load64(RCX, R11, C_T1)
        a.inc(RCX)
        a.store64(R11, RCX, C_T1)
        a.label("hf_b2_nocarry")
        a.mov_ri(RAX, -1)
        a.store64(R11, RAX, C_F0)
        a.load64(R8, R11, C_BUFLEN)
        a.lea_base_disp(RDI, R11, C_BUF)
        a.add_rr(RDI, R8)
        a.mov_ri(RCX, 128)
        a.sub_rr(RCX, R8)
        a.xor32(RAX)
        g.memset_rdi_al_rcx()
        a.lea_base_disp(RSI, R11, C_BUF)
        a.mov_ri(RDX, 1)
        a.mov_ri(R8, 1)  # is_final = 1 (T0 and F0 already set)
        a.call("b2_blocks")
        ctx(g, R11)
        a.load64(R9, R11, C_OUTLEN)
        a.lea_base_disp(RSI, R11, C_STATE)
        a.lea_base_disp(RDI, R15, F_DIGEST)
        a.mov_rr(RCX, R9)
        g.memcpy_rsi_rdi_rcx()
        a.mov_rr(RAX, R9)
        a.ret()

    if A_CRC in algos:
        a.label("hf_crc")
        ctx(g, R11)
        a.load32(R8, R11, C_CRC)
        a.load64(RDX, R11, C_BYTES)
        a.lea_base_disp(RDI, R15, F_CRC)
        a.label("hf_crc_len")
        a.test_rr(RDX, RDX)
        a.jz("hf_crc_inv")
        a.mov32_rr(RCX, R8)
        a.shr32_ri(RCX, 24)
        a.mov_rr(RAX, RDX)
        a.and_ri(RAX, 0xFF)
        a.xor32_rr(RCX, RAX)
        a.load32_idx(RAX, RDI, RCX, 4)
        a.shl32_ri(R8, 8)
        a.xor32_rr(R8, RAX)
        a.shr_ri(RDX, 8)
        a.jmp("hf_crc_len")
        a.label("hf_crc_inv")
        a.not32(R8)
        a.store32(R15, R8, F_DIGEST)
        a.mov_ri(RAX, 4)
        a.ret()

    if A_BSD in algos:
        a.label("hf_bsd")
        ctx(g, R11)
        a.load32(RAX, R11, C_SUM)
        a.store32(R15, RAX, F_DIGEST)
        a.mov_ri(RAX, 2)
        a.ret()

    if A_SYSV in algos:
        a.label("hf_sysv")
        ctx(g, R11)
        a.load64(RAX, R11, C_SUM)
        a.and32_ri(RAX, 0xFFFFFFFF)
        a.label("hf_sysv_fold")
        a.mov_rr(RCX, RAX)
        a.shr_ri(RCX, 16)
        a.test_rr(RCX, RCX)
        a.jz("hf_sysv_done")
        a.and_ri(RAX, 0xFFFF)
        a.add_rr(RAX, RCX)
        a.jmp("hf_sysv_fold")
        a.label("hf_sysv_done")
        a.store32(R15, RAX, F_DIGEST)
        a.mov_ri(RAX, 2)
        a.ret()


def emit_hash_routines(g: G, which: str = "all", unroll: bool = False) -> None:
    if not hasattr(g, "soft"):
        from vcall import install
        g.soft = install(g.a)
    algos = _algos_for(which)
    emit_hash_init(g, algos)
    emit_blocks_dispatch(g, algos)
    emit_hash_update(g, algos)
    emit_hash_final(g, algos)
    if A_MD5 in algos:
        emit_md5_blocks(g)
    if A_SHA1 in algos:
        emit_sha1_blocks(g, unroll)
    if algos & {A_SHA224, A_SHA256}:
        emit_sha256_blocks(g, unroll)
    if algos & {A_SHA384, A_SHA512}:
        emit_sha512_blocks(g)
    if A_SM3 in algos:
        emit_sm3_blocks(g)
    if A_BLAKE2B in algos:
        emit_b2_blocks(g, unroll)
