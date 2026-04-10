from fastapi import FastAPI, APIRouter
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
import asyncio
from pathlib import Path

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

app = FastAPI(title="Tensormatics Agentic GTM Engine")

# Import routers
from routes.funnel import router as funnel_router
from routes.leads import router as leads_router
from routes.scores import router as scores_router
from routes.agents import router as agents_router
from routes.reports import router as reports_router
from routes import leads as leads_module
from routes import agents as agents_module

# Set DB references
leads_module.set_db(db)
agents_module.set_db(db)

# Include routers
app.include_router(funnel_router)
app.include_router(leads_router)
app.include_router(scores_router)
app.include_router(agents_router)
app.include_router(reports_router)

# Health check
api_router = APIRouter(prefix="/api")

@api_router.get("/")
async def root():
    return {"message": "Tensormatics Agentic GTM Engine API", "status": "running"}

@api_router.post("/seed")
async def seed_data():
    from services.data_seeder import seed_all
    total = await seed_all(db)
    return {"status": "ok", "records_seeded": total}

@api_router.get("/cron/status")
async def cron_status():
    """Check cron automation status."""
    return {
        "cron_enabled": True,
        "jobs": [
            {"name": "stalled_deal_scan", "interval_hours": 6, "status": "active"},
            {"name": "outbound_signal_scan", "interval_hours": 12, "status": "active"},
        ]
    }

app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


@app.on_event("startup")
async def startup():
    # Auto-seed if leads collection is empty
    count = await db.leads.count_documents({})
    if count == 0:
        logger.info("No data found, seeding from CSVs...")
        from services.data_seeder import seed_all
        await seed_all(db)
        logger.info("Seeding complete")
    else:
        # Ensure feature files exist
        feature_path = ROOT_DIR / "data" / "features" / "model1_mql_to_sal.csv"
        if not feature_path.exists():
            logger.info("Feature files missing, building...")
            from services.data_seeder import build_feature_tables
            build_feature_tables()
            logger.info("Feature tables built")

    # Pre-warm propensity models (prevents cold-start SHAP failures)
    try:
        from services.scoring.propensity import propensity_service
        for model_name in ["mql_sal", "sal_sql", "sql_paid"]:
            propensity_service._load_model(model_name)
        logger.info("All 3 propensity models pre-warmed with SHAP explainers")
    except Exception as e:
        logger.warning(f"Model pre-warming failed (non-fatal): {e}")

    # Start cron automations
    asyncio.create_task(_cron_loop())
    logger.info("Cron automations started")


async def _cron_loop():
    """Background cron: run stalled-deal and outbound-signal scans periodically."""
    from services.agents.base_agent import get_agent
    import services.agents.agent_implementations  # noqa: F401

    # Wait for initial startup to settle
    await asyncio.sleep(30)

    cycle = 0
    while True:
        try:
            cycle += 1
            # Run stalled-deal scan every 6 hours (every 6th cycle)
            if cycle % 6 == 0:
                logger.info("[CRON] Running stalled_deal scan...")
                agent = get_agent("stalled_deal")
                result = await agent.run({}, db)
                logger.info(f"[CRON] stalled_deal: alerts={result.get('alerts', 0)}")

            # Run outbound-signal scan every 12 hours (every 12th cycle)
            if cycle % 12 == 0:
                logger.info("[CRON] Running outbound_signal scan...")
                agent = get_agent("outbound_signal")
                result = await agent.run({"top_n": 20}, db)
                logger.info(f"[CRON] outbound_signal: high={result.get('high_signal', 0)}")

        except Exception as e:
            logger.error(f"[CRON] Error: {e}")

        # Sleep 1 hour between cycles
        await asyncio.sleep(3600)


@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
