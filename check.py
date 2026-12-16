import json
import boto3

s3 = boto3.client("s3")
LANDING = "a2g6-landing"
REQUIRED = ["test_id", "lab_id", "patient_id", "timestamp", "results"]
MIN_SIZE, MAX_SIZE = 50, 100_000

def check_1_json(body):
    try:
        data = json.loads(body)
    except ValueError:
        return None, "check1"
    if not all(f in data for f in REQUIRED) or not isinstance(data["results"], dict):
        return None, "check1"
    return data, None

def check_2_size(size):
    return None if MIN_SIZE <= size <= MAX_SIZE else "check2"

resp = s3.list_objects_v2(Bucket=LANDING, Prefix="incoming/")
for obj in resp.get("Contents", []):
    key, size = obj["Key"], obj["Size"]
    body = s3.get_object(Bucket=LANDING, Key=key)["Body"].read()
    fails = []
    r2 = check_2_size(size)
    if r2: fails.append(r2)
    data, r1 = check_1_json(body)
    if r1: fails.append(r1)
    print(key, "OK" if not fails else "FAIL: " + "-".join(fails))

