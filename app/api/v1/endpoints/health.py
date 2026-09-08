from fastapi import APIRouter


router = APIRouter()


@router.get("/health", tags=["health"])
def health() -> dict[str, str]:
	return {"status": "ok"}


@router.get("/health/live", tags=["health"])
def live() -> dict[str, str]:
	return {"status": "ok"}


@router.get("/health/ready", tags=["health"])
def ready() -> dict[str, str]:
	return {"status": "ok"}
