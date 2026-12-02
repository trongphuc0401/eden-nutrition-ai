from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
from typing import Any
from uuid import UUID

from sqlalchemy import func, or_, select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

import logging

from app.database import SessionLocal
from app.models.profile import UserProfile
from app.models.user import User

SCRYPT_N = 16384
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_DKLEN = 32
SCRYPT_MAXMEM = 32 * 1024 * 1024

logger = logging.getLogger(__name__)

USERNAME_RE = re.compile(r"^[a-z0-9._-]{3,64}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class AuthError(Exception):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=SCRYPT_DKLEN,
        maxmem=SCRYPT_MAXMEM,
    )
    salt_b64 = base64.urlsafe_b64encode(salt).decode("ascii")
    digest_b64 = base64.urlsafe_b64encode(digest).decode("ascii")
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${salt_b64}${digest_b64}"


def verify_password(password: str, stored_hash: str | None) -> bool:
    if not stored_hash or not password:
        return False
    parts = stored_hash.split("$")
    if len(parts) != 6 or parts[0] != "scrypt":
        return False
    try:
        n = int(parts[1])
        r = int(parts[2])
        p = int(parts[3])
        salt = base64.urlsafe_b64decode(parts[4].encode("ascii"))
        expected = base64.urlsafe_b64decode(parts[5].encode("ascii"))
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=n,
            r=r,
            p=p,
            dklen=len(expected),
            maxmem=SCRYPT_MAXMEM,
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


def user_payload(user: User) -> dict[str, Any]:
    return {
        "id": str(user.id),
        "username": user.username,
        "email": user.email,
        "name": user.display_name or user.username,
        "avatar_url": user.avatar_url,
        "has_password": bool(user.password_hash),
    }


def _clean_optional(raw: str | None) -> str | None:
    if raw is None:
        return None
    trimmed = raw.strip()
    return trimmed or None


def normalize_username(raw: str | None) -> str | None:
    cleaned = _clean_optional(raw)
    if cleaned is None:
        return None
    normalized = cleaned.lower()
    if not USERNAME_RE.fullmatch(normalized):
        raise AuthError(
            422,
            "invalid_username",
            "Tên tài khoản phải dài 3–64 ký tự và chỉ gồm chữ cái, số, dấu chấm (.), gạch dưới (_) hoặc gạch ngang (-).",
        )
    return normalized


def normalize_email(raw: str | None) -> str | None:
    cleaned = _clean_optional(raw)
    if cleaned is None:
        return None
    normalized = cleaned.lower()
    if len(normalized) > 255 or not EMAIL_RE.fullmatch(normalized):
        raise AuthError(422, "invalid_email", "Email chưa đúng định dạng.")
    return normalized


def validate_password(password: str) -> str:
    if len(password) < 6:
        raise AuthError(422, "weak_password", "Mật khẩu cần có ít nhất 6 ký tự.")
    if len(password) > 128:
        raise AuthError(422, "password_too_long", "Mật khẩu tối đa 128 ký tự.")
    if not password.strip():
        raise AuthError(422, "weak_password", "Mật khẩu không được chỉ chứa khoảng trắng.")
    return password


def _parse_user_uuid(user_id: str) -> UUID:
    try:
        return UUID(user_id)
    except ValueError as error:
        raise AuthError(
            400,
            "local_dev_readonly",
            "Tài khoản phát triển cục bộ không hỗ trợ thao tác này.",
        ) from error


def register_user(
    *,
    username: str | None = None,
    email: str | None = None,
    password: str,
    name: str | None = None,
) -> dict[str, Any]:
    clean_username = normalize_username(username)
    clean_email = normalize_email(email)
    if clean_username is None and clean_email is None:
        raise AuthError(422, "missing_identifier", "Vui lòng nhập tên tài khoản hoặc email.")
    valid_password = validate_password(password)
    clean_name = _clean_optional(name)
    display_name = clean_name or clean_username or (clean_email.split("@")[0] if clean_email else None)

    try:
        with SessionLocal.begin() as db:
            if clean_username:
                existing_username = db.scalar(
                    select(User).where(func.lower(User.username) == clean_username)
                )
                if existing_username is not None:
                    raise AuthError(409, "username_taken", "Tên tài khoản này đã được sử dụng.")
            if clean_email:
                existing_email = db.scalar(
                    select(User).where(func.lower(User.email) == clean_email)
                )
                if existing_email is not None:
                    raise AuthError(409, "email_taken", "Email này đã được đăng ký.")

            user = User(
                username=clean_username,
                email=clean_email,
                display_name=display_name,
                password_hash=hash_password(valid_password),
            )
            db.add(user)
            db.flush()
            return user_payload(user)
    except IntegrityError as error:
        raise AuthError(409, "account_exists", "Tài khoản hoặc email này đã tồn tại.") from error
    except SQLAlchemyError as error:
        raise AuthError(
            503,
            "database_unavailable",
            "Hệ thống cơ sở dữ liệu tạm thời không khả dụng. Vui lòng thử lại sau.",
        ) from error


def authenticate_user(*, account: str, password: str) -> dict[str, Any]:
    ident = _clean_optional(account)
    if not ident or not password:
        raise AuthError(422, "missing_credentials", "Vui lòng nhập tài khoản và mật khẩu.")
    normalized = ident.lower()

    try:
        with SessionLocal.begin() as db:
            user = db.scalar(
                select(User).where(
                    or_(
                        func.lower(User.username) == normalized,
                        func.lower(User.email) == normalized,
                    )
                )
            )
            if user is None or not verify_password(password, user.password_hash):
                raise AuthError(401, "invalid_credentials", "Tài khoản hoặc mật khẩu không đúng.")
            return user_payload(user)
    except AuthError:
        raise
    except SQLAlchemyError as error:
        raise AuthError(
            503,
            "database_unavailable",
            "Hệ thống cơ sở dữ liệu tạm thời không khả dụng. Vui lòng thử lại sau.",
        ) from error


def change_user_password(
    *,
    user_id: str,
    current_password: str | None,
    new_password: str,
) -> dict[str, Any]:
    uid = _parse_user_uuid(user_id)
    valid_new_password = validate_password(new_password)

    try:
        with SessionLocal.begin() as db:
            user = db.scalar(select(User).where(User.id == uid))
            if user is None:
                raise AuthError(404, "user_not_found", "Không tìm thấy tài khoản người dùng.")
            if user.password_hash:
                if not current_password or not verify_password(current_password, user.password_hash):
                    raise AuthError(401, "invalid_password", "Mật khẩu hiện tại không đúng.")
            user.password_hash = hash_password(valid_new_password)
            db.flush()
            return user_payload(user)
    except AuthError:
        raise
    except SQLAlchemyError as error:
        raise AuthError(
            503,
            "database_unavailable",
            "Hệ thống cơ sở dữ liệu tạm thời không khả dụng. Vui lòng thử lại sau.",
        ) from error


def update_user_account(
    *,
    user_id: str,
    name: str | None = None,
    email: str | None = None,
) -> dict[str, Any]:
    uid = _parse_user_uuid(user_id)
    clean_name = _clean_optional(name)
    clean_email = normalize_email(email) if email is not None else None

    try:
        with SessionLocal.begin() as db:
            user = db.scalar(select(User).where(User.id == uid))
            if user is None:
                raise AuthError(404, "user_not_found", "Không tìm thấy tài khoản người dùng.")
            if clean_email is not None and clean_email != (user.email or "").lower():
                existing = db.scalar(
                    select(User).where(func.lower(User.email) == clean_email, User.id != uid)
                )
                if existing is not None:
                    raise AuthError(409, "email_taken", "Email này đã được sử dụng bởi tài khoản khác.")
                user.email = clean_email
            if name is not None:
                user.display_name = clean_name or user.username or user.email
            db.flush()
            return user_payload(user)
    except AuthError:
        raise
    except IntegrityError as error:
        raise AuthError(409, "email_taken", "Email này đã được sử dụng bởi tài khoản khác.") from error
    except SQLAlchemyError as error:
        raise AuthError(
            503,
            "database_unavailable",
            "Hệ thống cơ sở dữ liệu tạm thời không khả dụng. Vui lòng thử lại sau.",
        ) from error


def upsert_google_user(userinfo: dict[str, Any]) -> dict[str, Any]:
    sub = userinfo["sub"]
    email = normalize_email(userinfo.get("email")) if userinfo.get("email_verified") else None
    with SessionLocal.begin() as db:
        user = db.scalar(select(User).where(User.google_sub == sub))
        if user is None and email:
            user = db.scalar(select(User).where(func.lower(User.email) == email))
        if user is None:
            user = User(email=email)
            db.add(user)
        user.google_sub = sub
        user.display_name = userinfo.get("name")
        user.avatar_url = userinfo.get("picture")
        if email:
            user.email = email
        db.flush()
        return user_payload(user)


def _profile_payload(row: UserProfile) -> dict[str, Any]:
    return {
        "completed": row.completion_status == "completed",
        "profile": {
            "age": row.age,
            "gender": row.gender,
            "heightCm": row.height_cm,
            "weightKg": float(row.weight_kg),
            "hometown": row.hometown_name or "",
            "allergies": list(row.allergies or []),
            "dislikes": list(row.disliked_ingredients or []),
            "preferences": list(row.preferences or []),
            "notes": row.medical_notes or "",
            "activityLevel": row.activity_level or "light",
            "healthRestrictionStatus": "unknown",
        },
    }


def get_user_profile(user_id: str) -> dict[str, Any] | None:
    try:
        uid = UUID(user_id)
    except ValueError:
        return None

    try:
        with SessionLocal() as db:
            row = db.scalar(
                select(UserProfile)
                .where(UserProfile.user_id == uid)
                .order_by(UserProfile.updated_at.desc())
                .limit(1)
            )
            if row is None:
                return None
            return _profile_payload(row)
    except SQLAlchemyError as error:
        raise AuthError(
            503,
            "database_unavailable",
            "Hệ thống cơ sở dữ liệu tạm thời không khả dụng. Vui lòng thử lại sau.",
        ) from error


def upsert_user_profile(*, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
    uid = _parse_user_uuid(user_id)

    try:
        with SessionLocal.begin() as db:
            row = db.scalar(
                select(UserProfile)
                .where(UserProfile.user_id == uid)
                .order_by(UserProfile.updated_at.desc())
                .limit(1)
            )
            if row is None:
                row = UserProfile(
                    user_id=uid,
                    age=data["age"],
                    gender=data["gender"],
                    height_cm=data["heightCm"],
                    weight_kg=data["weightKg"],
                    goal="overweight_obesity_weight_management",
                )
                db.add(row)
            else:
                row.age = data["age"]
                row.gender = data["gender"]
                row.height_cm = data["heightCm"]
                row.weight_kg = data["weightKg"]
                row.version = (row.version or 1) + 1

            row.hometown_name = data.get("hometown") or None
            row.allergies = list(data.get("allergies") or [])
            row.disliked_ingredients = list(data.get("dislikes") or [])
            row.preferences = list(data.get("preferences") or [])
            row.medical_notes = (data.get("notes") or "").strip() or None
            row.activity_level = data.get("activityLevel") or "light"
            row.completion_status = "completed"
            db.flush()
            return _profile_payload(row)
    except AuthError:
        raise
    except SQLAlchemyError as error:
        raise AuthError(
            503,
            "database_unavailable",
            "Hệ thống cơ sở dữ liệu tạm thời không khả dụng. Vui lòng thử lại sau.",
        ) from error


def record_privacy_consent(*, user_id: str, version: str) -> dict[str, Any]:
    """Store the explicit consent to process health data (Nghị định 13/2023/NĐ-CP, điều 11)."""
    uid = _parse_user_uuid(user_id)
    try:
        with SessionLocal.begin() as db:
            db.execute(
                text("UPDATE users SET privacy_consent_at = NOW(), privacy_consent_version = :version WHERE id = :id"),
                {"version": version, "id": uid},
            )
            consented_at = db.execute(text("SELECT privacy_consent_at FROM users WHERE id = :id"), {"id": uid}).scalar_one_or_none()
    except SQLAlchemyError as error:
        # usually migration 0013 has not run (users.privacy_consent_* missing): make that visible in the logs
        logger.exception("saving privacy consent failed")
        raise AuthError(503, "database_unavailable", "Hệ thống cơ sở dữ liệu tạm thời không khả dụng. Vui lòng thử lại sau.") from error
    return {"version": version, "consented_at": consented_at.isoformat() if consented_at else None}


def get_privacy_consent(user_id: str) -> dict[str, Any] | None:
    try:
        uid = UUID(user_id)
    except ValueError:
        return None
    try:
        with SessionLocal() as db:
            row = db.execute(
                text("SELECT privacy_consent_at, privacy_consent_version FROM users WHERE id = :id"), {"id": uid}
            ).mappings().one_or_none()
    except SQLAlchemyError:
        return None
    if not row or not row["privacy_consent_at"]:
        return None
    return {"version": row["privacy_consent_version"], "consented_at": row["privacy_consent_at"].isoformat()}


def delete_user_account(user_id: str) -> dict[str, int]:
    """Delete the account and every row that belongs to it, in one transaction.

    Returns the PDF storage keys of the deleted reports so the caller can remove the files too.
    """
    uid = _parse_user_uuid(user_id)
    owner = str(uid)
    counts: dict[str, Any] = {}
    try:
        with SessionLocal.begin() as db:
            pdf_rows = db.execute(
                text(
                    "SELECT COALESCE(pdf_key, payload->'state'->'pdf_metadata'->>'path') FROM report_jobs "
                    "WHERE owner_id = :owner OR payload->>'owner_id' = :owner"
                ),
                {"owner": owner},
            ).scalars().all()
            counts["pdf_keys"] = [key for key in pdf_rows if key]
            for name, statement in (
                ("chat_threads", "DELETE FROM chat_threads WHERE owner_id = :owner"),  # messages cascade
                ("report_jobs", "DELETE FROM report_jobs WHERE owner_id = :owner OR payload->>'owner_id' = :owner"),
                ("rate_limit_hits", "DELETE FROM rate_limit_hits WHERE subject = :owner"),
                ("smoothie_plans", "DELETE FROM smoothie_plans WHERE user_id = CAST(:owner AS UUID)"),
                ("user_profiles", "DELETE FROM user_profiles WHERE user_id = CAST(:owner AS UUID)"),
                ("users", "DELETE FROM users WHERE id = CAST(:owner AS UUID)"),
            ):
                counts[name] = db.execute(text(statement), {"owner": owner}).rowcount or 0
    except SQLAlchemyError as error:
        raise AuthError(503, "database_unavailable", "Không thể xóa tài khoản lúc này. Vui lòng thử lại sau.") from error
    if not counts.get("users"):
        raise AuthError(404, "user_not_found", "Không tìm thấy tài khoản.")
    return counts
