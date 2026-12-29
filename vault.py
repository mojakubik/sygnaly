"""Szyfrowanie pliku z sygnalami: PBKDF2-SHA256 + AES-256-GCM. Ten sam format odczytuje docs/index.html."""
import base64, hashlib, json, os
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ITER = 600000
MIN_LEN = 16
b64, unb64 = lambda b: base64.b64encode(b).decode(), base64.b64decode


def key(password, salt, n):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, n)


def read(path, password):
    box = json.load(open(path))
    try:
        raw = AESGCM(key(password, unb64(box["salt"]), box["iter"])).decrypt(unb64(box["iv"]), unb64(box["ct"]), None)
    except InvalidTag:
        raise SystemExit("Haslo nie pasuje do zapisanego pliku. Po zmianie hasla usun docs/data/signals.enc (historia zacznie sie od nowa).")
    return json.loads(raw), unb64(box["salt"])


def write(path, password, data, salt=None):
    salt, iv = salt or os.urandom(16), os.urandom(12)
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
    ct = AESGCM(key(password, salt, ITER)).encrypt(iv, raw, None)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump({"salt": b64(salt), "iter": ITER, "iv": b64(iv), "ct": b64(ct)}, open(path, "w"))
