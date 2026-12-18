"""Seal a transcript bundle with a per-request RSA public key and AES-256-GCM.
Private keys never enter GitHub. Only the sealed envelope may be uploaded.
"""
from pathlib import Path
import argparse
import base64
import hashlib
import json
import os
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

def b64(data):
    return base64.b64encode(data).decode("ascii")

def seal(source, transcript, pubkey, run_id, commit):
    key = serialization.load_pem_public_key(pubkey)
    if not isinstance(key, rsa.RSAPublicKey) or key.key_size < 3072:
        raise ValueError("Expected RSA public key of at least 3072 bits")
    public_der = key.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    meta = {"version":1,"algorithm":"RSA-OAEP-SHA256+A256GCM",
            "key_sha256":hashlib.sha256(public_der).hexdigest(),"run_id":run_id,
            "commit":commit,"episode_id":source["episode_id"]}
    aad = json.dumps(meta, sort_keys=True, separators=(",",":")).encode()
    payload = json.dumps({"source":source,"transcript":transcript}, ensure_ascii=False, separators=(",",":")).encode()
    aes_key = AESGCM.generate_key(bit_length=256)
    nonce = os.urandom(12)
    ciphertext = AESGCM(aes_key).encrypt(nonce, payload, aad)
    wrapped = key.encrypt(aes_key, padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
    return {"meta":meta,"wrapped_key":b64(wrapped),"nonce":b64(nonce),"ciphertext":b64(ciphertext)}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--transcript", type=Path, required=True)
    p.add_argument("--public-key",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    source=json.loads(args.source.read_text())
    transcript=json.loads(args.transcript.read_text())
    if not transcript.get("segments"):
        raise ValueError("Empty transcript")
    envelope=seal(source,transcript,args.public_key.read_bytes(),os.environ["GITHUB_RUN_ID"],os.environ["GITHUB_SHA"])
    args.output.write_text(json.dumps(envelope,separators=(",",":")))
    print("Encrypted envelope generated; plaintext not published.")

if __name__=="__main__":
    main()
