"""
Sağlayıcı araç şemaları, resmî SDK'ların tür tanımlarıyla çevrimdışı (canlı API çağrısı yok):

- Anthropic: ``anthropic.types.ToolParam`` (Messages API ``tools=``), pydantic ``TypeAdapter`` ile; TypedDict fazla
  anahtarı yok saydığı için anahtarlar ayrıca SDK'nın tanımladıklarıyla karşılaştırılır.
- OpenAI: ``openai.types.chat.ChatCompletionFunctionToolParam`` ve ``openai.types.shared_params.FunctionDefinition``
  (Chat Completions ``tools=``), aynı yolla.
- Google: ``google.genai.types.Tool`` (pydantic, ``extra='forbid'``: bilinmeyen alan reddedilir).
- JSON Schema: ``parameters`` Draft 2020-12 meta-şemasına uyar (Anthropic ``input_schema``'yı JSON Schema olarak
  tanımlar); ``required``'daki her ad ``properties``'te vardır.

SDK kurulu değilse test atlanır; ``pip install -e ".[dev]"`` kurar (CI dahil).
"""
import pytest

from ltspice_llm import get_ltspice_tool_schemas

pydantic = pytest.importorskip("pydantic")

SETS = pytest.mark.parametrize("extended", [False, True], ids=["temel", "genisletilmis"])


def _keys(typed_dict):
    return set(typed_dict.__annotations__)


@SETS
def test_anthropic_sdk_accepts_every_tool(extended):
    types = pytest.importorskip("anthropic.types")
    adapter = pydantic.TypeAdapter(types.ToolParam)
    for tool in get_ltspice_tool_schemas("anthropic", include_extended=extended):
        adapter.validate_python(tool)
        assert set(tool) <= _keys(types.ToolParam), tool["name"]
        assert tool["input_schema"]["type"] == "object"


@SETS
def test_openai_sdk_accepts_every_tool(extended):
    chat = pytest.importorskip("openai.types.chat")
    shared = pytest.importorskip("openai.types.shared_params")
    adapter = pydantic.TypeAdapter(chat.ChatCompletionFunctionToolParam)
    for tool in get_ltspice_tool_schemas("openai", include_extended=extended):
        adapter.validate_python(tool)
        assert set(tool) <= _keys(chat.ChatCompletionFunctionToolParam)
        assert set(tool["function"]) <= _keys(shared.FunctionDefinition), tool["function"]["name"]


@SETS
def test_google_genai_sdk_accepts_every_tool(extended):
    types = pytest.importorskip("google.genai.types")
    (group,) = get_ltspice_tool_schemas("gemini", include_extended=extended)
    tool = types.Tool.model_validate(group)
    generic = get_ltspice_tool_schemas("generic", include_extended=extended)
    assert [d.name for d in tool.function_declarations] == [s["name"] for s in generic]


@SETS
def test_tool_names_fit_every_provider(extended):
    """En dar ortak kural: OpenAI ``FunctionDefinition.name`` "a-z, A-Z, 0-9, or contain underscores and dashes, with a
    maximum length of 64"; google-genai ``FunctionDeclaration.name`` "Must start with a letter or an underscore"."""
    import re

    names = [s["name"] for s in get_ltspice_tool_schemas("generic", include_extended=extended)]
    assert [n for n in names if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]{0,63}", n)] == []
    assert len(set(names)) == len(names)


@SETS
def test_parameters_are_valid_json_schema(extended):
    jsonschema = pytest.importorskip("jsonschema")
    for schema in get_ltspice_tool_schemas("generic", include_extended=extended):
        params = schema["parameters"]
        jsonschema.Draft202012Validator.check_schema(params)
        assert set(params.get("required", [])) <= set(params.get("properties", {})), schema["name"]
