import os
import json

from sie_sdk import SIEClient

key = os.getenv("SIE_API_KEY")

if not key:
    raise SystemExit("SIE_API_KEY is not configured.")

client = SIEClient(
    base_url=os.getenv("SIE_BASE_URL")
    or "https://api.superlinked.com",
    api_key=key,
    timeout_s=120,
)

models = client.list_models()

for model in models:
    print(json.dumps(
        model,
        default=str,
        ensure_ascii=False,
    ))
