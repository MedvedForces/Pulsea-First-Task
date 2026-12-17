from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.database import Base, create_database, get_session
from app.models import Client, Membership, Plan, Visit
from app.schemas import (
    ActiveMembershipDetails,
    ClientCreate,
    ClientRead,
    MembershipCreate,
    MembershipRead,
    PlanRead,
    VisitHistoryRead,
    VisitRead,
    is_valid_phone,
)


DEFAULT_PLANS = (
    {"id": 1, "name": "Разовое", "visits_limit": 1, "duration_days": 7, "price": 1000},
    {"id": 2, "name": "8 занятий", "visits_limit": 8, "duration_days": 30, "price": 6000},
    {"id": 3, "name": "Безлимит", "visits_limit": None, "duration_days": 30, "price": 9000},
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def membership_expiration(membership: Membership) -> date:
    return membership.purchased_at.date() + timedelta(days=membership.plan.duration_days)


def membership_is_active(membership: Membership, today: date) -> bool:
    within_term = today <= membership_expiration(membership)
    has_visits = membership.remaining_visits is None or membership.remaining_visits > 0
    return within_term and has_visits


def active_membership_for(client: Client, today: date) -> Membership | None:
    memberships = sorted(client.memberships, key=lambda item: (item.purchased_at, item.id), reverse=True)
    return next((item for item in memberships if membership_is_active(item, today)), None)


def membership_response(membership: Membership) -> MembershipRead:
    return MembershipRead(
        id=membership.id,
        plan=membership.plan,
        purchased_at=membership.purchased_at,
        expires_at=membership_expiration(membership),
        remaining_visits=membership.remaining_visits,
    )


def active_membership_response(membership: Membership) -> ActiveMembershipDetails:
    return ActiveMembershipDetails(
        plan_id=membership.plan.id,
        plan_name=membership.plan.name,
        visits_limit=membership.plan.visits_limit,
        duration_days=membership.plan.duration_days,
        price=membership.plan.price,
        purchased_at=membership.purchased_at,
        expires_at=membership_expiration(membership),
        remaining_visits=membership.remaining_visits,
    )


def client_response(client: Client) -> ClientRead:
    membership = active_membership_for(client, utc_now().date())
    return ClientRead(
        id=client.id,
        name=client.name,
        phone=client.phone,
        active_membership=active_membership_response(membership) if membership else None,
    )


def create_app(database_url: str = "sqlite:///./pulsea.db") -> FastAPI:
    engine, session_factory = create_database(database_url)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        Base.metadata.create_all(engine)
        with session_factory() as session:
            for plan_data in DEFAULT_PLANS:
                if session.get(Plan, plan_data["id"]) is None:
                    session.add(Plan(**plan_data))
            session.commit()
        yield
        engine.dispose()

    app = FastAPI(title="Pulsea Membership API", lifespan=lifespan)

    def db_session():
        yield from get_session(session_factory)

    DbSession = Annotated[Session, Depends(db_session)]

    @app.get("/plans", response_model=list[PlanRead])
    def list_plans(session: DbSession):
        return session.scalars(select(Plan).order_by(Plan.id)).all()

    @app.post("/clients", response_model=ClientRead, status_code=status.HTTP_201_CREATED)
    def create_client(payload: ClientCreate, session: DbSession):
        client = Client(name=payload.name, phone=payload.phone)
        session.add(client)
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Клиент с таким телефоном уже существует",
            ) from None
        session.refresh(client)
        return ClientRead(
            id=client.id,
            name=client.name,
            phone=client.phone,
            active_membership=None,
        )

    @app.get("/clients", response_model=ClientRead)
    def find_client_by_phone(
        phone: Annotated[str, Query()],
        session: DbSession,
    ):
        if not is_valid_phone(phone):
            raise HTTPException(
                status_code=422,
                detail="Телефон должен быть в международном формате",
            )
        client = session.scalar(
            select(Client)
            .options(selectinload(Client.memberships).joinedload(Membership.plan))
            .where(Client.phone == phone)
        )
        if client is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Клиент не найден")
        return client_response(client)

    @app.get("/clients/{id}", response_model=ClientRead)
    def get_client(id: int, session: DbSession):
        client = session.scalar(
            select(Client)
            .options(selectinload(Client.memberships).joinedload(Membership.plan))
            .where(Client.id == id)
        )
        if client is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Клиент не найден")
        return client_response(client)

    @app.post(
        "/clients/{id}/memberships",
        response_model=MembershipRead,
        status_code=status.HTTP_201_CREATED,
    )
    def purchase_membership(id: int, payload: MembershipCreate, session: DbSession):
        client = session.scalar(
            select(Client)
            .options(selectinload(Client.memberships).joinedload(Membership.plan))
            .where(Client.id == id)
        )
        if client is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Клиент не найден")

        plan = session.get(Plan, payload.plan_id)
        if plan is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Тариф не найден")

        now = utc_now()
        if active_membership_for(client, now.date()) is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="У клиента уже есть активный абонемент",
            )

        membership = Membership(
            client=client,
            plan=plan,
            purchased_at=now,
            remaining_visits=plan.visits_limit,
        )
        session.add(membership)
        session.commit()
        session.refresh(membership)
        return membership_response(membership)

    @app.post(
        "/clients/{id}/visits",
        response_model=VisitRead,
        status_code=status.HTTP_201_CREATED,
    )
    def record_visit(id: int, session: DbSession):
        client = session.scalar(
            select(Client)
            .options(selectinload(Client.memberships).joinedload(Membership.plan))
            .where(Client.id == id)
        )
        if client is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Клиент не найден")

        membership = active_membership_for(client, utc_now().date())
        if membership is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Нет активного абонемента")

        if membership.remaining_visits is not None:
            membership.remaining_visits -= 1
        visit = Visit(membership=membership, visited_at=utc_now())
        session.add(visit)
        session.commit()
        session.refresh(visit)
        return VisitRead(
            id=visit.id,
            membership_id=membership.id,
            visited_at=visit.visited_at,
            remaining_visits=membership.remaining_visits,
        )

    @app.get("/clients/{id}/visits", response_model=list[VisitHistoryRead])
    def list_visits(id: int, session: DbSession):
        if session.get(Client, id) is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Клиент не найден")
        visits = session.scalars(
            select(Visit)
            .join(Membership)
            .where(Membership.client_id == id)
            .order_by(Visit.visited_at.desc(), Visit.id.desc())
        ).all()
        return [
            VisitHistoryRead(
                id=visit.id,
                membership_id=visit.membership_id,
                visited_at=visit.visited_at,
            )
            for visit in visits
        ]

    return app


app = create_app()
