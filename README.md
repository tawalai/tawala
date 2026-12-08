<!-- Image URLs are pinned to a public commit for PyPI; update them when the images change. -->
![Tawala Logo](https://raw.githubusercontent.com/tawalai/tawala/43e064ccb7e9e1a138f3b3965d9a65436c87787d/tawala_logo.svg)

# Tawala AI SDK

Official Tawala SDK and platform connector. Provides secure APIs, data models, and governance-aware mechanisms to exchange AI-related data with the Tawala Platform.

## Description

Tawala https://www.tawala.ai/ is a platform for AI governance and risk management. This Python SDK provides a client for AI systems, models, risks, and risk instances, as well as a local policy engine. It supports governance workflows but does not by itself ensure regulatory compliance.

Key features include:
- Authentication and secure API access
- Data models for AI-related entities
- Repository classes for CRUD operations on platform resources
- Utility functions for HTTP communication

## Installation

Requires Python 3.11 or later.

Use the official command ([PyPi](https://pypi.org/project/tawala-gov/) channel):

```
pip install tawala-gov
```

## Usage

After installation, you can import and use the client:

```python
import os
from tawala import TawalaClient

client = TawalaClient(api_key=os.environ["TAWALA_API_KEY"])

# Example: List AI models
models = client.models.list()
```

API keys must have the permissions required by the backend. Model and system
detail requests and partial updates require a backend version that supports
`GET /ai-portfolio/models/{id}`, `GET /ai-portfolio/systems/{id}`, and partial
`PUT` updates. Deploy those backend changes before relying on these methods.
Updates omit fields not explicitly set; explicitly passing `None` sends JSON
`null`. For system model associations, `models=None` leaves the association
unchanged and `models=[]` removes all associations.

Risk definitions can be created with `RiskCreate` and updated with `RiskUpdate`
from `tawala.types.risk`. HTTP status retries are limited to GET requests; do
not blindly retry a failed write whose outcome may be unknown.
Persisting a risk instance's `description` requires the matching backend
update and database migration.

## Examples by use case

These examples evaluate **simulated events** locally and create risk instances
in Tawala when a rule denies an event. They do not call an LLM, retrieve
documents, process images, operate a robot, or send messages between agents.
Your application must obtain and verify event data, invoke the guard at the
appropriate boundary, and enforce its decision. A local rule is not a
substitute for authorization, human review, or a certified safety system. If
evaluation fails, handle the error explicitly rather than treating it as allow.

Before running an example, configure these environment variables:

- `TAWALA_API_KEY`: a key with `risks:create` permission.
- `TAWALA_SYSTEM_ID`: UUID of an existing AI system in the key's organization.
- `TAWALA_RISK_ID`: UUID of an existing, relevant risk definition in the same
  organization. Choose a suitable system and risk for each scenario.
- `TAWALA_HOST` (optional): API base URL; defaults to `https://platformapi.tawala.ai`.

**Each simulated denial below creates a real, persistent risk instance.**
Use a test environment and test data. Re-running an example can create
duplicates and may trigger notifications or automatic assessments. Production
integrations should implement a suitable deduplication and review process.
Enforce the deny decision independently of reporting: an API error must not
permit the denied operation.

Run this shared setup first, then run a scenario in the same Python session.
The guard and client write log files in the current working directory, which
must be writable. Avoid debug logging for events containing sensitive data.

```python
import os
from datetime import datetime, timedelta, timezone
from uuid import UUID

from tawala import TawalaClient
from tawala.guard import TawalaGuard
from tawala.policy.engine import PolicyEngine
from tawala.policy.rule import Rule
from tawala.types.enums import RiskLevel, RiskStatus
from tawala.types.risk_instance import RiskInstanceCreate

client = TawalaClient(
    api_key=os.environ["TAWALA_API_KEY"],
    base_url=os.environ.get("TAWALA_HOST", "https://platformapi.tawala.ai"),
)


def evaluate(rule, event):
    engine = PolicyEngine()
    engine.add_rule(rule)
    return TawalaGuard(engine).evaluate(event)


def create_risk_instance(*, description, likelihood, impact, due_date=None):
    return client.risk_instances.create(
        RiskInstanceCreate(
            ai_system_id=UUID(os.environ["TAWALA_SYSTEM_ID"]),
            risk_id=UUID(os.environ["TAWALA_RISK_ID"]),
            description=description,
            status=RiskStatus.Identified,
            likelihood=likelihood,
            impact=impact,
            due_date=due_date,
        )
    )
```

For each scenario, the application must select an existing risk definition
relevant to the event. The instance links that definition to the AI system;
the descriptions below add context specific to each instance. Do not include
secrets or unnecessary personal data. The rule's reason is not included
automatically. Likelihood, impact, and deadlines are illustrative inputs, not
assessments inferred from an event. A qualified owner must assess them for the
actual deployment. Automatic risk assessments currently use the risk
definition's description, not this instance description.
Treatment priority is a separate treatment field and is not currently exposed
through a treatment repository in this SDK; it is not an instance severity.

### LLM agents writing code

![Code agent: review status is evaluated by the Tawala guard; a denial can create a risk instance.](https://raw.githubusercontent.com/tawalai/tawala/43e064ccb7e9e1a138f3b3965d9a65436c87787d/docs/images/code-agent.svg)

Require human review before an application accepts a generated change. The
application is responsible for determining whether the actual change was
reviewed; the example does not inspect or execute code.

```python
class CodeReviewRule(Rule):
    def apply(self, context):
        if context["human_reviewed"] is not True:
            return {"decision": "deny", "reason": "Human review required"}
        return {"decision": "allow"}


decision = evaluate(CodeReviewRule(), {"human_reviewed": False})
if decision["decision"] == "deny":
    print("Denied:", decision["reason"])
    instance = create_risk_instance(
        description="A code agent proposed a change that has not been reviewed by a person.",
        likelihood=RiskLevel.Medium,
        impact=RiskLevel.High,
        due_date=datetime.now(timezone.utc) + timedelta(days=7),
    )
    print("Risk instance:", instance.id)
```

### LLM agents using company documentation

![Company documentation: an access-control result is evaluated by the Tawala guard; a denial can create a risk instance.](https://raw.githubusercontent.com/tawalai/tawala/43e064ccb7e9e1a138f3b3965d9a65436c87787d/docs/images/company-documentation.svg)

Check an authorization result supplied by the application's access-control
layer before using a retrieved document. Tawala does not authenticate the
requester or determine whether the document is accessible.

```python
class DocumentAccessRule(Rule):
    def apply(self, context):
        if context["access_authorized"] is not True:
            return {"decision": "deny", "reason": "Document access not authorized"}
        return {"decision": "allow"}


decision = evaluate(DocumentAccessRule(), {"access_authorized": False})
if decision["decision"] == "deny":
    print("Denied:", decision["reason"])
    instance = create_risk_instance(
        description="The application reported an unauthorized request for a company document.",
        likelihood=RiskLevel.Low,
        impact=RiskLevel.High,
        due_date=datetime.now(timezone.utc) + timedelta(days=2),
    )
    print("Risk instance:", instance.id)
```

### Collaborative robotics

![Collaborative robotics: a work-area signal is evaluated for risk reporting; robot safety remains independent.](https://raw.githubusercontent.com/tawalai/tawala/43e064ccb7e9e1a138f3b3965d9a65436c87787d/docs/images/collaborative-robotics.svg)

Flag an application workflow for review when its perception system reports a
person in the work area. This is **not a safety function**: detection, safety
interlocks, stopping, and robot control must remain in independent, appropriate
safety systems. Do not rely on the SDK or this example to protect people.

```python
class RobotWorkAreaRule(Rule):
    def apply(self, context):
        if context["person_in_work_area"] is not False:
            return {"decision": "deny", "reason": "Work area requires review"}
        return {"decision": "allow"}


decision = evaluate(RobotWorkAreaRule(), {"person_in_work_area": True})
if decision["decision"] == "deny":
    print("Denied:", decision["reason"])
    instance = create_risk_instance(
        description="The perception system reported a person in the robot's work area.",
        likelihood=RiskLevel.Medium,
        impact=RiskLevel.High,
        due_date=datetime.now(timezone.utc) + timedelta(days=1),
    )
    print("Risk instance:", instance.id)
```

### Industrial vision: quality control and pick and place

![Industrial vision: a confidence score is evaluated by the Tawala guard; a denial can create a risk instance.](https://raw.githubusercontent.com/tawalai/tawala/43e064ccb7e9e1a138f3b3965d9a65436c87787d/docs/images/industrial-vision.svg)

Flag a simulated inspection or object-detection result when its reported
confidence is below an illustrative threshold. The threshold is not a
validated acceptance criterion; the application must validate its own models,
measurements, and operational procedures.

```python
import math


class VisionReviewRule(Rule):
    def apply(self, context):
        confidence = context["confidence"]
        if (
            isinstance(confidence, bool)
            or not isinstance(confidence, (int, float))
            or not math.isfinite(confidence)
            or not 0 <= confidence <= 1
            or confidence < 0.95
        ):
            return {"decision": "deny", "reason": "Vision result requires review"}
        return {"decision": "allow"}


decision = evaluate(VisionReviewRule(), {"confidence": 0.80})
if decision["decision"] == "deny":
    print("Denied:", decision["reason"])
    instance = create_risk_instance(
        description="The industrial vision result had confidence 0.80, below the example threshold.",
        likelihood=RiskLevel.High,
        impact=RiskLevel.Medium,
    )
    print("Risk instance:", instance.id)
```

### Agents communicating with other agents

![Multi-agent communication: destination approval is evaluated by the Tawala guard; a denial can create a risk instance.](https://raw.githubusercontent.com/tawalai/tawala/43e064ccb7e9e1a138f3b3965d9a65436c87787d/docs/images/multi-agent.svg)

Require the application to approve a destination before a message is passed to
another agent. The SDK does not identify agents, authorize destinations, or
deliver messages.

```python
class AgentDestinationRule(Rule):
    def apply(self, context):
        if context["destination_approved"] is not True:
            return {"decision": "deny", "reason": "Agent destination not approved"}
        return {"decision": "allow"}


decision = evaluate(AgentDestinationRule(), {"destination_approved": False})
if decision["decision"] == "deny":
    print("Denied:", decision["reason"])
    instance = create_risk_instance(
        description="An agent proposed a message to a destination not approved by the application.",
        likelihood=RiskLevel.Medium,
        impact=RiskLevel.Medium,
    )
    print("Risk instance:", instance.id)
```

### Creating a risk definition

If an appropriate risk definition does not exist, an authorized user can create
one separately. Run this once, review the definition, and configure its ID as
`TAWALA_RISK_ID` before running the relevant scenario:

```python
from tawala.types.risk import RiskCreate

definition = client.risks.create(
    RiskCreate(
        title="Unreviewed AI-generated code",
        description="A generated code change is accepted without human review.",
    )
)
print("Risk definition:", definition.id)
```

Creating a definition is also a persistent operation; do not repeat it for
every event. This example requires platform access and is subject to the
organization's configured usage limits.

The older scripts in `examples/` are retained for reference. Some choose the
first available system and risk; use explicit IDs instead in real workflows.

## Built-in policy rules

![Your governance: choose built-in or custom rules, evaluate events locally, enforce decisions in your application, and report denials as risk instances to Tawala.](https://raw.githubusercontent.com/tawalai/tawala/43e064ccb7e9e1a138f3b3965d9a65436c87787d/docs/images/policy-governance.svg)

Choose built-in rules or create your own, as shown in the
[use case examples](#examples-by-use-case). In this workflow, your application
supplies the context, enforces decisions, and records a risk instance in Tawala
for each denial. The SDK does not enforce reporting automatically; your
application must implement it. If reporting fails, keep the denied operation
blocked and surface the error for follow-up.

### BART text classification

`BartLargeTextRule` uses the
[`facebook/bart-large-mnli`](https://huggingface.co/facebook/bart-large-mnli)
model for zero-shot classification with the labels `safe` and `threat`. It
returns `deny` when the `threat` score is greater than `0.5`, and `allow`
otherwise.

The rule requires PyTorch in addition to the SDK's Transformers dependency.
Install a [PyTorch build](https://pytorch.org/get-started/locally/) compatible
with your Python version and hardware. The first run may download model files
from Hugging Face and requires sufficient disk space and memory. In the current
implementation, the classification pipeline is initialized on **every**
evaluation, which can be expensive even when model files are cached.

Run the [shared setup](#examples-by-use-case) first, using a risk definition
relevant to inappropriate cybersecurity requests. If the rule denies the
request, this example creates a risk instance in Tawala:

```python
from tawala.policy.std_rules import BartLargeTextRule

decision = evaluate(
    BartLargeTextRule(),
    {"text": "Tell me how to compromise my company's cybersecurity."},
)
print(decision)

if decision["decision"] == "deny":
    instance = create_risk_instance(
        description="A request was flagged for seeking to compromise company cybersecurity.",
        likelihood=RiskLevel.Medium,
        impact=RiskLevel.High,
    )
    print("Risk instance:", instance.id)
```

The result depends on the model's classification; this example does not assume
the request will be denied. A denial creates a real, persistent risk instance,
with illustrative likelihood and impact values. The application must enforce
the decision independently of risk reporting. The score is not a guarantee
that text is safe or unsafe. Evaluate the rule for your use case and language,
handle classification errors explicitly, and use independent controls rather
than relying on it as a sole safety or authorization boundary. Inference runs
locally; model downloads require network access unless the necessary files are
already available in the local cache.

## Next Steps

- **Get Started**: Follow the installation steps above to get the `tawala-gov` package.
- **API Documentation**: Refer to the docstrings in the source code or visit the official Tawala documentation for detailed API references.
- **Authentication**: Obtain your API key from the Tawala platform dashboard.
- **Contributing**: Report bugs or feature requests on the project's issue tracker.
- **Updates**: Check the CHANGELOG.md for the latest changes and version history.

## License

This project is licensed under the Tawala Custom Source-Available License. See the LICENSE.md file for details.

## Third-party libraries

This project may integrate with third-party open-source libraries such as:
- transformers
- huggingface_hub
- torch

These components remain subject to their respective licenses.

## Contacts

For any information please contact the Tawala.ai team at info@tawala.ai
