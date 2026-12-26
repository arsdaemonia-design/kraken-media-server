"""
Kraken Auth - Sistema de autenticación local con tokens JWT-like
Zero dependencias externas. Usa hmac + hashlib de la stdlib.
"""
import hashlib
import hmac
import json
import time
import os
import base64
import secrets
import uuid
import re

# Generar o cargar secreto persistente
def _get_or_create_secret():
    import sys
    import config
    local_secret = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '.kraken_secret'))
    appdata_secret = os.path.join(config.app_data_dir, '.kraken_secret')

    # 1. Preferir app_data_dir en todas las plataformas (evita secretos compartidos en repo)
    if os.path.exists(appdata_secret):
        try:
            with open(appdata_secret, 'r', encoding='utf-8') as f:
                val = f.read().strip()
                if val:
                    return val
        except OSError:
            pass

    # 2. En Windows, migrar secreto local previo hacia app_data_dir si existía para no invalidar sesiones
    if sys.platform == 'win32' and os.path.exists(local_secret):
        try:
            with open(local_secret, 'r', encoding='utf-8') as f:
                val = f.read().strip()
            if val:
                try:
                    os.makedirs(config.app_data_dir, exist_ok=True)
                    with open(appdata_secret, 'w', encoding='utf-8') as wf:
                        wf.write(val)
                except OSError:
                    pass
                return val
        except OSError:
            pass

    secret = secrets.token_hex(32)
    try:
        os.makedirs(config.app_data_dir, exist_ok=True)
        with open(appdata_secret, 'w', encoding='utf-8') as f:
            f.write(secret)
    except OSError:
        pass
    return secret

JWT_SECRET = _get_or_create_secret()
TOKEN_EXPIRY = 30 * 24 * 3600  # 30 días

# ═══ Validación de Password ═══

MIN_PASSWORD_LENGTH = 8

def validate_password_strength(password):
    """
    Valida que la contraseña cumpla requisitos mínimos:
    - Mínimo 8 caracteres
    - No permitir contraseñas comunes (lista básica)
    Retorna (valid: bool, error_msg: str)
    """
    if not password or len(password) < MIN_PASSWORD_LENGTH:
        return False, f"La contraseña debe tener al menos {MIN_PASSWORD_LENGTH} caracteres"

    # Lista básica de contraseñas comunes a rechazar
    COMMON_PASSWORDS = {
        'password', '12345678', '123456789', 'qwerty12', 'abc12345',
        'letmein1', 'welcome1', 'monkey12', 'master12', 'dragon12',
        'password1', 'iloveyou', 'trustno1', 'sunshine1', 'princess',
        'football', 'shadow12', 'superman', 'michael1', 'password123',
        'kraken1234', 'krakenadmin', 'admin1234', '12341234',
    }
    if password.lower() in COMMON_PASSWORDS:
        return False, "Esta contraseña es demasiado común, elige una más segura"

    # Verificar que no sea una secuencia simple
    if re.match(r'^(0123456789|abcdefghijklmnopqrstuvwxyz|qwertyuiop|asdfghjkl|zxcvbnm)\d*$', password.lower()):
        return False, "No se permiten secuencias simples como contraseña"

    return True, ""

# ═══ Hash & Verificación ═══

def hash_password(password):
    """Hash a password with salt for storage."""
    salt = secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 100000)
    return salt + ':' + h.hex()

def verify_password(password, stored_hash):
    """Verify a password against its stored hash."""
    if not stored_hash or ':' not in stored_hash:
        return False
    salt, expected = stored_hash.split(':', 1)
    h = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 100000)
    return hmac.compare_digest(h.hex(), expected)

# Alias for backwards compatibility
hash_pin = hash_password
verify_pin = verify_password

# ═══ Token Creation & Verification ═══

def create_token(user_email, username='', is_superadmin=False, expires_at=None, role='user'):
    """Create a signed token (JWT-like) for a user con JTI único."""
    jti = str(uuid.uuid4())  # Unique token ID para blacklist
    exp_time = int(expires_at) if expires_at else (int(time.time()) + TOKEN_EXPIRY)
    payload = {
        'jti': jti,
        'email': user_email,
        'username': username,
        'is_superadmin': is_superadmin,
        'role': role,
        'iat': int(time.time()),
        'exp': exp_time
    }
    payload_b64 = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode()
    signature = hmac.new(JWT_SECRET.encode(), payload_b64.encode(), hashlib.sha256).hexdigest()
    return f"{payload_b64}.{signature}"

def inspect_token_status(token):
    """Inspecciona firma, expiración y blacklist del token.

    Retorna `(is_valid: bool, payload: dict | None, expired_or_revoked: bool)`.
    """
    if not token or '.' not in token:
        return (False, None, False)
    try:
        payload_b64, signature = token.rsplit('.', 1)
        expected_sig = hmac.new(JWT_SECRET.encode(), payload_b64.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected_sig):
            return (False, None, False)
        payload = json.loads(base64.urlsafe_b64decode(payload_b64))
        import state
        jti = payload.get('jti')
        if jti and state.is_token_blacklisted(jti):
            return (False, payload, True)
        if state.is_user_email_revoked(payload.get('email'), payload.get('iat')):
            return (False, payload, True)
        if payload.get('exp', 0) < time.time():
            return (False, payload, True)
        return (True, payload, False)
    except Exception:
        return (False, None, False)


def verify_token(token):
    """Verify and decode a token. Returns payload dict or None. Checkea blacklist."""
    valid, payload, _ = inspect_token_status(token)
    return payload if valid else None

# ═══ Invite Codes ═══

def generate_invite_code():
    """Generate a 6-char invite code like KRK-A7X9."""
    chars = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'  # Sin I/O/0/1 para evitar confusión
    code = ''.join(secrets.choice(chars) for _ in range(4))
    return f"KRK-{code}"

MEDIA_QUERY_AUTH_PREFIXES = (
    '/api/tv/music/stream',
    '/api/tv/music/lyrics',
    '/api/tv/poster',
    '/api/tv/thumbnail',
    '/api/tv/backdrop',
    '/api/tv/music/cover',
    '/stream',
    '/descargas',
    '/caratula',
    '/api/hls',
    '/api/stream',
    '/api/events',
    '/hls'
)

def get_user_from_request(request):
    """Extract user email from request. Checks JWT in Authorization header, or query param for media endpoints only."""
    auth = request.headers.get('Authorization', '')
    if auth.startswith('Bearer '):
        token = auth[7:]
        payload = verify_token(token)
        if payload:
            return payload.get('email', '')

    # Permitir token en query parameter únicamente en endpoints multimedia/streaming
    # donde reproductores nativos (Media3/ExoPlayer/etiquetas <audio>/<img>) no inyectan cabeceras Bearer.
    if request.path.startswith(MEDIA_QUERY_AUTH_PREFIXES):
        query_token = request.args.get('token')
        if query_token:
            payload = verify_token(query_token)
            if payload:
                return payload.get('email', '')

    return ''
