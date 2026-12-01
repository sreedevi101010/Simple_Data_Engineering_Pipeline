
import config
import os

from azure.cosmos import CosmosClient, PartitionKey


# ==========================================
# 1. COSMOS DB CONFIGURATION
# ==========================================

COSMOS_ENDPOINT = os.getenv(
    "COSMOS_ENDPOINT",
    "http://localhost:8081"
)

COSMOS_KEY = os.getenv("COSMOS_KEY")

DATABASE_NAME = os.getenv(
    "COSMOS_DATABASE",
    "ourtask"
)


# ==========================================
# 2. CONNECT TO COSMOS DB
# ==========================================

client = CosmosClient(
    COSMOS_ENDPOINT,
    credential=COSMOS_KEY,
    enable_endpoint_discovery=False
)

database = client.get_database_client(DATABASE_NAME)


# ==========================================
# 3. MEDALLION CONTAINERS
# ==========================================

# BRONZE LAYER
bronze = database.create_container_if_not_exists(
    id="bronze",
    partition_key=PartitionKey(path="/source_file")
)


# SILVER LAYER
silver = database.create_container_if_not_exists(
    id="silver",
    partition_key=PartitionKey(path="/source_file")
)


# GOLD LAYER
gold = database.create_container_if_not_exists(
    id="gold",
    partition_key=PartitionKey(path="/summary_type")
)


# ==========================================
# 4. AUTHENTICATION CONTAINER
# ==========================================

users = database.create_container_if_not_exists(
    id="users",
    partition_key=PartitionKey(path="/email")
)
