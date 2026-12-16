"""Role-isolated authentication, JWT issuance, account registration, and verification documents."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.serializers import serialize_account_summary, serialize_document
from app.core.security import (
    create_access_token,
    enforce_rate_limit,
    get_current_account,
    hash_password,
    record_audit,
    verify_password,
)
from app.db.base import get_db
from app.db.models import (
    Account,
    ClientProfile,
    EmployerProfile,
    Locality,
    ProfessionalProfile,
    Skill,
    User,
    UserDocument,
    WorkerProfile,
    WorkerSkill,
)
from app.schemas.portal import (
    AccountSummaryOut,
    AuthDemoLoginRequest,
    AuthLoginRequest,
    AuthRegisterRequest,
    AuthTokenResponse,
    DocumentCreate,
    DocumentOut,
)


router = APIRouter(prefix="/auth", tags=["auth"])


def _load_account_full(db: Session, account_id: int) -> Account | None:
    stmt = (
        select(Account)
        .where(Account.id == account_id)
        .options(
            selectinload(Account.user).selectinload(User.locality),
            selectinload(Account.worker_profile),
            selectinload(Account.employer_profile),
            selectinload(Account.client_profile),
            selectinload(Account.professional_profile),
        )
    )
    return db.scalar(stmt)


@router.post(
    "/register",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_role_account(
    payload: AuthRegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    """Register a separate role-specific account (worker, employer, client, or professional)."""
    enforce_rate_limit(request, "auth_register")
    identifier = payload.login_identifier.strip().lower()
    if db.scalar(select(Account.id).where(Account.login_identifier == identifier)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Login identifier '{identifier}' is already registered.",
        )

    if db.get(Locality, payload.locality_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Locality {payload.locality_id} not found",
        )

    # Reuse existing User if phone matches, keeping role accounts strictly separate (Slide 05).
    phone_clean = payload.phone.strip()
    user = db.scalar(select(User).where(User.phone == phone_clean))
    if user is None:
        user = User(
            full_name=payload.full_name.strip(),
            phone=phone_clean,
            locality_id=payload.locality_id,
            preferred_language=payload.preferred_language,
        )
        db.add(user)
        db.flush()

    account = Account(
        user_id=user.id,
        role=payload.role,
        login_identifier=identifier,
        password_hash=hash_password(payload.password),
        is_verified=False,
    )
    db.add(account)
    db.flush()

    if payload.role == "worker":
        skill_ids = payload.skill_ids
        if not skill_ids:
            first_skill = db.scalar(select(Skill.id).order_by(Skill.id).limit(1))
            skill_ids = [first_skill] if first_skill else []
        else:
            valid_ids = set(
                db.scalars(select(Skill.id).where(Skill.id.in_(skill_ids))).all()
            )
            if len(valid_ids) != len(set(skill_ids)):
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="One or more supplied skill_ids do not exist",
                )

        profile = WorkerProfile(
            account_id=account.id,
            experience_years=payload.experience_years,
            expected_daily_wage=payload.expected_daily_wage,
            wage_negotiable=payload.wage_negotiable,
            travel_radius_km=payload.travel_radius_km,
            availability_status="available",
            shift_preference=payload.shift_preference,
            available_weekdays=list(payload.available_weekdays),
            bio_note=payload.bio_note,
        )
        db.add(profile)
        db.flush()
        for idx, sid in enumerate(dict.fromkeys(skill_ids)):
            db.add(
                WorkerSkill(
                    worker_id=profile.id,
                    skill_id=sid,
                    is_primary=(idx == 0),
                    years_in_skill=payload.experience_years,
                )
            )

    elif payload.role == "employer":
        db.add(
            EmployerProfile(
                account_id=account.id,
                employer_type=payload.employer_type,
                organization_name=payload.organization_name,
            )
        )
    elif payload.role == "client":
        db.add(
            ClientProfile(
                account_id=account.id,
                client_type=payload.client_type,
                organization_name=payload.organization_name,
            )
        )
    else:
        db.add(
            ProfessionalProfile(
                account_id=account.id,
                specialization=payload.specialization,
                secondary_specializations=list(payload.secondary_specializations),
                qualifications=list(payload.qualifications),
                licenses=list(payload.licenses),
                experience_years=payload.experience_years,
                expected_fee=payload.expected_fee,
                fee_unit=payload.fee_unit,
                travel_radius_km=payload.travel_radius_km,
                availability_status="available",
                bio_note=payload.bio_note,
            )
        )

    record_audit(
        db,
        account_id=account.id,
        action="account_registered",
        resource_type="account",
        resource_id=account.id,
        detail=f"Registered separate {payload.role} account ({identifier})",
    )
    db.commit()

    loaded = _load_account_full(db, account.id)
    assert loaded is not None
    return AuthTokenResponse(
        access_token=create_access_token(loaded),
        account=serialize_account_summary(loaded, include_phone=True),
    )


@router.post("/login", response_model=AuthTokenResponse)
def login_account(
    payload: AuthLoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    """Authenticate a role-specific account with credentials and return a signed JWT."""
    enforce_rate_limit(request, "auth_login")
    identifier = payload.login_identifier.strip().lower()
    account = db.scalar(
        select(Account).where(Account.login_identifier == identifier)
    )
    if account is None or not verify_password(payload.password, account.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid login identifier or password",
        )
    loaded = _load_account_full(db, account.id)
    assert loaded is not None
    record_audit(
        db,
        account_id=loaded.id,
        action="account_login",
        resource_type="account",
        resource_id=loaded.id,
        detail=f"Role '{loaded.role}' signed in",
    )
    db.commit()
    return AuthTokenResponse(
        access_token=create_access_token(loaded),
        account=serialize_account_summary(loaded, include_phone=True),
    )


@router.post("/demo-login", response_model=AuthTokenResponse)
def demo_login(
    payload: AuthDemoLoginRequest,
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    """Issue a signed JWT for a seeded demo account to preserve 1-click college demo flow."""
    loaded = _load_account_full(db, payload.account_id)
    if loaded is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Demo account {payload.account_id} not found",
        )
    return AuthTokenResponse(
        access_token=create_access_token(loaded),
        account=serialize_account_summary(loaded, include_phone=True),
    )


@router.get("/me", response_model=AccountSummaryOut)
def get_me(account: Account = Depends(get_current_account)) -> AccountSummaryOut:
    """Return the currently authenticated role-specific account summary."""
    return serialize_account_summary(account, include_phone=True)


@router.get("/documents", response_model=list[DocumentOut])
def list_my_documents(
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> list[DocumentOut]:
    """List verification documents submitted for the active account."""
    docs = list(
        db.scalars(
            select(UserDocument)
            .where(UserDocument.account_id == account.id)
            .order_by(UserDocument.id.desc())
        ).all()
    )
    return [serialize_document(doc) for doc in docs]


@router.post(
    "/documents",
    response_model=DocumentOut,
    status_code=status.HTTP_201_CREATED,
)
def submit_document(
    payload: DocumentCreate,
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> DocumentOut:
    """Submit an ID, trade certificate, or professional license for verification."""
    doc = UserDocument(
        account_id=account.id,
        doc_type=payload.doc_type.strip(),
        title=payload.title.strip(),
        reference_number=payload.reference_number.strip(),
        verified_status="verified",  # Auto-verified in MVP demo after valid reference submission
    )
    db.add(doc)
    account.is_verified = True
    record_audit(
        db,
        account_id=account.id,
        action="document_submitted",
        resource_type="user_document",
        detail=f"Submitted {doc.doc_type}: {doc.title}",
    )
    db.commit()
    db.refresh(doc)
    return serialize_document(doc)
