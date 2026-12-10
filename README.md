# plutus-secp256r1

**Passkeys sign with the P-256 curve, and Plutus has no builtin for it. Checking one P-256 signature in a Cardano script costs about 0.74 ADA and over half a transaction's memory, or 0.35 ADA and a quarter of it with every shortcut a script can take. One builtin, `verifyEcdsaSecp256r1Signature`, would bring that down to about 0.003 ADA.**

- `CIP-draft.md`: the proposal, in CIP format.
- `onchain/`: a P-256 ECDSA verifier in hand-written UPLC, with its generator. It's the in-script baseline the proposal measures.
- `model/model.py`: the Python model the on-chain program follows.
- `tests/`: test vectors, judge cases and expected results.

As of 9 December 2026 I found no Cardano CIP proposing secp256r1 support.

## Measured cost today

Measured with the `uplc-judge` from Ryun1's improve.blue challenges (pinned PV11 mainnet cost model):

| | Execution fee | CPU | Memory |
|---|---|---|---|
| **P-256 ECDSA in a script** (this repo) | **~0.744 ADA** | 3.20B (32% of the transaction limit) | 8.89M (**54%** of the transaction limit) |
| P-256 ECDSA in plain Aiken v1.1.21 (`onchain/aiken`) | ~0.918 ADA | 4.06B (41%) | 10.84M (**66%**) |
| P-256 ECDSA in plain Aiken with inversion hints ([cardano-passkey-wallet](https://github.com/cardanobikes/cardano-passkey-wallet), first version) | ~0.724 ADA | 3.25B (33%) | 8.49M (**51%**) |
| P-256 ECDSA in plain Aiken with half-size scalars and hints ([cardano-passkey-wallet](https://github.com/cardanobikes/cardano-passkey-wallet)) | ~0.353 ADA | 1.57B (16%) | 4.17M (**25%**) |
| `verifyEcdsaSecp256k1Signature` builtin | ~0.0032 ADA | 43.3M | 1,710 |
| `verifyEd25519Signature` builtin | ~0.0040 ADA | 53.7M | 1,710 |

**Correctness:** 48 cases with 0 mismatches. There are 12 valid signatures from 6 keys, accepted in both low-s and high-s form, since WebAuthn authenticators don't normalize s. For each key, the verifier rejects:
- A tampered s.
- A tampered r.
- A tampered hash.
- A wrong public key, which fails the curve check.
- s = 0.
- s = n.

The on-chain program follows EIP-7951's checks:
- r and s are in [1, n − 1].
- The key is on the curve.
- R′ is not at infinity.
- r ≡ x(R′) mod n.

It isn't heavily optimized. A tuned version might halve the cost, which is still about 100 times a builtin.

**Aiken version.** `onchain/aiken/lib/p256.ak` is the same algorithm written the way an Aiken developer would today. It passes the same 48 cases. It costs about 23% more than the hand-written UPLC (0.918 vs 0.744 ADA; 10.8M memory, a 2,906-byte script). The likely causes (not separately measured): Aiken v1.1.21 doesn't expose `expModInteger`, so both inversions are square-and-multiply loops, and the ladder passes 11 arguments on each of its 256 iterations. Either way a single passkey check uses about two-thirds of a transaction's memory.

**Inversion hints, half-size scalars and a complete wallet.** [cardano-passkey-wallet](https://github.com/cardanobikes/cardano-passkey-wallet) passes the inverses in as hints and checks each with one multiplication; that alone brought plain Aiken to 0.724 ADA on the same 48 cases, below the hand-written UPLC. It then halves the work with the accelerated verification of Antipa, Brown, Gallant, Lambert, Struik and Vanstone (SAC 2005). The wallet supplies the signature's point R and a short pair (v1, v2) with v1 ≡ v2·u2 (mod n), both under 2¹²⁸. The script then checks t0·G + t1·G′ + v1·Q − v2·R = O, with t = v2·u1 mod n = t0 + t1·2¹²⁸ and G′ = 2¹²⁸·G: 128 doublings instead of 256. That's 0.353 ADA (1.57B CPU, 4.17M memory). The repository wraps it in a passkey-controlled script wallet: a full WebAuthn check (challenge bound to the transaction, user verification) that runs once per transaction, at 0.365 ADA and 26% of a transaction's memory per spend. It accepts a real Touch ID approval from Chrome on macOS, and on preprod a whole spend costs 0.63 ADA in fees. With the proposed builtin, that spend's execution would be roughly 0.01 ADA.

## Other chains

| Chain | Support |
|---|---|
| Ethereum | EIP-7951 `P256VERIFY` precompile, 6,900 gas (Final); RIP-7212 on rollups |
| Solana | SIMD-0075 secp256r1 precompile, activated (requires low s) |
| Stacks | secp256r1 verification in Clarity 4 (SIP-031) |
| Avalanche | ACP-204 secp256r1 precompile |

## Reproduce

```
pip install pycryptodome
```
```
python3 tests/genvec.py
```
```
python3 tests/mkcases.py
```
```
python3 onchain/gen.py
```

For the Aiken version (Aiken v1.1.21):

```
cd onchain/aiken
```
```
aiken export --module p256 --name verify --trace-level silent > p256.json
```
```
uplc-judge import p256.json --out p256_aiken.flat.hex
```

To measure, build `uplc-judge` from https://github.com/Ryun1/improve.blue (`challenges/plutus-slh-dsa/judge`), then:

```
uplc-judge import onchain/p256_ecdsa_verify.uplc --out p256.flat.hex
```
```
uplc-judge eval --program p256.flat.hex --cases tests/cases.json
```

The verifier's arguments are `pk` (64 bytes, x‖y), `hash` (32 bytes) and `sig` (64 bytes, r‖s), each a bytestring in Data.

## Limits

- **Edge cases:** the in-script baseline uses standard incomplete Jacobian formulas. Edge cases where an intermediate sum hits a doubling or the point at infinity occur with negligible probability for honest inputs, but a production verifier should use complete formulas. The proposed builtin would rely on an audited native library instead.
- **Not audited.**

## Sources and credits

- **EIP-7951** (Carl Beekhuizen, Ulaş Erdoğan, Doğan Alpaslan) and **RIP-7212:** the verification rules and the fixes this proposal adopts: https://eips.ethereum.org/EIPS/eip-7951
- **SIMD-0075** (Orion and Jstnw of Bunkr, Dean of Web3 Builders Alliance): Solana's secp256r1 precompile.
- **SIP-031:** Stacks Clarity 4, which adds secp256r1 verification.
- **ACP-204** (Santiago Cammi, Arran Schlosberg): Avalanche's secp256r1 precompile.
- **CIP-0049:** ECDSA and Schnorr secp256k1 builtins, whose interface this proposal mirrors. **CIP-0109:** `expModInteger`, used for inversion in the UPLC baseline. **Aiken** (aiken-lang), for the Aiken version. **CIP-0122/0123** (Koz Ross): `readBit`, used for the scalar bits.
- **NIST** (FIPS 186-5, SP 800-186), the **W3C WebAuthn** and **FIDO2** specifications, and **Wycheproof** (Google), for the proposed conformance tests.
- **Adrian Antipa, Daniel Brown, Robert Gallant, Rob Lambert, René Struik and Scott Vanstone,** "Accelerated verification of ECDSA signatures", SAC 2005: the half-size verification used by cardano-passkey-wallet.
- **pycryptodome:** key generation and signing for the test vectors.
- **Ryun1:** improve.blue, its `uplc-judge` and the pinned cost model used for every measurement: https://github.com/Ryun1/improve.blue
- **This repository:** cardanobikes (BIKES stake pool), author. Research, code and measurements were done with Claude (Anthropic) as an AI assistant.

## License

Code Apache-2.0 (`LICENSE`), documents CC-BY-4.0 (`LICENSE-docs`).
