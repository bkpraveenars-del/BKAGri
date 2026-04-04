from fastapi import APIRouter

api_v1_router = APIRouter()

try:
    from app.api.v1.auth import router as auth_router
    api_v1_router.include_router(auth_router)
except ImportError as e:
    import logging; logging.getLogger(__name__).error(f"auth router: {e}")

try:
    from app.api.v1.users import router as users_router
    api_v1_router.include_router(users_router)
except ImportError as e:
    import logging; logging.getLogger(__name__).error(f"users router: {e}")

try:
    from app.api.v1.files import router as files_router
    api_v1_router.include_router(files_router)
except ImportError as e:
    import logging; logging.getLogger(__name__).error(f"files router: {e}")

try:
    from app.api.v1.analysis import router as analysis_router
    api_v1_router.include_router(analysis_router)
except ImportError as e:
    import logging; logging.getLogger(__name__).error(f"analysis router: {e}")

try:
    from app.api.v1.results import router as results_router
    api_v1_router.include_router(results_router)
except ImportError as e:
    import logging; logging.getLogger(__name__).error(f"results router: {e}")

try:
    from app.api.v1.export import router as export_router
    api_v1_router.include_router(export_router)
except ImportError as e:
    import logging; logging.getLogger(__name__).error(f"export router: {e}")
