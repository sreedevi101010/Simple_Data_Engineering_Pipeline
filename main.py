
import config

from fastapi import (
    FastAPI,
    UploadFile,
    File,
    HTTPException,
    Depends
)

from fastapi import Query
from database import bronze, silver, gold
import math

from storage import upload_to_blob
from auth import router as auth_router
from rbac import require_permission


app = FastAPI(title="CSV Lakehouse API")

app.include_router(auth_router)
def get_paginated_records(container, page, page_size):

    offset = (page - 1) * page_size

    # Fetch the requested page
    query = f"""
        SELECT * FROM c
        OFFSET {offset} LIMIT {page_size}
    """

    records = list(
        container.query_items(
            query=query,
            enable_cross_partition_query=True
        )
    )

    # Get total record count
    count_query = "SELECT VALUE COUNT(1) FROM c"

    total_records = list(
        container.query_items(
            query=count_query,
            enable_cross_partition_query=True
        )
    )[0]

    total_pages = math.ceil(total_records / page_size)

    return {
        "page": page,
        "page_size": page_size,
        "total_records": total_records,
        "total_pages": total_pages,
        "records_returned": len(records),
        "data": records
    }


@app.get("/")
def home():
    return {"message": "CSV Lakehouse API is running"}


@app.post("/upload")
def upload_file(
    file: UploadFile = File(...),
    current_user: dict = Depends(
        require_permission("upload_csv")
    )
):

    # Validate file extension
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=400,
            detail="Only CSV files are allowed"
        )

    try:
        # Read uploaded file
        file_bytes = file.file.read()

        if not file_bytes:
            raise HTTPException(
                status_code=400,
                detail="Uploaded file is empty"
            )

        # Upload to Azure Blob Storage
        blob_name = upload_to_blob(
            file_bytes,
            file.filename,
            file.content_type
        )

        return {
            "message": "File uploaded successfully",
            "filename": file.filename,
            "blob_name": blob_name,
            "container": "raw-files"
        }

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )

@app.get("/bronze")
def get_bronze(
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=500),
    current_user: dict = Depends(
        require_permission("read_bronze")
    )
):
    return get_paginated_records(
        bronze, page, page_size
    )


@app.get("/silver")
def get_silver(
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=500),
    current_user: dict = Depends(
        require_permission("read_silver")
    )
):
    return get_paginated_records(
        silver, page, page_size
    )


@app.get("/gold")
def get_gold(
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=500),
    current_user: dict = Depends(
        require_permission("read_gold")
    )
):
    return get_paginated_records(
        gold, page, page_size
    )