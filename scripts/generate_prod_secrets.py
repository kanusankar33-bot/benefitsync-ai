#!/usr/bin/env python3
"""Generate cryptographically strong JWT and Fernet encryption keys for production .env."""
import secrets
from cryptography.fernet import Fernet


def main():
    print("# Copy these securely into your production secrets manager (Render / Railway / Cloudflare)")
    print(f"JWT_SECRET_KEY={secrets.token_urlsafe(48)}")
    print(f"FIELD_ENCRYPTION_KEY={Fernet.generate_key().decode('utf-8')}")


if __name__ == "__main__":
    main()
