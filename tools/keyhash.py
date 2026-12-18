"""Print the SHA-256 of a file (the commitment to a secret key).

python tools/keyhash.py agent-a/keys/r1.json
python tools/keyhash.py agent-a/keys/r1.json --check HASH   -> OK / MISMATCH

The hash is taken over the raw bytes, so the key file must be sent
exactly as it was hashed: no re-saving, no reformatting.
"""
import argparse
import hashlib
import sys
from pathlib import Path


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser(description="SHA-256 of a file")
    ap.add_argument("file", type=Path)
    ap.add_argument("--check", metavar="HASH",
                    help="compare with the hash the faker sent first")
    args = ap.parse_args()
    digest = sha256_file(args.file)
    print(digest)
    if args.check:
        ok = digest == args.check.strip().lower()
        print("OK" if ok else "MISMATCH: the turn is void")
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
