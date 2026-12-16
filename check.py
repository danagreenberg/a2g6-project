import json
import time
import uuid
import sys
from datetime import datetime, timezone
import boto3
from botocore.exceptions import ClientError

s3 = boto3.client("s3")
LANDING = "a2g6-landing"
CLEAN = "a2g6-clean"
QUARANTINE = "a2g6-quarantine"
LOGS = "a2g6-logs"
REQUIRED = ["test_id", "lab_id", "patient_id", "timestamp", "results"]
MIN_SIZE, MAX_SIZE = 50, 100_000
RANGES = {"hemoglobin": (3, 25), "wbc": (0.5, 100),
          "platelets": (5, 1500), "glucose": (20, 1000)}
BAD_PATTERNS = ["<script", "javascript:", "drop table", ";--"]
EICAR_MARK = b"EICAR-STANDARD-ANTIVIRUS-TEST-FILE"

# Or's email function; until it exists, just print
try:
    from alert_email import send_alert_email
except ImportError:
    def send_alert_email(alert):
        print("EMAIL (not configured yet):", alert)

# ---------- checks ----------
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

def check_3_content(body, data):
    if EICAR_MARK in body:
        return "check3"
    for name, value in data["results"].items():
        if name not in RANGES or not isinstance(value, (int, float)):
            return "check3"
        low, high = RANGES[name]
        if not low <= value <= high:
            return "check3"
    for v in data.values():
        if isinstance(v, str):
            low_v = v.lower()
            if v[:1] in "=+@" or any(p in low_v for p in BAD_PATTERNS):
                return "check3"
    return None

def check_4_lab(key, data):
    return None if key.split("/")[1] == data["lab_id"] else "check4"

def check_5_replay(data):
    try:
        s3.head_object(Bucket=CLEAN, Key=f"{data['lab_id']}/{data['test_id']}.json")
        return "check5"
    except ClientError:
        return None

def check_6_workflow(key):
    head = s3.head_object(Bucket=LANDING, Key=key, ChecksumMode="ENABLED")
    return None if head.get("ChecksumSHA256") else "check6"

# ---------- routing ----------
def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def audit(event):
    s3.put_object(Bucket=LOGS, Key=f"audit/{now()}-{uuid.uuid4().hex[:8]}.json",
                  Body=json.dumps(event).encode())

def to_clean(key, data):
    dest = f"{data['lab_id']}/{data['test_id']}.json"
    s3.copy_object(Bucket=CLEAN, Key=dest, CopySource={"Bucket": LANDING, "Key": key},
                   Tagging="scan-status=clean", TaggingDirective="REPLACE")
    s3.delete_object(Bucket=LANDING, Key=key)
    audit({"time": now(), "file": key, "result": "clean", "dest": f"{CLEAN}/{dest}"})

def to_quarantine(key, fails):
    reason = "-".join(fails)
    dest = key.split("/", 1)[1]
    s3.copy_object(Bucket=QUARANTINE, Key=dest, CopySource={"Bucket": LANDING, "Key": key},
                   Tagging=f"scan-status=suspicious&reason={reason}", TaggingDirective="REPLACE")
    s3.delete_object(Bucket=LANDING, Key=key)
    alert = {"time": now(), "lab_id": key.split("/")[1], "file": key,
             "reason": reason, "quarantine_path": f"{QUARANTINE}/{dest}"}
    s3.put_object(Bucket=QUARANTINE, Key=f"alerts/{now()}-{uuid.uuid4().hex[:8]}.json",
                  Body=json.dumps(alert).encode())
    send_alert_email(alert)
    audit({"time": now(), "file": key, "result": "quarantine", "reason": reason})

# ---------- main ----------
def process_once():
    resp = s3.list_objects_v2(Bucket=LANDING, Prefix="incoming/")
    for obj in resp.get("Contents", []):
        key, size = obj["Key"], obj["Size"]
        body = s3.get_object(Bucket=LANDING, Key=key)["Body"].read()
        fails = []
        r2 = check_2_size(size)
        if r2: fails.append(r2)
        data, r1 = check_1_json(body)
        if r1: fails.append(r1)
        if data:
            for r in (check_3_content(body, data), check_4_lab(key, data),
                      check_5_replay(data), check_6_workflow(key)):
                if r: fails.append(r)
        if fails:
            to_quarantine(key, fails)
            print(key, "-> QUARANTINE:", "-".join(fails))
        else:
            to_clean(key, data)
            print(key, "-> CLEAN")

if __name__ == "__main__":
    if "--once" in sys.argv:
        process_once()
    else:
        while True:
            process_once()
            time.sleep(60)