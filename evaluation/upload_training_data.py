from adaption import Adaption
from dotenv import load_dotenv

load_dotenv(".env")

client = Adaption()

dataset = client.datasets.upload_file(
    "data/local_training/creator_intent_training.jsonl",
    processing_mode="raw",
    column_mapping={
        "prompt": "prompt",
        "completion": "completion"
    }
)

print(f"Dataset ID: {dataset.dataset_id}")
print("Waiting for dataset processing...")

client.datasets.wait_for_completion(dataset.dataset_id)

print("Dataset processing finished.")