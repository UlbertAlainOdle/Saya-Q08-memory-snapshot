"""r194 isolated host-strict JSON protocol. Pure only; production execution disabled.
Never returns the legacy Prepared type or a settlement/permit. No network/write.
"""
from dataclasses import dataclass,asdict
import json,copy
from . import owner_memory_source_scope_scalar_auto_provider as SP
V=SP.V
MODE="host_strict_json_observation_v2"
STAGES=("I","S0","ACTOR","ACTUALITY","RELATION","SUPPORT","L","QUALIFY","QUALIFY_SUPPORT")
SUFFIX="\n严格遵守以下 JSON Schema（字段、类型、枚举、长度及禁止额外字段均为要求）：\n"
def need(ok,msg):
    if not ok:raise ValueError(msg)
def strict_schema(rule,depth=0):
    need(type(rule) is dict and depth<=6,"schema depth/type")
    t=rule.get("type")
    required={"type"}
    if t=="object":
        required|={"properties","required","additionalProperties"}
        need(set(rule)==required and rule["additionalProperties"] is False and type(rule["properties"]) is dict and type(rule["required"]) is list and len(rule["required"])==len(set(rule["required"])) and set(rule["required"])==set(rule["properties"]),"schema object")
        for r in rule["properties"].values():strict_schema(r,depth+1)
    elif t=="array":
        required|={"items","maxItems"}
        need(required<=set(rule)<=required|{"minItems"} and type(rule["maxItems"]) is int and type(rule.get("minItems",0)) is int and 0<=rule.get("minItems",0)<=rule["maxItems"]<=24,"schema array")
        strict_schema(rule["items"],depth+1)
    elif t=="string":
        need(required<=set(rule)<=required|{"enum","minLength","maxLength"},"schema string keys")
        if "enum" in rule:need(type(rule["enum"]) is list and bool(rule["enum"]) and all(type(x) is str for x in rule["enum"]) and len(set(rule["enum"]))==len(rule["enum"]),"schema enum")
        need(type(rule.get("minLength",0)) is int and type(rule.get("maxLength",2400)) is int and 0<=rule.get("minLength",0)<=rule.get("maxLength",2400)<=2400,"schema string bounds")
    else:raise ValueError("unsupported frozen schema type")
def schema_check(value,rule,depth=0):
    t=rule["type"]
    if t=="object":
        need(type(value) is dict and set(value)==set(rule["properties"]),"exact object fields")
        for k,x in value.items():schema_check(x,rule["properties"][k],depth+1)
    elif t=="array":
        need(type(value) is list and rule.get("minItems",0)<=len(value)<=rule["maxItems"],"array bounds")
        if all(type(x) is str for x in value):need(len(set(value))==len(value),"duplicate array ref")
        for x in value:schema_check(x,rule["items"],depth+1)
    elif t=="string":
        need(type(value) is str and rule.get("minLength",0)<=len(value)<=rule.get("maxLength",2400),"string bounds")
        if "enum" in rule:need(value in rule["enum"],"enum")
    else:raise ValueError("unsupported schema")
@dataclass(frozen=True)
class ObservationPrepared:
    protocol:str
    stage:str
    wire_json:str
    wire_sha256:str
    template_sha256:str
    schema_json:str
    schema_sha256:str
    old_prepared_sha256:str
    old_template_sha256:str
    source_sha256:str
    stable_binding_sha256:str
    candidate_sha256:str
    trace_sha256:str
    metadata_json:str
    write_authorized:bool=False
    native_settlement:bool=False

def _convert(old):
    need(type(old) is V.Prepared and old.stage in STAGES and V.digest(old.wire_json)==old.wire_sha256,"old prepared mismatch")
    wire=V.parse(old.wire_json);need(V.canonical(wire)==old.wire_json,"noncanonical old wire")
    expected={"model","temperature","top_p","max_tokens","stream","stream_options","chat_template_kwargs","messages","response_format","thinking_token_budget"}
    need(set(wire)==expected and wire["model"]==V.MODEL and wire["temperature"]==0 and wire["top_p"]==1 and wire["max_tokens"]==3072 and wire["stream"] is True and wire["stream_options"]=={"include_usage":True} and wire["chat_template_kwargs"]=={"enable_thinking":True,"reasoning_effort":"xhigh"} and wire["thinking_token_budget"]==1536,"old wire config")
    need(type(wire["temperature"]) is int and type(wire["top_p"]) is int and type(wire["max_tokens"]) is int and type(wire["thinking_token_budget"]) is int and type(wire["stream_options"]) is dict and wire["stream_options"].get("include_usage") is True and type(wire["chat_template_kwargs"]) is dict and wire["chat_template_kwargs"].get("enable_thinking") is True and type(wire["chat_template_kwargs"].get("reasoning_effort")) is str,"exact frozen runtime types")
    f=wire["response_format"]
    need(type(f) is dict and set(f)=={"type","json_schema"} and f["type"]=="json_schema" and type(f["json_schema"]) is dict and set(f["json_schema"])=={"name","strict","schema"} and f["json_schema"]["strict"] is True and type(f["json_schema"]["name"]) is str,"schema envelope")
    m=wire["messages"];need(type(m) is list and len(m)==2 and all(type(x) is dict and set(x)=={"role","content"} and type(x["content"]) is str for x in m) and [x["role"] for x in m]==["system","user"],"messages")
    need(V.objhash({"messages":m,"response_format":f})==old.template_sha256,"old template mismatch")
    schema=f["json_schema"]["schema"];strict_schema(schema)
    sj=V.canonical(schema);wh=copy.deepcopy(wire);wh.pop("response_format")
    wh["messages"][0]["content"]+=SUFFIX+sj
    need(set(wh)==expected-{"response_format"} and wh["messages"][1]==m[1],"non-schema wire drift")
    tj={"protocol":MODE,"messages":wh["messages"],"host_schema":schema,"old_template_sha256":old.template_sha256,"stage":old.stage}
    wj=V.canonical(wh)
    return ObservationPrepared(MODE,old.stage,wj,V.digest(wj),V.objhash(tj),sj,V.digest(sj),V.objhash(asdict(old)),old.template_sha256,old.source_sha256,old.stable_binding_sha256,old.candidate_sha256,old.trace_sha256,old.metadata_json)
async def _no_execute(*args,**kwargs):raise RuntimeError("host-strict observation deliberately not executable")
class ObservationProvider:
    def __init__(self):self._legacy=SP.SourceScopeScalarAutoProvider(_no_execute)
    def prepare(self,stage,current,binding,payload,candidate_sha,trace_sha,*,prior=None,typed_packet=None):
        need(stage in STAGES,"unsupported observation stage")
        old=self._legacy.prepare(stage,current,binding,payload,candidate_sha,trace_sha,prior=prior,typed_packet=typed_packet)
        return _convert(old)
    def verify(self,prepared,current,binding,payload,candidate_sha,trace_sha,*,prior=None,typed_packet=None):
        need(type(prepared) is ObservationPrepared and prepared.protocol==MODE and prepared.write_authorized is False and prepared.native_settlement is False,"wrong observation type/authority")
        expected=self.prepare(prepared.stage,current,binding,payload,candidate_sha,trace_sha,prior=prior,typed_packet=typed_packet)
        need(expected==prepared,"observation reconstructed wire/schema/source mismatch")
        return expected
    def validate_raw(self,prepared,raw,current,binding,payload,candidate_sha,trace_sha,*,prior=None,typed_packet=None):
        actual=self.verify(prepared,current,binding,payload,candidate_sha,trace_sha,prior=prior,typed_packet=typed_packet)
        obj=V.parse(raw);rule=V.parse(actual.schema_json);strict_schema(rule);schema_check(obj,rule)
        if actual.stage=="I":
            case=self._legacy.build_scope_case(current,binding)
            verdict=self._legacy.validate_importance(raw,current,binding,case["candidate"])
            need(verdict["parsed"]==obj and verdict["write_authorized"] is False and verdict["semantic_truth_proven"] is False,"original I verifier mismatch")
        return {"protocol":MODE,"stage":actual.stage,"raw_sha256":V.digest(raw),"wire_sha256":actual.wire_sha256,"schema_sha256":actual.schema_sha256,"parsed":obj,"structural_only":True,"native_settlement":False,"write_authorized":False,"semantic_truth_proven":False,"advance":False}
    async def execute(self,*args,**kwargs):raise RuntimeError("host-strict observation offline only; no settlement or model permit")

class IObservationProvider(ObservationProvider):
    """Only this narrower type may be used by future real I-only host."""
    def prepare(self,stage,current,binding,payload,candidate_sha,trace_sha,*,prior=None,typed_packet=None):
        need(stage=="I" and prior is None and typed_packet is None,"observation_I_only_no_prior_packet")
        return super().prepare(stage,current,binding,payload,candidate_sha,trace_sha)
    def verify(self,prepared,current,binding,payload,candidate_sha,trace_sha,*,prior=None,typed_packet=None):
        need(type(prepared) is ObservationPrepared and prepared.stage=="I" and prior is None and typed_packet is None,"observation_I_only_no_prior_packet")
        return super().verify(prepared,current,binding,payload,candidate_sha,trace_sha)

