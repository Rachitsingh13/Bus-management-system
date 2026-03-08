# file: utils.py

import hashlib
import random
import string

class AuthManager:
    def hash_password(self, password):
        """Hash password using SHA-256"""
        return hashlib.sha256(password.encode()).hexdigest()

    def verify_password(self, password, hashed):
        """Verify password against hash"""
        return self.hash_password(password) == hashed

    def generate_id(self, prefix):
        """Generate unique ID with prefix"""
        return f"{prefix}_{''.join(random.choices(string.ascii_uppercase + string.digits, k=8))}"