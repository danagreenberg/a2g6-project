import base64
import hashlib
import time
import uuid
import urllib.request
import urllib.error
import boto3
from botocore.config import Config

AWS_REGION = "us-east-1"
S3_ENDPOINT = "https://s3.amazonaws.com"
LANDING_BUCKET = "a2g6-landing"
CLEAN_BUCKET = "a2g6-clean"

s3 = boto3.client(
    "s3",
    region_name=AWS_REGION,
    endpoint_url=S3_ENDPOINT,
    config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
)

SAMPLE_BODY = (
    b'{"test_id":"BT-TEST","lab_id":"lab-001","patient_id":"P-1",'
    b'"timestamp":"2026-12-16T12:00:00Z","results":{"hemoglobin":13.5}}'
)


def sha256_b64(data):
    return base64.b64encode(hashlib.sha256(data).digest()).decode()


def put_request(url, data, headers):
    req = urllib.request.Request(url, data=data, headers=headers, method="PUT")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode("utf-8", errors="replace")


def make_presigned(body, expires_in=300):
    checksum = sha256_b64(body)
    key = f"incoming/lab-001/{uuid.uuid4()}.json"
    url = s3.generate_presigned_url(
        ClientMethod="put_object",
        Params={
            "Bucket": LANDING_BUCKET,
            "Key": key,
            "ContentType": "application/json",
            "ChecksumSHA256": checksum,
            "IfNoneMatch": "*",
        },
        ExpiresIn=expires_in,
    )
    return url, checksum


def test_2_http_rejected():
    url, checksum = make_presigned(SAMPLE_BODY)
    http_url = url.replace("https://", "http://", 1)
    status, _ = put_request(
        http_url,
        SAMPLE_BODY,
        {
            "Content-Type": "application/json",
            "x-amz-checksum-sha256": checksum,
            "If-None-Match": "*",
        },
    )
    print(f"[Scenario 2 - HTTP rejected] HTTP {status} -> {'PASS' if status == 403 else 'CHECK'}")


def test_3_expired_url():
    url, checksum = make_presigned(SAMPLE_BODY, expires_in=1)
    time.sleep(3)
    status, _ = put_request(
        url,
        SAMPLE_BODY,
        {
            "Content-Type": "application/json",
            "x-amz-checksum-sha256": checksum,
            "If-None-Match": "*",
        },
    )
    print(f"[Scenario 3 - Expired URL] HTTP {status} -> {'PASS' if status == 403 else 'CHECK'}")


def test_4_tampered_checksum():
    url, checksum = make_presigned(SAMPLE_BODY)
    tampered = SAMPLE_BODY.replace(b"13.5", b"99.9")
    status, _ = put_request(
        url,
        tampered,
        {
            "Content-Type": "application/json",
            "x-amz-checksum-sha256": checksum,
            "If-None-Match": "*",
        },
    )
    print(f"[Scenario 4 - Tampered file] HTTP {status} -> {'PASS' if status == 400 else 'CHECK'}")


def test_5_direct_clean_bypass():
    url = f"{S3_ENDPOINT}/{CLEAN_BUCKET}/lab-001/bypass-test.json"
    status, _ = put_request(url, SAMPLE_BODY, {"Content-Type": "application/json"})
    print(f"[Scenario 5 - Direct write to clean] HTTP {status} -> {'PASS' if status == 403 else 'CHECK'}")


if __name__ == "__main__":
    test_2_http_rejected()
    test_3_expired_url()
    test_4_tampered_checksum()
    test_5_direct_clean_bypass()
