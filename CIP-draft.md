---
CIP: ?
Title: secp256r1 (P-256) ECDSA signature verification builtin for Plutus Core
Category: Plutus
Status: Proposed
Authors:
    - cardanobikes (BIKES stake pool)
Implementors: []
Discussions:
    - https://github.com/cardanobikes/plutus-secp256r1
Created: 2026-12-09
License: CC-BY-4.0
---

## Abstract

This CIP adds one builtin to Plutus Core: `verifyEcdsaSecp256r1Signature`, ECDSA signature verification over the NIST P-256 curve (secp256r1). P-256 is the curve used by passkeys (WebAuthn/FIDO2), Apple's Secure Enclave, Android Keystore, hardware security keys such as YubiKeys, TPMs, and most cloud key-management services. With this builtin, a Cardano script can accept a signature from a phone's Face ID or fingerprint prompt directly. Today, checking one P-256 signature in a script costs about 0.74 ADA and over half of a transaction's memory budget, or 0.35 ADA and a quarter of it with every shortcut a script can take.

## Motivation: why is this CIP necessary?

### Passkeys and secure hardware sign with P-256

Plutus can verify Ed25519, ECDSA and Schnorr over secp256k1 (CIP-0049), and BLS12-381 (CIP-0381). None of these is the curve that consumer secure hardware uses:

- **Passkeys (WebAuthn/FIDO2):** ES256 (ECDSA over P-256 with SHA-256) is the algorithm that the major passkey providers (Apple, Google, Microsoft) and hardware security keys support, and the one WebAuthn relying parties are advised to accept.
- **Apple Secure Enclave and Android StrongBox:** elliptic-curve keys held in this hardware are P-256.
- **Hardware keys, TPMs and cloud KMS/HSMs:** P-256 is the common denominator.

Wallets built on these let users hold funds behind a biometric prompt with no seed phrase. The key never leaves the secure element, and recovery can use a second passkey or a time-locked guardian. On Cardano this needs a script that checks a P-256 signature, and today that script is expensive.

### Measured cost in a script today

We implemented P-256 ECDSA verification in hand-written UPLC (Jacobian coordinates, Shamir's trick over 256 bits, inversion via `expModInteger` from CIP-0109). It checks the full EIP-7951 rule set: r and s in range, the public key on the curve, R′ not at infinity, and r ≡ x(R′) mod n. It's correct on 48 cases: 12 valid signatures, including high-s forms, and 36 that must fail, covering tampered r, s, hash and key, s = 0 and s = n. Measured with Ryun1's improve.blue `uplc-judge` and the pinned PV11 mainnet cost model:

| | Execution fee | CPU | Memory |
|---|---|---|---|
| **P-256 ECDSA in a script** (this work, not heavily optimized) | **~0.744 ADA** | 3.20B (32% of the transaction limit) | 8.89M (**54%** of the transaction limit) |
| `verifyEcdsaSecp256k1Signature` builtin, for comparison | ~0.0032 ADA | 43.3M | 1,710 |
| `verifyEd25519Signature` builtin, for comparison | ~0.0040 ADA | 53.7M | 1,710 |

A tuned script roughly halves the in-script cost. [cardano-passkey-wallet](https://github.com/cardanobikes/cardano-passkey-wallet) passes every inversion in as a hint and uses the half-size scalars of Antipa et al. ("Accelerated verification of ECDSA signatures", SAC 2005). It reaches ~0.353 ADA, 1.57B CPU and 4.17M memory (25% of the transaction limit), in plain Aiken. That is still about 100 times the cost of a builtin, and a quarter of the transaction's memory. It leaves little room for the rest of a wallet's logic, and checking two signatures, for example the user's passkey plus a guardian's, would take half.

### Other chains have added it

- **Ethereum:** EIP-7951 `P256VERIFY` precompile at 6,900 gas (Final), following RIP-7212, which most rollups already support.
- **Solana:** SIMD-0075 secp256r1 signature verification precompile, activated.
- **Stacks:** secp256r1 verification in Clarity 4 (SIP-031). A passkey smart-wallet library is live on mainnet.
- **Avalanche:** ACP-204, a secp256r1 precompile.

## Specification

### New builtin

```
verifyEcdsaSecp256r1Signature :: BuiltinByteString -> BuiltinByteString -> BuiltinByteString -> BuiltinBool
```

The arguments follow the order and encodings of `verifyEcdsaSecp256k1Signature` (CIP-0049):

1. **Public key:** 33 bytes, SEC1 compressed encoding (`0x02` or `0x03` followed by the 32-byte big-endian x-coordinate).
2. **Message hash:** exactly 32 bytes, interpreted as the big-endian integer e. ECDSA's truncation is a no-op for 32 bytes.
3. **Signature:** exactly 64 bytes, `r || s`, each a 32-byte big-endian integer.

### Semantics

Evaluation **fails** (like CIP-0049's builtins) if:
- an argument has the wrong length;
- the public key isn't a valid compressed encoding of a point on P-256 (x < p, and the curve equation has a solution with the encoded parity);
- r or s isn't in [1, n − 1].

Otherwise the builtin computes w = s⁻¹ mod n, u1 = e·w mod n, u2 = r·w mod n and R′ = u1·G + u2·Q. It returns:
- **False** if R′ is the point at infinity;
- **True** if x(R′) mod n = r;
- **False** otherwise.

These are the checks of EIP-7951, which fixed two problems in RIP-7212: the missing infinity check and comparing x(R′) without reducing mod n.

### High s

**Any s in [1, n − 1] is accepted.** WebAuthn authenticators don't normalize s, and EIP-7951 adds no low-s rule.

Malleability doesn't affect Cardano transaction ids, because signatures supplied to a script sit in redeemers, outside the transaction body. A script that needs a canonical form can require s ≤ n/2 itself with one comparison. This is an open question for review: Solana's precompile instead requires low s. Requiring low s would only add an off-chain step (replace s by n − s), so either choice works for passkeys.

### Costing

All arguments are fixed-size, so both CPU and memory costs are constants, set by benchmarking under the CIP-0035 process. A native P-256 verification takes roughly the same time as a secp256k1 one, so we expect a cost close to `verifyEcdsaSecp256k1Signature`'s.

### Test vectors

- The Wycheproof `ecdsa_secp256r1_sha256` suite (valid, invalid and edge cases), adapted to the encodings above. Cases that the encoding rules reject must fail evaluation.
- NIST CAVP SigVer vectors for P-256 with SHA-256.
- The vectors and harness in this repository: `tests/cases.json`, with expected results from `model/model.py`.

## Using it for passkeys (WebAuthn)

A passkey doesn't sign the raw message. It signs `authenticatorData || SHA-256(clientDataJSON)`, and `clientDataJSON` contains the challenge (base64url). A script verifies an assertion with existing builtins plus the new one:

1. `cdHash = sha2_256(clientDataJSON)`, and `msgHash = sha2_256(authenticatorData ++ cdHash)`.
2. Check that `clientDataJSON` contains `"type":"webauthn.get"` and `"challenge":"<base64url of the expected challenge>"` at offsets supplied in the redeemer. For example, the challenge can be the transaction id or a hash of the outputs being authorized.
3. Check the flags byte of `authenticatorData` (user present, and user verified if required) and its RP-ID hash.
4. `verifyEcdsaSecp256r1Signature pubKey msgHash sig`.

Steps 1–3 cost a few hashes and slices, a small fraction of the transaction budget (estimate, not measured).

## Rationale: how does this CIP achieve its goals?

- **Same shape as CIP-0049.** The same argument order, compressed keys, a 32-byte hash and a 64-byte signature make it familiar to implementers and tooling. WebAuthn's COSE keys carry x and y, so wallets compress them off-chain.
- **Verify, not recover.** Passkey public keys are registered in advance, so recovery isn't needed, and verification is the operation every other chain standardized.
- **Prehashed message.** WebAuthn already produces a SHA-256 digest, and Plutus has `sha2_256`, so taking the hash keeps the builtin fixed-cost.
- **Alternatives considered:**
  - Keep it in scripts: measured above as too costly.
  - Generic elliptic-curve arithmetic builtins: much larger in scope, and P-256 verification is the one operation in demand.
- **Implementation:** mature, audited C or Rust P-256 implementations exist, such as BoringSSL/OpenSSL, `p256-m` from the Mbed TLS project, and RustCrypto's `p256`. Inputs are public, so constant-time execution isn't required. The implementation must match the EIP-7951 checks exactly, including the r ≡ x(R′) mod n comparison.
- **Backward compatibility:** it's a new builtin and changes no existing one. Like the protocol-version-11 builtins, it can be enabled in all Plutus ledger language versions.

## Path to Active

### Acceptance Criteria

- [ ] Plutus: specification, implementation, costing and conformance tests (Wycheproof and CAVP) merged in the Plutus repository.
- [ ] Ledger: the builtin enabled in a protocol version with a cost model update.
- [ ] Released in a node version and enabled on mainnet by a hard fork.

### Implementation Plan

- [x] In-script baseline measured (this repository): ~0.744 ADA, 54% of transaction memory.
- [ ] Choose and benchmark the native implementation; set the cost constants.
- [ ] A WebAuthn assertion-verification example validator (Plinth or Aiken) using the builtin.

## Copyright

This CIP is licensed under [CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/legalcode).
