"""Reports API: Data Quality HTML, Model Card HTML."""
from fastapi import APIRouter
from fastapi.responses import HTMLResponse
from services.reports import generate_data_quality_html, generate_model_card_html

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("/data-quality", response_class=HTMLResponse)
async def data_quality_report():
    return generate_data_quality_html()


@router.get("/model-card/{model_name}", response_class=HTMLResponse)
async def model_card(model_name: str):
    return generate_model_card_html(model_name)
