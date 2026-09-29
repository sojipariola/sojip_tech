from sqlalchemy.orm import joinedload

from app.core.repository import TenantRepository
from app.models.game_score import GameScore


class GameScoreRepository(TenantRepository[GameScore]):
    model = GameScore

    async def leaderboard(
        self, *, phase: str | None = None, limit: int = 10
    ) -> list[GameScore]:
        stmt = (
            self._base_query()
            .options(joinedload(GameScore.user))
            .order_by(GameScore.score.desc())
            .limit(limit)
        )
        if phase is not None:
            stmt = stmt.where(GameScore.phase == phase)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())
