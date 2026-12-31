from splent_io.splent_feature_careers.models import CareersApplication
from splent_framework.repositories.BaseRepository import BaseRepository


class CareersRepository(BaseRepository):
    def __init__(self):
        super().__init__(CareersApplication)

    def newest_first(self):
        """Every application, newest first, in an order rows cannot swap in."""
        return CareersApplication.query.order_by(
            CareersApplication.created_at.desc(), CareersApplication.id.desc()
        )

    def all_newest_first(self) -> list[CareersApplication]:
        return self.newest_first().all()

    def pending(self) -> list[CareersApplication]:
        return (
            CareersApplication.query.filter_by(read=False)
            .order_by(CareersApplication.created_at.desc())
            .all()
        )

    def count_pending(self) -> int:
        return CareersApplication.query.filter_by(read=False).count()

    def talent_pool(self) -> list[CareersApplication]:
        return (
            CareersApplication.query.filter_by(talent_pool=True)
            .order_by(CareersApplication.created_at.desc())
            .all()
        )
