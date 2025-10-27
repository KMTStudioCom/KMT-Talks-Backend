from .router import router
from .users import router as user_router

router = router
router.include_router(user_router, prefix="/users")
# router.include_router(tag_router, prefix="/tags")
# router.include_router(tutor_router, prefix="/tutors")
