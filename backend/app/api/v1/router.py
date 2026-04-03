from fastapi import APIRouter

api_v1_router = APIRouter()

# Lazy imports to avoid circular dependencies and allow routers
# to be developed incrementally.
try:
    from app.api.v1.endpoints.auth import router as auth_router
    api_v1_router.include_router(auth_router, prefix="/auth", tags=["auth"])
except ImportError:
    pass

try:
    from app.api.v1.endpoints.users import router as users_router
    api_v1_router.include_router(users_router, prefix="/users", tags=["users"])
except ImportError:
    pass

try:
    from app.api.v1.endpoints.files import router as files_router
    api_v1_router.include_router(files_router, prefix="/files", tags=["files"])
except ImportError:
    pass

try:
    from app.api.v1.endpoints.analysis import router as analysis_router
    api_v1_router.include_router(analysis_router, prefix="/analysis", tags=["analysis"])
except ImportError:
    pass

try:
    from app.api.v1.endpoints.results import router as results_router
    api_v1_router.include_router(results_router, prefix="/results", tags=["results"])
except ImportError:
    pass

try:
    from app.api.v1.endpoints.export import router as export_router
    api_v1_router.include_router(export_router, prefix="/export", tags=["export"])
except ImportError:
    pass
