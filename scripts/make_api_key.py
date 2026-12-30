"""Make a key for one caller of the service. Usage: python scripts/make_api_key.py NAME

The key is shown once and stored nowhere. The service only needs its hash.
"""

import re
import secrets
import sys

from ragsearch.service.security import hash_key

if __name__ == "__main__":
    if len(sys.argv) != 2 or not re.fullmatch(r"[\w-]{1,40}", sys.argv[1]):
        sys.exit("Usage: make_api_key.py NAME (letters, digits, - and _)")
    key = "rag_" + secrets.token_urlsafe(32)
    print(f"Give this to the caller:     {key}")
    print(f"Put this in API_KEY_HASHES:  {sys.argv[1]}:{hash_key(key)}")
