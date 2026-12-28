"""Default-off non-writing I-stage observation ingress policy.
Inherits actual admit/handoff/delivery/drain/revoke semantics. Cannot issue a permit.
"""
import asyncio,os,secrets
from pathlib import Path
from . import owner_memory_automatic_policy as P, owner_memory_automatic_evidence as E
from . import owner_memory_host_strict_observation_v2 as H
class ObservationPolicy(P.OrdinaryPolicy):
    def __init__(self,*,enabled=False,fixture_root=None,policy_version=None,reviewer_shas=None):
        super().__init__(enabled=False)
        if enabled is not True:return
        p=Path(fixture_root).resolve()
        E.need(p.name=="fixture" and p.is_dir() and "r194-native-host-strict-contract-v1" in p.parts and str(p)==os.environ.get("HOME")==os.environ.get("SAYA_TYPED_REVIEW_LAB"),"observation_fixture_only")
        E.need(E.hx(policy_version) and type(reviewer_shas) is dict and set(reviewer_shas)=={"SUPPORT","QUALIFY_SUPPORT"} and all(E.hx(v) for v in reviewer_shas.values()),"observation_policy_pins")
        self.enabled=True;self.version=policy_version;self.execution_mode=H.MODE
        self.reviewers=dict(reviewer_shas);self.nonce=secrets.token_hex(16);self.wake=asyncio.Event()
    def issue(self,*args,**kwargs):raise ValueError("observation_never_permit")
    def permit_live(self,*args,**kwargs):return False

