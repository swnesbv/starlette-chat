import base64
import binascii
import io
import os
from datetime import datetime

import anyio
from PIL import Image, UnidentifiedImageError

BASE_WIDTH = 800


def _save_image(raw: bytes, user) -> str | None:
    try:
        with Image.open(io.BytesIO(raw)) as fle:
            fmt = (fle.format or "").lower()
            if fmt not in ("png", "jpeg"):
                return None
            save_path = f"./static/upload/chat/{user}/"
            os.makedirs(save_path, exist_ok=True)
            name = datetime.now().strftime("%Y-%m-%d-%H-%M-%S-%f")
            file_path = f"{save_path}{name}.{fmt}"
            if fle.size[0] > BASE_WIDTH:
                wpercent = BASE_WIDTH / float(fle.size[0])
                hsize = int(float(fle.size[1]) * wpercent)
                fle.resize((BASE_WIDTH, hsize), Image.Resampling.LANCZOS).save(
                    file_path
                )
            else:
                fle.save(file_path)
    except (UnidentifiedImageError, OSError):
        return None
    return file_path.replace(".", "", 1)


async def update_file(user, file):
    try:
        raw = base64.b64decode(file, validate=True)
    except (binascii.Error, ValueError, TypeError):
        return None
    return await anyio.to_thread.run_sync(_save_image, raw, user)
