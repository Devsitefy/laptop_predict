from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from noutmetr.web.presentation import WEB_DIR
from noutmetr.web.routes import catalog, estimate, status, upgrade

app = FastAPI(title="Ноутметр")
app.mount("/static", StaticFiles(directory=WEB_DIR / "static"), name="static")
app.include_router(catalog.router)
app.include_router(estimate.router)
app.include_router(status.router)
app.include_router(upgrade.router)
