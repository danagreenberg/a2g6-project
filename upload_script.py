import os
import uuid
import base64
import boto3
from botocore.config import Config
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)

AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")
LANDING_BUCKET = os.environ.get("LANDING_BUCKET", "a2g6-landing")
PORTAL_ORIGIN = os.environ.get("PORTAL_ORIGIN", "https://s3.amazonaws.com")

AUTHORIZED_LABS = {
    "lab-001",
    "lab-002",
    "lab-003",
}

PRESIGNED_URL_TTL = 300

CORS(app, origins=[PORTAL_ORIGIN])

s3_client = boto3.client(
    "s3",
    region_name=AWS_REGION,
    endpoint_url="https://s3.amazonaws.com",
    config=Config(
        signature_version="s3v4",
        s3={"addressing_style": "path"},
    ),
)


def is_valid_sha256_b64(value):
    if not isinstance(value, str):
        return False
    try:
        decoded = base64.b64decode(value, validate=True)
        return len(decoded) == 32
    except Exception:
        return False


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"}), 200


@app.route("/request-upload", methods=["POST"])
def request_upload():
    data = request.get_json(silent=True) or {}
    lab_id = (data.get("lab_id") or "").strip()
    checksum_sha256 = (data.get("checksum_sha256") or "").strip()

    if lab_id not in AUTHORIZED_LABS:
        return jsonify({"error": "Unauthorized laboratory ID"}), 403

    if not is_valid_sha256_b64(checksum_sha256):
        return jsonify({"error": "Invalid SHA-256 checksum"}), 400

    object_key = f"incoming/{lab_id}/{uuid.uuid4()}.json"

    try:
        upload_url = s3_client.generate_presigned_url(
            ClientMethod="put_object",
            Params={
                "Bucket": LANDING_BUCKET,
                "Key": object_key,
                "ContentType": "application/json",
                "ChecksumSHA256": checksum_sha256,
                "IfNoneMatch": "*",
            },
            ExpiresIn=PRESIGNED_URL_TTL,
        )
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

    return jsonify({
        "upload_url": upload_url,
        "object_key": object_key,
        "expires_in": PRESIGNED_URL_TTL,
    }), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
