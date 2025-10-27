from fastapi import APIRouter

from . import (
    auth,
    groups,
    roles,
    courses,
    health,
    activity,
    management,
    tags,
    tutors,
    category,
    coin,
    daily_checkin,
    coupon,
    tx,
    portfolio,
    waitlist,
    me,
    contribution,
)


api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth")
api_router.include_router(groups.router, prefix="/group")
api_router.include_router(roles.router, prefix="/role")
api_router.include_router(courses.router, prefix="/course")
api_router.include_router(health.router, prefix="/health")
api_router.include_router(activity.router, prefix="/activity", tags=["activity"])
api_router.include_router(management.router, prefix="/management")
api_router.include_router(tags.router, prefix="/tags", tags=["tags"])
api_router.include_router(tutors.router, prefix="/tutors", tags=["tutors"])
api_router.include_router(category.router, prefix="/category", tags=["category"])
api_router.include_router(coin.router, prefix="/coin", tags=["coin"])
api_router.include_router(
    daily_checkin.router, prefix="/daily_checkin", tags=["daily_checkin"]
)
api_router.include_router(coupon.router, prefix="/coupon", tags=["coupon"])
api_router.include_router(tx.router, prefix="/tx", tags=["tx"])
api_router.include_router(portfolio.router, prefix="/portfolio", tags=["portfolio"])
api_router.include_router(waitlist.router, prefix="/waitlist", tags=["waitlist"])
api_router.include_router(me.router, prefix="/me", tags=["self_info"])
api_router.include_router(
    contribution.router, prefix="/contribution", tags=["contribution"]
)
