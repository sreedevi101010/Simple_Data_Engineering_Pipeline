import config
import os
import csv
import io
import uuid
from datetime import datetime, timezone

from azure.storage.blob import BlobServiceClient
from azure.cosmos import CosmosClient, PartitionKey


# ----------------------------------
# 1. Configuration
# ----------------------------------

BLOB_CONNECTION_STRING = os.getenv(
    "AZURE_STORAGE_CONNECTION_STRING"
)

COSMOS_ENDPOINT = os.getenv(
    "COSMOS_ENDPOINT", "http://localhost:8081"
)

COSMOS_KEY = os.getenv("COSMOS_KEY")

DATABASE_NAME = os.getenv(
    "COSMOS_DATABASE", "day2_lab"
)

BLOB_CONTAINER = "raw-files"
BRONZE_CONTAINER = "bronze"


# ----------------------------------
# 2. Connect to Blob Storage
# ----------------------------------

blob_service = BlobServiceClient.from_connection_string(
    BLOB_CONNECTION_STRING
)

blob_container = blob_service.get_container_client(
    BLOB_CONTAINER
)


# ----------------------------------
# 3. Connect to Cosmos DB
# ----------------------------------

cosmos_client = CosmosClient(
    COSMOS_ENDPOINT,
    credential=COSMOS_KEY,
    enable_endpoint_discovery=False
)

database = cosmos_client.create_database_if_not_exists(
    id=DATABASE_NAME
)

bronze = database.create_container_if_not_exists(
    id=BRONZE_CONTAINER,
    partition_key=PartitionKey(path="/source_file")
)


# ----------------------------------
# 4. Extract and ingest CSV
# ----------------------------------

def ingest_csv(blob_name):

    print(f"Downloading: {blob_name}")

    blob_client = blob_container.get_blob_client(blob_name)

    # Download original CSV
    csv_bytes = blob_client.download_blob().readall()

    csv_text = csv_bytes.decode("utf-8-sig")

    reader = csv.DictReader(io.StringIO(csv_text))

    count = 0

    # Process each row
    for row_number, row in enumerate(reader, start=1):

        document = {
            "id": uuid.uuid5(
                uuid.NAMESPACE_URL,
                f"{blob_name}:{row_number}"
            ).hex,
            "source_file": blob_name,
            "row_number": row_number,
            "ingestion_timestamp": datetime.now(
                timezone.utc
            ).isoformat(),
            "data": row
        }

        # Insert into Bronze
        bronze.upsert_item(document)

        count += 1

    print(f"Successfully ingested {count} records!")

    return count


# ----------------------------------
# 5. Main execution
# ----------------------------------

if __name__ == "__main__":

    blobs = list(blob_container.list_blobs())

    if not blobs:
        print("No CSV files found in Blob Storage.")

    else:
        for blob in blobs:

            if blob.name.lower().endswith(".csv"):
                ingest_csv(blob.name)
