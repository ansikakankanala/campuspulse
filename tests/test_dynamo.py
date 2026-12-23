import boto3
import pytest

moto = pytest.importorskip("moto")

from app.extensions import db  # noqa: E402
from app.models import RouterEntry  # noqa: E402
from app.router import dynamo  # noqa: E402
from app.router.service import route_query  # noqa: E402
from test_app import app  # noqa: E402,F401


def test_sync_match_and_unmatched(app, monkeypatch):
    for name, value in {"KEYWORD_STORE": "dynamodb", "AWS_REGION": "ap-south-1",
                        "AWS_ACCESS_KEY_ID": "x", "AWS_SECRET_ACCESS_KEY": "x"}.items():
        monkeypatch.setenv(name, value)
    with moto.mock_aws():
        client = boto3.client("dynamodb", region_name="ap-south-1")
        for name, kind in (("campuspulse-keywords", "N"), ("campuspulse-unmatched", "S")):
            client.create_table(TableName=name, BillingMode="PAY_PER_REQUEST",
                                KeySchema=[{"AttributeName": "id", "KeyType": "HASH"}],
                                AttributeDefinitions=[{"AttributeName": "id", "AttributeType": kind}])
        with app.app_context():
            db.session.add(RouterEntry(category="c", intent="i", keywords="exam date:3", answer="Monday"))
            db.session.commit()
        assert "Synced 1" in app.test_cli_runner().invoke(args=["router", "sync"]).output
        with app.test_request_context():
            assert route_query("exam date") == "Monday"
            assert route_query("hostel fees") is None
        assert dynamo.table("campuspulse-unmatched").scan()["Count"] == 1
