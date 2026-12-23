"""DynamoDB store for the keyword router. Credentials come from the EC2 IAM role."""
import os
import uuid
from datetime import datetime, timezone

import boto3


def enabled():
    return os.getenv("KEYWORD_STORE") == "dynamodb"


def table(name):
    return boto3.resource("dynamodb", region_name=os.getenv("AWS_REGION", "ap-south-1")).Table(name)


class DynamoKeywordRepository:
    def __init__(self):
        self.entries = table("campuspulse-keywords")

    def _scan(self):
        page = self.entries.scan()
        yield from page["Items"]
        while "LastEvaluatedKey" in page:
            page = self.entries.scan(ExclusiveStartKey=page["LastEvaluatedKey"])
            yield from page["Items"]

    def list_active(self):
        return [{**i, "id": int(i["id"]), "priority": int(i["priority"])}
                for i in self._scan() if i["status"] == "active"]

    def mirror(self, rows):
        """Make the table match the admin's entries."""
        keep = {r.id for r in rows}
        stale = [i["id"] for i in self._scan() if int(i["id"]) not in keep]
        with self.entries.batch_writer() as batch:
            for r in rows:
                batch.put_item(Item={f: getattr(r, f) for f in
                                     ("id", "category", "intent", "keywords", "answer", "priority", "status")})
            for old in stale:
                batch.delete_item(Key={"id": old})


def log_unmatched(question):
    table("campuspulse-unmatched").put_item(Item={
        "id": uuid.uuid4().hex, "question": question,
        "created_at": datetime.now(timezone.utc).isoformat()})
