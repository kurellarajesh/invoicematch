from fastapi import APIRouter, Depends

from app.security import CurrentUser, get_current_user

router = APIRouter(prefix="/v1", tags=["system"])


@router.get("/whoami", summary="Show the identity read from the JWT")
async def whoami(user: CurrentUser = Depends(get_current_user)):
    return {"user_id": user.user_id, "email": user.email, "role": user.role}
