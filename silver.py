import config
import os
from datetime import datetime, timezone

from azure.cosmos import CosmosClient, PartitionKey

COSMOS_ENDPOINT = os.getenv("COSMOS_ENDPOINT", "http://localhost:8081")
COSMOS_KEY = os.getenv("COSMOS_KEY")
DATABASE_NAME = os.getenv("COSMOS_DATABASE", "ourtask")

client = CosmosClient(
    COSMOS_ENDPOINT,
    credential=COSMOS_KEY,
    enable_endpoint_discovery=False
)

database = client.get_database_client(DATABASE_NAME)

bronze = database.get_container_client("bronze")

silver = database.create_container_if_not_exists(
    id="silver",
    partition_key=PartitionKey(path="/source_file")
)


def to_bool(value):
    if isinstance(value, bool):
        return value

    value = str(value).strip().lower()

    if value == "true":
        return True
    if value == "false":
        return False

    raise ValueError(f"Invalid boolean: {value}")


def transform(record):
    raw = record["data"]

    return {
        "id": record["id"],
        "source_file": record["source_file"],
        "row_number": record["row_number"],

        "processed_timestamp": datetime.now(
            timezone.utc
        ).isoformat(),

        "Date": raw["Date"],
        "Product_ID": raw["Product_ID"],
        "Base_Sales": int(raw["Base_Sales"]),
        "Marketing_Campaign": raw["Marketing_Campaign"],
        "Marketing_Effect": float(raw["Marketing_Effect"]),
        "Seasonal_Trend": raw["Seasonal_Trend"],
        "Seasonal_Effect": float(raw["Seasonal_Effect"]),
        "Price": float(raw["Price"]),
        "Discount": float(raw["Discount"]),
        "Competitor_Price": float(raw["Competitor_Price"]),
        "Stock_Availability": int(raw["Stock_Availability"]),
        "Public_Holiday": to_bool(raw["Public_Holiday"]),
        "Demand": int(raw["Demand"])
    }


def process_bronze():
    query = """
        SELECT c.id, c.source_file, c.row_number, c.data
        FROM c
    """

    records = bronze.query_items(
        query=query,
        enable_cross_partition_query=True
    )

    processed = 0

    for record in records:
        clean_record = transform(record)
        silver.upsert_item(clean_record)

        processed += 1

        if processed % 1000 == 0:
            print(f"Processed {processed} records")

    print(f"Silver processing complete: {processed} records")


if __name__ == "__main__":
    process_bronze()
