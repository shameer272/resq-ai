import re
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import Integer, Table, inspect, text

from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.models import AgentRun, Dispatch
from app.routers import audit, auth, dispatches, inventory, locations, simulation
from app.security import get_client_ip, rate_limiter
from app.seed import seed_database


def _rebuild_sqlite_table(conn, table: Table, backup_name: str) -> None:
    """Rebuilds a SQLite table safely while PRAGMA legacy_alter_table=ON and foreign_keys=OFF."""
    old_cols = {row[1] for row in conn.execute(text(f"PRAGMA table_info({table.name})")).fetchall()}
    common_cols = [col.name for col in table.columns if col.name in old_cols]
    col_list = ", ".join(common_cols)

    conn.execute(text("BEGIN IMMEDIATE"))
    try:
        for idx in table.indexes:
            conn.execute(text(f"DROP INDEX IF EXISTS {idx.name}"))
        conn.execute(text(f"ALTER TABLE {table.name} RENAME TO {backup_name}"))
        table.create(bind=conn)
        if common_cols:
            conn.execute(text(f"INSERT INTO {table.name} ({col_list}) SELECT {col_list} FROM {backup_name}"))
        if table.name == "agent_runs":
            max_id = conn.execute(text("SELECT COALESCE(MAX(id), 0) FROM agent_runs")).scalar() or 0
            if max_id > 0:
                conn.execute(text("DELETE FROM sqlite_sequence WHERE name='agent_runs'"))
                conn.execute(
                    text("INSERT INTO sqlite_sequence (name, seq) VALUES ('agent_runs', :seq)"),
                    {"seq": max_id},
                )
        conn.execute(text(f"DROP TABLE {backup_name}"))
        conn.execute(text("COMMIT"))
    except Exception:
        conn.execute(text("ROLLBACK"))
        raise


def migrate_sqlite_schema(target_engine) -> None:
    """Applies safe additive/repair migrations for existing SQLite databases."""
    if target_engine.dialect.name != "sqlite":
        return

    with target_engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        cols = {row[1] for row in conn.execute(text("PRAGMA table_info(agent_runs)")).fetchall()}
        if cols and "briefing_json" not in cols:
            conn.execute(text("ALTER TABLE agent_runs ADD COLUMN briefing_json TEXT"))

        agent_ddl_row = conn.execute(
            text("SELECT sql FROM sqlite_master WHERE type='table' AND name='agent_runs'")
        ).fetchone()
        dispatch_ddl_row = conn.execute(
            text("SELECT sql FROM sqlite_master WHERE type='table' AND name='dispatches'")
        ).fetchone()

        needs_agent_rebuild = bool(
            agent_ddl_row and agent_ddl_row[0] and "AUTOINCREMENT" not in agent_ddl_row[0].upper()
        )
        # Repair any dispatches FK corrupted by earlier ALTER TABLE RENAME without legacy_alter_table=ON
        needs_dispatch_rebuild = bool(
            dispatch_ddl_row and dispatch_ddl_row[0] and "agent_runs_old" in dispatch_ddl_row[0]
        )

        if needs_agent_rebuild or needs_dispatch_rebuild:
            conn.execute(text("PRAGMA foreign_keys=OFF"))
            conn.execute(text("PRAGMA legacy_alter_table=ON"))
            try:
                if needs_agent_rebuild:
                    _rebuild_sqlite_table(conn, AgentRun.__table__, "agent_runs_legacy_bak")
                if needs_dispatch_rebuild:
                    _rebuild_sqlite_table(conn, Dispatch.__table__, "dispatches_legacy_bak")
            finally:
                conn.execute(text("PRAGMA legacy_alter_table=OFF"))
                conn.execute(text("PRAGMA foreign_keys=ON"))

            fk_errors = conn.execute(text("PRAGMA foreign_key_check")).fetchall()
            if fk_errors:
                raise RuntimeError(f"SQLite foreign key check failed after migration: {fk_errors}")


def ensure_postgresql_schema(target_engine, schema_name: str) -> None:
    """Ensures dedicated PostgreSQL schema exists and checks for incompatible pre-existing tables without modifying data."""
    if target_engine.dialect.name != "postgresql":
        return

    schema = (schema_name or "").strip()
    if schema and not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", schema):
        raise RuntimeError("Invalid RESQ_DB_SCHEMA identifier.")

    effective_schema = schema or "public"
    with target_engine.begin() as conn:
        if schema:
            conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{schema}"'))
        inspector = inspect(conn)
        if inspector.has_table("users", schema=effective_schema):
            cols = {c["name"]: c for c in inspector.get_columns("users", schema=effective_schema)}
            id_col = cols.get("id")
            if id_col is not None and not isinstance(id_col["type"], Integer):
                raise RuntimeError(
                    f"Existing '{effective_schema}.users.id' has incompatible type "
                    f"{id_col['type']!r}; use a dedicated RESQ_DB_SCHEMA (e.g. 'resq_ai')."
                )


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    settings.validate_runtime_security()
    ensure_postgresql_schema(engine, settings.resq_db_schema)
    Base.metadata.create_all(bind=engine)
    migrate_sqlite_schema(engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="RESQ AI — Autonomous Disaster Response & Logistics API",
        version="1.0.0",
        description="Deterministic simulated disaster logistics intelligence & human-in-the-loop dispatch command API.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Token", "Accept"],
    )

    @app.middleware("http")
    async def security_and_rate_limit_middleware(request: Request, call_next):
        path = request.url.path
        if path.startswith("/api/") and request.method != "OPTIONS":
            ip = get_client_ip(request)
            is_login = path == "/api/auth/login"
            limit = settings.resq_login_rate_limit_per_min if is_login else settings.resq_api_rate_limit_per_min
            bucket = "login" if is_login else "api"
            allowed, remaining, retry_after = rate_limiter.check((ip, bucket), limit=limit, window_seconds=60)
            if not allowed:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Rate limit exceeded. Please retry shortly."},
                    headers={
                        "Retry-After": str(retry_after),
                        "X-RateLimit-Limit": str(limit),
                        "X-RateLimit-Remaining": "0",
                    },
                )
            response = await call_next(request)
            response.headers["X-RateLimit-Limit"] = str(limit)
            response.headers["X-RateLimit-Remaining"] = str(remaining)
        else:
            response = await call_next(request)

        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        return response

    @app.get("/api/health")
    def health():
        return {
            "status": "ok",
            "service": "resq-ai-backend",
            "environment": settings.resq_env,
            "simulation_mode": True,
        }

    app.include_router(auth.router)
    app.include_router(locations.router)
    app.include_router(inventory.router)
    app.include_router(simulation.router)
    app.include_router(dispatches.router)
    app.include_router(audit.router)

    return app


app = create_app()
