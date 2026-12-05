import os
import uuid
from flask import current_app
from werkzeug.utils import secure_filename


def save_uploaded_file(file_storage, subfolder: str, allow_pdf: bool = False) -> str | None:
    """
    Validate extension & save uploaded image/document securely into app/static/uploads/<subfolder>.
    Returns relative static path like 'uploads/avatars/uuid_name.png', or None if empty.
    Raises ValueError on unsupported extension.
    """
    if not file_storage or not file_storage.filename:
        return None

    filename = secure_filename(file_storage.filename)
    if "." not in filename:
        raise ValueError("Uploaded file must have a valid file extension.")

    ext = filename.rsplit(".", 1)[1].lower()
    allowed = (
        current_app.config["ALLOWED_DOC_EXTENSIONS"]
        if allow_pdf
        else current_app.config["ALLOWED_IMAGE_EXTENSIONS"]
    )
    if ext not in allowed:
        allowed_str = ", ".join(sorted(allowed))
        raise ValueError(f"Unsupported file type '.{ext}'. Allowed types: {allowed_str}.")

    target_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], subfolder)
    os.makedirs(target_dir, exist_ok=True)

    unique_name = f"{uuid.uuid4().hex[:12]}_{filename}"
    abs_path = os.path.join(target_dir, unique_name)
    file_storage.save(abs_path)
    return f"uploads/{subfolder}/{unique_name}"
