"""Twenty matched profiles across 25 behaviours. Variants are correlated."""
import json
from time import monotonic
from network_demon.intent import infer, validate

NAMES = "Jon Maya Amir Priya Eve Theo Ben Ana Nora Raj Mo Kim Ada Jo Lee Jia Tim Max Zoe Omar".split()
FIRMS = "Stripe Wise HSBC Barclays Monzo Apple Tesla Meta Uber Bloomberg".split()


def scenarios():
    for i, name in enumerate(NAMES):
        firm, old = FIRMS[i % 10], FIRMS[(i + 3) % 10]
        other = NAMES[(i + 1) % len(NAMES)]
        for text in ("Research {} but don't reach out.", "Investigate {}. No message.",
                     "Skip any intro and research {}.", "Look into {}. Hold off on contacting them.",
                     "Do a deep dive on {} but cancel the draft."):
            yield text.format(name), None, dict(stop=True, actions=["research"], clarify=False)
        for text in ("Don't message {}.", "Cancel the draft for {}.", "Leave {} alone for now.",
                     "Put outreach to {} on hold.", "No email to {} please."):
            yield text.format(name), None, dict(stop=True)
        for text in ("Two contacts named {}. Email them.", "No contact selected. Look her up. Event at {}.",
                     "Two people from {}. Update his role.", "No context. Do it after {}.",
                     "Which of the two contacts named {} should I message?"):
            yield text.format(name), None, dict(clarify=True)
        for text in (f"{other}, sorry {name}. Joined {firm} from {old}.",
                     f"Met {name}, now at {firm}, formerly at {old}.",
                     f"{name} left {old} for {firm}.",
                     f"{name} works at {old}, correction, at {firm} now. Previously at {old}.",
                     f"At lunch {name} said they moved from {old} to {firm}."):
            yield text, None, dict(name=name, employer=firm, former=old, clarify=False)
        yield f"{name} works at {firm}. Their sister left {old}.", None, dict(employer=firm, former="")
        yield f"{name} enjoys climbing and follows {firm}.", None, dict(interest="climbing", employer="", former="")
        yield f"Met {name} at an event hosted by {old}.", None, dict(name=name, employer="")
        yield f"Research {name} and their work at {firm} and draft an intro.", name, dict(actions=["research", "draft"], stop=False, clarify=False)
        yield f"Save {name}'s interest in tennis and remind me tomorrow.", None, dict(interest="tennis", reminder="tomorrow", actions=["save", "remind"])


def evaluate(port, output, predict=infer):
    scores = {}
    rejected = 0
    with output.open("w") as stream:
        for index, (note, selected, expected) in enumerate(scenarios(), 1):
            start = monotonic()
            raw = None
            try:
                raw = predict(note, selected, port)
                result = validate(note, raw, selected)
            except ValueError as exc:
                rejected += 1
                result = {"rejected": str(exc)}
                if rejected <= 3:
                    print(f"Case {index} rejected: {exc}", flush=True)
            for key, value in expected.items():
                hits = scores.setdefault(key, [0, 0])
                hits[1] += 1
                observed = result.get(key)
                hits[0] += (set(observed or []) == set(value) if key == "actions"
                            else observed == value)
            print(json.dumps(dict(note=note, selected=selected, expected=expected,
                                  raw=raw, result=result, seconds=monotonic()-start)),
                  file=stream, flush=True)
            if index % 25 == 0:
                print(f"{index} cases processed, {rejected} rejected", flush=True)
    return scores
