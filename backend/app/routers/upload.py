from fastapi import APIRouter, UploadFile, File
from ..schemas import UploadResponse
import os
from ..config import UPLOAD_DIR

router = APIRouter(prefix="/api/chat/sessions", tags=["chat"])

os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.post("/upload-excel", response_model=UploadResponse)
async def upload_excel(file: UploadFile = File(...)):
    """
    旧接口：上传 Excel，并记录到 CURRENT_FILE_PATH（兼容用）
    """
    save_path = os.path.join(UPLOAD_DIR, file.filename)
    contents = await file.read()
    with open(save_path, "wb") as f:
        f.write(contents)

    # 这里可以调用一个 service：UploadService.set_current_global(save_path)
    return {"status": "ok", "file_path": save_path}

