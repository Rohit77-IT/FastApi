from fastapi import FastAPI, HTTPException, File, UploadFile, Depends, Form, Request
from uuid import UUID

from app.schemas import PostCreate, PostResponse, UserRead,UserCreate,UserUpdate
from app.db import Post, create_db_and_tables, get_asynced_session,User
from sqlalchemy.ext.asyncio import AsyncSession
from contextlib import asynccontextmanager
from sqlalchemy import select
from app.images import get_imagekit
import shutil
import os
import uuid
import tempfile
from pathlib import Path
from fastapi.staticfiles import StaticFiles
import asyncio
from app.users import auth_backend, fastapi_users, current_active_user


@asynccontextmanager
async def lifespan(app: FastAPI):
    await create_db_and_tables()
    yield

app = FastAPI(lifespan=lifespan)

app.include_router(fastapi_users.get_auth_router(auth_backend), prefix="/auth/jwt", tags=["auth"])
app.include_router(fastapi_users.get_register_router(UserRead, UserCreate), prefix="/auth", tags=["auth"])
app.include_router(fastapi_users.get_reset_password_router(), prefix="/auth", tags=["auth"])
app.include_router(fastapi_users.get_verify_router(UserRead), prefix="/auth", tags=["auth"])
app.include_router(fastapi_users.get_users_router(UserRead, UserUpdate), prefix="/users", tags=["users"])

# Serve uploaded files (local fallback) from /uploads
_uploads_dir = Path(__file__).resolve().parent.parent / "uploads"
_uploads_dir.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(_uploads_dir)), name="uploads")


@app.get("/")
async def root():
    return {"status": "ok", "message": "FastAPI is running"}

@app.post("/upload")
async def upload_file(
        request: Request,
        file: UploadFile | None = File(None),
        caption: str = Form(""),
        user: User = Depends(current_active_user),
        # Optional form field (NOT JSON body). Keeping it as a string avoids 422 errors when empty.
        payload: str = Form(""),
        session: AsyncSession = Depends(get_asynced_session)
):
    # If the client sends JSON instead of multipart/form-data, FastAPI will not receive `file`.
    # Return a clean 400 instead of a confusing 422 validation error.
    if file is None:
        raise HTTPException(
            status_code=400,
            detail=(
                "Upload expects multipart/form-data with fields: file (binary) and caption (text). "
                + "In Swagger UI select 'multipart/form-data' and choose a file."
            ),
        )
    temp_file_path = None
    imagekit = None
    try:
        imagekit = get_imagekit()
    except Exception:
        # No ImageKit config. We'll fall back to saving locally.
        imagekit = None

    try:
        suffix = os.path.splitext(file.filename or "")[1]
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            temp_file_path = temp_file.name
            # UploadFile.file is a SpooledTemporaryFile opened in binary mode.
            shutil.copyfileobj(file.file, temp_file)

        uploaded_url: str | None = None
        uploaded_name: str | None = None

        if imagekit is not None:
            # NOTE: this `imagekitio` version exposes the upload API under `imagekit.beta.v2.files.upload(...)`.
            with open(temp_file_path, "rb") as f:
                # The installed SDK exposes a *sync* upload method.
                upload_result = await asyncio.to_thread(
                    imagekit.beta.v2.files.upload,
                    file=f,
                    file_name=file.filename or f"upload-{uuid.uuid4()}{suffix}",
                    use_unique_file_name=True,
                    tags=["backend-upload"],
                )

            # Successful response is a FileUploadResponse model.
            uploaded_url = getattr(upload_result, "url", None) or getattr(upload_result, "file_url", None)
            uploaded_name = getattr(upload_result, "name", None) or getattr(upload_result, "file_name", None)

        else:
            # Fallback: store file locally so the endpoint works without ImageKit credentials.
            uploads_dir = Path(__file__).resolve().parent.parent / "uploads"
            uploads_dir.mkdir(parents=True, exist_ok=True)

            stored_name = f"{uuid.uuid4()}{suffix}" if suffix else str(uuid.uuid4())
            stored_path = uploads_dir / stored_name
            shutil.copyfile(temp_file_path, stored_path)

            uploaded_name = stored_name
            # Return an absolute URL so the client can open it in a new tab.
            uploaded_url = str(request.base_url).rstrip("/") + f"/uploads/{stored_name}"

        if not uploaded_url:
            raise HTTPException(status_code=502, detail="Upload failed")

        db_post = Post(
            user_id=str(user.id),
            caption=caption,
            url=uploaded_url,
            file_type="video" if (file.content_type or "").startswith("video/") else "image",
            file_name=uploaded_name or (file.filename or "uploaded-file"),
        )
        session.add(db_post)
        await session.commit()
        await session.refresh(db_post)
        return db_post


    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if temp_file_path and os.path.exists(temp_file_path):
            os.unlink(temp_file_path)
        # UploadFile.close() is async in Starlette/FastAPI.
        if file is not None:
            await file.close()

@app.get("/feed")
async def get_feed(
        session: AsyncSession = Depends(get_asynced_session),
        user: User = Depends(current_active_user),
):
    result = await session.execute(select(Post).order_by(Post.created_at.desc()))
    posts = result.scalars().all()

    result = await session.execute(select(User))
    users = [row[0] for row in result.all()]
    user_dict = {u.id: u.email for u in users}

    posts_data = []
    for p in posts:
        posts_data.append(
            {
                "id": str(p.id),
                "user_id": str(getattr(p, "user_id", None)) if getattr(p, "user_id", None) else None,
                "caption": p.caption,
                "url": p.url,
                "file_type": p.file_type,
                "file_name": p.file_name,
                "created_at": p.created_at.isoformat() if p.created_at else None,
                "is_owner": getattr(p, "user_id", None) == user.id,
                "email": user_dict.get(getattr(p, "user_id", None), "unknown"),
            }
        )

    return {"posts": posts_data}

@app.delete("/posts/{post_id}")
async def delete_post(post_id: UUID, session: AsyncSession = Depends(get_asynced_session),
                      user: User = Depends(current_active_user),
):
    try:
        result = await session.execute(select(Post).where(Post.id == post_id))
        db_post = result.scalars().first()

        if not db_post:
            raise HTTPException(status_code=404, detail="Post not found")

        if getattr(db_post, "user_id", None) is not None and str(db_post.user_id) != str(user.id):
            raise HTTPException(status_code=403, detail="You don't have permission to delete this post")

        await session.delete(db_post)
        await session.commit()

        return {"success": True, "message": "Post deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
