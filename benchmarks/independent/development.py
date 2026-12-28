"""Synthetic development examples. Safe to use for debugging."""
CASES = [
    dict(note="Keep a record of Cato. He enjoys pottery. Remind me tomorrow.",
         fields=dict(name="Cato", interest="pottery", due="2027-01-01",
                     actions=["save", "remind"], clarify=False)),
    dict(note="Draft an email to Orla.", contacts=["Orla", "Orla"],
         fields=dict(matches=[1, 2], clarify=True)),
    dict(note="Draft a message for Quin.", fields=dict(name="Quin", clarify=False,
         actions=["draft"]), draft="Quin"),
    dict(note="Cancel the draft for Val.", contacts=["Val"], selected=1, pending=1,
         fields=dict(stop=True, clarify=False, actions=[])),
]
