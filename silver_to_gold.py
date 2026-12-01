import config
import os
from collections import defaultdict

from azure.cosmos import CosmosClient, PartitionKey


# 1. Cosmos DB configuration
COSMOS_ENDPOINT = os.getenv("COSMOS_ENDPOINT", "http://localhost:8081")
COSMOS_KEY = os.getenv("COSMOS_KEY")
DATABASE_NAME = os.getenv("COSMOS_DATABASE", "ourtask")


# 2. Connect to Cosmos DB
client = CosmosClient(
    COSMOS_ENDPOINT,
    credential=COSMOS_KEY,
    enable_endpoint_discovery=False
)

database = client.get_database_client(DATABASE_NAME)


# 3. Access Silver container
silver = database.get_container_client("silver")


# 4. Create Gold container if it doesn't exist
gold = database.create_container_if_not_exists(
    id="gold",
    partition_key=PartitionKey(path="/summary_type")
)


product_summary = defaultdict(lambda: {
    "total_demand": 0,
    "total_base_sales": 0,
    "total_price": 0.0,
    "record_count": 0
})

daily_summary = defaultdict(lambda: {
    "total_demand": 0,
    "total_base_sales": 0,
    "record_count": 0
})

campaign_summary = defaultdict(lambda: {
    "total_demand": 0,
    "total_marketing_effect": 0.0,
    "total_discount": 0.0,
    "record_count": 0
})


def aggregate_records():

    query = """
        SELECT
            c.Product_ID,
            c.Date,
            c.Marketing_Campaign,
            c.Demand,
            c.Base_Sales,
            c.Price,
            c.Marketing_Effect,
            c.Discount
        FROM c
    """

    records = silver.query_items(
        query=query,
        enable_cross_partition_query=True
    )

    processed = 0

    for record in records:

        product_id = record["Product_ID"]
        date = record["Date"]
        campaign = record["Marketing_Campaign"]

        demand = record["Demand"]
        base_sales = record["Base_Sales"]
        price = record["Price"]
        marketing_effect = record["Marketing_Effect"]
        discount = record["Discount"]

        # Product-wise aggregation
        product_summary[product_id]["total_demand"] += demand
        product_summary[product_id]["total_base_sales"] += base_sales
        product_summary[product_id]["total_price"] += price
        product_summary[product_id]["record_count"] += 1

        # Date-wise aggregation
        daily_summary[date]["total_demand"] += demand
        daily_summary[date]["total_base_sales"] += base_sales
        daily_summary[date]["record_count"] += 1

        # Campaign-wise aggregation
        campaign_summary[campaign]["total_demand"] += demand
        campaign_summary[campaign]["total_marketing_effect"] += marketing_effect
        campaign_summary[campaign]["total_discount"] += discount
        campaign_summary[campaign]["record_count"] += 1

        processed += 1

        if processed % 5000 == 0:
            print(f"Processed {processed} Silver records")

    print(f"Total Silver records processed: {processed}")
    print("Unique products:", len(product_summary))
    print("Unique dates:", len(daily_summary))
    print("Unique campaigns:", len(campaign_summary))


def write_gold_documents():

    # 1. Product-wise summaries
    for product_id, values in product_summary.items():

        count = values["record_count"]

        document = {
            "id": f"product_{product_id}",
            "summary_type": "product_demand_summary",
            "Product_ID": product_id,
            "total_demand": values["total_demand"],
            "average_demand": values["total_demand"] / count,
            "total_base_sales": values["total_base_sales"],
            "average_price": values["total_price"] / count,
            "record_count": count
        }

        gold.upsert_item(document)

    print("Product demand summaries written:", len(product_summary))


    # 2. Daily demand summaries
    for date, values in daily_summary.items():

        count = values["record_count"]

        document = {
            "id": f"daily_{date}",
            "summary_type": "daily_demand_summary",
            "Date": date,
            "total_demand": values["total_demand"],
            "average_demand": values["total_demand"] / count,
            "total_base_sales": values["total_base_sales"],
            "record_count": count
        }

        gold.upsert_item(document)

    print("Daily demand summaries written:", len(daily_summary))


    # 3. Campaign performance summaries
    for campaign, values in campaign_summary.items():

        count = values["record_count"]

        document = {
            "id": f"campaign_{campaign}",
            "summary_type": "campaign_performance",
            "Marketing_Campaign": campaign,
            "total_demand": values["total_demand"],
            "average_demand": values["total_demand"] / count,
            "average_marketing_effect": (
                values["total_marketing_effect"] / count
            ),
            "average_discount": values["total_discount"] / count,
            "record_count": count
        }

        gold.upsert_item(document)

    print("Campaign summaries written:", len(campaign_summary))


if __name__ == "__main__":

    print("Starting Silver to Gold transformation...")

    aggregate_records()

    print("\nWriting aggregated results to Gold...")

    write_gold_documents()

    print("\nSilver to Gold transformation completed successfully!")


