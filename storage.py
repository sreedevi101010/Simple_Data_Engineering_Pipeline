import config
import os
from uuid import uuid4
from pathlib import Path

from azure.storage.blob import BlobServiceClient
from azure.core.exceptions import ResourceExistsError

# Connection to local Azurite
CONNECTION_STRING = os.getenv("AZURE_STORAGE_CONNECTION_STRING")

CONTAINER_NAME = "raw-files"


def upload_to_blob(file_bytes: bytes, filename: str, content_type: str):

    # Connect to Blob Storage
    blob_service = BlobServiceClient.from_connection_string(
        CONNECTION_STRING
    )

    # Get container client
    container_client = blob_service.get_container_client(
        CONTAINER_NAME
    )

    # Create container if it doesn't exist
    try:
        container_client.create_container()
        print("Created container:", CONTAINER_NAME)

    except ResourceExistsError:
        print("Container already exists:", CONTAINER_NAME)

    # Generate a unique blob name
    safe_filename = Path(filename).name
    blob_name = f"{uuid4().hex}_{safe_filename}"

    # Get blob client
    blob_client = container_client.get_blob_client(blob_name)

    # Upload file
    blob_client.upload_blob(
        file_bytes,
        overwrite=False,
        content_type=content_type or "text/csv"
    )

    return blob_name
