#!/bin/bash
G=a2g6
ACCOUNT=021094627638
DATA="$G-landing $G-clean $G-quarantine $G-logs"

for B in $DATA; do
  aws s3 mb s3://$B || true
  aws s3api put-public-access-block --bucket $B --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
  aws s3api put-bucket-encryption --bucket $B --server-side-encryption-configuration '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'
  aws s3api put-bucket-versioning --bucket $B --versioning-configuration Status=Enabled
done

for B in $G-landing $G-clean $G-quarantine; do
  aws s3api put-bucket-policy --bucket $B --policy "{\"Version\":\"2012-10-17\",\"Statement\":[{\"Sid\":\"DenyHTTP\",\"Effect\":\"Deny\",\"Principal\":\"*\",\"Action\":\"s3:*\",\"Resource\":[\"arn:aws:s3:::$B\",\"arn:aws:s3:::$B/*\"],\"Condition\":{\"Bool\":{\"aws:SecureTransport\":\"false\"}}}]}"
done

aws s3api put-bucket-policy --bucket $G-logs --policy "{\"Version\":\"2012-10-17\",\"Statement\":[{\"Sid\":\"AllowLogDelivery\",\"Effect\":\"Allow\",\"Principal\":{\"Service\":\"logging.s3.amazonaws.com\"},\"Action\":\"s3:PutObject\",\"Resource\":\"arn:aws:s3:::$G-logs/*\",\"Condition\":{\"StringEquals\":{\"aws:SourceAccount\":\"$ACCOUNT\"}}},{\"Sid\":\"DenyHTTP\",\"Effect\":\"Deny\",\"Principal\":\"*\",\"Action\":\"s3:*\",\"Resource\":[\"arn:aws:s3:::$G-logs\",\"arn:aws:s3:::$G-logs/*\"],\"Condition\":{\"Bool\":{\"aws:SecureTransport\":\"false\"}}}]}"

for B in $G-landing $G-clean $G-quarantine; do
  aws s3api put-bucket-logging --bucket $B --bucket-logging-status "{\"LoggingEnabled\":{\"TargetBucket\":\"$G-logs\",\"TargetPrefix\":\"$B/\"}}"
done

aws s3api put-bucket-lifecycle-configuration --bucket $G-quarantine --lifecycle-configuration '{"Rules":[{"ID":"expire-90","Status":"Enabled","Filter":{},"Expiration":{"Days":90},"NoncurrentVersionExpiration":{"NoncurrentDays":90}}]}'

aws s3api put-bucket-cors --bucket $G-landing --cors-configuration '{"CORSRules":[{"AllowedOrigins":["https://a2g6-portal.s3.amazonaws.com"],"AllowedMethods":["PUT"],"AllowedHeaders":["*"],"MaxAgeSeconds":3000}]}'

echo "Done"
