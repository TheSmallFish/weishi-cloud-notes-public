from fastapi import FastAPI

from .system import router as system_router


app = FastAPI(title="唯实云记")
app.include_router(system_router)
