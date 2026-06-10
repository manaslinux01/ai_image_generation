from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from mangum import Mangum
from .routers.settings import settings
from .routers.campaign import campaign
from src.routers.auth import auth
from .routers.midjourney import midjourney
from src.routers.twitter import twitter
from src.routers.instagram import instagram
from src.routers.facebook import facebook
from src.routers.users import users
from src.routers.super_admin import super_admin
from src.routers.home import home
from src.routers.reports import reports
from src.routers.stripe import stripe
from src.routers.video import video

@asynccontextmanager
async def lifespan(app: FastAPI):
    await campaign.start_scheduler()
    yield
    await campaign.stop_scheduler()


app = FastAPI(lifespan=lifespan)

handler = Mangum(app)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(midjourney.router)
app.include_router(twitter.router)

app.include_router(campaign.router)
app.include_router(settings.router)
app.include_router(instagram.router)

app.include_router(facebook.router)

app.include_router(users.router)


app.include_router(super_admin.router)

app.include_router(home.router)

app.include_router(reports.router)

app.include_router(stripe.router)

app.include_router(video.router)

@app.get("/")
async def root():
    return {"message": "Hello RAVER!"}



