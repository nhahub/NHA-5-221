import json
import re
from pathlib import Path

import pytest

WORKFLOW_PATH = Path(__file__).resolve().parents[1] / "n8n" / "workflows" / "us_accidents_chatbot.json"
ALLOWED_PATHS = {
    "/analytics/overview",
    "/analytics/counts",
    "/analytics/geography",
    "/predict/options",
    "/predict",
}


@pytest.fixture(scope="module")
def workflow():
    return json.loads(WORKFLOW_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def nodes_by_name(workflow):
    return {node["name"]: node for node in workflow["nodes"]}


def tool_nodes(workflow):
    return [node for node in workflow["nodes"] if node["type"].endswith("toolHttpRequest")]


def test_workflow_is_valid_and_inactive(workflow):
    assert workflow["name"] == "US Accidents Chatbot"
    assert workflow["active"] is False


def test_required_nodes_exist(nodes_by_name):
    for name in ["Chat Trigger", "Accidents Assistant", "Groq Chat Model", "Conversation Memory"]:
        assert name in nodes_by_name


def test_node_names_and_ids_are_unique(workflow):
    names = [node["name"] for node in workflow["nodes"]]
    ids = [node["id"] for node in workflow["nodes"]]
    assert len(names) == len(set(names))
    assert len(ids) == len(set(ids))


def test_connections_reference_existing_nodes(workflow, nodes_by_name):
    for source, kinds in workflow["connections"].items():
        assert source in nodes_by_name
        for outputs in kinds.values():
            for group in outputs:
                for target in group:
                    assert target["node"] in nodes_by_name


def test_every_tool_is_connected_to_agent(workflow):
    connections = workflow["connections"]
    for node in tool_nodes(workflow):
        target = connections[node["name"]]["ai_tool"][0][0]["node"]
        assert target == "Accidents Assistant"


def test_model_and_memory_are_connected_to_agent(workflow):
    connections = workflow["connections"]
    assert connections["Groq Chat Model"]["ai_languageModel"][0][0]["node"] == "Accidents Assistant"
    assert connections["Conversation Memory"]["ai_memory"][0][0]["node"] == "Accidents Assistant"


def test_chat_trigger_feeds_agent(workflow):
    assert workflow["connections"]["Chat Trigger"]["main"][0][0]["node"] == "Accidents Assistant"


def test_tools_only_call_allowlisted_api_paths(workflow):
    urls = set()
    for node in tool_nodes(workflow):
        url = node["parameters"]["url"]
        assert url.startswith("http://host.docker.internal:8000/")
        urls.add(url.replace("http://host.docker.internal:8000", ""))
    assert urls == ALLOWED_PATHS


def test_analytics_tools_are_read_only(workflow):
    for node in tool_nodes(workflow):
        if node["parameters"]["url"].endswith("/predict"):
            assert node["parameters"]["method"] == "POST"
        else:
            assert node["parameters"]["method"] == "GET"


def test_predict_tool_sends_model_supplied_json_body(nodes_by_name):
    parameters = nodes_by_name["predict_severity"]["parameters"]
    assert parameters["sendBody"] is True
    assert "$fromAI" in parameters["jsonBody"]


def test_no_secrets_in_workflow():
    text = WORKFLOW_PATH.read_text(encoding="utf-8")
    assert not re.search(r"gsk_[A-Za-z0-9]{10,}", text)
    assert not re.search(r"(?i)api[_-]?key\"\s*:\s*\"[^\"]+\"", text)
    credentials = json.loads(text)["nodes"][2]["credentials"]["groqApi"]
    assert credentials["id"] == "REPLACE_IN_N8N"


def test_chat_trigger_restricts_origins(nodes_by_name):
    origins = nodes_by_name["Chat Trigger"]["parameters"]["options"]["allowedOrigins"]
    assert "*" not in origins
    assert origins


def test_system_prompt_contains_required_safeguards(nodes_by_name):
    prompt = nodes_by_name["Accidents Assistant"]["parameters"]["options"]["systemMessage"].lower()
    for phrase in [
        "never estimate",
        "not injury or fatality risk",
        "arbitrary sql",
        "denominator",
        "unavailable",
        "predict_options",
    ]:
        assert phrase in prompt


def test_agent_iterations_are_limited(nodes_by_name):
    assert nodes_by_name["Accidents Assistant"]["parameters"]["options"]["maxIterations"] <= 8


def test_memory_window_is_small(nodes_by_name):
    assert nodes_by_name["Conversation Memory"]["parameters"]["contextWindowLength"] <= 10
