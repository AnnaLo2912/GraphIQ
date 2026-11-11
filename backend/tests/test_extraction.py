"""Tests for the Phase 4 entity/relationship extraction from Gemma output."""

from __future__ import annotations

import pytest

from app.llm.extraction import (
    EXAMPLE_JSON,
    _parse_json_object,
    _validate,
    build_user_prompt,
    extract_from_text,
    is_valid_entity,
    normalize_entity,
    normalize_relation,
)
from app.llm.models import ChunkExtraction, ExtractedRelationship


class FakeClient:
    """Minimal stand-in for OllamaClient: records prompts, returns canned text."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.prompts: list[str] = []

    async def generate(self, prompt, **kwargs):
        self.prompts.append(prompt)
        if self.responses:
            return self.responses.pop(0)
        return "{}"


# --- normalization ---------------------------------------------------------


def test_normalize_entity_trims_quotes_and_whitespace():
    assert normalize_entity('  "GraphRAG"  ') == "GraphRAG"
    assert normalize_entity("\u201cRAG\u201d") == "RAG"


def test_normalize_relation_uppercases_and_uses_underscores():
    assert normalize_relation("is a part of") == "IS_A_PART_OF"
    assert normalize_relation(" uses ") == "USES"
    assert normalize_relation("Cites/refers") == "CITES/REFERS"


# --- noise-entity filter ---------------------------------------------------


def test_is_valid_entity_rejects_single_letters_and_math_noise():
    assert is_valid_entity("A") is False
    assert is_valid_entity("x") is False
    assert is_valid_entity("#{ a | \u03d5}") is False
    assert is_valid_entity("E*") is False
    assert is_valid_entity("D(\u00b7)") is False
    assert is_valid_entity("?y") is False
    assert is_valid_entity("") is False


def test_is_valid_entity_accepts_real_concepts_and_acronyms():
    assert is_valid_entity("GraphRAG") is True
    assert is_valid_entity("Knowledge Graph") is True
    assert is_valid_entity("RAG") is True
    assert is_valid_entity("LightRAG") is True
    assert is_valid_entity("EM") is True


# --- prompt building -------------------------------------------------------


def test_build_user_prompt_contains_example_and_chunk():
    prompt = build_user_prompt("hello paper text")
    assert "hello paper text" in prompt
    assert EXAMPLE_JSON in prompt


# --- JSON parsing ----------------------------------------------------------


def test_parse_plain_json():
    data = _parse_json_object('{"entities": ["A"], "relationships": []}')
    assert data == {"entities": ["A"], "relationships": []}


def test_parse_json_with_code_fences():
    raw = '```json\n{"entities": ["A"]}\n```'
    assert _parse_json_object(raw) == {"entities": ["A"]}


def test_parse_json_wrapped_in_prose():
    raw = 'Here is the result:\n{"entities": ["A"], "relationships": []}\nHope that helps.'
    assert _parse_json_object(raw) == {"entities": ["A"], "relationships": []}


def test_parse_json_raises_when_no_object():
    with pytest.raises(ValueError):
        _parse_json_object("no json here at all")


# --- validation ------------------------------------------------------------


def test_validate_deduplicates_entities_case_insensitively():
    data = {
        "entities": ["GraphRAG", "graphrag", "RAG"],
        "relationships": [],
    }
    entities, rels = _validate(data)
    assert entities == ["GraphRAG", "RAG"]
    assert rels == []


def test_validate_adds_endpoint_entities_from_relationships():
    data = {
        "entities": ["GraphRAG"],
        "relationships": [
            {"source": "GraphRAG", "relation": "uses", "target": "Knowledge Graph"}
        ],
    }
    entities, rels = _validate(data)
    # "Knowledge Graph" was not listed but is auto-added as an endpoint.
    assert "Knowledge Graph" in entities
    assert rels[0].relation == "USES"


def test_validate_deduplicates_relationships():
    data = {
        "entities": ["GraphRAG", "RAG"],
        "relationships": [
            {"source": "GraphRAG", "relation": "EXTENDS", "target": "RAG"},
            {"source": "GraphRAG", "relation": "extends", "target": "RAG"},
        ],
    }
    _, rels = _validate(data)
    assert len(rels) == 1


def test_validate_skips_non_dict_relationships():
    data = {
        "entities": ["GraphRAG", "RAG"],
        "relationships": [
            "not-a-dict",
            {"source": "GraphRAG", "relation": "X", "target": "RAG"},
        ],
    }
    _, rels = _validate(data)
    assert len(rels) == 1


def test_validate_drops_noise_entities_and_their_relationships():
    data = {
        "entities": ["A", "GraphRAG", "E*", "RAG"],
        "relationships": [
            {"source": "A", "relation": "X", "target": "GraphRAG"},
            {"source": "GraphRAG", "relation": "EXTENDS", "target": "RAG"},
        ],
    }
    entities, rels = _validate(data)
    assert entities == ["GraphRAG", "RAG"]
    assert len(rels) == 1
    assert rels[0].source == "GraphRAG"


# --- extract_from_text -----------------------------------------------------


@pytest.mark.asyncio
async def test_extract_from_text_returns_valid_data():
    client = FakeClient(
        [
            '{"entities": ["GraphRAG", "Knowledge Graph", "RAG"], '
            '"relationships": [{"source": "GraphRAG", "relation": "EXTENDS", '
            '"target": "RAG"}]}'
        ]
    )
    entities, rels = await extract_from_text(client, "some paper text")
    assert entities == ["GraphRAG", "Knowledge Graph", "RAG"]
    assert [r.relation for r in rels] == ["EXTENDS"]


@pytest.mark.asyncio
async def test_extract_from_text_reprompts_once_on_malformed():
    client = FakeClient(
        [
            "no json here",  # first attempt fails
            '{"entities": ["GraphRAG"], "relationships": []}',  # retry succeeds
        ]
    )
    entities, rels = await extract_from_text(client, "text")
    assert entities == ["GraphRAG"]
    # Two generate calls happened: original + one retry.
    assert len(client.prompts) == 2


@pytest.mark.asyncio
async def test_extract_from_text_returns_empty_after_exhausting_retries():
    client = FakeClient(["still not json", "still not json"])
    entities, rels = await extract_from_text(client, "text", retries=1)
    assert entities == []
    assert rels == []


# --- ChunkExtraction helper -------------------------------------------------


def test_chunk_extraction_model_shape():
    cx = ChunkExtraction(
        chunk_id="c1",
        document_id="d1",
        page_number=2,
        entities=["A"],
        relationships=[ExtractedRelationship(source="A", relation="X", target="B")],
    )
    assert cx.page_number == 2
    assert cx.relationships[0].relation == "X"
