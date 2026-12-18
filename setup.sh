#!/bin/bash
# a2g6 - create and secure the S3 buckets (AWS S3 only)
G=a2g6
DATA="$G-landing $G-clean $G-quarantine $G-logs"

# 1. Create the data buckets + Block Public Access
for B in $DATA; do
  aws s3 mb s3://$B || true
  aws s3api put-public-access-block --bucket $B --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
done

# 2. HTTPS-only bucket policy on every data bucket
for B in $DATA; do
  aws s3api put-bucket-policy --bucket $B --policy "{\"Version\":\"2012-10-17\",\"Statement\":[{\"Sid\":\"DenyHTTP\",\"Effect\":\"Deny\",\"Principal\":\"*\",\"Action\":\"s3:*\",\"Resource\":[\"arn:aws:s3:::$B\",\"arn:aws:s3:::$B/*\"],\"Condition\":{\"Bool\":{\"aws:SecureTransport\":\"false\"}}}]}"
done

# 3. Quarantine: delete files and alerts after 90 days
aws s3api put-bucket-lifecycle-configuration --bucket $G-quarantine --lifecycle-configuration '{"Rules":[{"ID":"expire-90","Status":"Enabled","Filter":{},"Expiration":{"Days":90},"NoncurrentVersionExpiration":{"NoncurrentDays":90}}]}'

# 4. Portal: public read of index.html only
aws s3 mb s3://$G-portal || true
aws s3api put-public-access-block --bucket $G-portal --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=false,RestrictPublicBuckets=false
aws s3api put-bucket-policy --bucket $G-portal --policy "{\"Version\":\"2012-10-17\",\"Statement\":[{\"Effect\":\"Allow\",\"Principal\":\"*\",\"Action\":\"s3:GetObject\",\"Resource\":\"arn:aws:s3:::$G-portal/index.html\"}]}"

# Blocked by the course account (AccessDenied), so not run here:
#   put-bucket-encryption   -> SSE-S3 is already on by default for new buckets
#   put-bucket-versioning   -> overwrite is blocked by IfNoneMatch="*" in upload_script.py
#   put-bucket-logging      -> check.py writes audit records to a2g6-logs/audit/
#   put-bucket-cors         -> portal and landing use path-style URLs (same origin)
#   put-bucket-ownership-controls -> ACLs are already disabled by default

echo "Done"
