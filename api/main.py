import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .config import config
from .db import init_db
from .routes.me import router as me_router
from .routes.internal import router as internal_router
from .routes.projects import router as projects_router
from .routes.tasks import router as tasks_router
from .routes.users import router as users_router
from .routes.org import router as org_router
from .routes.attachments import router as attachments_router
from .routes.billing import router as billing_router
from .routes.oauth import router as oauth_router
from .routes.oauth_clients import router as oauth_clients_router
from .routes.orders import router as orders_router
from .routes.bulk_invites import router as bulk_invites_router
from .routes.keys import router as keys_router
from .routes.scim import router as scim_router
from .routes.integrations import router as integrations_router
from .routes.webhooks import router as webhooks_router
from .routes.realtime import router as realtime_router
from .routes.dashboard import router as dashboard_router
from .routes.collab import router as collab_router
from .routes.reporting import router as reporting_router
from .routes.comments import router as comments_router
from .routes.project_readme import router as project_readme_router
from .routes.avatars import router as avatars_router
from .routes.preferences import router as preferences_router
from .routes.directory import router as directory_router
from .routes.links import router as links_router
from .routes.token_verify import router as token_verify_router
from .routes.rewards import router as rewards_router
from .routes.admin import router as admin_router
from .routes.project_detail import router as project_detail_router
from .routes.profile import router as profile_router
from .routes.audit import router as audit_router
from .routes.link_preview import router as link_preview_router
from .routes.search import router as search_router
from .routes.user_detail import router as user_detail_router
from .routes.auth_continue import router as auth_continue_router
from .routes.profile_v1 import router as profile_v1_router
from .routes.password_reset import router as password_reset_router
from .routes.coupons import router as coupons_router
from .routes.notifications import router as notifications_router
from .routes.preferences_import import router as preferences_import_router
from .routes.debug import router as debug_router
from .routes.events import router as events_router
from .routes.diagnostics import router as diagnostics_router
from .routes.downloads import router as downloads_router
from .routes.widget import router as widget_router
from .routes.login_attempt import router as login_attempt_router
from .routes.graphql_api import router as graphql_router


def _print_startup_banner() -> None:
    if os.getenv("PROLANE_NO_BANNER"):
        return
    from .banner import render_banner
    if os.getenv("PROLANE_RUNTIME") == "docker":
        runtime = "Docker (production build)"
        stop = "Ctrl-C   (then: docker compose down)"
    else:
        runtime = "Server (uvicorn)"
        stop = "Ctrl-C"
    web_url = config.WEB_ORIGINS[0] if config.WEB_ORIGINS else "http://localhost:8082"
    api_url = "http://localhost:%d" % config.PORT
    print(
        render_banner(runtime, web_url, api_url, stop),
        flush=True,
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    _print_startup_banner()
    yield


app = FastAPI(
    title="Prolane API",
    version="0.1.0",
    description=(
        "Service tier for the Prolane platform. Bearer-token authenticated; "
        "obtain a token from the web app's session-to-token exchange."
    ),
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.WEB_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health():
    return {"status": "ok"}


app.include_router(me_router)
app.include_router(internal_router)
app.include_router(projects_router)
app.include_router(tasks_router)
app.include_router(users_router)
app.include_router(org_router)
app.include_router(attachments_router)
app.include_router(billing_router)
app.include_router(oauth_router)
app.include_router(oauth_clients_router)
app.include_router(orders_router)
app.include_router(bulk_invites_router)
app.include_router(keys_router)
app.include_router(scim_router)
app.include_router(integrations_router)
app.include_router(webhooks_router)
app.include_router(realtime_router)
app.include_router(dashboard_router)
app.include_router(collab_router)
app.include_router(reporting_router)
app.include_router(comments_router)
app.include_router(project_readme_router)
app.include_router(avatars_router)
app.include_router(preferences_router)
app.include_router(directory_router)
app.include_router(links_router)
app.include_router(token_verify_router)
app.include_router(rewards_router)
app.include_router(admin_router)
app.include_router(search_router)
app.include_router(project_detail_router)
app.include_router(profile_router)
app.include_router(audit_router)
app.include_router(link_preview_router)
app.include_router(user_detail_router)
app.include_router(auth_continue_router)
app.include_router(profile_v1_router)
app.include_router(password_reset_router)
app.include_router(coupons_router)
app.include_router(notifications_router)
app.include_router(preferences_import_router)
app.include_router(debug_router)
app.include_router(events_router)
app.include_router(diagnostics_router)
app.include_router(downloads_router)
app.include_router(widget_router)
app.include_router(login_attempt_router)
app.include_router(graphql_router)
