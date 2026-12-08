import unittest
from unittest.mock import Mock
from uuid import UUID, uuid4

import requests

from tawala.repositories.ai_model_repo import AIModelRepository
from tawala.repositories.ai_system_repo import AISystemRepository
from tawala.repositories.risk_instance_repo import RiskInstanceRepository
from tawala.repositories.risk_repo import RiskRepository
from tawala.types.ai_model import AIModelUpdate
from tawala.types.ai_system import AISystemUpdate
from tawala.types.risk import Risk, RiskCreate, RiskUpdate
from tawala.types.risk_instance import RiskInstanceCreate, RiskInstanceUpdate
from tawala.utils.config import Config
from tawala.utils.exceptions import TawalaAPIError, TawalaAuthenticationError, TawalaTimeoutError
from tawala.utils.http import HttpClient


class BackendContractTests(unittest.TestCase):
    def setUp(self):
        self.http = Mock()
        self.id = str(uuid4())
        self.user = {
            "id": str(uuid4()), "email": "user@example.invalid",
            "name": None, "created_at": "2026-01-01T00:00:00Z", "is_active": True,
        }
        self.model = {
            "id": self.id, "name": "Model", "model_type": "LLM",
            "created_at": "2026-01-01T00:00:00Z", "updated_at": "2026-01-01T00:00:00Z",
            "provider": None, "version": None, "training_date": None,
            "training_data_description": None, "evaluation_metrics": None,
            "known_limitations": None, "update_policy": None,
        }
        self.system = {
            "id": self.id, "name": "System", "description": None,
            "intended_purpose": "Help", "decision_type": None,
            "business_owner": self.user, "technical_owner": None,
            "organization_unit": None, "lifecycle_status": None,
            "eu_ai_act_risk_class": None, "human_oversight_description": None,
            "models": [self.model],
        }
        self.instance = {
            "id": self.id, "risk_id": str(uuid4()), "ai_system_id": str(uuid4()),
            "created_at": "2026-01-01T00:00:00Z",
            "owner": self.user, "collaborators": [self.user],
        }

    def test_reads_backend_users_and_nullable_risk_description(self):
        self.http.get.return_value = [self.system]
        system = AISystemRepository(self.http).list()[0]
        self.assertIsNone(system.business_owner.role)
        self.http.get.return_value = [self.instance]
        instance = RiskInstanceRepository(self.http).list()[0]
        self.assertIsNone(instance.owner.role)
        self.assertIsNone(instance.collaborators[0].role)
        self.http.get.return_value = [{"id": self.id, "title": "Risk", "description": None}]
        self.assertIsNone(RiskRepository(self.http).list()[0].description)

    def test_risk_create_and_update_serialize_backend_payload(self):
        category_id = uuid4()
        self.http.post.return_value = {"id": self.id, "title": "Risk", "description": None}
        repo = RiskRepository(self.http)
        repo.create(RiskCreate(title="Risk", category_id=category_id))
        self.http.post.assert_called_once_with(
            "/risks", json={"title": "Risk", "category_id": str(category_id), "description": None},
        )
        self.http.post.reset_mock()
        repo.create(Risk(id=self.id, title="Risk"))
        self.assertNotIn("id", self.http.post.call_args.kwargs["json"])
        self.http.put.return_value = {"id": self.id, "title": "Updated", "description": None}
        repo.update(self.id, RiskUpdate(title="Updated", description=None))
        self.http.put.assert_called_once_with(
            f"/risks/{self.id}", json={"title": "Updated", "description": None},
        )
        repo.update(self.id, {"category": "legacy"})
        self.http.put.assert_called_with(f"/risks/{self.id}", json={"category": "legacy"})

    def test_partial_updates_preserve_omitted_fields_and_serialize_values(self):
        self.http.put.return_value = self.model
        AIModelRepository(self.http).update(self.id, AIModelUpdate(name="New", provider=None))
        self.http.put.assert_called_with(
            f"/ai-portfolio/models/{self.id}", json={"name": "New", "provider": None},
        )
        self.http.put.return_value = self.system
        AISystemRepository(self.http).update(self.id, AISystemUpdate(name="New"))
        self.http.put.assert_called_with(f"/ai-portfolio/systems/{self.id}", json={"name": "New"})
        self.http.put.return_value = self.instance
        owner_id = uuid4()
        RiskInstanceRepository(self.http).update(self.id, RiskInstanceUpdate(owner_id=owner_id))
        self.http.put.assert_called_with(
            f"/risks/instances/{self.id}", json={"owner_id": str(owner_id)},
        )

    def test_detail_routes_match_backend(self):
        self.http.get.return_value = self.model
        AIModelRepository(self.http).get(self.id)
        self.http.get.assert_called_with(f"/ai-portfolio/models/{self.id}")
        self.http.get.return_value = self.system
        AISystemRepository(self.http).get(self.id)
        self.http.get.assert_called_with(f"/ai-portfolio/systems/{self.id}")

    def test_create_instance_sends_description(self):
        self.http.post.return_value = {**self.instance, "description": "Unreviewed change."}
        data = RiskInstanceCreate(
            risk_id=UUID(self.instance["risk_id"]),
            ai_system_id=UUID(self.instance["ai_system_id"]),
            description="Unreviewed change.",
        )
        result = RiskInstanceRepository(self.http).create(data)
        self.assertEqual(self.http.post.call_args.kwargs["json"]["description"], "Unreviewed change.")
        self.assertEqual(result.description, "Unreviewed change.")


class HttpContractTests(unittest.TestCase):
    def setUp(self):
        self.client = HttpClient(Config(api_key="key", base_url="https://example.invalid"))

    def test_put_authentication_payload_and_json(self):
        response = Mock(status_code=200)
        response.json.return_value = {"id": "123"}
        self.client.session.put = Mock(return_value=response)
        self.assertEqual(self.client.put("/resource", json={"name": "new"}), {"id": "123"})
        self.client.session.put.assert_called_once_with(
            "https://example.invalid/resource",
            headers={"Authorization": "ApiKey key", "Content-Type": "application/json"},
            timeout=5, json={"name": "new"},
        )

    def test_put_surfaces_authentication_api_and_timeout_errors(self):
        response = Mock(status_code=401, text="Unauthorized", url="https://example.invalid/resource")
        response.raise_for_status.side_effect = requests.HTTPError()
        self.client.session.put = Mock(return_value=response)
        with self.assertRaises(TawalaAuthenticationError):
            self.client.put("/resource")
        response.status_code = 403
        with self.assertRaises(TawalaAPIError) as error:
            self.client.put("/resource")
        self.assertEqual(error.exception.status_code, 403)
        self.client.session.put.side_effect = requests.Timeout()
        with self.assertRaises(TawalaTimeoutError):
            self.client.put("/resource")

    def test_status_retries_are_limited_to_get(self):
        retry = self.client.session.get_adapter(self.client.base_url).max_retries
        self.assertTrue(retry.is_retry("GET", 500))
        self.assertFalse(retry.is_retry("POST", 500))
        self.assertFalse(retry.is_retry("PUT", 500))


if __name__ == "__main__":
    unittest.main()
