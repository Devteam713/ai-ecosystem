# Examples

`synthetic_signature.json` is a **synthetic textbook test vector** —
a signature over `sha256("hello")` that verifies against the
secp256k1 generator point used as the public key. Not a real wallet,
not an identity, and its `s` is deliberately high so the
malleability flag fires. Try:

```bash
python3 -m sigkeys verify --file examples/synthetic_signature.json
python3 -m sigkeys demo
```
