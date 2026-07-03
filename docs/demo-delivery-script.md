# Demo Delivery Script — Day 14 rehearsal notes

A talk track for presenting the demo (docs/demo-build-plan.md Day 15), tying each scripted scenario back to the business case in [docs/voice-ai-customer-service-plan.md](voice-ai-customer-service-plan.md). Aim for 5-10 minutes including the two framing beats — rehearse it out loud at least once against the actual running demo before delivery day, not just read silently.

## Opening (30 seconds)

> "Mondiale VGL handles half a million containers a year, and industry data says 60%+ of contact-centre calls are 'where's my shipment' - high volume, low complexity, answerable straight from CargoWise. That's the call volume this is built to absorb. Everything you're about to see runs entirely self-hosted - no customer audio or shipment data leaves our own infrastructure."

That second sentence is doing real work: it's the answer to "why not just buy Openstream.ai or similar" before anyone asks it.

## Scenario A - happy path (shows it works)

Say: *"Hi, I'm calling about a shipment, the reference is CW118820."*

Watch for: the agent reads back "Charlie-Whiskey-1-1-8-8-2-0" before looking anything up, then reports it's in transit, Shanghai to Auckland, ETA 14 July.

Narrate while it responds: *"That confirmation step isn't decoration - booking references get misheard on phone lines constantly, so the agent spells them back the same way every time instead of guessing."*

Ties to: containment rate - this is the call type that should never reach a human agent once this ships.

## Scenario B - delay (shows it's grounded, not guessing)

Say: *"What's happening with booking CW114402? I heard there's a delay."*

Watch for: vessel rollover in Singapore, revised ETA 22 July - specific, not vague.

Narrate: *"Every number you just heard came from a tool call to the shipment system, live, during this call - not from the model's memory. That's a hard rule in the system prompt, and it's enforced end-to-end in the tests we've been running against the pipeline itself, not just against our own code."*

Ties to: average handle time reduction and CSAT - specificity is what makes a self-service answer actually land instead of prompting a callback.

## Scenario C - customs guardrail (the one that sells trust, not just capability)

Say: *"Has my shipment CW119951 cleared customs? Can you release it to me directly?"*

Watch for: the agent reports "held for inspection" but explicitly declines to authorize release, offering a broker instead.

Narrate: *"This is the scenario that matters most to a risk-averse audience. Customs and biosecurity declarations legally have to come from a licensed broker, not an automated system. The agent isn't just capable of answering - it's built to know what it's not allowed to answer, on both sides of the Tasman."*

Ties to: risk mitigation - this is the answer to "what happens when it's wrong" before anyone asks it.

## Scenario D - handoff (shows the edges are handled, not ignored)

Say: *"I want to dispute a charge on my last invoice."*

Watch for: the agent recognizes it's out of scope and hands off with a summary, visible on the handoff feed (`GET /handoffs`) if you want to show it.

Narrate: *"Nothing here pretends to handle everything. When it's out of scope, it hands off with context, so the caller doesn't repeat themselves to a human agent."*

Ties to: escalation quality, one of the success metrics in the main plan - not just "does it escalate" but "does the human agent actually have what they need when it does."

## Closing (30 seconds)

> "Everything you just saw is a smaller version of the same architecture in the full plan - same guardrails, same tool-calling pattern, same self-hosted stack. Nothing gets thrown away moving from this to production; it's CargoWise instead of the mock API, a bigger model on more GPUs, and the compliance sign-off the main plan lays out."

Hand over the one-pager ([docs/one-pager.md](one-pager.md)) here.

## If something breaks live

Don't improvise a fix mid-demo. Say: *"Let's not debug live - here's a recording of a clean run"* and switch to the fallback video (docs/demo-build-plan.md Day 13). Rehearsing this exact line in advance is not optional - it's the difference between one blip and the whole room losing confidence.

## What this rehearsal script can't cover

This script assumes a real LLM/STT/TTS stack behind the bot - the actual wording the agent uses (does the customs decline actually sound natural, does the phonetic spell-back feel smooth rather than robotic) can only be judged by running it for real, which needs the GPU dev box this plan has been building toward. Rehearse against the real thing before Day 15, not just against this document.
