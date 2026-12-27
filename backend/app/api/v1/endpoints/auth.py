from datetime import UTC, datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies.auth import get_current_user
from app.core.database import get_db
from app.core.errors import ensure_access
from app.core.security import (
    create_access_token,
    hash_password,
    verify_password,
)
from app.core.sign_in_mode import refuse_local_accounts
from app.legal import TERMS_VERSION
from app.models.audit_event import SCOPE_SELF
from app.models.password_reset_token import PasswordResetToken
from app.models.tenant import REGISTRATION_OPEN, Tenant
from app.models.user import ROLES, SELF_REGISTRATION_ROLES, SKILL_TIERS, User
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserRead,
)
from app.services.audit_service import record_audit
from app.services.email_change import confirm_email_change
from app.services.email_service import send_email_changed_notice, send_password_reset_email
from app.services.password_reset import hash_token, issue_reset_link
from app.services.rate_limiter import (
    client_ip,
    throttle_action,
    throttle_login,
    throttle_reset_request,
)

router = APIRouter()

# Always the same response, whether or not the account exists — the
# whole point is that a caller can't use this endpoint to discover
# which emails have accounts.
_GENERIC_FORGOT_PASSWORD_RESPONSE = MessageResponse(
    message="If an account exists for that email, a password reset link has been sent."
)




@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(refuse_local_accounts)],
)
async def register(
    payload: RegisterRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Self-register under an existing tenant.

    The caller must supply the tenant_slug. Tenants are created by the
    platform admin (see /platform/tenants), never here.

    Two rules keep this public endpoint from being a way in:
      * Only non-staff roles (student, innovator) can be self-selected.
        teacher and admin see every student and project in the tenant, so
        they are granted only by an institution admin (/admin/users).
      * A tenant set to invite-only accepts no self-registration at all.
    """
    if payload.role not in ROLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid role. Must be one of: {', '.join(ROLES)}",
        )
    if payload.role not in SELF_REGISTRATION_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Teacher and admin accounts are created by your institution's "
                "administrator, not through self-registration."
            ),
        )
    if not payload.accept_terms:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "You need to accept the Terms of Service and Privacy Policy "
                "to create an account."
            ),
        )
    if payload.skill_tier not in SKILL_TIERS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid skill_tier. Must be one of: {', '.join(SKILL_TIERS)}",
        )

    # Find the tenant
    tenant = (await db.execute(
        select(Tenant).where(Tenant.slug == payload.tenant_slug)
    )).scalar_one_or_none()
    if tenant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tenant '{payload.tenant_slug}' not found",
        )
    if not tenant.is_active:
        # Deliberately doesn't say "suspended": a stranger has proved nothing.
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This institution isn't accepting new accounts right now.",
        )

    if tenant.registration_mode != REGISTRATION_OPEN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "This institution doesn't accept self-registration. Ask your "
                "administrator to create your account."
            ),
        )

    # Check email uniqueness within the tenant
    existing_stmt = select(User).where(
        User.tenant_id == tenant.id,
        User.email == payload.email,
    )
    existing = (await db.execute(existing_stmt)).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered in this tenant",
        )

    user = User(
        tenant_id=tenant.id,
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role=payload.role,
        skill_tier=payload.skill_tier,
        terms_accepted_at=datetime.now(UTC),
        terms_version=TERMS_VERSION,
    )
    db.add(user)
    await db.flush()
    return user


@router.post("/login", response_model=TokenResponse, dependencies=[Depends(refuse_local_accounts)])
async def login(
    payload: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    Login and receive a JWT.

    The token carries `sub` (user_id) and `tid` (tenant_id). Every
    authenticated request uses these claims — never the request body —
    to establish tenant context.

    Attempts are throttled (HTTP 429 + Retry-After) BEFORE the password is
    checked, and accounts that don't exist are throttled identically — see
    app.services.rate_limiter.
    """
    throttle = await throttle_login(request, payload.tenant_slug, payload.email)

    # Suspended institutions and deactivated accounts are found like any other:
    # we must verify the password BEFORE saying anything about their status, or
    # this form would tell strangers which institutions are suspended. A wrong
    # password gets the same plain 401 whatever the status.
    tenant = (await db.execute(
        select(Tenant).where(Tenant.slug == payload.tenant_slug)
    )).scalar_one_or_none()
    if tenant is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    user = (await db.execute(
        select(User).where(User.tenant_id == tenant.id, User.email == payload.email)
    )).scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    await throttle.succeeded()  # a correct password doesn't count against the budget
    # They've proved who they are, so it's safe — and kind — to say why they can't come in.
    # (Refunded above on purpose: someone confused by this shouldn't get rate-limited for retrying.)
    ensure_access(role=user.role, user_active=user.is_active, tenant_active=tenant.is_active)
    token, expires_in = create_access_token(
        user_id=user.id,
        tenant_id=user.tenant_id,
        role=user.role,
        skill_tier=user.skill_tier,
    )
    return TokenResponse(access_token=token, expires_in=expires_in)


@router.post(
    "/forgot-password", response_model=MessageResponse,
    dependencies=[Depends(refuse_local_accounts)],
)
async def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    Request a password reset link. Always returns the same generic
    message — whether the tenant or email actually match anything is
    never revealed, so this endpoint can't be used to enumerate real
    accounts. Delivery failures are swallowed for the same reason (see
    app.services.email_service), and the email is sent AFTER the response so
    an existing account doesn't answer measurably slower than a missing one.
    """
    # Counted whether or not the account exists, so the limit itself can't be
    # used to find out; also stops this being a way to flood someone's inbox
    # once email is wired in.
    await throttle_reset_request(request, payload.tenant_slug, payload.email)

    tenant = (await db.execute(
        select(Tenant).where(Tenant.slug == payload.tenant_slug, Tenant.is_active.is_(True))
    )).scalar_one_or_none()

    if tenant is not None:
        user = (await db.execute(
            select(User).where(
                User.tenant_id == tenant.id,
                User.email == payload.email,
                User.is_active.is_(True),
            )
        )).scalar_one_or_none()

        if user is not None:
            reset_link = await issue_reset_link(db, user)
            # Commit BEFORE the email can go out: the token must exist by the
            # time someone can click the link in their inbox.
            await db.commit()
            background_tasks.add_task(send_password_reset_email, user.email, reset_link)

    return _GENERIC_FORGOT_PASSWORD_RESPONSE


@router.post(
    "/reset-password", response_model=MessageResponse,
    dependencies=[Depends(refuse_local_accounts)],
)
async def reset_password(
    payload: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db),
):
    """Complete a password reset using the token from the emailed link."""
    token_hash = hash_token(payload.token)
    now = datetime.now(UTC)

    reset_token = (await db.execute(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
    )).scalar_one_or_none()

    if (
        reset_token is None
        or reset_token.used_at is not None
        or reset_token.expires_at < now
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This reset link is invalid or has expired. Request a new one.",
        )

    user = (await db.execute(
        select(User).where(User.id == reset_token.user_id)
    )).scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This reset link is invalid or has expired. Request a new one.",
        )

    user.hashed_password = hash_password(payload.new_password)
    reset_token.used_at = now

    # Invalidate any other outstanding tokens for this user too — a
    # successful reset should retire every link that was ever sent,
    # not just the one that got clicked.
    other_tokens = (await db.execute(
        select(PasswordResetToken).where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.id != reset_token.id,
        )
    )).scalars().all()
    for t in other_tokens:
        t.used_at = now

    await db.flush()
    # So an admin who relayed a link can later see that it was used, and
    # anyone investigating an account can see when its password changed.
    await record_audit(
        db, actor=user, scope=SCOPE_SELF, action="user.password_reset_completed",
        tenant_id=user.tenant_id, target_type="user", target_id=user.id,
        target_label=user.email,
    )
    return MessageResponse(message="Password updated. You can now log in.")


@router.get("/me", response_model=UserRead)
async def me(user: User = Depends(get_current_user)):
    """Return the currently authenticated user. Requires Bearer token."""
    return UserRead.from_user(user)


class ConfirmEmailChangeRequest(BaseModel):
    token: str = Field(..., min_length=10, max_length=200)


@router.post(
    "/confirm-email-change", response_model=MessageResponse,
    dependencies=[Depends(refuse_local_accounts)],
)
async def confirm_email_change_endpoint(
    payload: ConfirmEmailChangeRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Finish an email change by following the link sent to the new address.
    The token is the proof, so no sign-in is needed (the link may be opened on
    another device). Single-use; expires in an hour."""
    await throttle_action("confirm-email", client_ip(request), 20, 3600, "confirmation attempts")
    user, old_email = await confirm_email_change(db, payload.token)
    await record_audit(
        db, actor=user, scope=SCOPE_SELF, action="user.email_changed",
        tenant_id=user.tenant_id, target_type="user", target_id=user.id,
        target_label=user.email, detail={"changed": ["email"]},
    )
    background_tasks.add_task(send_email_changed_notice, old_email, user.email)
    return MessageResponse(
        message="Your email address has been updated. Use it to sign in from now on."
    )
