from fastapi import APIRouter

from app.core.database import SessionDep
from app.core.deps import HRUser
from app.schemas.stats import StatsRead
from app.services import stats as service

router = APIRouter(prefix="/stats", tags=["Статистика"])


@router.get("/", response_model=StatsRead)
async def read_stats(session: SessionDep, _: HRUser):
    """Сводная статистика, только для HR и админа"""
    return await service.get_stats(session)
