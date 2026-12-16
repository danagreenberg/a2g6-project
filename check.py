import boto3

s3 = boto3.client("s3")
LANDING = "a2g6-landing"

resp = s3.list_objects_v2(Bucket=LANDING, Prefix="incoming/")
for obj in resp.get("Contents", []):
    print(obj["Key"], obj["Size"])

